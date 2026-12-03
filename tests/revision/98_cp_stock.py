"""Sonda 19: ¿de qué depende el stock que devuelve el carrito?

Lo medido:
  - carrito con CP 5501 -> Nestle acepta 33
  - carrito con CP 1043 -> acepta 50
  - carrito sin CP      -> acepta 50

Entonces el CP cambia el stock. La pregunta: ¿cambia por el CP o por algo mas?
Y en particular: ¿la sucursal "MAXI San Martin 169" esta entre las 9 que
devuelve regions para 5501?

Prueba: iterar muchos CP de Mendoza y ver si el stock del Nestle cambia.
Si cambia con CP distintos del mismo radio, entonces es por zona/sucursal.
"""
import json

import http.client

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
HOST = "www.carrefour.com.ar"
SKU = "52054"      # Nestle: 33 en 5501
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


def stock(cp):
    cuerpo = {"items": [{"id": SKU, "quantity": 999, "seller": "1"}],
              "country": "ARG"}
    if cp:
        cuerpo["postalCode"] = cp
    st, b = pedir("/api/checkout/pub/orderForms/simulation?sc=1",
                  "POST", json.dumps(cuerpo))
    if st != 200:
        return None
    d = json.loads(b)
    for it in d.get("items") or []:
        return it.get("quantity")
    return None


# codigos postales de Mendoza capital y alrededor
CPS = {
    "5500": "Mendoza centro",
    "5501": "Godoy Cruz / San Martin (el del usuario)",
    "5502": "Mendoza oeste",
    "5503": "Guaymallen",
    "5505": "Las Heras",
    "5507": "Maipu",
    "5515": "Lujan",
    "5519": "Palmira",
    "5600": "San Rafael",
    "5410": "Capital Federal (control)",
    "5000": "Cordoba (control)",
}

print("=" * 78)
print(f"STOCK DEL SKU {SKU} (Nestle 90g) SEGUN CODIGO POSTAL")
print("=" * 78)
for cp, zona in CPS.items():
    n = stock(cp)
    marca = ""
    if cp == "5501":
        marca = "   <-- el del usuario"
    print(f"  CP {cp}  {zona:<42} acepta={str(n):>5}{marca}")

print("\n" + "=" * 78)
print("QUE SUCURSALES DEVUELVE `regions` PARA CADA CP")
print("=" * 78)
import base64
import re
for cp in ("5500", "5501", "5505"):
    st, b = pedir(f"/api/checkout/pub/regions?country=ARG&postalCode={cp}")
    try:
        d = json.loads(b)
    except ValueError:
        continue
    if not d:
        print(f"  CP {cp}: sin region")
        continue
    rid = d[0].get("id") or ""
    dec = ""
    try:
        dec = base64.b64decode(rid + "==").decode()
    except Exception:
        pass
    sucs = re.findall(r"carrefourar\d{4}", dec)
    nombres = [s.get("name") for s in (d[0].get("sellers") or [])]
    print(f"\n  CP {cp}: {len(sucs)} sucursales")
    for i, (n, nom) in enumerate(zip(sucs, nombres)):
        print(f"     {n:<18} {nom}")
