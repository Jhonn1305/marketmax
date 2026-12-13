"""Qué funciona y qué no en el paquete estático (modo local).

Reproduce el problema de la PC de mamá: la página abre con productos pero no
hay comparaciones ni gráficos.

NO es el puerto en la PC de ella: ahí el .exe es el único MarketMax que corre.
El problema es que `modo-local.js` no implementa TODAS las rutas que pide la
página. Las que no conoce devuelven 404, y la página las lee como [] / {}.
"""
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
PAGINA = BASE / "app" / "public" / "index.html"
ADAPTADOR = BASE / "app" / "public" / "modo-local.js"

fallas = 0


def check(nombre, cond, detalle=""):
    global fallas
    if cond:
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}   {detalle}")


pagina = PAGINA.read_text(encoding="utf-8", errors="replace")
adaptador = ADAPTADOR.read_text(encoding="utf-8", errors="replace")

# Todas las rutas /api/... que pide la pagina (con y sin parametro).
pedidas = set()
for m in re.finditer(r"['\"`](/api/[a-zA-Z0-9_\-/]+)", pagina):
    ruta = m.group(1).rstrip("/")
    ruta = re.sub(r"\$\{[^}]*\}", "", ruta).rstrip("/")
    if ruta and ruta != "/api":
        pedidas.add(ruta)

# Las que el adaptador contesta (busca la ruta tal cual en modo-local.js).
def contesta(ruta):
    return f"'{ruta}'" in adaptador or f'"{ruta}"' in adaptador or \
           f"{ruta}/" in adaptador or ruta in adaptador

print(f"=== rutas /api que pide la página: {len(pedidas)} ===")
faltan = sorted(r for r in pedidas if not contesta(r))
for r in sorted(pedidas):
    print(f"  {'OK   ' if r in pedidas and r not in faltan else 'FALTA'}  {r}")

print(f"\n=== al adaptador le faltan {len(faltan)} ===")
for r in faltan:
    print(f"    {r}")

# Las que rompen algo visible.
GRAFICOS = ["/api/history", "/api/product_links"]
for r in GRAFICOS:
    check(f"{r} implementada (gráficos / links por súper)", r not in faltan)

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALTAN'}")
sys.exit(1 if fallas else 0)
