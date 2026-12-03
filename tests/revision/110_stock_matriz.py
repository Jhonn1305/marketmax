"""Sonda 31: el precio sale de `sellingPrice` - ¿cuantas veces trae stock?

`sellingPrice / 100` ya se confirmo como el precio real (3.465,00 Nestle).
Ahora falta el STOCK. La pregunta es: cuando pido N unidades y el carrito
devuelve `quantity` distinto de N, ¿ese `quantity` es el stock?

Pruebas:
  A) matriz de cantidades: pido 1, 2, 3, 5, 10, 20, 50, 100 de 20 productos.
     Si un producto se queda en 3 al pedir 10, 20 o 50, ese 3 es su stock.
  B) ¿se estabiliza? repetir 5 veces el mismo producto pidiendo 999.
  C) ¿coincide con lo que dice la ficha? abrir 5 productos en la web.
"""
import json
import time
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"


def pedir(ruta, metodo="GET", cuerpo=None, timeout=60):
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


def traer(palabras, n=20):
    out, vistos = [], set()
    for p in palabras:
        for d in range(0, 300, 50):
            st, b = pedir(f"/api/catalog_system/pub/products/search?ft={p}"
                          f"&_from={d}&_to={d+49}&sc=1")
            if st not in (200, 206):
                break
            for pr in json.loads(b):
                for it in (pr.get("items") or []):
                    if not it.get("itemId") or it["itemId"] in vistos:
                        continue
                    vistos.add(it["itemId"])
                    out.append({"sku": str(it["itemId"]),
                                "nombre": pr.get("productName"),
                                "seller": str((it.get("sellers") or [{}])[0].get("sellerId") or "1")})
            if len(out) >= n:
                return out[:n]
    return out[:n]


def carrito(items):
    st, b = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        return None, f"crear HTTP {st}"
    o = json.loads(b).get("orderFormId")
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                    json.dumps({"orderItems": items}))
    if st2 != 200:
        return None, f"agregar HTTP {st2}"
    d = json.loads(b2)
    porid = {str(i.get("id")): i.get("quantity") or 0 for i in d.get("items") or []}
    return porid, sorted({str(m.get("code")) for m in d.get("messages") or []})


M = traer(("leche", "galleta", "yerba", "aceite", "arroz", "cafe"), 20)
print(f"material: {len(M)} productos")

print("\n" + "=" * 78)
print("A) MATRIZ: pido N de CADA producto (uno por carrito, lote de 20)")
print("=" * 78)
print("    si el carrito se queda con el mismo numero para 10, 20 y 50,")
print("    ese numero es el STOCK\n")
print(f"  {'producto':<36} " + " ".join(f"{n:>5}" for n in (1, 2, 3, 5, 10, 20, 50, 100)))
print("  " + "-" * 82)
stock = {}
for n in (1, 2, 3, 5, 10, 20, 50, 100):
    porid, msgs = carrito([{"id": x["sku"], "quantity": n, "seller": x["seller"]} for x in M])
    if porid is None:
        print(f"  pedir {n}: FAIL {msgs}")
        continue
    for x in M:
        stock.setdefault(x["sku"], {})[n] = porid.get(x["sku"], 0)
for x in M:
    fila = stock.get(x["sku"], {})
    print(f"  {str(x['nombre'])[:36]:<36} " +
          " ".join(f"{fila.get(n, 0):>5}" for n in (1, 2, 3, 5, 10, 20, 50, 100)))

print("\n" + "=" * 78)
print("B) ESTABILIDAD: 5 veces el mismo producto pidiendo 999")
print("=" * 78)
for x in M[:6]:
    vals = []
    for k in range(5):
        porid, _ = carrito([{"id": x["sku"], "quantity": 999, "seller": x["seller"]}])
        vals.append(porid.get(x["sku"], 0) if porid else None)
        time.sleep(0.6)
    print(f"  {str(x['nombre'])[:44]:<44} {vals}  "
          f"{'ESTABLE' if len(set(vals)) == 1 else 'CAMBIA'}")
