# -*- coding: utf-8 -*-
r"""Verduleria REAL en el catalogo de VEA, para fijar el piso de la guardia."""
import json

RUTA = "D:/Escritorio/MARKETMAX/VEA/vea_catalogo_v4.jsonl"

verd = []      # /Frutas y Verduras/Verduras/...
frut = []      # /Frutas y Verduras/Frutas/...
otros = []     # resto de Frutas y Verduras
for linea in open(RUTA, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    cats = d.get("cats") or []
    if any("/Frutas y Verduras/Verduras/" in x for x in cats):
        verd.append(d)
    elif any("/Frutas y Verduras/Frutas/" in x for x in cats):
        frut.append(d)
    elif any("/Frutas y Verduras/" in x for x in cats):
        otros.append(d)

print(f"Verduras : {len(verd)}  (con stock: {sum(1 for d in verd if d.get('available'))})")
print(f"Frutas   : {len(frut)}  (con stock: {sum(1 for d in frut if d.get('available'))})")
print(f"Otros    : {len(otros)}")
print(f"TOTAL verduleria (verduras+frutas): {len(verd) + len(frut)}")

print()
print("=== ¿hay granel (por kg) y trae refid? ===")
granel = [d for d in verd + frut if "refid" in d]
print(f"  productos con campo refid: {len(granel)}")
con_ref = [d for d in granel if d.get("refid")]
print(f"  con refid cargado        : {len(con_ref)}")
for d in con_ref[:8]:
    print(f"     {d['ean']:16} refid={d['refid']:14} {d['name'][:34]}")

print()
print("=== con stock, verduras y frutas ===")
print(f"  verduras con stock: {sum(1 for d in verd if d.get('available'))}")
print(f"  frutas con stock  : {sum(1 for d in frut if d.get('available'))}")
