# -*- coding: utf-8 -*-
r"""¿Se pueden representar los precios por AREA en Carrefour?

Carrefour es VTEX: la region se elige con la cookie vtex_segment. Hay que ver si
distintas regiones dan precios distintos (filtra_precio = true) o no.
"""
import base64
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}
HOST = "www.carrefour.com.ar"

# Las sucursales de las 3 areas que importan
AREAS = {
    "Godoy Cruz": ["carrefourar0029"],      # Hiper
    "Mendoza Capital": [],                   # hay que descubrir
    "Guaymallén": [],
}

# Productos de prueba
EANS = ["7790045826200", "7790070507341", "7790170902503",
        "7794000008007", "7796133001011"]


def consultar(region_id, ean):
    seg = base64.b64encode(json.dumps({
        "channel": "1", "regionId": region_id, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + seg
    url = (f"https://{HOST}/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_Ean:{ean}&sc=1&_from=0&_to=0")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        if not d:
            return ean, None
        o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
        return ean, o.get("Price")
    except Exception:
        return ean, None


print("=== 1) ¿el regionId de una sucursal cambia el precio? ===")
print("   (carrefourar0029 = Hiper Mendoza Azul)")
print()
print(f"{'EAN':18} {'sin region':>12} {'con 0029':>12} {'difiere':>9}")
print("-" * 56)
with ThreadPoolExecutor(max_workers=8) as ex:
    fut_1 = {e: ex.submit(consultar, "", e) for e in EANS}
    fut_2 = {e: ex.submit(consultar, "carrefourar0029", e) for e in EANS}
    for ean in EANS:
        _, p1 = fut_1[ean].result()
        _, p2 = fut_2[ean].result()
        dif = "SI" if (p1 and p2 and abs(p1 - p2) > 0.01) else "no"
        print(f"{ean:18} {str(p1):>12} {str(p2):>12} {dif:>9}")

print()
print("=== 2) ¿la cookie con CP cambia el precio? ===")
# Probar el segmento que arma el sitio con un CP
for cp in ["5501", "5504", "5500"]:
    url = (f"https://{HOST}/api/segments?country=ARG&postalCode={cp}&sc=1")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=25).read())
        seg = d.get("segment") or d
        rid = seg.get("regionId")
        print(f"   CP {cp}: regionId={'presente' if rid else 'null'}"
              f" ({str(rid)[:40]})")
    except Exception as e:
        print(f"   CP {cp}: ERR {getattr(e,'code',e)}")
