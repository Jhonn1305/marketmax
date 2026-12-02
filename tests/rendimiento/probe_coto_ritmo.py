"""Sonda COTO: es un limite por tasa (se recupera con pausa) o por conexion?

Observacion: pedidos sueltos tardan 1.2s pero 16 seguidos tardan 133s.
Hipotesis: COTO cuenta pedidos en una ventana y frena (throttle temporal).
Prueba: rafagas de N pedidos con pausa entre rafagas de P segundos, midiendo
si el tiempo medio por pedido vuelve a ~1.2s.
"""
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

FINAL = "https://www.coto.com.ar/sitios/cdigi/browse?format=json&Nrpp=1000&No={o}"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def bajar(o):
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(FINAL.format(o=o), headers=H), timeout=180) as r:
            b = r.read()
        return len(b), time.time() - t0
    except Exception as e:
        return 0, time.time() - t0


def rafaga(offsets, hilos):
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=hilos) as ex:
        res = list(ex.map(bajar, offsets))
    dt = time.time() - t0
    ok = sum(1 for n, _ in res if n > 0)
    mb = sum(n for n, _ in res) / 1e6
    lat = [d for n, d in res if n > 0]
    prom = sum(lat) / len(lat) if lat else 0
    return dt, ok, mb, prom


if __name__ == "__main__":
    # Barrido de las ~39 paginas del catalogo, en rafagas de 8 con pausa.
    offsets = [o * 1000 for o in range(39)]
    for pausa in (0, 2, 5):
        print(f"--- rafagas de 8, pausa {pausa}s entre rafagas ---")
        t0 = time.time()
        tot_ok = tot_mb = 0
        for i in range(0, len(offsets), 8):
            trozo = offsets[i:i + 8]
            dt, ok, mb, prom = rafaga(trozo, 8)
            tot_ok += ok
            tot_mb += mb
            print(f"  bloque {i // 8 + 1}: {dt:6.2f}s ok={ok}/8 mb={mb:5.1f} lat_prom={prom:5.2f}s")
            if pausa:
                time.sleep(pausa)
        total = time.time() - t0
        print(f"  TOTAL {total:6.1f}s | {tot_ok} pags | {tot_mb:.0f} MB | "
              f"{tot_mb / total:.2f} MB/s | {tot_ok / total:.2f} pag/s\n")
