# -*- coding: utf-8 -*-
r"""Encontrar el endpoint REAL del selector de sucursal de la web.

El dropdown de la web carga las sucursales; ese endpoint tiene la lista completa.
Se prueban los nombres tipicos de la API de VTEX para pickup points.
"""
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "application/json, text/plain, */*",
      "Accept-Language": "es-AR,es;q=0.9",
      "Referer": "https://www.vea.com.ar/"}
HOST = "www.vea.com.ar"

RUTAS = [
    "/api/checkout/pub/pickupPoints",
    "/api/checkout/pub/pickuppoints",
    "/api/logistics-pvt/pickuppoints",
    "/api/logistics/pvt/shipping/pickuppoints",
    "/api/logistics/pub/pickuppoints",
    "/api/checkout/pub/regions/by-postal-code?postalCode=5501&country=ARG",
    "/api/checkout/pub/regions/1",
    "/api/catalog_system/pub/saleschannel/list",
    "/api/checkout/pub/orderForms/site-selector",
    "/api/checkout/pub/orderForms/site-selector?sc=34",
    "/api/logistics-pvt/docks",
    "/api/shipping/pub/pickup-points?page=1&pageSize=100",
    "/api/checkout/pub/pickups",
    "/api/portal/pvt/sites",
]

print("=== buscando el endpoint del selector de sucursal ===")
for ruta in RUTAS:
    url = f"https://{HOST}{ruta}"
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=20)
        c = r.read()
        mendoza = b"mendoza" in c.lower() or b"sarmiento" in c.lower()
        print(f"   {ruta[:62]:64} {r.getcode()} {len(c):>8,}B mendoza={mendoza}")
        if mendoza:
            print(f"      >>> CONTIENE MENDOZA <<<")
            open("D:/Escritorio/MARKETMAX/tests/revision/_selector.json", "wb").write(c)
    except Exception as e:
        print(f"   {ruta[:62]:64} {getattr(e,'code','ERR')}")

print()
print("=== ¿el HTML de la pagina de producto trae el selector? ===")
try:
    html = urllib.request.urlopen(urllib.request.Request(
        f"https://{HOST}/tomate-cherry-por-kg-4/p", headers=UA),
        timeout=30).read().decode("utf-8", "replace")
    print(f"   {len(html):,} bytes")
    for b in ["Dalvian", "Guaymall", "Plaza Shopping", "San Miguel",
              "pickupPoint", "regionId", "sucursal", "tienda"]:
        print(f"      '{b}': {html.count(b)}")
except Exception as e:
    print(f"   ERR {e}")
