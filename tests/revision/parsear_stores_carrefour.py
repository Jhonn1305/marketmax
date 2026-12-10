# -*- coding: utf-8 -*-
r"""Parsear /stores de Carrefour: las 33 sucursales de Mendoza con sus IDs."""
import json
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "text/html,application/xhtml+xml"}

print("=== bajando /stores de Carrefour ===")
html = urllib.request.urlopen(
    urllib.request.Request("https://www.carrefour.com.ar/stores", headers=UA),
    timeout=60).read().decode("utf-8", "replace")
print(f"   {len(html):,} bytes")

print()
print("=== ¿hay datos estructurados (JSON embebido)? ===")
for patron in [r'"postalCode":"(M?\d{4})"', r'"city":"([^"]{3,30})"',
               r'"name":"(Carrefour[^"]{0,60})"']:
    n = len(re.findall(patron, html))
    print(f"   {patron[:44]:46} -> {n} ocurrencias")

print()
print("=== buscar bloques de sucursal ===")
# Buscar el patron de una sucursal con direccion
m = re.findall(r'\{[^{}]*"street"[^{}]*\}', html)
print(f"   objetos con 'street': {len(m)}")
if m:
    print(f"   ejemplo: {m[0][:400]}")

print()
print("=== buscar por el nombre de una sucursal conocida ===")
for buscar in ["Perito Moreno", "Acceso Este", "Las Heras 798", "Balcarce"]:
    idx = html.find(buscar)
    print(f"   '{buscar}': {'pos ' + str(idx) if idx >= 0 else 'NO'}")
    if idx >= 0:
        print(f"      ...{html[max(0, idx - 200):idx + 200]}...")
        print()
