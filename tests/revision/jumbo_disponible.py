# -*- coding: utf-8 -*-
r"""¿DISPONIBLE (P:[1 TO 99999999]) rompe el filtro de precio en Jumbo?"""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402
from http_rapido import pedir_varios  # noqa: E402


def ids(fqs, tope=600):
    vistos = set()
    for desde in range(0, tope, 50):
        c = pedir_varios(Jumbo.HOST, Jumbo.H,
                         [Jumbo._url(fqs, desde, desde + 49)], hilos=1, timeout=45)
        cuerpo = c[0] if c else None
        if not cuerpo:
            break
        docs = json.loads(cuerpo)
        if not docs:
            break
        for d in docs:
            vistos.add(str(d["productId"]))
        if len(docs) < 50:
            break
    return vistos


print("=== el mismo tramo, con y sin DISPONIBLE ===")
for etiqueta, fqs in [
    ("C:3 + P:[1 TO 300] + DISPONIBLE", ["C:3", "P:[1 TO 300]", Jumbo.DISPONIBLE]),
    ("C:3 + P:[1 TO 300]             ", ["C:3", "P:[1 TO 300]"]),
    ("C:3 + P:[300 TO 500] + DISPONIBLE", ["C:3", "P:[300 TO 500]", Jumbo.DISPONIBLE]),
    ("C:3 + P:[300 TO 500]             ", ["C:3", "P:[300 TO 500]"]),
    ("C:3 + DISPONIBLE solo          ", ["C:3", Jumbo.DISPONIBLE]),
    ("C:3 solo                        ", ["C:3"]),
]:
    s = ids(fqs)
    print(f"   {etiqueta:36} -> {len(s)}")

print()
print("=== ¿DISPONIBLE solo acota a 513? (no es precio, es 'disponible') ===")
for etiqueta, fqs in [
    ("C:3 + DISPONIBLE", ["C:3", Jumbo.DISPONIBLE]),
    ("Almacén + DISPONIBLE", ["C:1", Jumbo.DISPONIBLE]),
]:
    s = ids(fqs, 1200)
    print(f"   {etiqueta:26} -> {len(s)}")
