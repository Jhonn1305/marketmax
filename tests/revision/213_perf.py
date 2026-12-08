"""Donde se va el tiempo dentro de /api/products."""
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


print("=== que endpoint cuesta que ===")
for nombre, ruta in [
    ("/api/stats", "/api/stats"),
    ("/api/stores", "/api/stores"),
    ("/api/categories", "/api/categories"),
]:
    t = time.time()
    with urllib.request.urlopen("http://127.0.0.1:3000" + ruta, timeout=120) as r:
        r.read()
    print(f"  {nombre:<18} {time.time()-t:>6.2f}s")

print()
print("=== productos: la consulta vs el resto ===")
# limit=1 vs limit=50 aísla el costo fijo (count + perfiles) del costo por fila
for lim in [1, 50, 200]:
    d, t = pedir(vista="diff", limit=lim)
    print(f"  limit={lim:<4} {t:>6.2f}s  filas={len(d['rows'])}")

print()
print("=== cuanto cuesta /api/sepa/checks (lo llama la pagina despues) ===")
d, _ = pedir(vista="diff", limit=50)
eans = ",".join(f["ean"] for f in d["rows"])
url = ("http://127.0.0.1:3000/api/sepa/checks?"
       + urllib.parse.urlencode({"eans": eans}))
t = time.time()
with urllib.request.urlopen(url, timeout=120) as r:
    r.read()
print(f"  sepa/checks con 50 EANs: {time.time()-t:.2f}s")
