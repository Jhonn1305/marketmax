"""Verificacion_coto_diversa.py — 5 términos de categorías distintas."""
import json
from urllib.request import Request, urlopen
from urllib.parse import quote

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
BASE = "https://www.cotodigital3.com.ar/sitios/cdigi/browse"

# Términos que cruzan categorías diferentes
TERMINOS = [
    "aire acondicionado",  # electro, probable sin stock online
    "remera",              # textil, muchos sin stock
    "detergente",          # limpieza, mixto
    "perfume",             # perfumería, mixto
    "leche",               # almacén, casi todo con stock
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

totales = {"1004": 0, "1001": 0, "otro": 0}
por_termino = {}

for term in TERMINOS:
    url = f"{BASE}?Ntt={quote(term)}&format=json&Nrpp=20&No=0"
    try:
        with urlopen(Request(url, headers=H), timeout=15) as r:
            data = json.loads(r.read())
    except Exception as e:
        print(f"'{term}': ERR {e}")
        continue

    records = extract_records(data)
    c = {"1004": 0, "1001": 0, "otro": 0}
    for rec in records:
        v200 = rec.get("product.sDisp_200")
        v200 = v200[0] if isinstance(v200, list) and v200 else "?"
        key = v200 if v200 in ("1004", "1001") else "otro"
        c[key] += 1
        totales[key] += 1
    por_termino[term] = c
    print(f"'{term}': {len(records)} records | 1004={c['1004']} 1001={c['1001']} otro={c['otro']}")

total = sum(totales.values())
print(f"\n=== Resumen ({total} productos, {len(TERMINOS)} categorías) ===")
print(f"1004 (stock online):   {totales['1004']}/{total} ({totales['1004']/total*100:.0f}%)")
print(f"1001 (sin stock 200):  {totales['1001']}/{total}")
print(f"otro:                  {totales['otro']}/{total}")

if totales["1001"] + totales["otro"] == 0:
    print("\n✅ Browse solo devuelve stock online en TODAS las categorías.")
    print("   La comparación actual es manzana con manzana.")
elif totales["1001"] + totales["otro"] < total * 0.05:
    print(f"\n⚠️ <5% sin stock online. Comparación casi manzana con manzana,")
    print("   pero el sesgo hacia COTO puede estar inflado por ese margen.")
else:
    print(f"\n❌ Browse NO filtra por stock online. any(sDisp_*) sobreestima.")
    print("   Hay que aplicar sDisp_200 en _available y re-walkear.")