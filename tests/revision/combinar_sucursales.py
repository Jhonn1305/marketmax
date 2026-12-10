# -*- coding: utf-8 -*-
r"""¿Se pueden combinar varias sucursales de Mendoza en un regionId?"""
import base64
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
HOST = "www.vea.com.ar"
MENDOZA = ["jumboargentinav171sarmientoyalen", "jumboargentinav185sanmartin1211",
           "jumboargentinav545tupungato", "jumboargentinav548sancarlos",
           "jumboargentinav803avdellibertadornorte", "jumboargentinav914malargue"]
OBJ = "23210317001"


def probar(nombre, stores):
    rid = base64.b64encode(("SW#" + ";".join(stores)).encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public",
    }).encode()).decode()
    url = (f"https://{HOST}/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    hdr = dict(UA)
    hdr["Cookie"] = "vtex_segment=" + seg
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=hdr), timeout=25).read())
        if not d:
            print(f"   {nombre:34} -> sin datos")
            return
        o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
        print(f"   {nombre:34} Price={o.get('Price'):>9} "
              f"avail={o.get('IsAvailable')} qty={o.get('AvailableQuantity')}")
    except Exception as e:
        print(f"   {nombre:34} -> ERR {getattr(e,'code',e)}")


print("Una sola:")
probar("solo v171", [MENDOZA[0]])
print()
print("Combinadas:")
probar("todas las 6", MENDOZA)
probar("las 2 primeras", MENDOZA[:2])

print()
print("=== ¿cuantos productos trae cada configuracion? ===")
for nombre, stores in [("solo v171", [MENDOZA[0]]), ("todas las 6", MENDOZA)]:
    rid = base64.b64encode(("SW#" + ";".join(stores)).encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public",
    }).encode()).decode()
    url = (f"https://{HOST}/api/catalog_system/pub/products/search"
           f"?fq=C:3&sc=34&_from=0&_to=0")
    hdr = dict(UA)
    hdr["Cookie"] = "vtex_segment=" + seg
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=hdr), timeout=30)
        r.read()
        total = (r.headers.get("resources") or "").split("/")[-1]
        print(f"   {nombre:14} C:3 -> {total} productos")
    except Exception as e:
        print(f"   {nombre:14} ERR {getattr(e,'code',e)}")
