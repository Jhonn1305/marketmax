# -*- coding: utf-8 -*-
r"""¿Atomo expone sucursales en su web, o solo en el PDF?"""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "*/*"}
BASE = "https://atomoconviene.com/atomo-ecommerce"

print("=== 1) ¿hay una pagina de sucursales? ===")
RUTAS = ["/sucursales", "/localidades", "/nuestros-locales", "/horarios",
         "/content/6-sucursales", "/index.php?controller=stores"]
for ruta in RUTAS:
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(BASE + ruta, headers=UA), timeout=20)
        c = r.read()
        print(f"   {ruta:28} {r.getcode()} {len(c):>8,}B")
        if b"sucursal" in c.lower() or b"godoy" in c.lower():
            print("      MENCIONA SUCURSALES")
    except Exception as e:
        print(f"   {ruta:28} {getattr(e,'code','ERR')}")

print()
print("=== 2) ¿el mapa de tiendas tiene datos? ===")
for ruta in ["/?controller=stores&action=getStores",
             "/module/blockstorelocator/stores",
             "/?ajax=1&action=getStores"]:
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(BASE + ruta, headers=UA), timeout=20)
        c = r.read()
        print(f"   {ruta:48} {r.getcode()} {len(c):>8,}B {c[:120]}")
    except Exception as e:
        print(f"   {ruta:48} {getattr(e,'code','ERR')}")

print()
print("=== 3) ¿los productos tienen stock por sucursal? ===")
# Atomo es PrestaShop: mirar si el JSON del catalogo tiene algo de tienda
import glob
archivo = "D:/Escritorio/MARKETMAX/ATOMO/atomo_catalogo_v1.jsonl"
campos = set()
n = 0
for linea in open(archivo, encoding="utf-8"):
    linea = linea.strip()
    if not linea:
        continue
    d = json.loads(linea)
    campos |= set(d.keys())
    n += 1
    if n >= 500:
        break
print(f"   {n} productos leidos")
print(f"   campos: {sorted(campos)}")
print()
print("   => Si no hay campo de sucursal/stock por tienda, Atomo publica")
print("      UN solo catalogo con un solo stock.")
