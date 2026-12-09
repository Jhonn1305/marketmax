# -*- coding: utf-8 -*-
r"""Desglose: que se rechaza, por que, y cuanto es verduleria."""
import json
import sys
from collections import Counter

sys.path.insert(0, "D:/Escritorio/MARKETMAX/db")
from load import is_valid_ean  # noqa: E402

motivos = Counter()
verd_rech = []
verd_ok = []
for linea in open("D:/Escritorio/MARKETMAX/VEA/vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    try:
        d = json.loads(linea)
    except ValueError:
        continue
    ean = d.get("ean")
    cats = d.get("cats") or []
    nombre = d.get("name") or ""
    es_verd = any("/Frutas y Verduras/Verduras/" in c or
                  "/Frutas y Verduras/Frutas/" in c for c in cats)
    granel = "Por Kg" in nombre or "X Kg" in nombre

    if not ean:
        motivos["sin ean"] += 1
        if es_verd:
            verd_rech.append((d, "sin ean"))
        continue
    if not isinstance(ean, str) or not ean.isdigit():
        motivos["no numerico"] += 1
        continue
    if len(ean) not in (8, 12, 13, 14):
        motivos[f"largo {len(ean)}"] += 1
        if es_verd:
            verd_rech.append((d, f"largo {len(ean)}"))
        continue
    p = int(ean[:3])
    if 200 <= p <= 299:
        motivos[f"prefijo GS1 interno ({ean[:3]})"] += 1
        if es_verd or granel:
            verd_rech.append((d, f"prefijo {ean[:3]}"))
        continue
    if 978 <= p <= 979:
        motivos["ISBN (libro)"] += 1
        continue
    if es_verd:
        verd_ok.append(d)

print("=== por que se rechaza ===")
for k, v in motivos.most_common():
    print(f"  {k:42} {v}")

print()
print("=== verduleria / granel RECHAZADA ===")
print(f"  {len(verd_rech)} productos")
for d, m in verd_rech[:25]:
    print(f"    {str(d.get('ean')):16} {str(d.get('name'))[:38]:40} "
          f"avail={str(d.get('available')):5} ${d.get('price_final'):>9} [{m}]")

print()
print(f"=== verduleria que SI pasa el filtro: {len(verd_ok)} ===")
con_stock = [d for d in verd_ok if d.get("available")]
print(f"    con stock: {len(con_stock)}")

print()
print("=== resumen ===")
verd_total = len(verd_rech) + len(verd_ok)
print(f"  verduleria en el catalogo scrapeado : {verd_total}")
print(f"    se guarda                          : {len(verd_ok)}")
print(f"    se PIERDE                          : {len(verd_rech)} "
      f"({100.0 * len(verd_rech) / verd_total:.0f}%)")
