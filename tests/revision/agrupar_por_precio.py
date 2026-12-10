# -*- coding: utf-8 -*-
r"""¿Cuantos grupos de precio hay entre las 87? ¿Se pueden identificar sucursales?"""
import base64
import json
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
OBJ = "23210317001"

todos = json.load(open("D:/Escritorio/MARKETMAX/tests/revision/_sellers.json",
                       encoding="utf-8"))["todos"]


def consultar(seller):
    rid = base64.b64encode(f"SW#{seller}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR", "channelPrivacy": "public",
    }).encode()).decode()
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + seg
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        if not d:
            return seller, None, None
        o = d[0]["items"][0]["sellers"][0]["commortialOffer" if False else "commertialOffer"]
        return seller, o.get("Price"), o.get("IsAvailable")
    except Exception:
        return seller, None, None


grupos = defaultdict(list)
with ThreadPoolExecutor(max_workers=8) as ex:
    for seller, p, a in ex.map(consultar, todos):
        if p is None:
            grupos["sin datos"].append(seller)
        else:
            grupos[(p, a)].append(seller)

print(f"{'PRECIO':>12} {'STOCK':>7} {'SUCURSALES':>11}  EJEMPLOS")
print("-" * 90)
for (p, a), lista in sorted(grupos.items(), key=lambda x: str(x[0])):
    if isinstance(p, str):
        print(f"{p:>12} {'-':>7} {len(lista):>11}")
        continue
    ej = ", ".join(s.replace("jumboargentinav", "") for s in sorted(lista)[:3])
    print(f"{p:>12,.2f} {str(a):>7} {len(lista):>11}  {ej}")

print()
print("=== ¿cuantos grupos distintos de (precio, stock)? ===")
print(f"   {len([k for k in grupos if not isinstance(k[0], str)])} grupos")
