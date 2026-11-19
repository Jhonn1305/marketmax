# probe_coto_estructura.py
import json
from urllib.request import Request, urlopen

URL = ("https://www.cotodigital3.com.ar/sitios/cdigi/browse/"
       "catalogo-almacen/_/N-1z141z3?format=json&Nrpp=5&No=0")
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

with urlopen(Request(URL, headers=H), timeout=20) as r:
    data = json.loads(r.read())

# 1. ¿Dónde están los registros?
def find_records(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in ("records", "results", "products", "items") and isinstance(v, list):
                print(f"✅ '{path}.{k}' → {len(v)} registros")
                if v:
                    print("   Primer registro:", json.dumps(v[0], indent=2)[:800])
            find_records(v, f"{path}.{k}")
    elif isinstance(obj, list) and obj:
        find_records(obj[0], f"{path}[0]")

find_records(data)

# 2. ¿Hay un total de resultados?
for key in ("totalNumRecords", "totalRecords", "recordCount", "total"):
    if key in str(data):
        print(f"Posible total en '{key}'")