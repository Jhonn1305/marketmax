"""Sonda COTO: frontera exacta del catalogo y comportamiento del ultimo bloque.

Se necesita saber:
  - cuantas paginas de 1000 hacen falta de verdad
  - si una pagina corta (<1000) es el final o hay huecos
  - que offset devuelve 0 productos
Probar offsets de 1000 en 1000 hasta encontrar el corte.
"""
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

FINAL = "https://www.coto.com.ar/sitios/cdigi/browse?format=json&Nrpp={n}&No={o}"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def contar(o, nrpp=1000):
    t0 = time.time()
    with urllib.request.urlopen(urllib.request.Request(FINAL.format(n=nrpp, o=o), headers=H), timeout=180) as r:
        b = r.read()
    n = 0
    stack = [json.loads(b)]
    while stack:
        x = stack.pop()
        if isinstance(x, dict):
            if "product.eanPrincipal" in x:
                n += 1
            stack.extend(x.values())
        elif isinstance(x, list):
            stack.extend(x)
    return n, len(b), time.time() - t0


if __name__ == "__main__":
    offs = list(range(0, 50 * 1000, 1000))
    with ThreadPoolExecutor(max_workers=6) as ex:
        res = list(ex.map(contar, offs))
    total = 0
    for o, (n, sz, dt) in zip(offs, res):
        total += n
        marca = "  <-- corte" if n == 0 else ""
        print(f"  No={o:<6} registros={n:<5} {sz / 1e6:6.2f} MB {dt:6.2f}s{marca}")
    print(f"TOTAL registros={total}")
