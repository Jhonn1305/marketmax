"""¿Qué IP ve Átomo de nosotros, y bloquea a las de datacenter?

El túnel sirve para que el pedido salga con la IP de casa. Antes de construirlo
hay que confirmar que el bloqueo es POR IP y no otra cosa (Cloudflare, cuenta,
user-agent...).

Se pide la página de inicio de Átomo y se mira:
  - si responde desde esta PC (IP de casa)
  - que dice el servidor cuando pides la misma cosa muy seguido desde aca
"""
import sys
import time
import urllib.request

BASE = "https://atomoconviene.com/atomo-ecommerce/"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def probar(n=1):
    for i in range(n):
        req = urllib.request.Request(BASE, headers={"User-Agent": UA})
        t0 = time.time()
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                cuerpo = r.read()
                print(f"  {i+1}. HTTP {r.status} en {time.time()-t0:.2f}s "
                      f"({len(cuerpo)} bytes)")
        except Exception as e:
            print(f"  {i+1}. FALLO en {time.time()-t0:.2f}s: {type(e).__name__}: {e}")
        if i + 1 < n:
            time.sleep(1.2)


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    print(f"probando {BASE} desde esta PC ({n} pedido/s)…")
    probar(n)
