"""Sonda COTO: el cuello de botella es el ancho de banda, no los hilos.

En la sonda anterior COTO tardo lo mismo con 4, 8 y 16 hilos (1.8 MB/s). Eso
sugiere un limite del servidor o de la red por conexion. Aca se comprueba:
  a) una sola pagina de 1000 tarda ~8s: medir ese tiempo aislado y varias veces
  b) paginas de 100 vs 1000: ver si el MB/s cambia
  c) dos paginas en paralelo vs secuencial
"""
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE = "https://www.cotodigital3.com.ar/sitios/cdigi/browse"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def bajar(nrpp, offset, repetir=1):
    url = f"{BASE}?format=json&Nrpp={nrpp}&No={offset}"
    t0 = time.time()
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=180) as r:
        b = r.read()
    return len(b), time.time() - t0


if __name__ == "__main__":
    print("--- pagina unica, medida 3 veces ---")
    for nrpp in (100, 1000):
        for k in range(3):
            n, dt = bajar(nrpp, 0)
            print(f"  Nrpp={nrpp:<5} int{k}  {n / 1e6:6.2f} MB en {dt:6.2f}s -> {n / 1e6 / dt:5.2f} MB/s")

    print("--- 2 paginas en paralelo vs secuencial (Nrpp=1000) ---")
    t0 = time.time()
    bajar(1000, 0)
    bajar(1000, 1000)
    seq = time.time() - t0
    print(f"  secuencial: {seq:6.2f}s")

    t0 = time.time()
    with ThreadPoolExecutor(max_workers=2) as ex:
        res = list(ex.map(lambda o: bajar(1000, o), (0, 1000)))
    par = time.time() - t0
    mb = sum(r[0] for r in res) / 1e6
    print(f"  paralelo 2: {par:6.2f}s  ({mb:.1f} MB) -> {mb / par:5.2f} MB/s")
    print(f"  ganancia: {seq / par:.2f}x")

    print("--- 4 paginas en paralelo (Nrpp=1000) ---")
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(lambda o: bajar(1000, o * 1000), range(4)))
    par4 = time.time() - t0
    mb = sum(r[0] for r in res) / 1e6
    print(f"  paralelo 4: {par4:6.2f}s  ({mb:.1f} MB) -> {mb / par4:5.2f} MB/s")
