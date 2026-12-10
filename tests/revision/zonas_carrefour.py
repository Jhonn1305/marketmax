# -*- coding: utf-8 -*-
r"""Carrefour: cuales de los 9 sellers son de Mendoza y sus puntos de retiro."""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}
SELLERS = ["carrefourar0029", "carrefourar0042", "carrefourar0137",
           "carrefourar0167", "carrefourar0191", "carrefourar0216",
           "carrefourar0218", "carrefourar0258", "carrefourar0899"]

# Nombres que ya conocemos del mapeo de regiones
NOMBRES = {
    "carrefourar0029": "Hiper Mendoza Azul",
    "carrefourar0042": "Hiper Merlo",
    "carrefourar0137": "carrefourar0137",
    "carrefourar0167": "Market Jujuy I (Maxi Lozano)",
    "carrefourar0191": "Market Mar del Plata II",
    "carrefourar0216": "Market Maipú",
    "carrefourar0218": "Market Hurlingham",
    "carrefourar0258": "Market Mosconi",
    "carrefourar0899": "Hogar & Electro",
}

print("=== nombres de las 9 regiones de Carrefour ===")
url = ("https://www.carrefour.com.ar/api/checkout/pub/regions"
       "?country=ARG&postalCode=5501&sc=1")
try:
    d = json.loads(urllib.request.urlopen(
        urllib.request.Request(url, headers=UA), timeout=25).read())
    lista = d if isinstance(d, list) else [d]
    for reg in lista:
        print(f"   region: {reg.get('id')[:40]}")
        for s in (reg.get("sellers") or []):
            print(f"      {s.get('id')}  name={s.get('name')!r}")
except Exception as e:
    print(f"   ERR {getattr(e,'code',e)}")

print()
print("=== puntos de retiro por seller (simulacion) ===")
SEG = json.load(open("D:/Escritorio/MARKETMAX/config.json",
                     encoding="utf-8")).get("vea_segment_cookie")
SIM = "https://www.carrefour.com.ar/api/checkout/pub/orderForms/simulation?sc=1"
COORDS = ["-68.8348", "-32.9394"]

for seller in SELLERS:
    cuerpo = {"country": "ARG", "geoCoordinates": COORDS,
              "items": [{"id": "1", "quantity": 1, "seller": seller}]}
    h = dict(UA)
    h["Content-Type"] = "application/json"
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            SIM, data=json.dumps(cuerpo).encode(), headers=h, method="POST"),
            timeout=25)
        dd = json.loads(r.read())
        li = (dd.get("logisticsInfo") or [{}])[0]
        slas = li.get("slas") or []
        retiro = [s.get("name") for s in slas if "Retiro" in str(s.get("name"))]
        print(f"   {seller:18} {NOMBRES.get(seller,'?'):28} "
              f"{len(slas)} SLAs, {len(retiro)} retiro")
        for n in retiro[:3]:
            print(f"         · {n}")
    except Exception as e:
        print(f"   {seller:18} {NOMBRES.get(seller,'?'):28} ERR "
              f"{getattr(e,'code',e)}")
