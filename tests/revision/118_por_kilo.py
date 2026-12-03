"""Sonda 39: identificar los productos por peso y ver como los cobra el carrito.

En la sonda 117: papa y cebolla dan 614,70 y 397,80 en el carrito contra
2.049,00 y 1.989,00 en la ficha. Se sospecha que son productos POR KILO y que
el carrito multiplica por `unitMultiplier`.

Esta sonda busca en el catalogo TODO lo que se venda por peso o a granel
(`measurementUnit`, `unitMultiplier`, `UnitMultiplier`, "x kg" en el nombre),
y para cada uno imprime:

  - lo que dice el catalogo crudo (todas las claves de unidades)
  - lo que devuelve el carrito (price, sellingPrice, unitMultiplier, cantidad)
  - la división que las reconcilia
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"


def pedir(ruta, metodo="GET", cuerpo=None, timeout=120):
    datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
    req = urllib.request.Request(ruta, data=datos, method=metodo)
    req.add_header("User-Agent", UA)
    req.add_header("Accept", "application/json")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:200]
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"[:150]


print("=" * 78)
print("1) ¿QUE CAMPOS DE UNIDAD TRAE EL CATALOGO?")
print("=" * 78)
st, b = pedir(BASE + "/api/catalog_system/pub/products/search?_from=0&_to=49&sc=1")
pl = json.loads(b)
it0 = pl[0]["items"][0]
print("  claves del item:", sorted(it0.keys()))
for k in sorted(it0.keys()):
    if any(p in k.lower() for p in ("unit", "measure", "multipl", "weight", "kg")):
        print(f"    {k} = {it0[k]!r}")

print("\n" + "=" * 78)
print("2) BARRIDO: productos con multiplicador != 1 o unidad de peso")
print("=" * 78)
pesados = []
todos = 0
d = 0
while d <= 2500:
    st, b = pedir(f"{BASE}/api/catalog_system/pub/products/search?_from={d}&_to={d+49}&sc=1")
    if st not in (200, 206):
        break
    for p in json.loads(b):
        for it in (p.get("items") or []):
            if not it.get("itemId"):
                continue
            todos += 1
            um = it.get("unitMultiplier")
            mu = it.get("measurementUnit")
            nombre = p.get("productName") or ""
            if (um not in (None, 1, 1.0)) or (mu and mu.lower() != "un") \
                    or "x kg" in nombre.lower():
                co = (it.get("sellers") or [{}])[0].get("commertialOffer") or {}
                pesados.append({
                    "sku": str(it["itemId"]), "nombre": nombre,
                    "unitMultiplier": um, "measurementUnit": mu,
                    "seller": str((it.get("sellers") or [{}])[0].get("sellerId") or "1"),
                    "price": co.get("Price"), "list": co.get("ListPrice"),
                })
    d += 50
print(f"  {todos} productos revisados, {len(pesados)} con unidad rara")
print(f"  combinaciones (unitMultiplier, measurementUnit):")
from collections import Counter  # noqa: E402
c = Counter((x["unitMultiplier"], x["measurementUnit"]) for x in pesados)
for k, v in c.most_common(12):
    print(f"     {k} -> {v}")

print("\n" + "=" * 78)
print("3) EL CARRITO PARA ESOS PRODUCTOS")
print("=" * 78)
lote = pesados[:60]
if lote:
    st, b = pedir(BASE + "/api/checkout/pub/orderForm?sc=1")
    o = json.loads(b).get("orderFormId")
    st2, b2 = pedir(f"{BASE}/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                    json.dumps({"orderItems": [
                        {"id": x["sku"], "quantity": 3, "seller": x["seller"]} for x in lote]}))
    dc = json.loads(b2)
    car = {str(i.get("id")): i for i in dc.get("items") or []}
    print(f"  pedi 3 de {len(lote)} -> entraron {len(car)}")
    print(f"\n  {'producto':<32} {'um':>6} {'cat.UM':>6} {'cat':>10} "
          f"{'sell':>10} {'qty':>4} {'sell/qty':>10}")
    print("  " + "-" * 88)
    for x in lote[:25]:
        i = car.get(x["sku"])
        if not i:
            print(f"  {x['nombre'][:32]:<32} {x['unitMultiplier']:>6} "
                  f"{str(x['measurementUnit']):>6} {x['price'] or 0:>10,.2f}  -- no entro")
            continue
        sp = (i.get("sellingPrice") or 0) / 100
        q = i.get("quantity") or 0
        print(f"  {x['nombre'][:32]:<32} {i.get('unitMultiplier')!s:>6} "
              f"{str(x['measurementUnit']):>6} {x['price'] or 0:>10,.2f} "
              f"{sp:>10,.2f} {q:>4} {(sp/q if q else 0):>10,.2f}")
