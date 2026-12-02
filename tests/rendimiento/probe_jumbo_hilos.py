"""Sonda JUMBO: cuanto queda por ganar si se sube de 6 a 24 hilos.

Jumbo.py usa MAX_WORKERS=6 pero lanza las paginas de forma SECUENCIAL dentro de
`recorrer` (un for que espera cada `_traer`). O sea: hoy NO hay paralelismo real
en la paginacion de un segmento. El probe de hilos mostro que 24 hilos andan sin
un solo error. Aca se confirma contra paginas de una categoria real.
"""
import base64
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
S = "https://www.jumbo.com.ar/api/catalog_system/pub/products/search"

ses = json.loads((BASE / "JUMBO" / "jumbo_session.json").read_text(encoding="utf-8"))
vtex = next(c["value"] for c in ses["cookies"] if c["name"] == "vtex_session")
seg = base64.b64encode(json.dumps({
    "channel": "32", "regionId": "U1cjanVtYm9hcmdlbnRpbmFqNTIyMm1lbmRvemE=",
    "currencyCode": "ARS", "countryCode": "ARG"}).encode()).decode()
H = {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_session={vtex}; vtex_segment={seg}"}


def pag(desde, hasta=49):
    url = f"{S}?sc=32&_from={desde}&_to={desde + hasta}"
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=90) as r:
            b = r.read()
            tot = int(r.headers.get("resources", "/0/0").split("/")[-1])
        return len(b), time.time() - t0, tot
    except Exception as e:
        return 0, time.time() - t0, None


if __name__ == "__main__":
    print("--- pagina suelta ---")
    for k in range(3):
        n, dt, tot = pag(0)
        print(f"  {n / 1e6:.2f} MB {dt:.2f}s total_con_stock={tot}")

    print("--- N paginas, variando hilos ---")
    for hilos in (6, 12, 24, 32):
        offs = [i * 50 for i in range(48)]
        t0 = time.time()
        with ThreadPoolExecutor(max_workers=hilos) as ex:
            res = list(ex.map(pag, offs))
        dt = time.time() - t0
        ok = sum(1 for n, _, _ in res if n > 0)
        mb = sum(n for n, _, _ in res) / 1e6
        print(f"  hilos={hilos:<3} 48 paginas {dt:6.2f}s ok={ok}/48 {mb:6.1f} MB -> {48 / dt:5.2f} pag/s")
