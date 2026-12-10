# -*- coding: utf-8 -*-
r"""El selector de sucursal usa facets (pickupPointsHash + coordinates).

Probar si distintos pickupPointsHash dan precios distintos de sucursales.
"""
import base64
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}
HOST = "www.vea.com.ar"
OBJ = "23210317001"

print("=== 1) ¿el segmento guarda el nombre de la tienda en algun lado? ===")
url = f"https://{HOST}/api/segments?country=ARG&postalCode=5501"
d = json.loads(urllib.request.urlopen(
    urllib.request.Request(url, headers=UA), timeout=30).read())
print(json.dumps(d, ensure_ascii=False, indent=1)[:1200])

print()
print("=== 2) ¿la API acepta la coordenada para elegir sucursal? ===")
# Mendoza capital: -32.8895, -68.8458
COORDS = "-68.8458,-32.8895"
PRUEBAS = [
    ("solo coordinates", {"channel": "34", "regionId": None, "currencyCode": "ARS",
                          "countryCode": "ARG",
                          "facets": f"coordinates={COORDS}"}),
    ("coordinates + zip 5501", {"channel": "34", "regionId": None,
                                "currencyCode": "ARS", "countryCode": "ARG",
                                "facets": f"coordinates={COORDS};zip-code=5501"}),
    ("zip solo", {"channel": "34", "regionId": None, "currencyCode": "ARS",
                  "countryCode": "ARG", "facets": "zip-code=5501"}),
    ("referencia (v171)", {"channel": "34",
                           "regionId": "U1cjanVtYm9hcmdlbnRpbmF2MTcxc2FybWllbnRveWFsZW4=",
                           "currencyCode": "ARS", "countryCode": "ARG"}),
]

for nombre, seg_json in PRUEBAS:
    cookie = base64.b64encode(json.dumps(seg_json).encode()).decode()
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + cookie
    url = (f"https://{HOST}/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    try:
        dd = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        if not dd:
            print(f"   {nombre:24} sin datos")
            continue
        o = dd[0]["items"][0]["sellers"][0]["commertialOffer"]
        p = o.get("Price")
        tag = "MENDOZA" if p and abs(p - 6790.0) < 1 else (
            "otra" if p else "?")
        print(f"   {nombre:24} Price={p:>10} avail={o.get('IsAvailable')} {tag}")
    except Exception as e:
        print(f"   {nombre:24} ERR {getattr(e,'code',e)}")

print()
print("=== 3) ¿regiones devuelve los pickupPoints con su nombre? ===")
url = (f"https://{HOST}/api/checkout/pub/regions"
       "?country=ARG&postalCode=5501&sc=34")
d = json.loads(urllib.request.urlopen(
    urllib.request.Request(url, headers=UA), timeout=30).read())
lista = d if isinstance(d, list) else [d]
print(f"   {len(lista)} regiones")
for reg in lista[:2]:
    print(f"   region keys: {sorted(reg.keys())}")
    print(f"      id: {str(reg.get('id'))[:70]}")
    pp = reg.get("pickupPoints")
    if pp:
        print(f"      pickupPoints: {len(pp)}")
        for p in pp[:3]:
            print(f"         {json.dumps(p, ensure_ascii=False)[:160]}")
