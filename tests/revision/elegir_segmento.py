# -*- coding: utf-8 -*-
r"""¿Cual segmento de VEA da los datos de Mendoza correctos?"""
import base64
import json
import urllib.request

HOST = "www.vea.com.ar"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
REGION = base64.b64decode(
    "U1cjanVtYm9hcmdlbnRpbmF2MTcxc2FybWllbnRveWFsZW4=").decode()
# EAN 2571186000002 = Tomate Cherry Por Kg. En la web: $6.790 y hay stock.
OBJ = "23210317001"

local = json.load(open("D:/Escritorio/MARKETMAX/config.json", encoding="utf-8"))
seg_local = json.loads(base64.b64decode(local["vea_segment_cookie"]))


def probar(nombre, cookie_json):
    cookie = base64.b64encode(json.dumps(cookie_json).encode()).decode()
    url = (f"https://{HOST}/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    hdr = dict(UA)
    hdr["Cookie"] = f"vtex_segment={cookie}"
    try:
        datos = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=hdr), timeout=30).read())
    except Exception as e:
        print(f"   {nombre:34} ERR {e}")
        return
    if not datos:
        print(f"   {nombre:34} -> 0 productos")
        return
    p = datos[0]
    o = p["items"][0]["sellers"][0]["commertialOffer"]
    print(f"   {nombre:34} Price={o.get('Price'):>9} "
          f"IsAvailable={o.get('IsAvailable')} qty={o.get('AvailableQuantity')}")


print("Tomate Cherry Por Kg — la web muestra $6.790 y CON stock")
print()
probar("minimo (5 claves)", {
    "channel": "34", "regionId": REGION,
    "currencyCode": "ARS", "countryCode": "ARG"})
probar("el del config.json local", seg_local)
probar("local + facets zip 5501", {**seg_local})
probar("minimo + cultureInfo", {
    "channel": "34", "regionId": REGION, "currencyCode": "ARS",
    "countryCode": "ARG", "cultureInfo": "es-AR",
    "channelPrivacy": "public"})
probar("minimo + facets del local", {
    "channel": "34", "regionId": REGION, "currencyCode": "ARS",
    "countryCode": "ARG", "cultureInfo": "es-AR",
    "channelPrivacy": "public", "facets": seg_local.get("facets")})
