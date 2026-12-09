# -*- coding: utf-8 -*-
r"""Carrefour: 989 de frutas y verduras en el catalogo, solo 52 con stock."""
import json
import sys
from collections import Counter

sys.path.insert(0, "D:/Escritorio/MARKETMAX/utils")
from verificar_catalogo import aplanar_cats, es_verduleria

RUTA = "D:/Escritorio/MARKETMAX/CARREFOUR/carrefour_catalogo_v1.jsonl"

tot = stock = 0
subs = Counter()
subs_stock = Counter()
sin_stock = []
for linea in open(RUTA, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    cs = aplanar_cats(d.get("cats"))
    if not any(es_verduleria(c) for c in cs):
        continue
    tot += 1
    tiene = bool(d.get("available"))
    if tiene:
        stock += 1
    for c in cs:
        p = [x for x in str(c).split("/") if x]
        if len(p) >= 2 and "frutas y verduras" in p[0].lower():
            subs[p[1]] += 1
            if tiene:
                subs_stock[p[1]] += 1
    if not tiene and len(sin_stock) < 8:
        sin_stock.append((d.get("name"), d.get("price")))

print(f"Frutas y verduras: {tot}   con stock: {stock}")
print()
print(f"{'SUBCATEGORIA':44} {'TOTAL':>6} {'STOCK':>6}")
for s, k in subs.most_common():
    print(f"{s[:42]:44} {k:>6} {subs_stock.get(s, 0):>6}")

print()
print("=== ejemplos sin stock ===")
for n, p in sin_stock:
    print(f"   ${p} {n}")
