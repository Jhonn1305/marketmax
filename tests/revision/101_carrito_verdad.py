"""Sonda 22: EL CARRITO REAL ES LA FUENTE DE VERDAD (precio Y stock).

Resultado de las ultimas pruebas:
  carrito real, 12 unidades:
      price = 770000 (7.700,00 de lista)
      descuento = -5082000 (-50.820,00)
      value = 4158000  -> 41.580,00  -> /12 = 3.465,00 c/u   == LA WEB
  simulacion, 12 unidades:
      price = 419400 (4.194,00)
      -> de aca salia el 1.887,30 que teniamos mal

O sea: el carrito REAL y la SIMULACION dan precios distintos. El del carrito
real es el que paga el cliente.

Esta sonda valida el metodo en varios productos:
  1. crea un carrito real
  2. agrega N unidades
  3. lee `value / cantidad` = precio unitario REAL
  4. lee cuanto acepto = STOCK real
  5. compara con la web (una ficha abierta en el navegador)

Si coincide en todos, ese es el metodo que hay que usar en el scraper.
"""
import json

import http.client

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"

# SKU a probar: el Nestle (el del problema) y 3 mas
CASOS = [
    ("52054", "Nestle chocolate mani 90g", "https://www.carrefour.com.ar/nestle-chocolate-con-mani-90-grs-679742/p"),
    ("201628", "Harina Bulnez 000 1k", None),
    ("93891", "Aceite girasol Carrefour", None),
]


def pedir(ruta, metodo="GET", cuerpo=None, ofid=None):
    h = {"User-Agent": UA, "Accept": "application/json",
         "Content-Type": "application/json"}
    c = http.client.HTTPSConnection(HOST, timeout=45)
    c.request(metodo, ruta, body=cuerpo, headers=h)
    r = c.getresponse()
    b = r.read().decode("utf-8", "replace")
    st = r.status
    ck = [v for k, v in r.getheaders() if k.lower() == "set-cookie"]
    c.close()
    return st, b, ck


def carrito_de(sku, cantidad=9999):
    """Crea un carrito real, mete el producto, y devuelve precio y stock."""
    # 1) carrito nuevo (sin cookie previa: cada carrito es independiente)
    st, b, _ = pedir("/api/checkout/pub/orderForm?sc=1")
    if st != 200:
        return {"error": f"no se pudo crear el carrito: HTTP {st}"}
    of = json.loads(b)
    ofid = of.get("orderFormId")
    if not ofid:
        return {"error": "el carrito vino sin orderFormId"}

    # 2) agregar el producto pidiendo de mas: el carrito se queda con el stock
    st2, b2, _ = pedir(f"/api/checkout/pub/orderForm/{ofid}/items?sc=1", "POST",
                       json.dumps({"orderItems": [
                           {"id": sku, "quantity": cantidad, "seller": "1"}]}))
    if st2 != 200:
        return {"error": f"no se pudo agregar: HTTP {st2} {b2[:120]}"}
    d = json.loads(b2)

    it = None
    for x in d.get("items") or []:
        if str(x.get("id")) == str(sku):
            it = x
            break
    if not it:
        # el carrito rechazo el producto por completo
        return {"stock": 0, "precio": None,
                "mensajes": [(m.get("code"), str(m.get("text"))[:80])
                             for m in (d.get("messages") or [])[:3]]}

    qty = it.get("quantity") or 0
    value = d.get("value") or 0
    precio_unit = (value / qty / 100) if qty else None
    return {
        "stock": qty,
        "precio": round(precio_unit, 2) if precio_unit else None,
        "value": value,
        "lista": (it.get("listPrice") or 0) / 100,
        "descuentos": [(t.get("name", "")[:18], t.get("rawValue"))
                       for t in (it.get("priceTags") or [])],
        "mensajes": [(m.get("code"), str(m.get("text"))[:80])
                     for m in (d.get("messages") or [])[:3]],
    }


print("=" * 80)
print("CARRITO REAL: stock y precio unitario")
print("=" * 80)
for sku, nombre, link in CASOS:
    r = carrito_de(sku)
    print(f"\n  {nombre}  (SKU {sku})")
    if r.get("error"):
        print(f"    ERROR: {r['error']}")
        continue
    print(f"    STOCK  : {r['stock']} unidades")
    print(f"    PRECIO : {r['precio']} c/u   (value={r['value']/100:.2f} / {r['stock']})")
    print(f"    lista  : {r['lista']}")
    if r["descuentos"]:
        print(f"    desc.  : {r['descuentos']}")
    if r["mensajes"]:
        print(f"    mensajes: {r['mensajes']}")
