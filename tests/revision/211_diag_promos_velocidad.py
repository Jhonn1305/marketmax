"""1) Que hace el boton 'Sin promos'.  2) Donde se va el tiempo de carga."""
import json
import sys
import time
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
BASE = "http://127.0.0.1:3000/api/products"


def pedir(**p):
    p.setdefault("limit", 50)
    url = BASE + "?" + urllib.parse.urlencode(p)
    t = time.time()
    with urllib.request.urlopen(url, timeout=120) as r:
        d = json.load(r)
    return d, time.time() - t


print("=== 'Sin promos': cambia algo? ===")
for promos in ["off", "sin"]:
    d, t = pedir(vista="diff", promos=promos)
    con_dto = sum(1 for f in d["rows"]
                  if any((v.get("discount") or "") for v in f["prices"].values()))
    print(f"  promos={promos:<4} total={d.get('total'):<6} filas={len(d['rows']):<3} "
          f"filas con descuento={con_dto:<3} t={t:.2f}s")

print()
print("=== tiempo por tipo de consulta ===")
casos = [
    ("sin nada", {"vista": "diff"}),
    ("busqueda", {"vista": "diff", "q": "leche"}),
    ("busqueda larga", {"vista": "diff", "q": "queso crema light la paulina"}),
    ("caidas 30d", {"vista": "caida", "dias": 30}),
    ("exclusivos", {"vista": "excl"}),
    ("empates", {"vista": "tie"}),
]
for nombre, p in casos:
    d, t = pedir(**p)
    print(f"  {nombre:<18} total={d.get('total'):<6} filas={len(d['rows']):<3} {t:>6.2f}s")
