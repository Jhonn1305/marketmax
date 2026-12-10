# -*- coding: utf-8 -*-
r"""Verificar diferencias REALES entre zonas de Mendoza con varios productos."""
import base64
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
SEG = json.load(open("D:/Escritorio/MARKETMAX/config.json",
                     encoding="utf-8"))["vea_segment_cookie"]

ZONAS = {
    "Capital": "jumboargentinav171sarmientoyalen",
    "Tunuyan": "jumboargentinav185sanmartin1211",
    "SanRafael": "jumboargentinav191irigoyen858",
    "Tupungato": "jumboargentinav545tupungato",
    "SanCarlos": "jumboargentinav548sancarlos",
    "GralAlvear": "jumboargentinav803avdellibertadornorte",
    "Malargue": "jumboargentinav914malargue",
}

# Los 11 productos del usuario + algunos mas
EANS = {
    "23210317001": "Tomate Cherry", "23210314001": "Tomate Perita",
    "23210320001": "Zapallito Redondo", "23210315008": "Tomate Redondo",
    "23210349001": "Pimiento Verde", "23210306001": "Pepino",
    "23210304001": "Chaucha Rolliza", "23210346001": "Pimiento Rojo",
    "23210416001": "Tomate Cherry Racimo", "23210317006": "Cherry Amarillo",
    "23210466001": "Pepino Mini",
}


def consultar(args):
    zona, seller, ean = args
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
            return zona, ean, None, None
        o = d[0]["items"][0]["sellers"][0]["commertialOffer"]
        return zona, ean, o.get("Price"), o.get("IsAvailable")
    except Exception:
        return zona, ean, None, None


tareas = [(z, s, e) for z, s in ZONAS.items() for e in EANS]
res = {}
with ThreadPoolExecutor(max_workers=10) as ex:
    for zona, ean, p, a in ex.map(consultar, tareas):
        res.setdefault(ean, {})[zona] = (p, a)

print(f"{'PRODUCTO':20} " + " ".join(f"{z[:8]:>10}" for z in ZONAS))
print("-" * 94)
diferentes = 0
for ean, nombre in EANS.items():
    vals = res.get(ean, {})
    unicos = {(p, a) for p, a in vals.values() if p is not None}
    if len(unicos) > 1:
        diferentes += 1
    fila = []
    for z in ZONAS:
        p, a = vals.get(z, (None, None))
        if p is None:
            fila.append(f"{'—':>10}")
        else:
            marca = "" if a else "*"
            fila.append(f"{p:>9.0f}{marca}")
    print(f"{nombre[:18]:20} " + " ".join(fila))

print()
print(f"productos con diferencias entre zonas: {diferentes}/{len(EANS)}")
print("(el * marca sin stock)")

print()
print("=== detalle de los que difieren ===")
for ean, nombre in EANS.items():
    vals = res.get(ean, {})
    unicos = {(p, a) for p, a in vals.values() if p is not None}
    if len(unicos) > 1:
        print(f"\n{nombre}:")
        for z in ZONAS:
            p, a = vals.get(z, (None, None))
            print(f"   {z:12} ${p if p else '-':>9} {'stock' if a else 'SIN stock'}")
