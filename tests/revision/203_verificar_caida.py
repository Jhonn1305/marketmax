"""Verifica la vista Caidas y la variacion del Vaso Valencia."""
import json
import sys
import time
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
BASE = "http://127.0.0.1:3000/api/products"


def pedir(**p):
    url = BASE + "?" + urllib.parse.urlencode(p)
    t = time.time()
    with urllib.request.urlopen(url, timeout=120) as r:
        return json.load(r), time.time() - t


print("=== vista caida, 30 dias ===")
d, t = pedir(vista="caida", dias=30, limit=5)
print(f"  total={d.get('total')}  tiempo={t:.2f}s")
for f in d["rows"][:5]:
    print(f"    {f['name'][:36]:<38} caida={round((f.get('caida') or 0)*100,1):>5}%"
          f"  variacion={f.get('variacion')}")

print()
print("=== vista caida sin supers (todos) ===")
d, t = pedir(vista="caida", dias=30, limit=3,
             supers="vea,coto,jumbo,carrefour,atomo")
print(f"  total={d.get('total')}  tiempo={t:.2f}s")

print()
print("=== el Vaso Valencia ===")
d, t = pedir(q="vaso valencia 395", limit=2)
for f in d["rows"][:2]:
    j = f["prices"].get("jumbo", {})
    print(f"  {f['name'][:40]}")
    print(f"    jumbo: precio={j.get('price')} dto={j.get('discount')} "
          f"tipo={j.get('tipo_dto')}")
    print(f"    variacion={f.get('variacion')}   caida={f.get('caida')}")

print()
print("=== control: caidas absurdas (>95%) ===")
d, t = pedir(vista="caida", dias=30, limit=200)
raros = [f for f in d["rows"] if (f.get("caida") or 0) > 0.95]
print(f"  de {len(d['rows'])} filas, {len(raros)} con caida > 95%")
