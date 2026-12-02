"""Ejecutar slim() del scraper ACTUAL sobre el producto y ver que produce.

Si slim() hoy produce 2500/None, entonces el JSONL es viejo: quedo de una
corrida anterior del scraper (con otro codigo) y no se regenero.
"""
import base64
import importlib.util
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "utils"))

spec = importlib.util.spec_from_file_location("CF", BASE / "CARREFOUR" / "Carrefour.py")
CF = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CF)

REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")
H = CF.cabeceras(REGION_MZ)
EAN = "7896359015160"

ruta = (f"/api/catalog_system/pub/products/search?_from=0&_to=4&sc=1&fq="
        + urllib.parse.quote(f"alternateIds_Ean:{EAN}", safe=":[]"))
with urllib.request.urlopen(
        urllib.request.Request(f"https://{CF.HOST}{ruta}", headers=H), timeout=45) as r:
    d = json.loads(r.read())

print("=== slim() del scraper ACTUAL sobre el producto ===")
for p in d:
    out = CF.slim(p)
    print(json.dumps(out, ensure_ascii=False, indent=1))

print("\n=== comparar con lo guardado ===")
for linea in (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8"):
    if EAN in linea:
        o = json.loads(linea)
        print(f"  guardado: price={o['price']} list={o.get('list_price')} dto={o.get('discount')}")
        break

print("\n=== fecha del JSONL ===")
jl = BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl"
import datetime
mtime = datetime.datetime.fromtimestamp(jl.stat().st_mtime)
print(f"  {jl.name} modificado: {mtime:%Y-%m-%d %H:%M:%S}")
print(f"  tamano: {jl.stat().st_size} bytes")

print("\n=== de donde sale 1750: hay otro producto con ese precio? ===")
n = 0
for linea in jl.open(encoding="utf-8"):
    o = json.loads(linea)
    if o.get("price") == 1750.0:
        n += 1
        if n <= 5:
            print(f"  {o['ean']:<15} {o['name'][:50]} dto={o.get('discount')}")
print(f"  total con precio 1750: {n}")
