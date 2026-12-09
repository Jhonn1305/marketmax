# -*- coding: utf-8 -*-
r"""¿Carrefour tiene frescos? El chequeo dice 0."""
import json
import sys
from collections import Counter

sys.path.insert(0, "D:/Escritorio/MARKETMAX/utils")
from verificar_catalogo import aplanar_cats, es_verduleria

RUTA = "D:/Escritorio/MARKETMAX/CARREFOUR/carrefour_catalogo_v1.jsonl"

n = 0
con_verd = 0
nivel1 = Counter()
muestra_cats = []
for linea in open(RUTA, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    n += 1
    cs = aplanar_cats(d.get("cats"))
    if len(muestra_cats) < 3:
        muestra_cats.append(cs)
    if any(es_verduleria(c) for c in cs):
        con_verd += 1
    for c in cs:
        partes = [p for p in str(c).split("/") if p]
        if partes:
            nivel1[partes[0]] += 1

print(f"productos Carrefour: {n}")
print(f"con 'Frutas y Verduras': {con_verd}")
print()
print("=== forma de cats (3 ejemplos) ===")
for m in muestra_cats:
    print(f"   {m!r}"[:200])
print()
print("=== nivel 1 ===")
for c, k in nivel1.most_common(15):
    print(f"   {k:6}  {c}")
