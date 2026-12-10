# -*- coding: utf-8 -*-
r"""¿Cuanto cuesta bajar los precios de las 7 zonas de VEA?

El catalogo (productos, nombres, categorias) es el mismo en las 7 zonas.
Solo cambian precio y stock. Se mide cuanto tarda pedir la categoria C:3
con cada zona.
"""
import base64
import json
import time
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
ZONAS = {
    "capital": "jumboargentinav171sarmientoyalen",
    "tunuyan": "jumboargentinav185sanmartin1211",
    "sanrafael": "jumboargentinav191irigoyen858",
    "tupungato": "jumboargentinav545tupungato",
    "sancarlos": "jumboargentinav548sancarlos",
    "gralalvear": "jumboargentinav803avdellibertadornorte",
    "malargue": "jumboargentina v914malargue".replace(" ", ""),
}


def pedir(seller, categoria="C:3", desde=0, tope=49):
    rid = base64.b64encode(f"SW#{seller}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + seg
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           f"?fq={categoria}&sc=34&_from={desde}&_to={desde + tope}")
    t0 = time.time()
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=30)
        d = json.loads(r.read())
        total = (r.headers.get("resources") or "").split("/")[-1]
        return len(d), total, time.time() - t0
    except Exception as e:
        return None, None, time.time() - t0


print("=== una pagina por zona (que tan rapido responde) ===")
for nombre, seller in ZONAS.items():
    n, total, dt = pedir(seller)
    print(f"   {nombre:12} {str(n):>3} productos  total={total}  {dt * 1000:.0f} ms")

print()
print("=== ¿cuantos productos tiene C:3 en cada zona? ===")
for nombre, seller in ZONAS.items():
    n, total, dt = pedir(seller)
    print(f"   {nombre:12} C:3 -> {total}")

print()
print("=== ¿el precio difiere realmente entre TODAS las zonas? ===")
EANS = ["23210320001", "23210349001", "23210314001", "23210346001"]


def precio(seller, ean):
    rid = base64.b64encode(f"SW#{seller}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + seg
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{ean}&sc=34&_from=0&_to=0")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        if not d:
            return None
        o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
        return o.get("Price"), o.get("IsAvailable")
    except Exception:
        return None


print(f"{'EAN':16} " + " ".join(f"{z[:8]:>11}" for z in ZONAS))
print("-" * 100)
for ean in EANS:
    fila = []
    for nombre, seller in ZONAS.items():
        r = precio(seller, ean)
        if r:
            fila.append(f"{r[0]:>10.0f}{'*' if not r[1] else ' '}")
        else:
            fila.append(f"{'—':>11}")
    print(f"{ean:16} " + " ".join(fila))
print("(el * es sin stock)")
