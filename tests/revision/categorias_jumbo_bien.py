# -*- coding: utf-8 -*-
r"""De que categorias es el JSONL de Jumbo, bien parseado."""
import json
from collections import Counter

RUTA = "D:/Escritorio/MARKETMAX/JUMBO/jumbo_catalogo_v1.jsonl"


def cats_de(d):
    c = d.get("cats")
    if isinstance(c, str):
        try:
            c = json.loads(c)
        except ValueError:
            return []
    return c or []


nivel1 = Counter()
n = 0
ejemplos_raro = []
for linea in open(RUTA, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    n += 1
    cs = cats_de(d)
    if not cs:
        if len(ejemplos_raro) < 5:
            ejemplos_raro.append(d.get("name"))
        continue
    vistos = set()
    for c in cs:
        partes = [p for p in str(c).split("/") if p]
        if partes:
            vistos.add(partes[0])
    for v in vistos:
        nivel1[v] += 1

print(f"Productos: {n}")
print()
print("=== categorias nivel 1 en el JSONL de Jumbo ===")
for c, k in nivel1.most_common():
    print(f"   {k:6}  {c}")
print()
print(f"sin categorias parseables: {n - sum(1 for _ in []) if not nivel1 else n}")
if ejemplos_raro:
    print(f"   ejemplos: {ejemplos_raro}")
