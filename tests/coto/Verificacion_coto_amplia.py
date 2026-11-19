"""Verificacion_coto_amplia.py — ¿hay productos con sDisp_200=1001 en el browse?"""
import json
from collections import Counter
from urllib.request import Request, urlopen

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
BASE = "https://www.cotodigital3.com.ar/sitios/cdigi/browse"

# 10 nav_ids de categorías diversas (las que tengas del walk anterior)
NAVS = [
    "N-m17c6b",   # congelados
    "N-136xopu",  # ?
    "N-18e50ij",  # ?
    "N-1xgbihs",  # ?
    "N-7guz69",   # ?
    "N-aexivp",   # ?
    "N-exfdmm",   # ?
    "N-ipskct",   # ?
    "N-k9ye1u",   # ?
    "N-lg2nai",   # ?
]

def extract_records(data):
    out = []
    def walk(obj):
        if isinstance(obj, dict):
            if "product.eanPrincipal" in obj:
                out.append(obj)
            for v in obj.values(): walk(v)
        elif isinstance(obj, list):
            for v in obj: walk(v)
    walk(data)
    return out

total = 0
disp_200_1004 = 0
disp_200_1001 = 0
disp_200_otro = 0
disp_any_sin_200 = 0  # stock en alguna sucursal pero NO en 200

for nav in NAVS:
    url = f"{BASE}/catalogo-almacen/_/{nav}?format=json&Nrpp=20&No=0"
    try:
        with urlopen(Request(url, headers=H), timeout=15) as r:
            data = json.loads(r.read())
    except Exception as e:
        print(f"{nav}: ERR {e}")
        continue

    records = extract_records(data)
    for rec in records:
        total += 1
        v200 = rec.get("product.sDisp_200")
        v200 = v200[0] if isinstance(v200, list) and v200 else "?"
        if v200 == "1004": disp_200_1004 += 1
        elif v200 == "1001": disp_200_1001 += 1
        else: disp_200_otro += 1

        # ¿hay stock en alguna sucursal que NO sea la 200?
        if v200 != "1004":
            disp_any_sin_200 += 1

    print(f"{nav}: {len(records)} records")

print(f"\n=== Resumen ({total} productos de {len(NAVS)} categorías) ===")
print(f"sDisp_200 = 1004 (stock online):  {disp_200_1004}/{total}")
print(f"sDisp_200 = 1001 (sin stock 200): {disp_200_1001}/{total}")
print(f"sDisp_200 = otro:                 {disp_200_otro}/{total}")
print(f"Sin stock en 200 (cualquier otro): {disp_any_sin_200}/{total}")

if disp_200_1001 + disp_200_otro == 0:
    print("\n✅ Browse solo devuelve productos con stock online → la comparación")
    print("   actual YA ES manzana con manzana. No re-walkear.")
else:
    print(f"\n⚠️ {disp_200_1001 + disp_200_otro} productos sin stock online en la muestra.")
    print("   El browse NO filtra por sucursal → re-walkear con sDisp_200.")