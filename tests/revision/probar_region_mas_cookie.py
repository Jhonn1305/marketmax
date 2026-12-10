# -*- coding: utf-8 -*-
r"""Combinacion: regionId (SW#seller) + cookie seguimiento_seller.

La captura del usuario tenia:
  - segunimento_seller=jumboargentinav171sarmientoyalen (cookie)
  - el request de simulation con geoCoordinates + seller
Vamos a ver si lo que importa es el par.
"""
import base64
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
OBJ = "23210317001"
REF_MENDOZA = 6790.0

SELLERS = [
    ("jumboargentinav171sarmientoyalen", "Mendoza Sarmiento (conocida)"),
    ("jumboargentinav185sanmartin1211", "Mendoza San Martin"),
    ("jumboargentinav546bdalvian", "Dalvian (el usuario la eligio)"),
    ("jumboargentinav008chivilcoy", "Chivilcoy (control)"),
]


def consultar(seller, usar_cookie, usar_region):
    rid = base64.b64encode(f"SW#{seller}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public",
    }).encode()).decode()
    partes = []
    if usar_cookie:
        partes.append(f"seguimiento_seller={seller}")
    if usar_region:
        partes.append(f"vtex_segment={seg}")
    h = dict(UA)
    if partes:
        h["Cookie"] = "; ".join(partes)
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        if not d:
            return None
        o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
        return o.get("Price"), o.get("IsAvailable")
    except Exception:
        return None


print(f"{'SELLER':34} {'cosa':24} {'PRECIO':>10} {'STOCK':>6}")
print("-" * 78)
for seller, desc in SELLERS:
    for etiqueta, ck, rg in [("solo regionId", False, True),
                             ("solo cookie", True, False),
                             ("regionId + cookie", True, True)]:
        r = consultar(seller, ck, rg)
        if r is None:
            print(f"{seller[:32]:34} {etiqueta:24} {'sin datos':>10}")
            continue
        p, a = r
        print(f"{seller[:32]:34} {etiqueta:24} {p:>10} {str(a):>6}")
    print()
