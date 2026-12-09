# -*- coding: utf-8 -*-
r"""¿Que muestra la paginacion REAL de C:3 en Jumbo? (cuantos productos por pagina)"""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402
from http_rapido import pedir_varios  # noqa: E402


def traer(fqs, desde, tope=49):
    cuerpos = pedir_varios(Jumbo.HOST, Jumbo.H,
                           [Jumbo._url(fqs, desde, desde + tope)],
                           hilos=1, timeout=45)
    c = cuerpos[0] if cuerpos else None
    return json.loads(c) if c else None


print("=== ¿cuantos productos REALES por tramo de precio? ===")
TRAMOS = [(0, 500), (500, 1000), (1000, 2000), (2000, 3000), (3000, 5000),
          (5000, 8000), (8000, 12000), (12000, 20000), (20000, 50000),
          (50000, 100000000)]
union = {}
for lo, hi in TRAMOS:
    fqs = ["C:3", f"P:[{lo} TO {hi}]"]
    vistos = {}
    for desde in range(0, 2600, 50):
        docs = traer(fqs, desde)
        if not docs:
            break
        for d in docs:
            vistos[str(d["productId"])] = d
        if len(docs) < 50:
            break
    union.update(vistos)
    print(f"   P:[{lo} TO {hi}] -> {len(vistos)}")

print()
print(f"UNION por precio: {len(union)} productos")
print(f"C:3 plano (tope) : 2550 productos")
print()

print("=== ¿Cuantos de la union NO estan en los 2550 planos? ===")
planos = {}
for desde in range(0, 2600, 50):
    docs = traer(["C:3"], desde)
    if not docs:
        break
    for d in docs:
        planos[str(d["productId"])] = d
    if len(docs) < 50:
        break
solo_precio = set(union) - set(planos)
solo_plano = set(planos) - set(union)
print(f"   planos: {len(planos)}")
print(f"   solo en precio: {len(solo_precio)}")
print(f"   solo en plano : {len(solo_plano)}")
print(f"   total cubierto: {len(set(union) | set(planos))} de 3693")
