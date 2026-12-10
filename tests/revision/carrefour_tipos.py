# -*- coding: utf-8 -*-
r"""¿Carrefour separa Hipermercado/Market/MAXI de Express en otro seller?

La simulacion con 'seller=1' devuelve los Express. Probar otros sellers.
"""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}
SIM = "https://www.carrefour.com.ar/api/checkout/pub/orderForms/simulation?sc=1"

item = None
for linea in open("D:/Escritorio/MARKETMAX/CARREFOUR/carrefour_catalogo_v1.jsonl",
                  encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    if d.get("available") and d.get("sku"):
        item = d
        break
SKU = str(item.get("sku"))
print(f"sku de prueba: {SKU}")

# Mendoza capital
LAT, LON = -32.8895, -68.8458


def simular(seller, sc="1"):
    cuerpo = {"country": "ARG", "geoCoordinates": [str(LON), str(LAT)],
              "items": [{"id": SKU, "quantity": 1, "seller": seller}]}
    h = dict(UA)
    h["Content-Type"] = "application/json"
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            SIM.replace("sc=1", f"sc={sc}"),
            data=json.dumps(cuerpo).encode(), headers=h, method="POST"),
            timeout=30)
        return json.loads(r.read())
    except Exception as e:
        return {"_e": str(getattr(e, "code", e))}


print()
print("=== con cada seller de la region ===")
for seller in ["1", "carrefourar0029", "carrefourar0042"]:
    d = simular(seller)
    if "_e" in d:
        print(f"   seller={seller:18} ERR {d['_e']}")
        continue
    li = (d.get("logisticsInfo") or [{}])[0]
    slas = li.get("slas") or []
    puntos = [s.get("pickupStoreInfo", {}).get("friendlyName")
              for s in slas if (s.get("pickupStoreInfo") or {}).get("isPickupStore")]
    print(f"   seller={seller:18} {len(slas)} SLAs, {len(puntos)} puntos")
    for p in puntos[:3]:
        print(f"      · {p}")

print()
print("=== ¿hay un seller aparte para hipermercado? ===")
print("   Los 9 sellers de la region:")
url = ("https://www.carrefour.com.ar/api/checkout/pub/regions"
       "?country=ARG&postalCode=5501&sc=1")
d = json.loads(urllib.request.urlopen(
    urllib.request.Request(url, headers=UA), timeout=25).read())
lista = d if isinstance(d, list) else [d]
for reg in lista:
    for s in (reg.get("sellers") or []):
        print(f"      {s.get('id'):20} {s.get('name')!r}")

print()
print("=== ¿la web usa otro endpoint para el listado de tiendas? ===")
RUTAS = [
    "/api/checkout/pub/regions/1",
    "/api/stores",
    "/api/tiendas",
    "/stores",
]
for ruta in RUTAS:
    url = "https://www.carrefour.com.ar" + ruta
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=20)
        c = r.read()
        tipo = r.headers.get("Content-Type", "")
        print(f"   {ruta:32} {r.getcode()} {len(c):>7,}B {tipo[:30]}")
    except Exception as e:
        print(f"   {ruta:32} {getattr(e,'code','ERR')}")
