# -*- coding: utf-8 -*-
r"""¿Jumbo tiene el mismo problema que VEA? (paginacion + verduleria)"""
import json
from pathlib import Path

RUTA = Path("D:/Escritorio/MARKETMAX/JUMBO/jumbo_catalogo_v1.jsonl")

n = 0
verd = []
granel = []
campos = set()
for linea in open(RUTA, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    n += 1
    campos |= set(d.keys())
    cats = d.get("cats") or []
    if isinstance(cats, str):
        cats = [cats]
    if any("Frutas y Verduras/Verduras/" in c or "Frutas y Verduras/Frutas/" in c
           for c in cats):
        verd.append(d)
    if any("Frutas y Verduras/Verduras/" in c or "Frutas y Verduras/Frutas/" in c
           for c in cats):
        granel.append(d)

print(f"Productos Jumbo      : {n}")
print(f"Campos               : {sorted(campos)}")
print(f"Frutas y verduras    : {len(verd)}")
print(f"  con stock          : {sum(1 for d in verd if d.get('available'))}")

print()
print("=== 'Por Kg' en el nombre ===")
porkg = [d for d in verd if "por kg" in (d.get("name") or "").lower()
         or "x kg" in (d.get("name") or "").lower()]
print(f"   {len(porkg)}")
for d in porkg[:10]:
    print(f"      {str(d.get('ean')):16} avail={str(d.get('available')):5} "
          f"${d.get('price') or d.get('price_final')} {d.get('name')[:40]}")

print()
print("=== ¿tiene campo refid? (VEA si) ===")
print(f"   refid presente en los campos: {'refid' in campos}")
print(f"   sku presente: {'sku' in campos}")
print(f"   id presente: {'id' in campos}")

print()
print("=== comparar 3 productos con VEA ===")
vea = {}
for linea in open("D:/Escritorio/MARKETMAX/VEA/vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    if d.get("name") and "Por Kg" in d["name"]:
        vea.setdefault(d["name"], d)
for d in porkg[:8]:
    nombre = d.get("name")
    v = vea.get(nombre)
    pj = d.get("price_final") or d.get("price")
    pv = (v.get("price_final") or v.get("price")) if v else None
    print(f"   {str(nombre)[:36]:38} jumbo=${pj}  vea=${pv}")
