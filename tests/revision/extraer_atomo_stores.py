# -*- coding: utf-8 -*-
r"""Extraer las sucursales de Atomo desde su pagina de locales."""
import json
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
html = urllib.request.urlopen(urllib.request.Request(
    "https://atomoconviene.com/atomo-ecommerce/index.php?controller=stores",
    headers=UA), timeout=45).read().decode("utf-8", "replace")
print(f"{len(html):,} bytes")

print()
print("=== ¿hay JSON de tiendas embebido? ===")
for pat in [r'"lat"\s*:\s*"?(-?\d+\.\d+)', r'"lng"\s*:\s*"?(-?\d+\.\d+)',
            r'"name"\s*:\s*"([^"]{4,60})"', r'"address"\s*:\s*"([^"]{4,80})"']:
    m = re.findall(pat, html)
    print(f"   {pat[:36]:38} -> {len(m)} ({m[:2]})")

print()
print("=== buscar el bloque de tiendas ===")
for clave in ["var stores", "stores =", "markers", "locations", "tiendas",
              "sucursales"]:
    idx = html.find(clave)
    if idx >= 0:
        print(f"   '{clave}' en pos {idx}")
        print(f"      ...{html[max(0,idx-100):idx+400]}...")
        print()

print()
print("=== buscar por nombres conocidos del PDF ===")
for nombre in ["AMIGORENA", "NUEVO COVIMET", "CAPILLA DEL ROSARIO", "GIOL",
               "Carrodilla", "Carrodilla"]:
    idx = html.find(nombre)
    print(f"   '{nombre}': {'pos ' + str(idx) if idx >= 0 else 'NO'}")

print()
print("=== ¿GODOY CRUZ aparece? ===")
print(f"   'GODOY CRUZ': {html.count('GODOY CRUZ')}")
print(f"   'Godoy Cruz': {html.count('Godoy Cruz')}")

# Guardar para inspeccionar
open("D:/Escritorio/MARKETMAX/tests/revision/_atomo_stores.html", "w",
     encoding="utf-8").write(html)
print()
print("HTML guardado en _atomo_stores.html")
