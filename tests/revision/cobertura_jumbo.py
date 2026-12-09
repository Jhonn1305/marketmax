# -*- coding: utf-8 -*-
r"""Cobertura de Jumbo: el plan actual vs los 3693 reales de C:3."""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402
from http_rapido import pedir_varios  # noqa: E402

print(f"CORTES = {Jumbo.CORTES}")


def traer(fqs, tope=2600):
    vistos = {}
    for desde in range(0, tope, 50):
        c = pedir_varios(Jumbo.HOST, Jumbo.H, [Jumbo._url(fqs, desde, desde + 49)],
                         hilos=1, timeout=45)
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


print()
print("=== C:3 con el plan ACTUAL de Jumbo (CORTES + DISPONIBLE) ===")
actual = {}
tramos_actual = [[f"C:3", Jumbo.DISPONIBLE, f"P:[{lo} TO {hi}]"]
                 for lo, hi in zip(Jumbo.CORTES, Jumbo.CORTES[1:])]
for fqs in tramos_actual:
    d = traer(fqs)
    actual.update(d)
    print(f"   {fqs[-1]:>20} -> {len(d)}")
print(f"   TOTAL actual: {len(actual)}")

print()
print("=== C:3 plano (sin CORTES) ===")
plano = traer(["C:3"])
print(f"   TOTAL plano: {len(plano)}")

print()
union = set(actual) | set(plano)
print(f"=== union: {len(union)} de 3693 ===")
print(f"   solo en el plan actual : {len(set(actual) - set(plano))}")
print(f"   solo en el plano       : {len(set(plano) - set(actual))}")
