# -*- coding: utf-8 -*-
r"""Aislar LA clave del segmento que hace que VEA devuelva Mendoza correcto."""
import base64
import json
import urllib.request

HOST = "www.vea.com.ar"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
local = json.load(open("D:/Escritorio/MARKETMAX/config.json", encoding="utf-8"))
SEG = json.loads(base64.b64decode(local["vea_segment_cookie"]))
OBJ = "23210317001"

MINIMO = {"channel": "34", "regionId": SEG["regionId"],
          "currencyCode": "ARS", "countryCode": "ARG"}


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
        print(f"   {nombre:40} ERR {e}")
        return
    if not datos:
        print(f"   {nombre:40} -> 0 productos")
        return
    o = datos[0]["items"][0]["sellers"][0]["commertialOffer"]
    ok = "BIEN" if o.get("IsAvailable") else "MAL "
    print(f"   {nombre:40} {ok} Price={o.get('Price'):>9} "
          f"avail={o.get('IsAvailable')}")


print("Objetivo: Price=6790.0 avail=True (lo que muestra la web)")
print()
probar("minimo", MINIMO)
# agregar UNA clave a la vez
for clave in ["campaigns", "priceTables", "utm_campaign", "utm_source",
              "utmi_campaign", "currencySymbol", "cultureInfo",
              "channelPrivacy", "facets"]:
    if clave in SEG:
        probar(f"minimo + {clave}", {**MINIMO, clave: SEG[clave]})

print()
print("=== todo menos facets ===")
sin_facets = {k: v for k, v in SEG.items() if k != "facets"}
probar("segmento completo SIN facets", sin_facets)
print("=== solo facets + minimo ===")
probar("minimo + facets", {**MINIMO, "facets": SEG["facets"]})
