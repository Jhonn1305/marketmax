# -*- coding: utf-8 -*-
r"""Verifica que el config.json generado por preparar_entorno.py da bien."""
import base64
import json
import sys
import urllib.request

RAIZ = "D:/Escritorio/MARKETMAX"
cfg = json.load(open(RAIZ + "/config.json", encoding="utf-8"))
seg = json.loads(base64.b64decode(cfg["vea_segment_cookie"]))
print("regionId:", base64.b64decode(seg["regionId"]).decode())
print("canal   :", seg["channel"])

hdr = {"User-Agent": "Mozilla/5.0",
       "Cookie": "vtex_segment=" + cfg["vea_segment_cookie"]}
url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
       "?fq=alternateIds_RefId:23210317001&sc=34&_from=0&_to=0")
d = json.loads(urllib.request.urlopen(
    urllib.request.Request(url, headers=hdr), timeout=30).read())
o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
print(f"Tomate Cherry: Price={o.get('Price')} IsAvailable={o.get('IsAvailable')}")
if o.get("Price") != 6790.0 or o.get("IsAvailable") is not True:
    print("FALLA: no reproduce la web ($6790 con stock)")
    sys.exit(1)
print("OK: reproduce la web")
