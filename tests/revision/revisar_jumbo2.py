# -*- coding: utf-8 -*-
r"""Revisar verduleria de Jumbo, parseando bien el campo cats."""
import json
from collections import Counter

RUTA = "D:/Escritorio/MARKETMAX/JUMBO/jumbo_catalogo_v1.jsonl"


def parsear_cats(d):
    """Jumbo guarda cats como string JSON; VEA como lista. Aceptar las dos."""
    c = d.get("cats")
    if isinstance(c, str):
        try:
            return json.loads(c)
        except ValueError:
            return [c]
    return c or []


n = 0
verd = []
nivel1 = Counter()
for linea in open(RUTA, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    n += 1
    cats = parsear_cats(d)
    v1 = set()
    for c in cats:
        partes = [p for p in str(c).split("/") if p]
        if partes:
            v1.add(partes[0])
    for v in v1:
        nivel1[v] += 1
    if any("/Frutas y Verduras/Verduras/" in str(c) or
           "/Frutas y Verduras/Frutas/" in str(c) for c in cats):
        verd.append(d)

print(f"Productos Jumbo: {n}")
print()
print("=== nivel 1 ===")
for c, k in nivel1.most_common():
    print(f"   {k:6}  {c}")

print()
print(f"=== Frutas y verduras: {len(verd)} ===")
print(f"   con stock: {sum(1 for d in verd if d.get('available'))}")
porkg = [d for d in verd if "por kg" in (d.get("name") or "").lower()
         or "x kg" in (d.get("name") or "").lower()]
print(f"   'Por Kg' en el nombre: {len(porkg)}")
for d in porkg[:12]:
    print(f"      {str(d.get('ean')):16} avail={str(d.get('available')):5} "
          f"${d.get('price_final') or d.get('price')} {d.get('name')[:38]}")
