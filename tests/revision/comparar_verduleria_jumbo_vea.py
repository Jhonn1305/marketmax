# -*- coding: utf-8 -*-
r"""Comparar la verduleria de Jumbo y VEA por EAN (mismo producto)."""
import json

JUMBO = "D:/Escritorio/MARKETMAX/JUMBO/jumbo_catalogo_v1.jsonl"
VEA = "D:/Escritorio/MARKETMAX/VEA/vea_catalogo_v4.jsonl"


def parsear_cats(d):
    c = d.get("cats")
    if isinstance(c, str):
        try:
            return json.loads(c)
        except ValueError:
            return [c]
    return c or []


def cargar(ruta):
    out = {}
    for linea in open(ruta, encoding="utf-8"):
        linea = linea.strip()
        if not linea:
            continue
        d = json.loads(linea)
        cats = parsear_cats(d)
        if not any("/Frutas y Verduras/Verduras/" in str(c) or
                   "/Frutas y Verduras/Frutas/" in str(c) for c in cats):
            continue
        ean = str(d.get("ean") or "")
        if not ean:
            continue
        nombre = d.get("name") or ""
        if not ("kg" in nombre.lower()):
            continue
        out[ean] = {
            "name": nombre,
            "price": d.get("price_final") or d.get("price"),
            "avail": d.get("available"),
            "refid": d.get("refid") or d.get("sku"),
        }
    return out


j = cargar(JUMBO)
v = cargar(VEA)
print(f"Granel Jumbo: {len(j)}   Granel VEA: {len(v)}")

comunes = set(j) & set(v)
print(f"EAN en comun: {len(comunes)}")
print()
print(f"{'PRODUCTO':32} {'JUMBO':>9} {'VEA':>9} {'diferencia'}")
print("-" * 68)
dif = 0
for ean in sorted(comunes, key=lambda e: j[e]["name"]):
    pj, pv = j[ean]["price"], v[ean]["price"]
    if not pj or not pv:
        continue
    d = pj - pv
    marca = "" if abs(d) < 1 else f"{d:+.0f}"
    if abs(d) >= 1:
        dif += 1
    print(f"{j[ean]['name'][:30]:32} {pj:>9,.0f} {pv:>9,.0f}  {marca}")
print("-" * 68)
print(f"con diferencia: {dif} de {len(comunes)}")

print()
print("=== ¿Jumbo tiene refid/sku estable? ===")
for ean in list(j)[:5]:
    print(f"   {ean:16} sku/refid={j[ean]['refid']}")
