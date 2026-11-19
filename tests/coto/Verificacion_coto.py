"""Verificacion_coto.py — ¿existe sDisp_200 y qué semántica tiene?"""
import json
from collections import Counter
from urllib.request import Request, urlopen

URL = ("https://www.cotodigital3.com.ar/sitios/cdigi/browse"
       "/catalogo-almacen/_/N-m17c6b?format=json&Nrpp=20&No=0")
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

with urlopen(Request(URL, headers=H), timeout=20) as r:
    data = json.loads(r.read())

def walk(obj, out):
    if isinstance(obj, dict):
        if "product.eanPrincipal" in obj:
            out.append(obj)
        for v in obj.values(): walk(v, out)
    elif isinstance(obj, list):
        for v in obj: walk(v, out)

records = []
walk(data, records)
print(f"Records: {len(records)}\n")

sdisp_keys = Counter()       # qué sDisp_* aparecen y cuántas veces
v200 = Counter()             # valores de sDisp_200
casos = {"200_y_otras": 0, "solo_200": 0, "solo_otras": 0, "ninguna": 0}

for rec in records:
    for k in rec:
        if "sDisp_" in k:
            sdisp_keys[k] += 1
    val200 = rec.get("product.sDisp_200")
    val200 = val200[0] if isinstance(val200, list) and val200 else None
    v200[val200] += 1

    disp_200 = str(val200) == "1004"
    disp_any = any(
        str(x) == "1004"
        for k, v in rec.items() if "sDisp_" in k
        for x in (v if isinstance(v, list) else [v])
    )
    if disp_200 and disp_any: casos["200_y_otras"] += 1
    elif disp_200 and not disp_any: casos["solo_200"] += 1
    elif disp_any and not disp_200: casos["solo_otras"] += 1
    else: casos["ninguna"] += 1

print(f"Claves sDisp_* encontradas: {len(sdisp_keys)}")
print(f"  Top 5: {sdisp_keys.most_common(5)}")
print(f"  ¿sDisp_200 presente en todos?: {'SÍ' if sdisp_keys.get('product.sDisp_200') == len(records) else 'NO'}")
print(f"\nValores de sDisp_200: {dict(v200)}")
print(f"\nDesglose:")
for k, n in casos.items():
    print(f"  {k:15} {n}/{len(records)}")

# Ejemplos concretos
print(f"\n=== Ejemplos por caso ===")
shown = set()
for rec in records:
    ean = (rec.get("product.eanPrincipal") or ["?"])[0]
    name = (rec.get("product.displayName") or ["?"])[0][:45]
    val200 = rec.get("product.sDisp_200")
    val200 = val200[0] if isinstance(val200, list) and val200 else "?"
    disp_200 = str(val200) == "1004"
    disp_any = any(
        str(x) == "1004"
        for k, v in rec.items() if "sDisp_" in k
        for x in (v if isinstance(v, list) else [v])
    )
    key = (disp_200, disp_any)
    if key not in shown:
        print(f"  sDisp_200={val200} | disp_200={disp_200} | disp_any={disp_any} | {name}")
        shown.add(key)