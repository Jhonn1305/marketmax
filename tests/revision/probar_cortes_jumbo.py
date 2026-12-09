# -*- coding: utf-8 -*-
r"""¿Los nuevos CORTES cubren C:3 de Jumbo sin tramos tapados?"""
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/JUMBO")
import Jumbo  # noqa: E402

print(f"CORTES: {len(Jumbo.CORTES)} cortes -> {len(Jumbo.CORTES) - 1} tramos")
print(f"TOPE_PRODUCTOS = {Jumbo.TOPE_PRODUCTOS}")
print()

print("=== C:3 total (sin DISPONIBLE) ===")
t = Jumbo._totales([["C:3"]], hilos=1)
print(f"   C:3 -> {t[0]}")

print()
print("=== totales por tramo ===")
fqs = [["C:3", f"P:[{lo} TO {hi}]"] for lo, hi in zip(Jumbo.CORTES, Jumbo.CORTES[1:])]
ts = Jumbo._totales(fqs, hilos=16)
suma = 0
tapados = []
for (lo, hi), t in zip(zip(Jumbo.CORTES, Jumbo.CORTES[1:]), ts):
    marca = ""
    if t > Jumbo.TOPE_PRODUCTOS:
        marca = "  <-- TAPADO (supera el tope)"
        tapados.append((lo, hi, t))
        suma += Jumbo.TOPE_PRODUCTOS
    else:
        suma += t
    print(f"   P:[{lo} TO {hi}] -> {t}{marca}")

print()
print(f"suma de tramos (recortando los tapados): {suma}")
print(f"tapados: {len(tapados)}")
for lo, hi, t in tapados:
    print(f"   P:[{lo} TO {hi}] tiene {t} de {Jumbo.TOPE_PRODUCTOS} posibles")
