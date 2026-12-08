"""Que contiene `price` en cada super: el precio de lista o el final?

Si `price` YA viene con el descuento aplicado, restarle el % de `discount`
descuenta dos veces.
"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8")

ARCHIVOS = {
    "vea": r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl",
    "coto": r"D:\Escritorio\MARKETMAX\COTO\coto_catalogo_v1.jsonl",
    "jumbo": r"D:\Escritorio\MARKETMAX\JUMBO\jumbo_catalogo_v1.jsonl",
    "carrefour": r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl",
    "atomo": r"D:\Escritorio\MARKETMAX\ATOMO\atomo_catalogo_v1.jsonl",
}

for sid, ruta in ARCHIVOS.items():
    try:
        with open(ruta, encoding="utf-8") as f:
            d = json.loads(f.readline())
    except FileNotFoundError:
        print(f"{sid:<10} (no existe {ruta})")
        continue
    claves = [k for k in d if "price" in k.lower() or "discount" in k.lower()]
    print(f"{sid:<10} campos de precio: {claves}")
    for k in claves:
        print(f"    {k} = {d.get(k)!r}")
    print()
