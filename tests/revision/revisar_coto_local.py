# -*- coding: utf-8 -*-
r"""¿Por que COTO da 0 con stock en el runner pero 26.140 aca?"""
import json
from pathlib import Path

RUTA = Path("D:/Escritorio/MARKETMAX/COTO/coto_catalogo_v1.jsonl")

n = 0
disp = 0
campos = set()
estrella = 0
precio_cero = 0
ejemplos = []
for linea in open(RUTA, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    n += 1
    campos |= set(d.keys())
    if d.get("available"):
        disp += 1
    if d.get("price") in (0, None):
        precio_cero += 1
    if len(ejemplos) < 5:
        ejemplos.append(d)

print(f"productos: {n}")
print(f"con stock: {disp}")
print(f"sin precio: {precio_cero}")
print(f"campos: {sorted(campos)}")
print()
print("=== ejemplos ===")
for d in ejemplos:
    print(f"   {json.dumps(d, ensure_ascii=False)[:220]}")
