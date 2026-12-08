"""Mide el endpoint completo sin diag, con y sin cada parte."""
import time
import sys
import urllib.parse
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
BASE = "http://127.0.0.1:3000/api/products"


def medir(etiqueta, **p):
    p.setdefault("limit", 50)
    url = BASE + "?" + urllib.parse.urlencode(p)
    tiempos = []
    for _ in range(4):
        t = time.time()
        with urllib.request.urlopen(url, timeout=120) as r:
            r.read()
        tiempos.append((time.time() - t) * 1000)
    print(f"  {etiqueta:<34} min={min(tiempos):>5.0f} ms  "
          f"mediana={sorted(tiempos)[len(tiempos)//2]:>5.0f} ms")


print("=== sin diag (respuesta completa) ===")
medir("vista diff, sin filtros", vista="diff")
medir("vista diff, 5 supers", vista="diff",
      supers="vea,coto,jumbo,carrefour,atomo")
medir("con busqueda", vista="diff", q="leche")
medir("con diag (cache only)", vista="diff", diag="1")

print()
print("=== el costo de armed la respuesta ===")
medir("limit=1", vista="diff", limit=1)
medir("limit=200", vista="diff", limit=200)
