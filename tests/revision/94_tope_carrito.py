"""Sonda 15: distinguir "tope del carrito" de "stock real".

Evidencia:
  - AvailableQuantity del catalogo: 10, 100, 99999. Son valores FIJOS, no stock.
  - carrito con 60 SKU distintos: TODOS devolvieron 50. Suena a tope del carrito.
  - pero el Nestle devolvio 33. Ese si es un numero distinto.

Si 50 es un tope del carrito y 33 es stock real, entonces:
  - cantidad < 50  -> stock real
  - cantidad == 50 -> "50 o mas" (no se puede saber exacto)

Y si es 0, no hay stock.

Se prueba pidiendo de a poco (1, 5, 10...) para ver si el 50 se mantiene o baja.
"""
import json

import http.client

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"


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


def cuanto(sku, pedir_=9999):
    d = sim([{"id": sku, "quantity": pedir_, "seller": "1"}])
    if not d:
        return None
    for it in d.get("items") or []:
        if str(it.get("id")) == str(sku):
            return it.get("quantity")
    return 0


# SKU conocidos
NESTLE = "52054"      # dio 33
OTROS = ["201628", "188262", "185966", "83406", "6796"]

print("=" * 78)
print("1) ¿50 ES UN TOPE DEL CARRITO?")
print("=" * 78)
print("  pidiendo cantidades cada vez mas grandes:")
for sku in OTROS[:3]:
    fila = []
    for n in (1, 5, 49, 50, 51, 100, 999, 9999):
        r = cuanto(sku, n)
        fila.append(f"{n}->{r}")
    print(f"  SKU {sku}: " + "  ".join(fila))

print("\n" + "=" * 78)
print("2) EL NESTLE (el que dio 33)")
print("=" * 78)
for n in (1, 12, 33, 34, 100, 999):
    print(f"  pedir {n:>4} -> {cuanto(NESTLE, n)}")

print("\n" + "=" * 78)
print("3) ¿EL STOCK CAMBIA SI SE PIDE CON OTRO CODIGO POSTAL?")
print("=" * 78)
for cp in ("5501", "1043", "5000"):
    cuerpo = {"items": [{"id": NESTLE, "quantity": 999, "seller": "1"}],
              "country": "ARG", "postalCode": cp}
    st, b = pedir("/api/checkout/pub/orderForms/simulation?sc=1",
                  "POST", json.dumps(cuerpo))
    if st != 200:
        print(f"  CP {cp}: HTTP {st}")
        continue
    d = json.loads(b)
    for it in d.get("items") or []:
        print(f"  CP {cp}: carrito acepta {it.get('quantity')} "
              f"(precio {it.get('price')})")

print("\n" + "=" * 78)
print("4) ¿QUE DICE LA FICHA? (el 'hasta 12 unidades')")
print("=" * 78)
st, b = pedir("/api/catalog_system/pub/products/search?"
              "fq=alternateIds_Ean:7613287529497&sc=1")
d = json.loads(b) if b else []
if d:
    for it in d[0]["items"]:
        print(f"  itemId={it.get('itemId')}")
        for sl in it["sellers"]:
            if str(sl.get("sellerId")) != "1":
                continue
            co = sl["commertialOffer"]
            print(f"     IsAvailable={co.get('IsAvailable')} "
                  f"AvailableQuantity={co.get('AvailableQuantity')} "
                  f"Price={co.get('Price')}")
            break
