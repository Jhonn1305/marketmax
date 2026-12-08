"""La vista 'Exclusivos' con un solo super tildado: que devuelve de verdad."""
import json
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
BASE = "http://127.0.0.1:3000/api/products"


def pedir(**p):
    p.setdefault("vista", "excl")
    p.setdefault("limit", 200)
    url = BASE + "?" + urllib.parse.urlencode(p)
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


print("=== vista excl: todos vs uno solo ===")
for supers in ["vea,coto,jumbo,carrefour,atomo", "vea", "coto", "atomo"]:
    d = pedir(supers=supers)
    print(f"  supers={supers:<40} total={d.get('total')} filas={len(d['rows'])}")

print()
print("=== con supers=vea, cuantos supers tienen cada producto ===")
d = pedir(supers="vea")
malos = 0
ejemplos = []
for f in d["rows"][:60]:
    # Cuantos supers lo tienen con stock segun lo que devolvio
    con = [k for k, v in f.get("prices", {}).items()
           if v and v.get("available") and v.get("price")]
    if len(con) != 1:
        malos += 1
        if len(ejemplos) < 10:
            ejemplos.append((f["name"][:45], con))
print(f"  filas revisadas: {min(60, len(d['rows']))}")
print(f"  con MAS de un super disponible: {malos}")
for n, con in ejemplos:
    print(f"    {n:<47} -> {con}")
