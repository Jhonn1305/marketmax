# -*- coding: utf-8 -*-
r"""Buscar el regionId de cada sucursal de Mendoza de VEA.

El regionId es 'SW#<storeId>'. Solo conocemos v171sarmientoyalen. Las demas
tienen que salir de algun endpoint: probar varios.
"""
import base64
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
HOST = "www.vea.com.ar"

# Sucursales que el usuario paso (nombres)
SUCURSALES = [
    "Vea Mendoza Barrio Dalvian",
    "Vea Mendoza Capital Paso de los Andes 82",
    "Vea Mendoza Capital R Panamericana 2675",
    "Vea Mendoza Godoy Cruz Sarmiento 998",
    "Vea Mendoza Guaymallén Plaza Shopping",
    "Vea Mendoza Las Heras San Miguel 1650",
    "Vea Mendoza Luján de Cuyo",
    "Vea Mendoza Maipú",
]

print("=== 1) ¿El sitio expone un listado de pickup points? ===")
CANDIDATOS = [
    "/api/logistics-pvt/pickuppoints",
    "/api/checkout/pub/pickup-points",
    "/api/logistics/pvt/configuration/pickuppoints",
    "/api/checkout/pub/regions/options",
    "/api/catalog_system/pub/category/tree/3",
]

for ruta in CANDIDATOS:
    for host in [HOST, "jumboargentina.vtexcommercestable.com.br"]:
        url = f"https://{host}{ruta}"
        try:
            r = urllib.request.urlopen(
                urllib.request.Request(url, headers=UA), timeout=20)
            cuerpo = r.read()
            tiene = b"mendoza" in cuerpo.lower() or b"sarmiento" in cuerpo.lower()
            print(f"   {host[:34]:36}{ruta:46} HTTP {r.getcode()} "
                  f"{len(cuerpo):>9,}B mendoza={tiene}")
        except Exception as e:
            codigo = getattr(e, "code", "ERR")
            print(f"   {host[:34]:36}{ruta:46} {codigo}")

print()
print("=== 2) ¿La home trae los nombres de sucursales? ===")
try:
    html = urllib.request.urlopen(
        urllib.request.Request(f"https://{HOST}/", headers=UA),
        timeout=45).read().decode("utf-8", "replace")
    print(f"   home: {len(html):,} bytes")
    for buscar in ["Dalvian", "Guaymall", "Plaza Shopping", "San Miguel",
                   "Luján de Cuyo", "Barrio Dalvian"]:
        n = html.count(buscar)
        print(f"      '{buscar}': {n} veces")
except Exception as e:
    print(f"   ERR {e}")

print()
print("=== 3) El formato del regionId conocido ===")
RID = "U1cjanVtYm9hcmdlbnRpbmF2MTcxc2FybWllbnRveWFsZW4="
print(f"   {base64.b64decode(RID).decode()}")
print("   patron: SW#jumboargentinav<numero><calle>")
