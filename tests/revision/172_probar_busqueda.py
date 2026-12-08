"""Compara el buscador de nivel 0 contra el LIKE viejo usando la API real."""
import json
import sys
import time
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
BASE = "http://127.0.0.1:3000/api/products"

CONSULTAS = [
    "queso crema", "queso untable", "pure de tomate", "leche entera",
    "shampoo sedal", "papel higienico", "serenisima", "lavandina",
    "fideos", "coca cola", "yerba mate", "QUESO CREMA",
]


def pedir(q, limit=5):
    url = BASE + "?" + urllib.parse.urlencode(
        {"q": q, "limit": limit, "vista": "todas"})
    t = time.time()
    with urllib.request.urlopen(url, timeout=30) as r:
        d = json.load(r)
    return d, time.time() - t


print(f"{'consulta':<18} {'total':>7} {'t(s)':>6}  primeros resultados")
print("-" * 100)
for q in CONSULTAS:
    try:
        d, t = pedir(q, 3)
        nombres = [r["name"][:34] for r in d.get("rows", [])]
        print(f"{q:<18} {d.get('total', 0):>7} {t:>6.2f}  {' | '.join(nombres)[:78]}")
    except Exception as e:
        print(f"{q:<18} ERROR: {e}")
