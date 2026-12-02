"""Sonda COTO: gzip sobre la URL final y keep-alive con la URL correcta.

El intento anterior midio un 301 (http.client no sigue redirecciones).
urllib SI las sigue, por eso "funcionaba". Aca:
  1. Descubrir la URL final a la que redirige urllib.
  2. Pedir gzip a esa URL final y medir cuanto baja el cuerpo.
"""
import gzip
import http.client
import time
import urllib.request

BASE = "https://www.cotodigital3.com.ar/sitios/cdigi/browse?format=json&Nrpp=1000&No=0"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

# 1. URL final
req = urllib.request.Request(BASE, headers=H)
with urllib.request.urlopen(req, timeout=180) as r:
    final = r.geturl()
    print("URL final:", final)
    print("  status", r.status, "len", len(r.read()))


# 2. gzip contra la URL final
def bajar(headers):
    t0 = time.time()
    with urllib.request.urlopen(urllib.request.Request(final, headers=headers), timeout=180) as r:
        b = r.read()
        enc = r.headers.get("Content-Encoding")
    return b, enc, time.time() - t0


if __name__ == "__main__":
    print("--- sin comprimir ---")
    for k in range(2):
        b, enc, dt = bajar(H)
        print(f"  int{k}: {len(b) / 1e6:6.2f} MB {dt:6.2f}s -> {len(b) / 1e6 / dt:5.2f} MB/s")

    print("--- gzip ---")
    HZ = dict(H)
    HZ["Accept-Encoding"] = "gzip, deflate, br"
    for k in range(3):
        b, enc, dt = bajar(HZ)
        if enc and b[:2] == b"\x1f\x8b":
            des = gzip.decompress(b)
            print(f"  int{k}: enc={enc} {len(b) / 1e6:6.2f} MB wire -> {len(des) / 1e6:6.2f} MB "
                  f"(ratio {len(des) / len(b):.1f}x) en {dt:5.2f}s -> {len(b) / 1e6 / dt:5.2f} MB/s wire")
        else:
            print(f"  int{k}: enc={enc} {len(b) / 1e6:6.2f} MB {dt:6.2f}s (sin comprimir)")
