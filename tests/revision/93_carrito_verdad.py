"""Sonda 14: EL CARRITO ES LA UNICA FUENTE CONFIABLE DE STOCK.

Lo medido:
  - catalogo: IsAvailable=True y AvailableQuantity=100 SIEMPRE, en todas las
    sucursales y para todos los productos. No es un dato de stock.
  - carrito: para el Nestle acepta 33 unidades (pidiendo 999, guarda 33).
  - la ficha muestra "hasta 12 unidades" y aun asi el usuario vio sin stock.

Hipotesis: el carrito responde con la cantidad REAL de la logistica elegida.
Si en el carrito la cantidad es 0, no hay stock aunque la ficha diga que si.

Se prueban muchos SKU para ver:
  - cuantos dan 0 en el carrito con IsAvailable=True en el catalogo
  - si el carrito coincide con lo que dice la ficha
"""
import json
import sys

sys.path.insert(0, r"D:\Escritorio\MARKETMAX")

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


def stock_carrito(skus, maximo=999):
    """Stock vendible de varios SKU en UN pedido. {sku: cantidad}."""
    items = [{"id": s, "quantity": maximo, "seller": "1"} for s in skus]
    cuerpo = {"items": items, "country": "ARG", "postalCode": "5501"}
    st, b = pedir("/api/checkout/pub/orderForms/simulation?sc=1",
                  "POST", json.dumps(cuerpo))
    if st != 200:
        return {}
    d = json.loads(b)
    out = {}
    for it in d.get("items") or []:
        sid = str(it.get("id"))
        out[sid] = it.get("quantity") or 0
    return out


# ---- tomar una muestra del catalogo ----
print("tomando muestra del catalogo...")
skus = []
catalogo = {}
for pagina in range(0, 500, 50):
    st, b = pedir(f"/api/catalog_system/pub/products/search?fq=C:161&sc=1"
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
                sku = str(it.get("itemId"))
                skus.append(sku)
                catalogo[sku] = {
                    "nombre": p.get("productName"),
                    "price": co.get("Price"),
                    "avail": co.get("IsAvailable"),
                    "qty": co.get("AvailableQuantity"),
                    "ean": it.get("ean"),
                }
                break
            break
    if len(skus) >= 60:
        break

skus = skus[:60]
print(f"{len(skus)} SKU. Consultando el carrito...\n")

reales = stock_carrito(skus)

print("=" * 84)
print(f"{'SKU':<9} {'catalogo':>9} {'IsAvail':>8} {'QtyCat':>7} {'CARRITO':>8}  nombre")
print("=" * 84)
cero = coinc = 0
for s in skus:
    c = catalogo[s]
    r = reales.get(s)
    marca = ""
    if r == 0:
        cero += 1
        marca = "  <-- SIN STOCK (la ficha diria que si)"
    if r and c["qty"] and r != c["qty"]:
        coinc += 1
    print(f"{s:<9} {str(c['price']):>9} {str(c['avail']):>8} {str(c['qty']):>7} "
          f"{str(r):>8}  {(c['nombre'] or '')[:30]}{marca}")

print("\n" + "=" * 84)
print(f"SKU con 0 en el carrito: {cero} de {len(skus)}")
print(f"SKU donde el carrito NO coincide con AvailableQuantity: {coinc} de {len(skus)}")
print(f"\nAvailableQuantity del catalogo, valores distintos vistos: "
      f"{sorted(set(c['qty'] for c in catalogo.values()))}")
