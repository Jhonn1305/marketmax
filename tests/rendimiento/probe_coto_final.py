"""Sonda COTO contra el host FINAL (www.coto.com.ar), sin redirect.

El host viejo (cotodigital3) devuelve 301 y cada pedido paga redirect + TLS
nuevo. Aca se mide el host final con Nrpp=1000 y se compara el total real de
un barrido completo con y sin paralelismo.
"""
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

FINAL = "https://www.coto.com.ar/sitios/cdigi/browse?format=json&Nrpp=1000&No={o}"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def bajar(o):
    t0 = time.time()
    with urllib.request.urlopen(urllib.request.Request(FINAL.format(o=o), headers=H), timeout=180) as r:
        b = r.read()
    return len(b), time.time() - t0


if __name__ == "__main__":
    print("--- paginas sueltas ---")
    for o in (0, 1000, 5000, 20000):
        n, dt = bajar(o)
        print(f"  No={o:<6} {n / 1e6:6.2f} MB {dt:6.2f}s -> {n / 1e6 / dt:5.2f} MB/s")

    for hilos in (1, 4, 8, 16):
        offs = list(range(0, 1000 * 16, 1000))
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=hilos) as ex:
            res = list(ex.map(bajar, offs))
        dt = time.time() - t0
        mb = sum(r[0] for r in res) / 1e6
        print(f"  16 pags, hilos={hilos:<3} {dt:7.2f}s  {mb:6.1f} MB -> {mb / dt:5.2f} MB/s "
              f"({16 / dt:5.2f} pag/s)")
