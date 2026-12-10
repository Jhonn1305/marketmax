# -*- coding: utf-8 -*-
r"""¿Como se identifica la sucursal de Mendoza? Buscar el picker de sucursales."""
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"}
HOST = "www.vea.com.ar"

CANDIDATOS = [
    ("/api/checkout/pub/orderForms/simulation?sc=34", "POST no, GET"),
    ("/api/catalog_system/pub/saleschannel", None),
    ("/api/checkout/pub/regions/", None),
    ("/api/segments/region", None),
    ("/api/vtexid/pub/authenticated/user", None),
    ("/api/logistics-pvt-capacity", None),
]

print("=== endpoints de sucursal disponibles ===")
for ruta, nota in CANDIDATOS:
    url = f"https://{HOST}{ruta}"
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA),
                                   timeout=20)
        cuerpo = r.read()
        print(f"   {ruta:52} HTTP {r.getcode()} | {len(cuerpo):,} bytes")
        if len(cuerpo) < 800 and cuerpo:
            print(f"      {cuerpo.decode('utf-8','replace')[:300]}")
    except Exception as e:
        print(f"   {ruta:52} ERR {e}")

print()
print("=== ¿la home trae el listado de sucursales? ===")
try:
    html = urllib.request.urlopen(
        urllib.request.Request(f"https://{HOST}/", headers=UA),
        timeout=30).read().decode("utf-8", "replace")
    print(f"   home: {len(html):,} bytes")
    import re
    for pat in ["sarmiento", "mendoza", "pickupPoints", "regionId",
                "deliveryZones", "postalCode"]:
        n = html.lower().count(pat.lower())
        print(f"      '{pat}': {n} veces")
except Exception as e:
    print(f"   ERR {e}")

print()
print("=== el regionId de Mendoza, ¿que contiene? ===")
import base64
RID = "U1cjanVtYm9hcmdlbnRpbmF2MTcxc2FybWllbnRveWFsZW4="
dec = base64.b64decode(RID).decode()
print(f"   {dec}")
print(f"   prefijo 'SW#': {dec.startswith('SW#')}")
print("   => 'SW#' = Store With? El id de la sucursal es 'jumboargentinav171sarmientoyalen'")
print("   => Es un identificador PLANO, no un codigo postal")
