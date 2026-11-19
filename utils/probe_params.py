"""Prueba las combinaciones de parámetros para ver cuál devuelve el $990 con stock.

La web muestra 990 con stock. catalog_system da 1000/False. Probamos:
  - sin sc
  - sc=34
  - regionId solo
  - sc=34 + regionId
  - con cookie de segmento
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

CFG = json.loads(Path(r"D:\Escritorio\MARKETMAX\config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
REG = CFG.get("vea_regionId", "")
SEG = CFG.get("vea_segment_cookie", "")

BASE_H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

PIDS = ["41367", "41379", "41370"]


def probar(etiqueta, params, con_cookie):
    h = dict(BASE_H)
    if con_cookie and SEG:
        h["Cookie"] = f"vtex_segment={SEG}"
    print(f"\n--- {etiqueta} {'(+cookie)' if con_cookie else ''} ---")
    for pid in PIDS:
        p = dict(params)
        p["fq"] = f"productId:{pid}"
        # urlencode respeta los ':' del fq
        qs = "&".join(f"{k}={urllib.parse.quote(str(v), safe=':')}" for k, v in p.items())
        url = f"{CS}?{qs}"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=25) as r:
                d = json.loads(r.read())
        except Exception as e:
            print(f"  {pid}: ERROR {e}")
            continue
        if not d:
            print(f"  {pid}: vacío")
            continue
        for it in d[0]["items"]:
            for s in it.get("sellers") or []:
                if str(s.get("sellerId")) == "1":
                    o = s.get("commertialOffer") or {}
                    print(f"  {pid}: Price={o.get('Price')} avail={o.get('IsAvailable')}")


probar("sin sc ni region", {}, False)
probar("sc=34", {"sc": SC}, False)
probar("regionId", {"regionId": REG}, False)
probar("sc=34 + regionId", {"sc": SC, "regionId": REG}, False)
probar("sc=34", {"sc": SC}, True)
probar("sc=34 + regionId", {"sc": SC, "regionId": REG}, True)
