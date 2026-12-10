# -*- coding: utf-8 -*-
r"""¿Las sucursales de Mendoza faltantes estan en Jumbo, no en VEA?"""
import base64
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 Chrome/131.0"}
OBJ = "23210317001"   # Tomate Cherry

# En Jumbo el precio de referencia es $6990 (lo que devolvio antes)
todos = json.load(open("D:/Escritorio/MARKETMAX/tests/revision/_sellers.json",
                       encoding="utf-8"))["todos"]


def precio_jumbo(store):
    rid = base64.b64encode(f"SW#{store}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "32", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR", "channelPrivacy": "public",
    }).encode()).decode()
    url = ("https://www.jumbo.com.ar/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=32&_from=0&_to=0")
    hdr = dict(UA)
    hdr["Cookie"] = "vtex_segment=" + seg
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=hdr), timeout=25).read())
        if not d:
            return store, None
        o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
        return store, o.get("Price")
    except Exception:
        return store, None


print("=== precios en Jumbo por sucursal ===")
res = []
with ThreadPoolExecutor(max_workers=8) as ex:
    for store, p in ex.map(precio_jumbo, todos):
        res.append((store, p))

from collections import Counter  # noqa: E402
c = Counter(p for _, p in res if p)
for p, n in c.most_common():
    print(f"   ${p:>12,.2f} -> {n}")

# En Jumbo, Mendoza = $6990
mend = sorted(s for s, p in res if p and abs(p - 6990.0) < 1)
print()
print(f"=== Mendoza segun Jumbo: {len(mend)} ===")
for s in mend:
    print(f"   {s}")

print()
vea = set(json.load(open(
    "D:/Escritorio/MARKETMAX/tests/revision/_mendoza.json",
    encoding="utf-8"))["mendoza"])
solo_jumbo = set(mend) - vea
print(f"=== en Jumbo pero NO en VEA: {len(solo_jumbo)} ===")
for s in sorted(solo_jumbo):
    print(f"   {s}")
