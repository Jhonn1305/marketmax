# -*- coding: utf-8 -*-
r"""Jumbo y Carrefour: cuales sellers son de Mendoza y que puntos tienen."""
import base64
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}


def regiones(host, cp, sc):
    url = (f"https://{host}/api/checkout/pub/regions"
           f"?country=ARG&postalCode={cp}&sc={sc}")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=25).read())
        lista = d if isinstance(d, list) else [d]
        out = []
        for reg in lista:
            out += [s.get("id") for s in (reg.get("sellers") or [])]
        return out
    except Exception as e:
        return [f"ERR {getattr(e,'code',e)}"]


print("=== JUMBO sellers para CP 5501 ===")
js = regiones("www.jumbo.com.ar", "5501", "32")
print(f"   {len(js)} sellers")
for s in sorted(js):
    print(f"      {s}")

print()
print("=== ¿alguno es de Mendoza? (probar el precio) ===")
OBJ = "23210317001"   # Tomate Cherry


def precio_jumbo(seller):
    rid = base64.b64encode(f"SW#{seller}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "32", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + seg
    url = ("https://www.jumbo.com.ar/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=32&_from=0&_to=0")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        if not d:
            return seller, None
        return seller, d[0]["items"][0]["sellers"][0]["commertialOffer"].get("Price")
    except Exception:
        return seller, None


with ThreadPoolExecutor(max_workers=8) as ex:
    res = list(ex.map(precio_jumbo, js))

from collections import Counter  # noqa: E402
c = Counter(p for _, p in res if p)
print("   precios:")
for p, n in c.most_common():
    print(f"      ${p:>10} -> {n} sellers")

print()
print("=== CARREFOUR sellers para CP 5501 ===")
cs = regiones("www.carrefour.com.ar", "5501", "1")
print(f"   {len(cs)} sellers: {sorted(cs)}")
