import json
from urllib.request import Request, urlopen
from urllib.parse import quote

# Buscamos el Alfajor en COTO
URL = "https://www.cotodigital3.com.ar/sitios/cdigi/browse?Ntt=Alfajor%20Santafesino&format=json&Nrpp=5"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

with urlopen(Request(URL, headers=H), timeout=20) as r:
    data = json.loads(r.read())

def extract_records(obj):
    out = []
    def walk(o):
        if isinstance(o, dict):
            if "product.eanPrincipal" in o:
                out.append(o)
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(obj)
    return out

records = extract_records(data)
for rec in records:
    name = rec.get("product.displayName", [""])[0]
    if "Alfajor" in name:
        print(f"=== PRODUCTO ENCONTRADO: {name} ===")
        print(f"record.id: {rec.get('record.id')}")
        # Buscamos cualquier campo que huela a URL
        for key, val in rec.items():
            if any(k in key.lower() for k in ["url", "route", "seo", "link", "slug"]):
                print(f"  {key}: {val}")
        break