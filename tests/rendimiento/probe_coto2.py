"""Sonda: cual es el mayor Nrpp que acepta COTO (techo real) y el tope de offset."""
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
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=90) as r:
            b = r.read()
            st = r.status
        dt = time.time() - t0
        n = contar(json.loads(b))
        print(f"Nrpp={nrpp:<6} No={offset:<7} HTTP {st} {len(b):>10} B {dt:6.2f}s registros={n}")
        return n
    except Exception as e:
        code = getattr(e, "code", "")
        print(f"Nrpp={nrpp:<6} No={offset:<7} ERROR {type(e).__name__} {code}")
        return None


if __name__ == "__main__":
    print("--- techo de Nrpp ---")
    for nrpp in (1500, 2000, 3000, 5000, 10000):
        probar(nrpp)
    print("--- offset alto con Nrpp=1000 ---")
    for off in (38000, 39000, 40000, 50000):
        probar(1000, off)
