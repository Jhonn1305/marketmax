# -*- coding: utf-8 -*-
r"""¿Que categorias trajo Jumbo? ¿Falta Frutas y Verduras?"""
import json
from collections import Counter

RUTA = "D:/Escritorio/MARKETMAX/JUMBO/jumbo_catalogo_v1.jsonl"

nivel1 = Counter()
nivel2 = Counter()
n = 0
for linea in open(RUTA, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    n += 1
    cats = d.get("cats")
    if isinstance(cats, str):
        try:
            cats = json.loads(cats)
        except ValueError:
            cats = [cats]
    cats = cats or []
    vistos1, vistos2 = set(), set()
    for c in cats:
        partes = [p for p in str(c).split("/") if p]
        if partes:
            vistos1.add(partes[0])
        if len(partes) >= 2:
            vistos2.add(partes[0] + "/" + partes[1])
    for v in vistos1:
        nivel1[v] += 1
    for v in vistos2:
        nivel2[v] += 1

print(f"Productos: {n}")
print()
print("=== categorias de nivel 1 ===")
for c, k in nivel1.most_common():
    print(f"   {k:6}  {c}")
print()
print("=== nivel 2 (solo las de Frutas/Verduras) ===")
for c, k in nivel2.most_common():
    if "Frut" in c or "Verdur" in c or "Carn" in c:
        print(f"   {k:6}  {c}")
