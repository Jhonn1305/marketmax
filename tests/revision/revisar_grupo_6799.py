# -*- coding: utf-8 -*-
r"""El grupo de 27 a $6999: ¿son otra zona de Mendoza o Córdoba?"""
import json

d = json.load(open("D:/Escritorio/MARKETMAX/tests/revision/_mendoza.json",
                   encoding="utf-8"))
print(f"Mendoza (6790): {len(d['mendoza'])}")
print(f"Otras: {len(d['otras'])}")
print()
print("=== las 27 del grupo 6799 (si se puede inferir por nombre) ===")
import base64
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 Chrome/131.0"}
OBJ = "23210317001"


def precio(store):
    rid = base64.b64encode(f"SW#{store}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR", "channelPrivacy": "public",
    }).encode()).decode()
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
    hdr = dict(UA)
    hdr["Cookie"] = "vtex_segment=" + seg
    try:
        dd = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=hdr), timeout=25).read())
        if not dd:
            return None
        return dd[0]["items"][0]["sellers"][0]["commertialOffer"].get("Price")
    except Exception:
        return None


from concurrent.futures import ThreadPoolExecutor  # noqa: E402

grupo = []
with ThreadPoolExecutor(max_workers=8) as ex:
    for store in d["otras"]:
        p = ex.submit(precio, store).result()
        if p and abs(p - 6799.0) < 1:
            grupo.append(store)

print(f"encontradas {len(grupo)} a $6799:")
for s in sorted(grupo):
    print(f"   {s}")

print()
print("=== ¿combinar Mendoza + este grupo trae mas productos? ===")
MENDOZA = d["mendoza"]
for nombre, stores in [("solo las 8 de 6790", MENDOZA),
                       ("las 8 + el grupo 6799", MENDOZA + sorted(grupo))]:
    rid = base64.b64encode(("SW#" + ";".join(stores)).encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR", "channelPrivacy": "public",
    }).encode()).decode()
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           "?fq=C:3&sc=34&_from=0&_to=0")
    hdr = dict(UA)
    hdr["Cookie"] = "vtex_segment=" + seg
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=hdr), timeout=30)
        r.read()
        total = (r.headers.get("resources") or "").split("/")[-1]
        print(f"   {nombre:24} C:3 -> {total}")
    except Exception as e:
        print(f"   {nombre:24} ERR {getattr(e,'code',e)}")
