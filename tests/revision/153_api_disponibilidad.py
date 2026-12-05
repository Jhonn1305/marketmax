"""Sonda 66: ¿hay una API que diga "No Disponible" como la ficha?

El problema del Nestle Semi Amargo:
    API IsAvailable     = True
    carrito quantity    = 50
    FICHA               = "No Disponible"

La ficha lo sabe de alguna forma. Las candidatas:

  A) El orderForm con la SUCURSAL elegida (el que usa la web al comprar).
     La ficha puede mostrar "No Disponible" porque el pickup/sla no cubre
     ese producto en la sucursal de Mendoza.

  B) El endpoint de simulation con postalCode (el que usa la web).

  C) El catalogo con regionId de Mendoza: `IsAvailable` puede cambiar.

  D) El endpoint de inteligencia regional.

Se prueba el producto reportado en cada una.
"""
import json
import urllib.error
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
BASE = "https://www.carrefour.com.ar"
SKU = "249043"        # Nestle Semi Amargo 25g
EAN = "8445291565364"
CP = "5501"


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
        return e.code, e.read().decode("utf-8", "replace")[:200]
    except Exception as e:  # noqa: BLE001
        return 0, f"{type(e).__name__}: {e}"


print("=" * 78)
print("A) CATALOGO SIN REGION (lo que usa el scraper)")
print("=" * 78)
st, b = pedir(f"/api/catalog_system/pub/products/search"
              f"?fq=alternateIds_Ean:{EAN}&sc=1")
if st == 200:
    for p in json.loads(b):
        for it in p.get("items") or []:
            for s in it.get("sellers") or []:
                if str(s.get("sellerId")) != "1":
                    continue
                co = s.get("commertialOffer") or {}
                print(f"  IsAvailable      = {co.get('IsAvailable')}")
                print(f"  AvailableQuantity= {co.get('AvailableQuantity')}")
                print(f"  Price            = {co.get('Price')}")

print("\n" + "=" * 78)
print("B) CATALOGO CON regionId DE MENDOZA")
print("=" * 78)
st, b = pedir(f"/api/checkout/pub/regions?country=ARG&postalCode={CP}")
rid = None
if st == 200:
    reg = json.loads(b)
    rid = reg[0].get("id") if reg else None
print(f"  regionId = {rid}")
for etiqueta, extra in (("sc=1&regionId", f"sc=1&regionId={rid}"),
                        ("sc=1 (base)", "sc=1")):
    st, b = pedir(f"/api/catalog_system/pub/products/search"
                  f"?fq=alternateIds_Ean:{EAN}&{extra}")
    if st != 200:
        print(f"  {etiqueta}: HTTP {st}")
        continue
    for p in json.loads(b):
        for it in p.get("items") or []:
            for s in it.get("sellers") or []:
                if str(s.get("sellerId")) != "1":
                    continue
                co = s.get("commertialOffer") or {}
                print(f"  {etiqueta:<16} IsAvailable={co.get('IsAvailable')} "
                      f"Price={co.get('Price')}")

print("\n" + "=" * 78)
print("C) SIMULATION con postalCode (lo que usa la web para la ficha)")
print("=" * 78)
cuerpo = json.dumps({
    "items": [{"id": SKU, "quantity": 1, "seller": "1"}],
    "postalCode": CP, "country": "ARG",
})
st, b = pedir("/api/checkout/pub/orderForms/simulation?sc=1", "POST", cuerpo)
print(f"  HTTP {st}")
if st == 200:
    d = json.loads(b)
    for it in d.get("items") or []:
        print(f"    quantity={it.get('quantity')} "
              f"availability={it.get('availability')}")
    for li in (d.get("logisticsInfo") or [])[:2]:
        print(f"    logisticsInfo itemIndex={li.get('itemIndex')} "
              f"slas={[s.get('id') for s in (li.get('slas') or [])][:4]}")
    print(f"    mensajes={[m.get('code') for m in (d.get('messages') or [])][:5]}")

print("\n" + "=" * 78)
print("D) ORDERFORM con SUCURSAL elegida (pickup)")
print("=" * 78)
st, b = pedir("/api/checkout/pub/orderForm?sc=1")
oid = json.loads(b)["orderFormId"]
# elegir una sucursal de retiro de Mendoza y pedir la sla
st2, b2 = pedir(f"/api/checkout/pub/orderForm/{oid}/items?sc=1", "POST",
                json.dumps({"orderItems": [
                    {"id": SKU, "quantity": 1, "seller": "1"}]}))
d = json.loads(b2 or "{}")
for it in d.get("items") or []:
    print(f"  sin sucursal: quantity={it.get('quantity')} "
          f"availability={it.get('availability')}")

cuerpo = json.dumps({
    "logisticsInfo": [{"itemIndex": 0, "selectedSla": "pickup-in-point",
                       "selectedDeliveryChannel": "pickup-in-point"}],
    "selectedAddresses": [{"addressType": "pickup",
                           "postalCode": CP, "country": "ARG"}],
})
st3, b3 = pedir(f"/api/checkout/pub/orderForm/{oid}/shippingData?sc=1",
                "POST", cuerpo)
print(f"  set pickup: HTTP {st3}")
st4, b4 = pedir(f"/api/checkout/pub/orderForm/{oid}?sc=1")
if st4 == 200:
    d4 = json.loads(b4)
    for it in d4.get("items") or []:
        print(f"  con pickup  : quantity={it.get('quantity')} "
              f"availability={it.get('availability')}")
    for li in ((d4.get("shippingData") or {}).get("logisticsInfo") or [])[:1]:
        slas = li.get("slas") or []
        print(f"  slas disponibles: {len(slas)}")
        for s in slas[:4]:
            print(f"    {s.get('id')} | pickupPoint={s.get('pickupPointId')} "
                  f"| price={s.get('price')}")
