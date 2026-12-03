"""Sonda 32: una compuerta de 1.000 SKUs distintos contra el carrito.

Idea: si el carrito aguanta 1.000 SKUs por pedido en vez de 50, sobran las
412 llamadas y quedan 21. Y si el tope real (que medimos en 300 cuando pediamos
2 unidades de cada uno) resultaba ser de UNIDADES y no de productos, con 1
unidad de cada uno entran 1.000.

Se prueba:
   A) 1 carrito nuevo, 1.000 SKUs distintos, 1 unidad de cada uno
   B) 1 carrito nuevo, 1.000 SKUs distintos, 2 unidades de cada uno
   C) si A entra entero, que precio trae (`sellingPrice`)
   D) si falla, en que numero exacto se planta
"""
import json
import sys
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


def material(n=1000):
    """SKUs reales del catalogo que lamentablemente solo pagina hasta 2.550."""
    vistos = {}
    d = 0
    while len(vistos) < n and d <= 2500:
        st, b = pedir(f"/api/catalog_system/pub/products/search?_from={d}"
                      f"&_to={d+49}&sc=1")
        if st not in (200, 206):
            break
        for p in json.loads(b):
            for it in (p.get("items") or []):
                if it.get("itemId") and it["itemId"] not in vistos:
                    vistos[it["itemId"]] = {
                        "sku": str(it["itemId"]),
                        "nombre": p.get("productName"),
                        "seller": str((it.get("sellers") or [{}])[0].get("sellerId") or "1"),
                        "api": ((it.get("sellers") or [{}])[0].get("commertialOffer") or {}).get("Price"),
                    }
        d += 50
    return list(vistos.values())[:n]


def carrito(lote, cant):
    st, b = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        return None, f"crear HTTP {st}"
    o = json.loads(b).get("orderFormId")
    cuerpo = json.dumps({"orderItems": [
        {"id": x["sku"], "quantity": cant, "seller": x["seller"]} for x in lote]})
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{o}/items?sc=1", "POST", cuerpo)
    if st2 != 200:
        return None, f"agregar HTTP {st2} {b2[:200]}"
    return json.loads(b2), ""


M = material(1000)
print(f"material: {len(M)} SKUs")

for cant in (1, 2):
    print("\n" + "=" * 78)
    print(f"CARRITO DE {len(M)} SKUs, {cant} unidad(es) de cada uno")
    print("=" * 78)
    d, err = carrito(M, cant)
    if d is None:
        print(f"  FAIL: {err}")
        continue
    items = d.get("items") or []
    print(f"  entraron {len(items)} de {len(M)}")
    msgs = {}
    for m in d.get("messages") or []:
        msgs[str(m.get("code"))] = msgs.get(str(m.get("code")), 0) + 1
    print(f"  mensajes: {msgs}")
    for m in (d.get("messages") or [])[:2]:
        print(f"    {m.get('code')}: {str(m.get('text'))[:90]}")
    con_precio = [i for i in items if (i.get("sellingPrice") or 0) > 0]
    print(f"  con sellingPrice>0: {len(con_precio)}")
    for it in items[:4]:
        print(f"    {str(it.get('name'))[:40]:<40} qty {it.get('quantity')} "
              f"selling {(it.get('sellingPrice') or 0)/100:>10,.2f} "
              f"price {(it.get('price') or 0)/100:>10,.2f}")
