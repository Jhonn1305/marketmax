"""probe_coto_estructura2.py — encuentra dónde están los productos en Endeca."""
import json, re
from urllib.request import Request, urlopen

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

URLS = [
    ("browse NRPP=20",
     "https://www.cotodigital3.com.ar/sitios/cdigi/browse/catalogo-almacen/_/N-1z141z3?format=json&Nrpp=20&No=0"),
    ("search leche",
     "https://www.cotodigital3.com.ar/sitios/cdigi/browse?Ntt=leche&format=json&Nrpp=20&No=0"),
    ("search arroz",
     "https://www.cotodigital3.com.ar/sitios/cdigi/browse?Ntt=arroz&format=json&Nrpp=20&No=0"),
]

def scan(label, url):
    print(f"\n=== {label} ===")
    try:
        with urlopen(Request(url, headers=H), timeout=20) as r:
            data = json.loads(r.read())
    except Exception as e:
        print(f"  ERR {type(e).__name__}: {e}")
        return

    # 1. @type de cada cartridge de la respuesta
    for c in data.get("contents", []):
        t = c.get("@type") or list(c.keys())[:3]
        print(f"  cartridge: {t}")

    # 2. Listas de dicts que parezcan productos
    def walk(obj, path="", depth=0):
        if depth > 5: return
        if isinstance(obj, dict):
            for k, v in obj.items():
                p = f"{path}.{k}" if path else k
                if isinstance(v, list) and v and isinstance(v[0], dict):
                    keys = list(v[0].keys())
                    if any("product" in x.lower() or "price" in x.lower() or "sku" in x.lower() for x in keys):
                        print(f"    {p} = list[{len(v)}], sample keys: {keys[:8]}")
                walk(v, p, depth+1)
        elif isinstance(obj, list):
            for i, v in enumerate(obj[:1]):
                walk(v, f"{path}[{i}]", depth+1)
    walk(data)

    # 3. EANs (13 dígitos, que son la llave del comparador)
    eans = set(re.findall(r'"(\d{13})"', json.dumps(data)))
    print(f"  EANs: {len(eans)} | sample: {list(eans)[:3]}")

for label, url in URLS:
    scan(label, url)