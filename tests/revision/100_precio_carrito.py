"""Sonda 21: el precio del carrito real NO es el de la web (trampa nueva).

En la prueba anterior:
    simular  33 unidades -> price = 419400   (4.194,00)
    carrito  33 unidades -> price = 770000   (7.700,00)  <-- el de LISTA

Dos cosas distintas para el mismo producto. Hay que saber cual paga el cliente.

Aca se compara, para el MISMO carrito:
  - el precio de cada unidad
  - el total
  - los descuentos aplicados
  - si al llegar al checkout el precio cambia

Y se prueba con la cantidad que permite la ficha (12) y con la máxima (33).
"""
import json

import http.client

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"
SKU = "52054"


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


def ver_items(d, titulo):
    print(f"\n  --- {titulo} ---")
    for it in d.get("items") or []:
        print(f"    id={it.get('id')} qty={it.get('quantity')}")
        print(f"      price       = {it.get('price')}")
        print(f"      listPrice   = {it.get('listPrice')}")
        print(f"      sellingPrice= {it.get('sellingPrice')}")
        print(f"      priceTags   = "
              f"{[(t.get('name','')[:20], t.get('value'), t.get('rawValue')) for t in (it.get('priceTags') or [])]}")
    print(f"    value      = {d.get('value')}")
    print(f"    itemsValue = {d.get('itemsValue')}")
    for t in (d.get("totalizers") or []):
        print(f"    totalizer {t.get('id')}: {t.get('value')}")
    for m in (d.get("messages") or [])[:4]:
        print(f"    msg {m.get('code')}: {str(m.get('text'))[:70]}")


print("=" * 78)
print("1) SIMULACION con 12 unidades (lo que la ficha deja pedir)")
print("=" * 78)
cuerpo = {"items": [{"id": SKU, "quantity": 12, "seller": "1"}],
          "country": "ARG", "postalCode": "5501"}
st, b = pedir("/api/checkout/pub/orderForms/simulation?sc=1", "POST",
              json.dumps(cuerpo))
if st == 200:
    d = json.loads(b)
    ver_items(d, "simulacion 12")
    print(f"\n    POR UNIDAD: price/100 = {((d.get('items') or [{}])[0].get('price') or 0)/100}")

print("\n" + "=" * 78)
print("2) CARRITO REAL con 12 unidades")
print("=" * 78)
st, b = pedir("/api/checkout/pub/orderForm?sc=1")
of = json.loads(b) if b else {}
ofid = of.get("orderFormId")
if ofid:
    # agregar 12
    st2, b2 = pedir(f"/api/checkout/pub/orderForm/{ofid}/items?sc=1", "POST",
                    json.dumps({"orderItems": [
                        {"id": SKU, "quantity": 12, "seller": "1"}]}))
    if st2 == 200:
        d2 = json.loads(b2)
        ver_items(d2, "carrito real 12")
        it = (d2.get("items") or [{}])[0]
        print(f"\n    POR UNIDAD: price/100 = {(it.get('price') or 0)/100}")

        # traer la logistica para ver el precio final
        print("\n  --- pidiendo la logistica (el precio que se paga) ---")
        cuerpo = {"postalCode": "5501", "country": "ARG",
                  "items": [{"id": SKU, "quantity": 12, "seller": "1"}],
                  "selectedSla": None}
        st3, b3 = pedir(
            f"/api/checkout/pub/orderForm/{ofid}/shippingData?sc=1", "PUT",
            json.dumps({"logisticsInfo": [
                {"itemIndex": 0, "selectedSla": "Normal",
                 "selectedDeliveryChannel": "delivery"}]}))
        print(f"    PUT shippingData: HTTP {st3}")
        if st3 == 200:
            d3 = json.loads(b3)
            for li in (d3.get("shippingData") or {}).get("logisticsInfo") or []:
                print(f"      slas: {[s.get('id') for s in (li.get('slas') or [])][:4]}")
            ver_items(d3, "carrito con logistica")

print("\n" + "=" * 78)
print("3) LA CUENTA")
print("=" * 78)
print("  web publica      : 3.465,00 c/u   (con 7.700,00 tachado)")
print("  ficha, highlight : 'Exclusivo online 55% Off'")
print("  catalogo API     : 3.465,00")
print("  simulacion       : 4.194,00       <- de donde salio el 1.887,30")
print("  carrito real     : ver arriba")
