"""Sonda de concurrencia: cuantos pedidos simultaneos aguanta cada super sin bloquear.

Mide latencia y tasa de error subiendo de 4 a 32 hilos. Esto es lo que define
el numero real de workers: mas hilos de los que aguanta el servidor no aceleran,
solo llenan de 429/503 y hacen perder tiempo en reintentos.
"""
import json
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8")) if (BASE_DIR / "config.json").exists() else {}
SC = CFG.get("vea_salesChannel", "1")
SEG = CFG.get("vea_segment_cookie", "")

JUMBO_SES = BASE_DIR / "JUMBO" / "jumbo_session.json"


def headers_jumbo():
    import base64
    ses = json.loads(JUMBO_SES.read_text(encoding="utf-8"))
    vtex = next(c["value"] for c in ses["cookies"] if c["name"] == "vtex_session")
    seg = base64.b64encode(json.dumps({
        "channel": "32", "regionId": "U1cjanVtYm9hcmdlbnRpbmFqNTIyMm1lbmRvemE=",
        "currencyCode": "ARS", "countryCode": "ARG"}).encode()).decode()
    return {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_session={vtex}; vtex_segment={seg}"}


H_VEA = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if SEG:
    H_VEA["Cookie"] = f"vtex_segment={SEG}"
H_COTO = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def url_jumbo(i):
    return (f"https://www.jumbo.com.ar/api/catalog_system/pub/products/search"
            f"?sc=32&_from={i * 50}&_to={i * 50 + 49}")


def url_vea(i):
    return (f"https://www.vea.com.ar/api/catalog_system/pub/products/search"
            f"?sc={SC}&_from={i * 50}&_to={i * 50 + 49}")


def url_coto(i):
    return f"https://www.cotodigital3.com.ar/sitios/cdigi/browse?format=json&Nrpp=1000&No={i * 1000}"


def medir(nombre, url_fn, hdr, n_pedidos, hilos):
    t0 = time.time()
    ok = err = 0
    bytes_tot = 0
    lat = []

    def uno(i):
        nonlocal ok, err, bytes_tot
        t = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url_fn(i), headers=hdr), timeout=90) as r:
                b = r.read()
            lat.append(time.time() - t)
            ok += 1
            bytes_tot += len(b)
            return True
        except Exception as e:
            err += 1
            return getattr(e, "code", type(e).__name__)

    with ThreadPoolExecutor(max_workers=hilos) as ex:
        res = list(ex.map(uno, range(n_pedidos)))
    dt = time.time() - t0
    prompt = sum(lat) / len(lat) if lat else 0
    tasa = ok / dt if dt else 0
    mb = bytes_tot / 1e6
    print(f"  {nombre:7} hilos={hilos:<3} {n_pedidos:>3} pedidos {dt:6.2f}s | ok={ok:<3} err={err:<3} "
          f"| lat_medio={prompt:5.2f}s | {tasa:5.2f} pag/s | {mb / dt:5.1f} MB/s")
    return ok, err, dt


if __name__ == "__main__":
    print("=== JUMBO (50/pag, ~1.4 MB cada una) ===")
    for h in (4, 8, 12, 16, 24):
        medir("jumbo", url_jumbo, headers_jumbo(), 24, h)
    print("=== VEA (50/pag) ===")
    for h in (8, 16, 24, 32):
        medir("vea", url_vea, H_VEA, 32, h)
    print("=== COTO (1000/pag) ===")
    for h in (4, 8, 16):
        medir("coto", url_coto, H_COTO, 16, h)
