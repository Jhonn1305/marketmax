# -*- coding: utf-8 -*-
r"""¿Las 8 de Mendoza devuelven EL MISMO stock? Si si, elegir una alcanza.

Se consultan 10 productos en cada una de las 8 y se comparan los resultados.
"""
import base64
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
MENDOZA = ["jumboargentinav171sarmientoyalen", "jumboargentinav185sanmartin1211",
           "jumboargentinav191irigoyen858", "jumboargentinav19425demayoyjujuy",
           "jumboargentinav545tupungato", "jumboargentinav548sancarlos",
           "jumboargentinav803avdellibertadornorte", "jumboargentinav914malargue"]

# Productos variados de verduleria y almacen
EANS = ["23210317001", "23210314001", "23210320001", "23210315008",
        "23210349001", "23210306001", "23210304001", "23210346001",
        "7790045826200", "7790070507341"]


def ficha(seller, ean):
    rid = base64.b64encode(f"SW#{seller}".encode()).decode()
    seg = base64.b64encode(json.dumps({
        "channel": "34", "regionId": rid, "currencyCode": "ARS",
        "countryCode": "ARG", "cultureInfo": "es-AR", "channelPrivacy": "public",
    }).encode()).decode()
    h = dict(UA)
    h["Cookie"] = "vtex_segment=" + seg
    url = ("https://www.vea.com.ar/api/catalog_system/pub/products/search"
           f"?fq=alternateIds_RefId:{ean}&sc=34&_from=0&_to=0")
    try:
        d = json.loads(urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=25).read())
        if not d:
            return ean, None, None
        o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
        return ean, o.get("Price"), o.get("IsAvailable")
    except Exception:
        return ean, None, None


resultados = {}
for seller in MENDOZA:
    datos = {}
    with ThreadPoolExecutor(max_workers=5) as ex:
        for ean, p, a in ex.map(lambda e: ficha(seller, e), EANS):
            datos[ean] = (p, a)
    resultados[seller] = datos

print("=== por producto, cuantos valores distintos hay entre las 8 ===")
print(f"{'PRODUCTO':16} {'PRECIOS':>22} {'¿IGUALES?':>10}")
print("-" * 54)
for ean in EANS:
    valores = {resultados[s][ean] for s in MENDOZA}
    precios = sorted({v[0] for v in valores if v[0] is not None})
    igual = len(valores) == 1
    mostrar = str(precios)[:20] if precios else "sin datos"
    print(f"{ean:16} {mostrar:>22} {('SI' if igual else 'NO'):>10}")

print()
print("=== resumen ===")
distintos = sum(1 for ean in EANS
                if len({resultados[s][ean] for s in MENDOZA}) > 1)
print(f"   productos con diferencias entre sucursales de Mendoza: {distintos}/{len(EANS)}")
if distintos == 0:
    print()
    print("   LAS 8 DEVUELVEN LO MISMO.")
    print("   => Elegir cualquiera da el stock real de Mendoza.")
    print("   => No hace falta combinar: una sola alcanza y es honesta.")
else:
    print()
    print("   Hay diferencias reales entre sucursales de Mendoza.")
    for ean in EANS:
        vals = {s: resultados[s][ean] for s in MENDOZA}
        if len(set(vals.values())) > 1:
            print(f"   {ean}:")
            for s, v in vals.items():
                print(f"      {s.replace('jumboargentinav',''):28} {v}")
