"""Verifica el nivel 0 + sinonimos con las consultas reales del usuario."""
import json
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")


def pedir(q, limit=200):
    url = ("http://127.0.0.1:3000/api/products?"
           + urllib.parse.urlencode({"q": q, "limit": limit}))
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


for q in ["queso crema", "queso untable", "pure de tomate"]:
    d = pedir(q)
    print(f"=== {q!r}: {d.get('total')} resultados ===")
    for f in d["rows"][:14]:
        print("  ", f["name"][:74])
    print()
