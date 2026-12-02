"""Sonda COTO: keep-alive (reutilizar conexion TCP) y limite por conexion.

Si la lentitud es por abrir una conexion TLS nueva en cada pedido (cada pedido
paga ~1s de handshake), mantener viva la conexion (urllib NO lo hace solo:
`Connection: keep-alive` y reusar el opener si). Aca se compara:
  a) urllib plano (cierra la conexion en cada pedido)
  b) http.client.HTTPSConnection reutilizando la MISMA conexion
"""
import http.client
import time
import urllib.request

HOST = "www.cotodigital3.com.ar"
PATH_T = "/sitios/cdigi/browse?format=json&Nrpp=1000&No={o}"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def con_urllib(offsets):
    t0 = time.time()
    tot = 0
    for o in offsets:
        url = f"https://{HOST}{PATH_T.format(o=o)}"
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=180) as r:
            tot += len(r.read())
    dt = time.time() - t0
    return tot, dt


def con_keepalive(offsets):
    """Una sola conexion TLS para todos los pedidos."""
    t0 = time.time()
    tot = 0
    c = http.client.HTTPSConnection(HOST, timeout=180)
    try:
        for o in offsets:
            c.request("GET", PATH_T.format(o=o), headers=H)
            r = c.getresponse()
            tot += len(r.read())
            if r.will_close:
                c.close()
                c = http.client.HTTPSConnection(HOST, timeout=180)
    finally:
        c.close()
    dt = time.time() - t0
    return tot, dt


if __name__ == "__main__":
    offs = [0, 1000, 2000, 3000, 4000]
    tot, dt = con_urllib(offs)
    print(f"urllib   (conexion nueva c/u): {tot / 1e6:6.2f} MB {dt:7.2f}s -> {tot / 1e6 / dt:5.2f} MB/s")
    tot, dt = con_keepalive(offs)
    print(f"keepalive(1 conexion)        : {tot / 1e6:6.2f} MB {dt:7.2f}s -> {tot / 1e6 / dt:5.2f} MB/s")
    tot, dt = con_urllib(offs)
    print(f"urllib   repetido            : {tot / 1e6:6.2f} MB {dt:7.2f}s -> {tot / 1e6 / dt:5.2f} MB/s")
