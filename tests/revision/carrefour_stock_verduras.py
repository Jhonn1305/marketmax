# -*- coding: utf-8 -*-
r"""¿Las verduras frescas de Carrefour tienen stock en la sucursal de Mendoza?"""
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/CARREFOUR")
import Carrefour as CF  # noqa: E402
from http_rapido import Sesion  # noqa: E402

EANS = ["2508844000005", "2308124000004", "2320056000006",
        "2300397000002", "2300377000008",
        # control: un producto que SI tiene stock (frutos secos)
        ]

print("=== region de Mendoza ===")
region = CF.region_de_mendoza()
print(f"   region_id = {region}")

print()
print("=== disponibilidad_sucursal ===")
ses = Sesion(CF.HOST, headers=CF.cabeceras(region), timeout=45, verboso=False)
try:
    res = CF.disponibilidad_sucursal(EANS, ses)
    for ean in EANS:
        print(f"   {ean} -> {res.get(ean)}")
finally:
    ses.cerrar()

# Un control con frutos secos que si aparecen con stock
print()
print("=== control: frutos secos con stock ===")
import json
control = []
for linea in open("D:/Escritorio/MARKETMAX/CARREFOUR/carrefour_catalogo_v1.jsonl",
                  encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    if "Frutos secos" in str(d.get("cats")) and d.get("available"):
        control.append(d.get("ean"))
    if len(control) >= 2:
        break
if control:
    ses = Sesion(CF.HOST, headers=CF.cabeceras(region), timeout=45, verboso=False)
    try:
        res = CF.disponibilidad_sucursal(control, ses)
        for ean in control:
            print(f"   {ean} -> {res.get(ean)}")
    finally:
        ses.cerrar()
