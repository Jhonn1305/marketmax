"""Sonda COTO: por que keep-alive devuelve 0 y cuanto pesa comprimido (gzip).

1. Ver el status y las cabeceras reales de http.client.
2. Pedir el mismo recurso con Accept-Encoding: gzip -> si COTO lo soporta, el
   cuerpo baja de 6.5 MB a una fraccion y se acaba el cuello de banda.
"""
import gzip
import http.client
import time

HOST = "www.cotodigital3.com.ar"
PATH = "/sitios/cdigi/browse?format=json&Nrpp=1000&No=0"
BASE_H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def ver(nombre, headers):
    c = http.client.HTTPSConnection(HOST, timeout=180)
    try:
        c.request("GET", PATH, headers=headers)
        r = c.getresponse()
        b = r.read()
        enc = r.getheader("Content-Encoding")
        te = r.getheader("Transfer-Encoding")
        cl = r.getheader("Content-Length")
        print(f"{nombre:22} status={r.status} {len(b):>9} B  "
              f"x-enc={enc} t-enc={te} c-len={cl} conn={r.getheader('Connection')}")
        return b, enc
    finally:
        c.close()


if __name__ == "__main__":
    print("--- keep-alive directo, ver status ---")
    ver("sin accept-encoding", BASE_H)

    print("--- gzip ---")
    h = dict(BASE_H)
    h["Accept-Encoding"] = "gzip"
    for k in range(3):
        t0 = time.time()
        b, enc = ver(f"gzip int{k}", h)
        dt = time.time() - t0
        if enc == "gzip" and b[:2] == b"\x1f\x8b":
            des = gzip.decompress(b)
            print(f"    comprimido {len(b) / 1e6:6.2f} MB -> {len(des) / 1e6:6.2f} MB "
                  f"(ratio {len(des) / len(b):.1f}x) en {dt:5.2f}s -> {len(b) / 1e6 / dt:.2f} MB/s wire")
        else:
            print(f"    sin comprimir en {dt:5.2f}s")

    print("--- brotli si existe ---")
    try:
        import urllib.request
        br = urllib.request.Request(
            f"https://{HOST}{PATH}",
            headers={**BASE_H, "Accept-Encoding": "br, gzip"},
        )
        t0 = time.time()
        with urllib.request.urlopen(br, timeout=180) as r:
            b = r.read()
            enc = r.headers.get("Content-Encoding")
        dt = time.time() - t0
        print(f"  br/gzip: enc={enc} {len(b) / 1e6:6.2f} MB en {dt:5.2f}s")
    except Exception as e:
        print("  brotli fallo:", type(e).__name__, getattr(e, "code", ""))
