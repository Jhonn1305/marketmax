# -*- coding: utf-8 -*-
r"""Verificacion final: verduleria en la app, todos los supers."""
import json
import urllib.parse
import urllib.request

BUSQUEDAS = ["banana", "papa", "tomate", "cebolla", "manzana",
             "zanahoria", "lechuga", "naranja"]

print(f"{'BUSQUEDA':12} {'RESULTADOS':>10}  SUPERS CON PRECIO")
print("-" * 66)
for q in BUSQUEDAS:
    url = (f"http://127.0.0.1:3000/api/products?q={urllib.parse.quote(q)}"
           f"&limit=50")
    with urllib.request.urlopen(url, timeout=30) as r:
        d = json.load(r)
    rows = d.get("rows", [])
    supers = set()
    for f in rows:
        for sid, p in (f.get("prices") or {}).items():
            if p.get("price") is not None and p.get("available"):
                supers.add(sid)
    print(f"{q:12} {len(rows):>10}  {', '.join(sorted(supers))}")

print()
print("=== ejemplo: banana (todas las fuentes) ===")
url = "http://127.0.0.1:3000/api/products?q=banana&limit=10"
with urllib.request.urlopen(url, timeout=30) as r:
    d = json.load(r)
for f in d.get("rows", [])[:8]:
    partes = []
    for sid, p in (f.get("prices") or {}).items():
        if p.get("price") is not None and p.get("available"):
            partes.append(f"{sid}=${p['price']:,.0f}")
    print(f"   {f['name'][:42]:44} {' '.join(partes)}")
