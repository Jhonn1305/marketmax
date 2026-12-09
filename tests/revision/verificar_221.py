# -*- coding: utf-8 -*-
r"""¿Los 221 con stock de VEA son el numero correcto? ¿Y por que COTO da 0?"""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/utils")
from verificar_catalogo import (aplanar_cats, contar_verduleria, es_verduleria)

print("=== VEA: desglose de la categoria completa ===")
tot = stock = 0
por_sub = {}
for linea in open("D:/Escritorio/MARKETMAX/VEA/vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    cats = aplanar_cats(d.get("cats"))
    if not any(es_verduleria(c) for c in cats):
        continue
    tot += 1
    if d.get("available"):
        stock += 1
    for c in cats:
        partes = [p for p in str(c).split("/") if p]
        if len(partes) >= 2 and partes[0] == "Frutas y Verduras":
            sub = partes[1]
            if d.get("available"):
                por_sub[sub] = por_sub.get(sub, 0) + 1
print(f"   total: {tot}   con stock: {stock}")
for s, k in sorted(por_sub.items(), key=lambda x: -x[1]):
    print(f"      {k:5}  {s}")

print()
print("=== COTO: ¿tiene la categoria? ===")
ruta = "D:/Escritorio/MARKETMAX/COTO/coto_catalogo_v1.jsonl"
cats_vistas = {}
n = 0
for linea in open(ruta, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    n += 1
    for c in aplanar_cats(d.get("cats")):
        partes = [p for p in str(c).split("/") if p]
        if partes:
            cats_vistas[partes[0]] = cats_vistas.get(partes[0], 0) + 1
    if n > 20000:
        break
print(f"   productos leidos: {n}")
print("   categorias nivel 1 encontradas:")
for c, k in sorted(cats_vistas.items(), key=lambda x: -x[1])[:10]:
    print(f"      {k:6}  {c}")
print()
print("   OJO: COTO puede usar otro formato o no tener 'cats'.")
# revisar si hay alguna con frutas
n_verd = 0
for linea in open(ruta, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    if any("Frut" in str(c) for c in aplanar_cats(d.get("cats"))):
        n_verd += 1
print(f"   con 'Frut' en categorias: {n_verd}")
