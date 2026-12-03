"""Sonda 4: aislar de donde sale el precio de la ficha (que es el correcto).

Hallazgo: la simulacion de carrito devuelve
    price = 419400 (4194.00, el precio de ayer)
    sellingPrice = 188730 (1887.30, lo que tenemos)
    reason = "priceTable"
    sellerChain = ["1", "carrefourar0029"]

Y el catalogo devuelve 3465, que es lo que muestra la web como
"Precio sin descuento 3.465" (con "Exclusivo online 55% Off" sobre 7700).

El 1887.30 NO esta en la web publica. Hay que ver si:
  a) la tabla de precios cambia segun el usuario/sesion
  b) hay un descuento que se acumula mal
  c) el carrito hereda una promo vieja que la ficha ya no muestra
"""
import json

import http.client

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"
SKU = "52054"


def pedir(ruta, metodo="GET", cuerpo=None, cab=None):
    h = {"User-Agent": UA, "Accept": "application/json",
         "Content-Type": "application/json"}
    if cab:
        h.update(cab)
    c = http.client.HTTPSConnection(HOST, timeout=45)
    c.request(metodo, ruta, body=cuerpo, headers=h)
    r = c.getresponse()
    b = r.read().decode("utf-8", "replace")
    st = r.status
    cookies = r.getheader("Set-Cookie") or ""
    c.close()
    return st, b, cookies


def sim(cab=None, postal="5501", extra=None):
    item = {"id": SKU, "quantity": 1, "seller": "1"}
    cuerpo = {"items": [item], "country": "ARG", "postalCode": postal}
    if extra:
        cuerpo.update(extra)
    st, b, ck = pedir("/api/checkout/pub/orderForms/simulation?sc=1",
                      "POST", json.dumps(cuerpo), cab)
    if st != 200:
        return st, None, ck
    try:
        it = json.loads(b)["items"][0]
        return st, it, ck
    except Exception:
        return st, None, ck


print("=" * 78)
print("1) SIMULACION SIN SESION (como la hace un cliente anonimo)")
print("=" * 78)
st, it, _ = sim()
if it:
    print(f"   price       = {it.get('price')}  -> {it.get('price')/100:.2f}")
    print(f"   sellingPrice= {it.get('sellingPrice')}  -> {it.get('sellingPrice')/100:.2f}")
    print(f"   listPrice   = {it.get('listPrice')}  -> {it.get('listPrice')/100:.2f}")
    print(f"   reason      = {it.get('priceDefinition', {}).get('reason')}")
    print(f"   sellerChain = {it.get('sellerChain')}")

print("\n" + "=" * 78)
print("2) SIN CODIGO POSTAL (para ver si el CP cambia la tabla)")
print("=" * 78)
for cp in ("", "5501", "1043", "5000"):
    st, it, _ = sim(postal=cp)
    if it:
        print(f"   CP {cp or '(vacio)':<8} price={it.get('price')/100:>9.2f} "
              f"selling={it.get('sellingPrice')/100:>9.2f} "
              f"reason={it.get('priceDefinition', {}).get('reason')}")
    else:
        print(f"   CP {cp or '(vacio)':<8} HTTP {st}")

print("\n" + "=" * 78)
print("3) QUE PRECIO TIENE EL PRODUCTO EN CADA TABLA")
print("=" * 78)
# la API de precios por tabla: /api/catalog_system/pub/products/prices
for sufijo in (
    f"/api/catalog_system/pub/products/prices?fq=skuId:{SKU}",
    "/api/catalog_system/pub/pricing/prices?fq=skuId:" + SKU,
    "/api/pricing/prices/" + SKU,
):
    try:
        st, b, _ = pedir(sufijo)
        print(f"   {sufijo[:58]:<58} HTTP {st} {len(b)}b")
        if st == 200 and b.strip().startswith(("[", "{")):
            print(f"      {b[:220]}")
    except Exception as e:
        print(f"   {sufijo[:58]:<58} {type(e).__name__}")

print("\n" + "=" * 78)
print("4) EL PRECIO CON CADA SUCURSAL EN EL CARRITO")
print("=" * 78)
# cambiando el seller de la cadena
for seller in ("1", "1#carrefourar0029", "1#carrefourar0042"):
    item = {"id": SKU, "quantity": 1, "seller": "1"}
    cuerpo = {"items": [item], "country": "ARG", "postalCode": "5501",
              "salesChannel": "1"}
    st, b, _ = pedir("/api/checkout/pub/orderForms/simulation?sc=1",
                     "POST", json.dumps(cuerpo))
    if st == 200:
        it2 = json.loads(b)["items"][0]
        print(f"   seller {seller:<22} price={it2.get('price')/100:>9.2f} "
              f"selling={it2.get('sellingPrice')/100:>9.2f} "
              f"chain={it2.get('sellerChain')}")
