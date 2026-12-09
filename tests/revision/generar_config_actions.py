# -*- coding: utf-8 -*-
r"""Generar config.json en un runner limpio: ¿hace falta el /api/segments?"""
import base64
import json
import urllib.request

HOST = "www.vea.com.ar"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
# regionId YA codificado, tal como lo usa el config.json real.
REGION_ID = "U1cjanVtYm9hcmdlbnRpbmF2MTcxc2FybWllbnRveWFsZW4="
OBJ = "23210317001"

print("=== ¿el /api/segments sirve para conseguir el regionId de Mendoza? ===")
url = f"https://{HOST}/api/segments?country=ARG&postalCode=5501"
d = json.loads(urllib.request.urlopen(
    urllib.request.Request(url, headers=UA), timeout=30).read())
devuelto = (d.get("segment") or d).get("regionId", "")
print(f"   devuelve : {devuelto[:50]}...")
print(f"   decod    : {base64.b64decode(devuelto).decode()[:70]}...")
print(f"   ¿es Mendoza? {'sarmiento' in base64.b64decode(devuelto).decode().lower()}")
print()
print("   => El endpoint NO sirve: sin un punto de retiro elegido devuelve")
print("      una lista de otras sucursales. El regionId de Mendoza hay que")
print("      fijarlo a mano (no es un secreto: es una direccion).")

print()
print("=== config.json minimo generado a mano ===")
cfg = {
    "vea_regionId": REGION_ID,
    "vea_salesChannel": "34",
    "vea_segment_cookie": base64.b64encode(json.dumps({
        "channel": "34",
        "regionId": REGION_ID,
        "currencyCode": "ARS",
        "countryCode": "ARG",
        "cultureInfo": "es-AR",
        "channelPrivacy": "public",
    }).encode()).decode(),
    "coto_storeId": "1",
}
print(json.dumps(cfg, indent=1))

print()
print("=== ¿ese config funciona? (Tomate Cherry: web $6.790) ===")
hdr = dict(UA)
hdr["Cookie"] = "vtex_segment=" + cfg["vea_segment_cookie"]
url = (f"https://{HOST}/api/catalog_system/pub/products/search"
       f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
dd = json.loads(urllib.request.urlopen(
    urllib.request.Request(url, headers=hdr), timeout=30).read())
o = dd[0]["items"][0]["sellers"][0]["commertialOffer"]
print(f"   Price={o.get('Price')} IsAvailable={o.get('IsAvailable')}")
assert o.get("Price") == 6790.0 and o.get("IsAvailable") is True, "NO COINCIDE"
print("   OK: reproduce la web exactamente")
