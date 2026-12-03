"""Sonda 29: ¿el orden de los productos dentro del carrito cambia el precio?

En el carrito grande (105) salieron precios raros: muchos `precio == lista`.
Se me ocurren dos explicaciones:
  (a) el descuento "exclusivo online" es UNO SOLO por pedido, y el primero de
      la lista se lo lleva. Si es asi, solo el primero tendria sellingPrice
      < price y los 49 restantes no.
  (b) el precio depende de la sucursal/zona y sin elegirla no hay descuento.

Esta sonda mira `price` vs `sellingPrice` de cada linea en un carrito de 10,
y repite con el mismo producto en distinta posicion.
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
NESTLE = "52054"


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


def catalogo(palabra="leche", n=20):
    out = []
    for d in range(0, 200, 50):
        st, b = pedir(f"/api/catalog_system/pub/products/search?ft={palabra}"
                      f"&_from={d}&_to={d+49}&sc=1")
        if st not in (200, 206):
            break
        for p in json.loads(b):
            for it in (p.get("items") or []):
                if it.get("itemId"):
                    out.append({"sku": str(it["itemId"]),
                                "nombre": p.get("productName"),
                                "seller": str((it.get("sellers") or [{}])[0].get("sellerId") or "1")})
        if len(out) >= n:
            break
    return out[:n]


M = catalogo("leche", 20) + catalogo("galleta", 20)
print(f"material: {len(M)} productos")


def carrito(items):
    st, b = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        return None
    o = json.loads(b).get("orderFormId")
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST",
                    json.dumps({"orderItems": items}))
    if st2 != 200:
        return None
    return json.loads(b2)


def lineas(d):
    for it in d.get("items") or []:
        p = (it.get("price") or 0) / 100
        sp = (it.get("sellingPrice") or 0) / 100
        q = it.get("quantity") or 0
        print(f"  {str(it.get('name'))[:44]:<44} qty {q:>3}  price {p:>10,.2f}  "
              f"selling {sp:>10,.2f}  {'DESCUENTO' if sp < p - .01 else ''}")


print("\n" + "=" * 78)
print("1) CARRITO DE 10: ¿cuantas lineas traen descuento?")
print("=" * 78)
d = carrito([{"id": x["sku"], "quantity": 2, "seller": x["seller"]} for x in M[:10]])
if d:
    lineas(d)
    con = sum(1 for i in d.get("items") or []
              if (i.get("sellingPrice") or 0) < (i.get("price") or 0) - 1)
    print(f"  lineas con descuento: {con}/{len(d.get('items') or [])}")

print("\n" + "=" * 78)
print("2) EL NESTLE PRIMERO vs ULTIMO: ¿cambia el precio?")
print("=" * 78)
otros = [{"id": x["sku"], "quantity": 1, "seller": x["seller"]} for x in M[:9]]
primero = [{"id": NESTLE, "quantity": 2, "seller": "1"}] + otros
ultimo = otros + [{"id": NESTLE, "quantity": 2, "seller": "1"}]
for nombre, items in (("primero", primero), ("ultimo", ultimo)):
    d = carrito(items)
    if not d:
        print(f"  {nombre}: FAIL")
        continue
    for it in d.get("items") or []:
        if str(it.get("id")) == NESTLE:
            p = (it.get("price") or 0) / 100
            sp = (it.get("sellingPrice") or 0) / 100
            print(f"  Nestle {nombre:<8}: price {p:>10,.2f}  selling {sp:>10,.2f}")

print("\n" + "=" * 78)
print("3) ¿EL DESCUENTO ES POR CANTIDAD? Nestle 1 / 3 / 6 unidades")
print("=" * 78)
for n in (1, 3, 6, 12):
    d = carrito([{"id": NESTLE, "quantity": n, "seller": "1"}])
    if not d:
        continue
    for it in d.get("items") or []:
        p = (it.get("price") or 0) / 100
        sp = (it.get("sellingPrice") or 0) / 100
        q = it.get("quantity")
        total = (d.get("value") or 0) / 100
        print(f"  pido {n:>2} -> qty {q:>2}  price {p:>10,.2f}  selling {sp:>10,.2f}  "
              f"total {total:>12,.2f}  unitario real {total/q if q else 0:>10,.2f}")
