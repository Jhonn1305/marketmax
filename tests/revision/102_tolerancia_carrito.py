"""Sonda 23: CUANTO TOLERA LA API DEL CARRITO.

Antes de meter 20.608 productos en el scraper hay que medir tres cosas:

  1. VARIOS PRODUCTOS POR CARRITO. Si un carrito acepta 50 productos, se pide
     de a 50 en vez de 1: 20.608 / 50 = 412 carritos en vez de 20.608.
  2. RITMO. Cuantos carritos por segundo acepta antes de bloquear o aflojar.
  3. QUE PASA CUANDO SE PASA. Si bloquea, cuanto dura.

Se usa el `orderForm` REAL (no la simulacion), que es el que da el precio
bueno: value / cantidad.

Uso:  python 102_tolerancia_carrito.py
"""
import json
import random
import statistics
import time
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
CATALOGO = ("/api/catalog_system/pub/products/search?ft=leche&_from=%d&_to=%d"
            "&sc=1")

def pedir(ruta, metodo="GET", cuerpo=None, timeout=45):
    """Devuelve (status, texto, segundos)."""
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            b = r.read().decode("utf-8", "replace")
            return r.status, b, time.time() - t0
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300], time.time() - t0
    except Exception as e:  # noqa: BLE001  (timeout, DNS, reset...)
        return 0, f"{type(e).__name__}: {e}"[:200], time.time() - t0


# ---------------------------------------------------------------- catalogo
print("=" * 78)
print("0) MATERIAL: SKUs reales para las pruebas")
print("=" * 78)
st, b, t = pedir(CATALOGO % (0, 49))
if st not in (200, 206):
    print(f"  FAIL catalogo: HTTP {st} {b[:150]}")
    raise SystemExit(1)
prods = json.loads(b)
for desde in (49, 98, 147, 196):
    st, b, t = pedir(CATALOGO % (desde, desde + 49))
    if st not in (200, 206):
        break
    prods += json.loads(b)
skus = []
for p in prods:
    for it in p.get("items") or []:
        if it.get("itemId"):
            skus.append(str(it["itemId"]))
random.seed(7)
random.shuffle(skus)
skus = skus[:300]
print(f"  {len(skus)} SKUs distintos sacados de {len(prods)} productos "
      f"({t*1000:.0f} ms)")

# ---------------------------------------------------------------- carrito
def nuevo_carrito():
    st, b, t = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        return None, st, b, t
    return json.loads(b).get("orderFormId"), st, b, t


def agregar(ofid, pares):
    """pares = [(sku, cantidad)]. Devuelve (status, dict, segundos)."""
    cuerpo = json.dumps({"orderItems": [
        {"id": s, "quantity": q, "seller": "1"} for s, q in pares]})
    st, b, t = pedir(f"/api/checkout/pub/orderForm/{ofid}/items?sc=1",
                     "POST", cuerpo)
    try:
        return st, json.loads(b), t
    except ValueError:
        return st, {"_crudo": b[:200]}, t


def leer_items(d):
    """{(sku): {qty, value}} a partir de la respuesta del carrito."""
    out = {}
    for x in d.get("items") or []:
        sku = str(x.get("id"))
        out.setdefault(sku, 0)
        out[sku] += x.get("quantity") or 0
    return out


# ================================================================ 1) TAMAÑO
print("\n" + "=" * 78)
print("1) ¿CUANTOS PRODUCTOS ACEPTA UN MISMO CARRITO?")
print("=" * 78)
print("  un carrito, N productos distintos, 1 unidad de cada uno\n")
print(f"  {'N pedidos':>10} {'HTTP':>6} {'en carrito':>11} {'fallo':>7} {'seg':>6}")
for n in (5, 10, 20, 50, 100, 200):
    ofid, st, b, _ = nuevo_carrito()
    if not ofid:
        print(f"  {n:>10}  no se pudo crear el carrito: HTTP {st}")
        break
    pares = [(s, 1) for s in skus[:n]]
    st2, d, t = agregar(ofid, pares)
    items = leer_items(d)
    print(f"  {n:>10} {st2:>6} {len(items):>11} {n-len(items):>7} {t:>6.2f}")
    msgs = [m.get("code") for m in (d.get("messages") or [])]
    if msgs:
        print(f"             mensajes: {sorted(set(str(m) for m in msgs))[:4]}")

# ================================================================ 2) RITMO
print("\n" + "=" * 78)
print("2) RITMO: ¿cuantos carritos por segundo aguanta?")
print("=" * 78)
print("  mismo carrito, tandas de 20 productos, 10 tandas, sin pausa\n")


def tanda_ritmo():
    ofid, st, b, _ = nuevo_carrito()
    if not ofid:
        return None, st, b
    tiempos = []
    ok = 0
    for k in range(10):
        lote = skus[20 * k:20 * (k + 1)]
        st2, d, t = agregar(ofid, [(s, 1) for s in lote])
        tiempos.append(t)
        if st2 == 200:
            ok += 1
        else:
            return {"status": st2, "resp": str(d)[:200], "ok": ok,
                    "tiempos": tiempos}, st2, ""
    return {"status": 200, "ok": ok, "tiempos": tiempos}, 200, ""


r, st, _ = tanda_ritmo()
if r is None:
    print(f"  FAIL al crear carrito: HTTP {st}")
else:
    if r["status"] != 200:
        print(f"  FALLO en la tanda {r['ok']+1}: HTTP {r['status']} {r['resp']}")
    print(f"  tandas OK: {r['ok']}/10")
    if r["tiempos"]:
        tt = r["tiempos"]
        print(f"  latencia  min {min(tt)*1000:.0f} ms | mediana "
              f"{statistics.median(tt)*1000:.0f} ms | max {max(tt)*1000:.0f} ms")
        print(f"  ritmo     {20/sum(tt):.1f} productos/s "
              f"({sum(tt)*1000:.0f} ms total)")

# ================================================================ 3) LIMITE
print("\n" + "=" * 78)
print("3) DONDE ESTA EL LIMITE: mas y mas productos en un carrito")
print("=" * 78)
print("  un carrito nuevo por prueba, 1 unidad de cada producto\n")
print(f"  {'N':>6} {'HTTP':>6} {'OK':>5} {'err400':>7} {'otro':>6} {'seg':>7}")
for n in (300, 500, 1000):
    ofid, st, b, _ = nuevo_carrito()
    if not ofid:
        print(f"  {n:>6}  no se pudo crear el carrito: HTTP {st}")
        break
    lote = (skus * 10)[:n]
    st2, d, t = agregar(ofid, [(s, 1) for s in lote])
    items = leer_items(d)
    errs = d.get("_crudo", "")
    print(f"  {n:>6} {st2:>6} {len(items):>5} "
          f"{'si' if errs else '-':>7} {'-':>6} {t:>7.2f}")
    if errs:
        print(f"        {errs[:180]}")

print("\n" + "=" * 78)
print("FIN")
print("=" * 78)
