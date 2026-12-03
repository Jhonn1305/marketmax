"""Sonda 33: EL TECHO REAL. Cantidades grandes en UN carrito, un sku por vez.

`cartMaxProductCountReached` dice "límite máximo de 300 ítems", pero en la
sonda 102 pedi 50 SKUs distintos x 1.000 unidades (50.000 unidades) y entraron.
Y ahi el tope se disparaba a los 234.

Entonces el tope no es de productos NI de unidades: es de **lineas en la
respuesta** o algo asi. Esta sonda aisla la variable cantidad con un solo SKU:

  A) 1 carrito, 1 SKU, 200.000 unidades -> ¿entran?
  B) 1 carrito, 10 SKUs, 1.000 c/u      -> ¿entran los 10 a 1.000?
  C) 1 carrito, 100 SKUs, 100 c/u       -> ¿entran?
  D) 1 carrito, 300 SKUs, 50 c/u
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"


def pedir(ruta, metodo="GET", cuerpo=None, timeout=120):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(BASE + ruta, data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300]
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"[:200]


SKUS = []
d = 0
while len(SKUS) < 400 and d <= 1000:
    st, b = pedir(f"/api/catalog_system/pub/products/search?_from={d}&_to={d+49}&sc=1")
    if st not in (200, 206):
        break
    for p in json.loads(b):
        for it in (p.get("items") or []):
            if it.get("itemId"):
                SKUS.append((str(it["itemId"]),
                             str((it.get("sellers") or [{}])[0].get("sellerId") or "1")))
    d += 50
SKUS = list(dict.fromkeys(SKUS))
print(f"material: {len(SKUS)} SKUs")


def prueba(skus, cant, etiqueta):
    st, b = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        print(f"  {etiqueta}: crear carrito HTTP {st}")
        return
    o = json.loads(b).get("orderFormId")
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                    json.dumps({"orderItems": [
                        {"id": s, "quantity": cant, "seller": sl} for s, sl in skus]}))
    if st2 != 200:
        print(f"  {etiqueta}: HTTP {st2} {b2[:150]}")
        return
    d = json.loads(b2)
    it = d.get("items") or []
    tot = sum(i.get("quantity") or 0 for i in it)
    qs = sorted({i.get("quantity") for i in it})
    msgs = sorted({str(m.get("code")) for m in d.get("messages") or []})
    print(f"  {etiqueta:<34} pedi {len(skus):>4} SKUs x {cant:>8}  ->  "
          f"{len(it):>4} lineas, {tot:>9} unidades, cantidades {qs[:6]}"
          f"{'...' if len(qs) > 6 else ''}")
    print(f"  {'':<34} mensajes {msgs}")


print("\n" + "=" * 78)
print("A) UN SOLO SKU, cantidades grandes")
print("=" * 78)
for n in (100, 1000, 10000, 100000, 200000):
    prueba(SKUS[:1], n, f"1 sku x {n}")

print("\n" + "=" * 78)
print("B/C/D) MUCHOS SKUs x cantidad moderada")
print("=" * 78)
prueba(SKUS[:10], 1000, "10 skus x 1000")
prueba(SKUS[:100], 100, "100 skus x 100")
prueba(SKUS[:300], 50, "300 skus x 50")
prueba(SKUS[:300], 3, "300 skus x 3")

print("\n" + "=" * 78)
print("E) DONDE SE PLANTA: 300 SKUs x N, bajando N")
print("=" * 78)
for n in (5, 10, 20, 40, 60):
    prueba(SKUS[:300], n, f"300 skus x {n}")
