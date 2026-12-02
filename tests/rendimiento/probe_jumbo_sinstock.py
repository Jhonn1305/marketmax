"""Jumbo: los 8265 descartados por slim() son realmente sin stock?

El plan encuentra 20180 items. slim() tira 8265. Hay que ver el motivo exacto
de cada descarte: sin precio, sin EAN, o IsAvailable=False.

OJO: `fq=P:[1 TO ...]` deberia significar "precio > 0", pero Jumbo igual manda
productos sin stock. Con el regionId puesto, IsAvailable es real.
"""
import base64
import collections
import importlib.util
import json
import sys
import urllib.parse
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "utils"))
spec = importlib.util.spec_from_file_location("Jumbo", BASE / "JUMBO" / "Jumbo.py")
J = importlib.util.module_from_spec(spec)
spec.loader.exec_module(J)

from http_rapido import Sesion, pedir_varios  # noqa: E402

ses = Sesion(J.HOST, headers=J.H, timeout=60)
try:
    arbol = ses.json(J.TREE) or []
    consultas = J._planificar(arbol)
finally:
    ses.cerrar()

tareas = []
for fqs, n, e in consultas:
    for desde in range(0, min(n, J.TOPE_PRODUCTOS), J.PAGINA):
        tareas.append(J._url(fqs, desde, desde + J.PAGINA - 1))

cuerpos = pedir_varios(J.HOST, J.H, tareas, hilos=J.MAX_WORKERS, timeout=60)

motivos = collections.Counter()
vistos = set()
ejemplos = {}
sin_stock_disponibles = 0
for c in cuerpos:
    if not c:
        continue
    for prod in json.loads(c):
        pid = prod.get("productId")
        if pid in vistos:
            continue
        vistos.add(pid)
        precio, lista, disp = J._precio(prod)
        ean = J._ean(prod)
        if not precio:
            motivos["sin precio"] += 1
        elif not disp:
            motivos["IsAvailable=False"] += 1
            if ean:
                sin_stock_disponibles += 1
                if "sin_stock" not in ejemplos:
                    ejemplos["sin_stock"] = (ean, prod.get("productName"), precio)
        elif not ean:
            motivos["sin EAN"] += 1
            if "sin_ean" not in ejemplos:
                ejemplos["sin_ean"] = (None, prod.get("productName"), precio)
        else:
            motivos["VALIDO"] += 1

print("motivos de descarte:")
for k, v in motivos.most_common():
    print(f"  {k:24} {v}")
print("\nejemplos:")
for k, v in ejemplos.items():
    print(f"  {k}: {v}")

# Cuantos de los sin-stock aparecen TAMBIEN con stock en otra consulta?
print(f"\nsin stock pero con EAN: {sin_stock_disponibles}")
