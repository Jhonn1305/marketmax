"""probe_coto_estructura3.py — vuelca el record que contiene un EAN real."""
import json, re
from urllib.request import Request, urlopen
from pathlib import Path

URL = ("https://www.cotodigital3.com.ar/sitios/cdigi/browse"
       "?Ntt=leche&format=json&Nrpp=20&No=0")
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

with urlopen(Request(URL, headers=H), timeout=20) as r:
    data = json.loads(r.read())

Path("coto_search_leche.json").write_text(
    json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
print("Guardado: coto_search_leche.json")

# Todos los candidatos a EAN (13 dígitos). Preferir 779 (AR real), pero mostrar todos.
all_13 = sorted(set(re.findall(r'"(\d{13})"', json.dumps(data))))
preferidos = [e for e in all_13 if e.startswith("779")]
print(f"EANs 13 díg: {len(all_13)} (empiezan con 779: {len(preferidos)})")
print(f"Sample: {all_13[:5]}")

ean = preferidos[0] if preferidos else (all_13[0] if all_13 else None)
if not ean:
    raise SystemExit("Sin EANs en el JSON")
print(f"EAN elegido: {ean}")

# Encuentra el dict más chico que contiene ese EAN
def find_record(obj, ean, path=""):
    if isinstance(obj, dict):
        if ean in json.dumps(obj):
            for k, v in obj.items():
                if isinstance(v, dict) and ean in json.dumps(v):
                    return find_record(v, ean, f"{path}.{k}" if path else k)
                if isinstance(v, list):
                    for i, item in enumerate(v):
                        if ean in json.dumps(item):
                            return find_record(item, ean, f"{path}.{k}[{i}]")
            return (path, obj)
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            if ean in json.dumps(item):
                return find_record(item, ean, f"{path}[{i}]")
    return None

hit = find_record(data, ean)
if hit:
    path, record = hit
    print(f"\nRecord en: {path}")
    print("=" * 60)
    print(json.dumps(record, indent=2, ensure_ascii=False)[:3000])
else:
    print("No encontré record — el EAN está en un string suelto, no en un dict")