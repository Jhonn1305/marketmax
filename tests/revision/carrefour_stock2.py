# -*- coding: utf-8 -*-
r"""¿Las verduras frescas de Carrefour tienen stock en la sucursal de Mendoza?"""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/CARREFOUR")
import Carrefour as CF  # noqa: E402
from http_rapido import Sesion  # noqa: E402

EANS = {
    "2508844000005": "Banana seleccion x kg",
    "2308124000004": "Papa cepillada x kg",
    "2320056000006": "Cebolla x kg",
    "2300397000002": "Manzana roja x kg",
    "2300377000008": "Tomate x kg",
}

ses = Sesion(CF.HOST, headers=CF.cabeceras(""), timeout=45, verboso=False)
region = None
try:
    region = CF.region_de_mendoza(ses)
finally:
    ses.cerrar()
print(f"region de Mendoza = {region}")

print()
print("=== disponibilidad real en la sucursal ===")
ses = Sesion(CF.HOST, headers=CF.cabeceras(region), timeout=45, verboso=False)
try:
    res = CF.disponibilidad_sucursal(list(EANS), ses)
    for ean, nombre in EANS.items():
        print(f"   {nombre:24} {ean} -> {res.get(ean)}")
finally:
    ses.cerrar()

print()
print("=== control: frutos secos que el catalogo da CON stock ===")
control = {}
for linea in open("D:/Escritorio/MARKETMAX/CARREFOUR/carrefour_catalogo_v1.jsonl",
                  encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    if "Frutos secos" in str(d.get("cats")) and d.get("available"):
        control[d.get("ean")] = d.get("name")
    if len(control) >= 3:
        break
ses = Sesion(CF.HOST, headers=CF.cabeceras(region), timeout=45, verboso=False)
try:
    res = CF.disponibilidad_sucursal(list(control), ses)
    for ean, nombre in control.items():
        print(f"   {str(nombre)[:24]:24} {ean} -> {res.get(ean)}")
finally:
    ses.cerrar()
