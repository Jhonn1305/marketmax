# -*- coding: utf-8 -*-
r"""¿Los ordenes desbloquean el cajon de Jumbo? (misma tecnica que VEA)"""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402
from http_rapido import pedir_varios  # noqa: E402


def con_orden(fqs, orden, tope=2600):
    vistos = {}
    for desde in range(0, tope, 50):
        ruta = Jumbo._url(fqs + [f"O={orden}"], desde, desde + 49)
        c = pedir_varios(Jumbo.HOST, Jumbo.H, [ruta], hilos=1, timeout=45)
        cuerpo = c[0] if c else None
        if not cuerpo:
            break
        docs = json.loads(cuerpo)
        if not docs:
            break
        for d in docs:
            vistos[str(d["productId"])] = d
        if len(docs) < 50:
            break
    return vistos


ORDENES = ["OrderByReleaseDateDESC", "OrderByBestDiscountDESC",
           "OrderByNameASC", "OrderByScoreDESC"]

print("=== C:3 con cada orden (sin fq=P:) ===")
todos = {}
for o in ORDENES:
    d = con_orden(["C:3"], o)
    nuevos = set(d) - set(todos)
    todos.update(d)
    print(f"   {o:26} -> {len(d):5} (aporta {len(nuevos)} nuevos) | acumulado {len(todos)}")

print()
print(f"union de ordenes: {len(todos)} de 3693")

print()
print("=== ¿y con fq=P:[0 TO 5] + orden? ===")
cajon = {}
for o in ORDENES:
    d = con_orden(["C:3", "P:[0 TO 5]"], o)
    nuevos = set(d) - set(cajon)
    cajon.update(d)
    print(f"   {o:26} -> {len(d):5} (aporta {len(nuevos)} nuevos) | acumulado {len(cajon)}")

print()
final = set(todos) | set(cajon)
print(f"union ordenes + cajon: {len(final)} de 3693")
