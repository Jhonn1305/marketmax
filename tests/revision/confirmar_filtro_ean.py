# -*- coding: utf-8 -*-
r"""¿El filtro is_valid_ean explica exactamente las perdidas?"""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/db")
from load import is_valid_ean  # noqa: E402

print("=== el filtro ===")
for ean in ["2599278000006", "2571186000002", "77940131", "7790645001199",
            "4006824005517", "9781234567897", "1234567890123",
            "2513935000000", "2598737000007", "2520584000008"]:
    print(f"  {ean:16} primeros3={ean[:3]} -> {'VALIDO' if is_valid_ean(ean) else 'RECHAZADO'}")

print()
print("=== cuantas filas de VEA rechaza el filtro ===")
tot = 0
mal = 0
ejemplos = []
for linea in open("D:/Escritorio/MARKETMAX/VEA/vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    try:
        d = json.loads(linea)
    except ValueError:
        continue
    tot += 1
    ean = d.get("ean")
    if not is_valid_ean(ean):
        mal += 1
        if len(ejemplos) < 12:
            ejemplos.append((ean, d.get("name"), d.get("available"), d.get("price_final")))
print(f"  filas totales: {tot}")
print(f"  rechazadas   : {mal}  ({100.0 * mal / tot:.1f}%)")
print(f"  aceptadas    : {tot - mal}")
print()
print("  ejemplos de rechazadas:")
for e, n, a, p in ejemplos:
    print(f"    {str(e):16} {str(n)[:40]:42} avail={a} ${p}")

print()
print("=== de las rechazadas, cuantas tienen precio y stock ===")
con_stock = 0
for linea in open("D:/Escritorio/MARKETMAX/VEA/vea_catalogo_v4.jsonl", encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    try:
        d = json.loads(linea)
    except ValueError:
        continue
    if not is_valid_ean(d.get("ean")) and d.get("available") and d.get("price_final"):
        con_stock += 1
print(f"  {con_stock} productos con stock y precio se estan perdiendo")
