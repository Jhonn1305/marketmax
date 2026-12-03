"""Sonda 20: ¿el 33 es stock real o solo un tope?

El usuario dice: "ahora si me aparece con stock despues de salir y volver a
entrar". O sea que el estado cambia y no es fiable.

Pruebas de fuego para validar el 33:

  A) REPETIBILIDAD. Consultar 10 veces seguidas. Si da 33 siempre, es estable.
     Si baila, no sirve para nada.

  B) ¿ES POR PRODUCTO O POR CARRITO? Meter el producto SOLO y con otros al lado.
     Si el numero cambia segun lo que haya en el carrito, es un tope del
     carrito y no stock.

  C) ¿EL 33 CAMBIA CON EL TIEMPO? Comparar con lo que dio hace un rato (33).

  D) CONTRASTE CON OTRO PRODUCTO distinto del mismo rubro: si tambien da 33,
     es un numero de zona, no de producto.

  E) EL MISMO PRODUCTO EN OTRA SUCURSAL DEL GRUPO: 0029 vs 0042.

  F) ¿SE PUEDE COMPRAR 33 DE VERDAD? Simular el checkout con 33 y ver si
     aparece un mensaje de "sin stock".
"""
import json
import time

import http.client

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"
NESTLE = "52054"          # el que da 33
OTRO = "201628"           # harina, daba 50
OTRO2 = "83406"           # harina, AvailableQuantity=100 en el catalogo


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


def sim(items, cp="5501"):
    cuerpo = {"items": items, "country": "ARG", "postalCode": cp}
    st, b = pedir("/api/checkout/pub/orderForms/simulation?sc=1",
                  "POST", json.dumps(cuerpo))
    if st != 200:
        return None
    return json.loads(b)


def cuanto(sku, cp="5501", n=9999):
    d = sim([{"id": sku, "quantity": n, "seller": "1"}], cp)
    if not d:
        return None
    for it in d.get("items") or []:
        if str(it.get("id")) == str(sku):
            return it.get("quantity")
    return 0


print("=" * 76)
print("A) REPETIBILIDAD (10 consultas seguidas, mismo momento)")
print("=" * 76)
vals = []
for i in range(10):
    v = cuanto(NESTLE)
    vals.append(v)
    print(f"  {i+1:>2}: {v}")
    time.sleep(0.4)
print(f"\n  valores: {sorted(set(vals))}   "
      f"{'ESTABLE' if len(set(vals)) == 1 else 'CAMBIA'}")

print("\n" + "=" * 76)
print("B) ¿ES STOCK DEL PRODUCTO O TOPE DEL CARRITO?")
print("=" * 76)
print("  solo el Nestle, pidiendo cada vez mas:")
for n in (1, 30, 33, 34, 100, 9999):
    print(f"     pido {n:>5} -> {cuanto(NESTLE, n=n)}")

print("\n  el Nestle + otros dos productos a la vez (pidiendo 9999 de cada uno):")
d = sim([{"id": NESTLE, "quantity": 9999, "seller": "1"},
         {"id": OTRO, "quantity": 9999, "seller": "1"},
         {"id": OTRO2, "quantity": 9999, "seller": "1"}])
if d:
    for it in d.get("items") or []:
        print(f"     sku {it.get('id')}: acepta {it.get('quantity')}")

print("\n" + "=" * 76)
print("C) OTROS PRODUCTOS DEL MISMO RUBRO (si todos dan 33, es de zona)")
print("=" * 76)
for sku in (OTRO, OTRO2, "188262", "185966", "6796", "8277"):
    print(f"  sku {sku:<8} -> {cuanto(sku)}")

print("\n" + "=" * 76)
print("D) ¿HAY MENSAJES DE SIN STOCK AL PEDIR EL MAXIMO?")
print("=" * 76)
d = sim([{"id": NESTLE, "quantity": 33, "seller": "1"}])
if d:
    it = (d.get("items") or [{}])[0]
    print(f"  pedir 33 -> guardada={it.get('quantity')} "
          f"availability={it.get('availability')} price={it.get('price')}")
    print(f"  mensajes: {[(m.get('code'), str(m.get('text'))[:60]) for m in (d.get('messages') or [])[:5]]}")
    print(f"  totalizers: {d.get('totalizers')}")
    # el precio unitario y el total
    print(f"  value={d.get('value')}  itemsValue={d.get('itemsValue')}")

print("\n" + "=" * 76)
print("E) ¿EL CARRITO REAL PERMITE 33? (orderForm de verdad, no simulacion)")
print("=" * 76)
# crear un orderForm nuevo y agregar 33
st, b = pedir("/api/checkout/pub/orderForm?sc=1")
print(f"  crear carrito: HTTP {st}")
of = json.loads(b) if b else {}
if of.get("orderFormId"):
    ofid = of["orderFormId"]
    cuerpo = json.dumps({"orderItems": [
        {"id": NESTLE, "quantity": 33, "seller": "1"}]})
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{ofid}/items?sc=1",
                    "POST", cuerpo)
    print(f"  agregar 33: HTTP {st2}")
    if st2 == 200:
        d2 = json.loads(b2)
        for it in d2.get("items") or []:
            print(f"     el carrito tiene: {it.get('quantity')} unidades "
                  f"precio={it.get('price')}")
        for m in (d2.get("messages") or [])[:3]:
            print(f"     {m.get('code')}: {str(m.get('text'))[:80]}")
    else:
        print(f"     respuesta: {b2[:200]}")
