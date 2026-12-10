# -*- coding: utf-8 -*-
r"""Jumbo: ¿hay mas de una sucursal en Mendoza? (Godoy Cruz y Chacras)."""
import base64
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}
OBJ = "23210317001"

# Todos los sellers de Jumbo que vimos
SELLERS = json.load(open("D:/Escritorio/MARKETMAX/tests/revision/_sellers.json",
                         encoding="utf-8"))["todos"]
jumbo = [s for s in SELLERS if "jumboargentinaj" in s or "jumboargentinav" in s]

print("=== 1) TODOS los sellers de Jumbo (probando con prefijo j) ===")
# El endpoint de regiones de Jumbo devuelve 19 con prefijo j
url = ("https://www.jumbo.com.ar/api/checkout/pub/regions"
       "?country=ARG&postalCode=5501&sc=32")
d = json.loads(urllib.request.urlopen(
    urllib.request.Request(url, headers=UA), timeout=25).read())
lista = d if isinstance(d, list) else [d]
sellers_j = []
for reg in lista:
    for s in (reg.get("sellers") or []):
        sellers_j.append(s.get("id"))
print(f"   {len(sellers_j)} sellers de Jumbo")
for s in sorted(sellers_j):
    print(f"      {s}")

print()
print("=== 2) ¿cuales dan precio de Mendoza ($6990)? ===")


def precio(seller):
    rid = base64.b64encode(f"SW#{seller}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "32", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + seg
    u = ("https://www.jumbo.com.ar/api/catalog_system/pub/products/search"
         f"?fq=alternateIds_RefId:{OBJ}&sc=32&_from=0&_to=0")
    try:
        dd = json.loads(urllib.request.urlopen(
            urllib.request.Request(u, headers=h), timeout=25).read())
        if not dd:
            return seller, None, None
        o = dd[0]["items"][0]["sellers"][0]["commertialOffer"]
        return seller, o.get("Price"), o.get("IsAvailable")
    except Exception:
        return seller, None, None


res = []
with ThreadPoolExecutor(max_workers=8) as ex:
    res = list(ex.map(precio, sellers_j))

from collections import Counter  # noqa: E402
print("   precios:")
for (p, a), n in Counter((p, a) for _, p, a in res if p).most_common():
    print(f"      ${p:>10} avail={a} -> {n} sellers")

print()
print("   sellers con precio de Mendoza ($6990):")
for s, p, a in res:
    if p and abs(p - 6990.0) < 2:
        print(f"      {s}")

print()
print("=== 3) puntos de retiro del seller de Mendoza ===")
SIM = "https://www.jumbo.com.ar/api/checkout/pub/orderForms/simulation?sc=32"
for seller in ["jumboargentinaj5222mendoza"]:
    cuerpo = {"country": "ARG",
              "geoCoordinates": ["-68.8495", "-32.9278"],
              "items": [{"id": "253158", "quantity": 1, "seller": seller}]}
    h = dict(UA)
    h["Content-Type"] = "application/json"
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            SIM, data=json.dumps(cuerpo).encode(), headers=h, method="POST"),
            timeout=30)
        dd = json.loads(r.read())
        li = (dd.get("logisticsInfo") or [{}])[0]
        for sla in (li.get("slas") or []):
            print(f"      {sla.get('name')[:60]:62} price={sla.get('price')}")
    except Exception as e:
        print(f"      {seller}: ERR {getattr(e,'code',e)}")
