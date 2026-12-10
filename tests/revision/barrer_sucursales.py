# -*- coding: utf-8 -*-
r"""Barrer las 87 sucursales y quedarse con las de Mendoza (precio $6790)."""
import base64
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
HOST = "www.vea.com.ar"
OBJ = "23210317001"

todos = json.load(open("D:/Escritorio/MARKETMAX/tests/revision/_sellers.json",
                       encoding="utf-8"))["todos"]
print(f"probando {len(todos)} sucursales...")


def consultar(store):
    rid = base64.b64encode(f"SW#{store}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR", "channelPrivacy": "public",
    }).encode()).decode()
    url = (f"https://{HOST}/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{OBJ}&sc=34&_from=0&_to=0")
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


resultados = []
with ThreadPoolExecutor(max_workers=8) as ex:
    for store, precio in ex.map(consultar, todos):
        resultados.append((store, precio))

# La sucursal de referencia es v171 (Mendoza). Las de la misma region dan $6790.
from collections import Counter
precios = Counter(p for _, p in resultados if p)
print()
print("=== precios encontrados ===")
for p, n in precios.most_common():
    print(f"   ${p:>12,.2f}  -> {n} sucursales")

REF = 6790.0
mendoza = sorted(s for s, p in resultados if p and abs(p - REF) < 1)
otras = sorted(s for s, p in resultados if p and abs(p - REF) >= 1)
sin = sorted(s for s, p in resultados if not p)

print()
print(f"=== MENDOZA: {len(mendoza)} ===")
for s in mendoza:
    print(f"   {s}")
print()
print(f"=== otras regiones: {len(otras)} | sin datos: {len(sin)} ===")

json.dump({"mendoza": mendoza, "otras": otras, "sin_datos": sin,
           "referencia_precio": REF},
          open("D:/Escritorio/MARKETMAX/tests/revision/_mendoza.json", "w",
               encoding="utf-8"), indent=1)
print()
print("guardado en _mendoza.json")
