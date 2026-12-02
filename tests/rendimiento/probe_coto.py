"""Sonda: cual es el mayor Nrpp que acepta COTO y cuanto tarda cada pagina."""
import json
import time
import urllib.request

BASE = "https://www.cotodigital3.com.ar/sitios/cdigi/browse"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def contar(o, n=0):
    if isinstance(o, dict):
        if "product.eanPrincipal" in o:
            n += 1
        for v in o.values():
            n = contar(v, n)
    elif isinstance(o, list):
        for v in o:
            n = contar(v, n)
    return n


def probar(nrpp, offset=0):
    url = f"{BASE}?format=json&Nrpp={nrpp}&No={offset}"
    t0 = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=60) as r:
            b = r.read()
            st = r.status
        dt = time.time() - t0
        n = contar(json.loads(b))
        print(f"Nrpp={nrpp:<5} No={offset:<6} HTTP {st} {len(b):>9} B {dt:6.2f}s registros={n}")
        return n
    except Exception as e:
        code = getattr(e, "code", "")
        print(f"Nrpp={nrpp:<5} No={offset:<6} ERROR {type(e).__name__} {code}")
        return None


if __name__ == "__main__":
    for nrpp in (100, 200, 250, 500, 1000):
        probar(nrpp)
