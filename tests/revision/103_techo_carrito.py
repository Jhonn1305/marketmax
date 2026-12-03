"""Sonda 24: el techo de 234 productos por carrito, y el ritmo real.

La sonda 102 dejo tres cosas sin explicar:
  - con 300, 500 y 1000 productos el carrito se queda en 234 justos
  - la latencia salta de 487 ms a 1.5 s mediada (parece que el carrito
    devuelve la info y ADEMAS se repite por otro canal)
  - no se sabe si el techo es `sin stock` o un limite duro

Esta sonda mide:
  A) la cola de mensajes completa cuando pido 300 productos, para saber si
     los que faltan son "sin stock" o "no se puede"
  B) si un carrito que ya tiene 234 acepta mas
  C) el ritmo por carrito NUEVO (que es lo que va a hacer el scraper)
  D) 3 carritos en paralelo, para saber si el ritmo se multiplica
  E) cuantas veces se pueden reutilizar carritos viejos
"""
import json
import statistics
import threading
import time
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
CAT = "/api/catalog_system/pub/products/search?ft=leche&_from=%d&_to=%d&sc=1"


def pedir(ruta, metodo="GET", cuerpo=None, timeout=60):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace"), time.time() - t0
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300], time.time() - t0
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"[:200], time.time() - t0


def skus_reales(n=600):
    out = []
    d = 0
    while len(out) < n and d < n + 100:
        st, b, _ = pedir(CAT % (d, d + 49))
        if st not in (200, 206):
            break
        for p in json.loads(b):
            for it in (p.get("items") or []):
                if it.get("itemId"):
                    out.append(str(it["itemId"]))
        d += 50
    return out[:n]


def crear():
    st, b, _ = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        return None
    return json.loads(b).get("orderFormId")


def agregar(ofid, skus, cant=1):
    cuerpo = json.dumps({"orderItems": [
        {"id": s, "quantity": cant, "seller": "1"} for s in skus]})
    st, b, t = pedir(f"/api/checkout/pub/orderForm/{ofid}/items?sc=1",
                     "POST", cuerpo)
    try:
        return st, json.loads(b), t
    except ValueError:
        return st, {"_crudo": b[:300]}, t


def resumen(d):
    msgs = {}
    for m in d.get("messages") or []:
        c = str(m.get("code"))
        msgs[c] = msgs.get(c, 0) + 1
    return len(d.get("items") or []), msgs


SKUS = skus_reales(600)
print(f"material: {len(SKUS)} SKUs\n")

# ------------------------------------------------------------------ A
print("=" * 78)
print("A) PEDIR 400 PRODUCTOS EN UN CARRITO NUEVO: ¿que se queda afuera?")
print("=" * 78)
ofid = crear()
st, d, t = agregar(ofid, SKUS[:400])
n, msgs = resumen(d)
print(f"  HTTP {st} | en carrito {n} de 400 | {t:.2f} s")
print(f"  mensajes: {msgs}")
ej = [str(m.get('text'))[:70] for m in (d.get('messages') or [])[:3]]
print(f"  ejemplos: {ej}")
# cuantas unidades totales
print(f"  unidades totales: {sum(i.get('quantity') or 0 for i in d.get('items') or [])}")

# ------------------------------------------------------------------ B
print("\n" + "=" * 78)
print("B) UN CARRITO LLENO, ¿ACEPTA MAS?")
print("=" * 78)
st, d, t = agregar(ofid, SKUS[400:500])
n2, m2 = resumen(d)
print(f"  agregar 100 mas al carrito de {n}: HTTP {st} | ahora {n2} | {m2}")

# ------------------------------------------------------------------ C
print("\n" + "=" * 78)
print("C) RITMO CON CARRITO NUEVO CADA VEZ (lo que hara el scraper)")
print("=" * 78)
print(f"  {'carrito':>8} {'crear':>7} {'agregar':>8} {'items':>6} {'total':>7}")
tot = []
for k in range(6):
    t0 = time.time()
    o = crear()
    tc = time.time() - t0
    if not o:
        print(f"  {k+1:>8}   FAIL al crear")
        break
    lote = SKUS[50 * k:50 * (k + 1)]
    st, d, ta = agregar(o, lote)
    n, _ = resumen(d)
    tt = time.time() - t0
    tot.append(tt)
    print(f"  {k+1:>8} {tc*1000:>6.0f}ms {ta*1000:>7.0f}ms {n:>3}/{len(lote)} {tt:>6.2f}s")
if tot:
    print(f"\n  mediana {statistics.median(tot):.2f} s por carrito de 50 "
          f"-> {50/statistics.median(tot):.1f} productos/s")

# ------------------------------------------------------------------ D
print("\n" + "=" * 78)
print("D) 3 y 6 CARRITOS EN PARALELO: ¿el ritmo se multiplica?")
print("=" * 78)


def uno(i, out):
    t0 = time.time()
    o = crear()
    if not o:
        out[i] = (0, 0)
        return
    st, d, _ = agregar(o, SKUS[i * 20:i * 20 + 20])
    n, _ = resumen(d)
    out[i] = (n, time.time() - t0)


for hilos in (3, 6):
    out = [None] * hilos
    t0 = time.time()
    th = [threading.Thread(target=uno, args=(i, out)) for i in range(hilos)]
    [x.start() for x in th]
    [x.join() for x in th]
    tt = time.time() - t0
    ok = sum(1 for x in out if x and x[0])
    print(f"  {hilos} en paralelo: {ok}/{hilos} OK | {tt:.2f} s total | "
          f"{hilos*20/tt:.1f} productos/s | tiempos "
          f"{[round(x[1],2) if x else None for x in out]}")

# ------------------------------------------------------------------ E
print("\n" + "=" * 78)
print("E) ¿SE PUEDEN REUTILIZAR CARRITOS?")
print("=" * 78)
print("  mismo carrito, 12 tandas de 20 productos distintos, sin pausa")
o = crear()
ok = 0
tiempos = []
for k in range(12):
    t0 = time.time()
    st, d, _ = agregar(o, SKUS[20 * k:20 * (k + 1)])
    tiempos.append(time.time() - t0)
    if st == 200:
        ok += 1
    else:
        print(f"    tanda {k+1}: HTTP {st} {str(d)[:120]}")
        break
print(f"  tandas OK {ok}/12 | mediana {statistics.median(tiempos)*1000:.0f} ms "
      f"| max {max(tiempos)*1000:.0f} ms")
print(f"  el carrito termino con {len(d.get('items') or [])} items")

# ------------------------------------------------------------------ F
print("\n" + "=" * 78)
print("F) ¿UN CARRITO SOPORTA MUCHAS UNIDADES DEL MISMO PRODUCTO VARIAS VECES?")
print("=" * 78)
o = crear()
st, d, _ = agregar(o, SKUS[0:1], cant=1)
print(f"  primera vez: {resumen(d)}")
for k in range(3):
    st, d, _ = agregar(o, SKUS[0:1], cant=1)
    it = (d.get("items") or [{}])
    print(f"  sumar 1 mas: HTTP {st} -> cantidad "
          f"{[i.get('quantity') for i in it if str(i.get('id')) == SKUS[0]]}")

print("\nFIN")
