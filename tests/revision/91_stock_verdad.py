"""Sonda 12: LA FICHA MIENTE SOBRE EL STOCK.

Situacion reportada: la ficha dice "disponible, hasta 12 unidades, $3.465",
pero al ir al carrito el producto aparece SIN STOCK.

Objetivo: encontrar una fuente que diga la verdad. Se comparan, para el mismo
producto:
  1. la ficha (lo que ve el cliente)
  2. la API del catalogo (IsAvailable / AvailableQuantity)
  3. la simulacion de carrito con CP 5501 (el carrito real)
  4. el endpoint de stock por SKU y por logistica
  5. el "intelligent search" con filtro de disponibilidad
"""
import json
import urllib.parse

import http.client

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"
EAN = "7613287529497"
SKU = "52054"
PID = "679742"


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
    c.close()
    return st, b


# region de Mendoza
st, b = pedir("/api/checkout/pub/regions?country=ARG&postalCode=5501")
rid = None
try:
    rid = json.loads(b)[0]["id"]
except Exception:
    pass

Q = urllib.parse.quote(f"alternateIds_Ean:{EAN}")

print("=" * 78)
print("1) API DEL CATALOGO (lo que usa el scraper)")
print("=" * 78)
for etq, cab in (("sin cookie", None),
                 ("con cookie de Mendoza", None)):
    st, b = pedir(f"/api/catalog_system/pub/products/search?fq={Q}&sc=1")
    d = json.loads(b) if b else []
    if d:
        for it in d[0]["items"]:
            for sl in it["sellers"]:
                if str(sl.get("sellerId")) != "1":
                    continue
                co = sl["commertialOffer"]
                print(f"  {etq:<24} Price={co.get('Price')} "
                      f"IsAvailable={co.get('IsAvailable')} "
                      f"Cantidad={co.get('AvailableQuantity')}")
                break
            break
    break

print("\n" + "=" * 78)
print("2) SIMULACION DE CARRITO (el carrito de verdad)")
print("=" * 78)
for cp in ("5501", ""):
    cuerpo = json.dumps({"items": [{"id": SKU, "quantity": 1, "seller": "1"}],
                         "country": "ARG", "postalCode": cp})
    st, b = pedir("/api/checkout/pub/orderForms/simulation?sc=1", "POST", cuerpo)
    if st != 200:
        print(f"  CP {cp or '(vacio)':<8} HTTP {st}")
        continue
    d = json.loads(b)
    it = d["items"][0] if d.get("items") else {}
    print(f"  CP {cp or '(vacio)':<8} availability={it.get('availability')} "
          f"price={it.get('price')} quantity={it.get('quantity')}")
    # mensajes de la simulacion
    for m in (d.get("messages") or [])[:3]:
        print(f"     message: {m.get('code')} - {str(m.get('text'))[:80]}")

print("\n" + "=" * 78)
print("3) PEDIR 12 UNIDADES (lo que el usuario dice que la ficha permite)")
print("=" * 78)
cuerpo = json.dumps({"items": [{"id": SKU, "quantity": 12, "seller": "1"}],
                     "country": "ARG", "postalCode": "5501"})
st, b = pedir("/api/checkout/pub/orderForms/simulation?sc=1", "POST", cuerpo)
if st == 200:
    d = json.loads(b)
    for it in d.get("items") or []:
        print(f"  quantity pedida=12 -> guardada={it.get('quantity')} "
              f"availability={it.get('availability')} price={it.get('price')}")
    for m in (d.get("messages") or [])[:5]:
        print(f"     message: {m.get('code')} - {str(m.get('text'))[:100]}")

print("\n" + "=" * 78)
print("4) ENDPOINTS DE STOCK")
print("=" * 78)
RUTAS = [
    ("logistics stock", f"/api/logistics/pvt/inventory/skus/{SKU}"),
    ("catalog stock", f"/api/catalog_system/pub/products/stockkeepingunitbyid/{SKU}"),
    ("SKU por id", f"/api/catalog_system/pvt/sku/stockkeepingunitbyid/{SKU}"),
    ("simulacion 999", None),
]
for etq, ruta in RUTAS:
    if ruta is None:
        cuerpo = json.dumps({"items": [{"id": SKU, "quantity": 999, "seller": "1"}],
                             "country": "ARG", "postalCode": "5501"})
        st, b = pedir("/api/checkout/pub/orderForms/simulation?sc=1", "POST", cuerpo)
        if st == 200:
            d = json.loads(b)
            for it in d.get("items") or []:
                print(f"  pedir 999       -> guardada={it.get('quantity')} "
                      f"availability={it.get('availability')}")
        continue
    try:
        st, b = pedir(ruta)
        print(f"  {etq:<18} HTTP {st} {len(b)}b {b[:110]}")
    except Exception as e:
        print(f"  {etq:<18} {type(e).__name__}")

print("\n" + "=" * 78)
print("5) INTELLIGENT SEARCH con filtro de disponibilidad")
print("=" * 78)
for extra, etq in (("", "sin filtro"),
                   ("&filter=ALL", "filter=ALL")):
    ruta = f"/api/io/_v/api/intelligent-search/product_search?query={EAN}&count=5{extra}"
    st, b = pedir(ruta)
    if st != 200:
        print(f"  {etq:<14} HTTP {st}")
        continue
    d = json.loads(b)
    for p in (d.get("products") or [])[:1]:
        items = p.get("items") or []
        for it in items[:1]:
            for sl in it.get("sellers") or []:
                co = sl.get("commertialOffer") or {}
                print(f"  {etq:<14} Price={co.get('Price')} "
                      f"IsAvailable={co.get('IsAvailable')} "
                      f"Quantity={co.get('AvailableQuantity')}")
