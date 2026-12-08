"""Por que "Vaso T/l Valencia 395 Ml" no encuentra nada."""
import json
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")

CONSULTAS = [
    "Vaso T/l Valencia 395 Ml",   # el nombre crudo de Jumbo (lo que pega el usuario)
    "Vaso T L Valencia 395",      # como lo muestra nuestra pagina
    "vaso valencia",
    "Vaso T/l Valencia",          # sin el tamaño
    "vaso t l",
]

for q in CONSULTAS:
    url = ("http://127.0.0.1:3000/api/products?"
           + urllib.parse.urlencode({"q": q, "limit": 5}))
    with urllib.request.urlopen(url, timeout=30) as r:
        d = json.load(r)
    print(f"{q!r}")
    print(f"   total={d.get('total')}  filas={len(d.get('rows', []))}")
    for f in d.get("rows", [])[:3]:
        print(f"      {f['name'][:50]}")
    print()
