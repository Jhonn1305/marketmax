# -*- coding: utf-8 -*-
r"""¿Carrefour realmente no tiene verduras frescas? Probar el carrito real."""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/CARREFOUR")

# Ver como marca el stock el scraper de Carrefour
import re
src = open("D:/Escritorio/MARKETMAX/CARREFOUR/Carrefour.py", encoding="utf-8").read()

print("=== ¿como decide el stock Carrefour? ===")
for m in re.finditer(r"^.*(available|disponible|stock|IsAvailable).*$", src, re.M):
    linea = m.group(0).strip()
    if linea.startswith("#"):
        continue
    if len(linea) < 150:
        print(f"   {linea}")

print()
print("=== ¿hay un filtro de disponibilidad en la URL? ===")
for m in re.finditer(r"^.*(hideUnavailable|isAvailable|DISPONIBLE|sc=).*$", src, re.M):
    linea = m.group(0).strip()
    if not linea.startswith("#") and len(linea) < 160:
        print(f"   {linea}")
