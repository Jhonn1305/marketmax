"""Sonda 13b: el stock real por sucursal, sin errores de import.

Lo medido hasta ahora:
  - el catalogo dice IsAvailable=True y AvailableQuantity=100 (numero FIJO,
    siempre 100: no es el stock)
  - el carrito acepta hasta 33 unidades
  - el usuario vio "sin stock" en el carrito

Se busca donde aparece un 0 de verdad: por sucursal, y en un producto que el
catalogo marca como agotado.
"""
import base64
import json
import urllib.parse

import http.client

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"
SKU = "52054"
EAN = "7613287529497"


def pedir(ruta, metodo="GET", cuerpo=None):
    h = {"User-Agent": UA, "Accept": "application/json",
         "Content-Type": "application/json"}
    c = http.client.HTTPSConnection(HOST, timeout=45)
    c.request(metodo, ruta, body=cuerpo, headers=h)
    r = c.getresponse()
    b = r.read().decode("utf-8", "replace")
    st = r.status
    c.close()
    return st, b


def sim(items):
    cuerpo = {"items": items, "country": "ARG", "postalCode": "5501"}
    st, b = pedir("/api/checkout/pub/orderForms/simulation?sc=1",
                  "POST", json.dumps(cuerpo))
    if st != 200:
        return None
    return json.loads(b)


def stock_carrito(sku, maximo=200):
    """Cuanto acepta el carrito de ese SKU. Es el stock vendible."""
    d = sim([{"id": sku, "quantity": maximo, "seller": "1"}])
    if not d:
        return None
    for it in d.get("items") or []:
        if str(it.get("id")) == str(sku):
            return it.get("quantity")
    return 0


print("=" * 78)
print("1) EL STOCK DEL CARRITO (lo que de verdad se puede comprar)")
print("=" * 78)
n = stock_carrito(SKU)
print(f"  SKU {SKU}: el carrito acepta {n} unidades")

# ---- por sucursal: el catalogo con cada regionId ----
print("\n" + "=" * 78)
print("2) EL CATALOGO POR SUCURSAL (precio y 'cantidad')")
print("=" * 78)
st, b = pedir("/api/checkout/pub/regions?country=ARG&postalCode=5501")
rid = json.loads(b)[0]["id"]
dec = base64.b64decode(rid + "==").decode()
sucs = dec.split("#")[-1].split(";") if "#" in dec else []
for suc in sucs:
    enc = base64.b64encode(("SW#" + suc).encode()).decode().rstrip("=")
    ruta = ("/api/catalog_system/pub/products/search?"
            f"fq=alternateIds_Ean:{EAN}&sc=1&regionId="
            + urllib.parse.quote(enc, safe=""))
    st2, b2 = pedir(ruta)
    pr = qty = av = None
    if st2 == 200 and b2:
        try:
            dd = json.loads(b2)
            if dd:
                for it in dd[0]["items"]:
                    for sl in it["sellers"]:
                        if str(sl.get("sellerId")) != "1":
                            continue
                        co = sl["commertialOffer"]
                        pr, qty, av = (co.get("Price"),
                                       co.get("AvailableQuantity"),
                                       co.get("IsAvailable"))
                        break
                    break
        except (ValueError, KeyError, IndexError):
            pass
    print(f"  {suc:<20} Price={str(pr):>9} IsAvailable={str(av):>5} Cantidad={qty}")

# ---- un producto que el catalogo marca agotado ----
print("\n" + "=" * 78)
print("3) UN PRODUCTO QUE EL CATALOGO MARCA AGOTADO")
print("=" * 78)
agotado = None
for pagina in range(0, 400, 50):
    st, b = pedir(f"/api/catalog_system/pub/products/search?fq=C:10&sc=1"
                  f"&_from={pagina}&_to={pagina + 49}")
    if not b:
        break
    try:
        d = json.loads(b)
    except ValueError:
        break
    for p in d:
        for it in p.get("items") or []:
            for sl in it.get("sellers") or []:
                if str(sl.get("sellerId")) != "1":
                    continue
                co = sl["commertialOffer"]
                if co.get("IsAvailable") is False:
                    agotado = (p.get("productName"), it.get("itemId"),
                               co.get("Price"), co.get("AvailableQuantity"))
                    break
            if agotado:
                break
        if agotado:
            break
    if agotado:
        break

if agotado:
    nom, sku, pr, qty = agotado
    print(f"  {nom[:50]}")
    print(f"  SKU={sku} Price={pr} AvailableQuantity={qty} IsAvailable=False")
    n2 = stock_carrito(sku)
    print(f"  el carrito acepta: {n2} unidades  "
          f"{'<-- coincide: 0' if n2 == 0 else '<-- NO coincide'}")
    d = sim([{"id": sku, "quantity": 1, "seller": "1"}])
    if d:
        for it in d.get("items") or []:
            print(f"     availability={it.get('availability')} "
                  f"quantity={it.get('quantity')}")
        for m in (d.get("messages") or [])[:3]:
            print(f"     {m.get('code')}: {str(m.get('text'))[:80]}")
else:
    print("  (no encontre ningun producto agotado en la categoria 10)")
