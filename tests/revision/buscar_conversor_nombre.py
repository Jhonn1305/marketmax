# -*- coding: utf-8 -*-
r"""Encontrar el endpoint que convierte el NOMBRE de sucursal en regionId.

El <option value="Vea Mendoza ..."> es lo que el JS manda al backend al elegir.
Hay que descubrir a donde va.
"""
import base64
import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json", "Content-Type": "application/json",
      "Referer": "https://www.vea.com.ar/", "Origin": "https://www.vea.com.ar"}
HOST = "www.vea.com.ar"
NOMBRE = "Vea Mendoza Godoy Cruz Perito Moreno 1481"


def probar(metodo, ruta, cuerpo=None, extra=None):
    url = f"https://{HOST}{ruta}"
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            url, data=datos, headers=UA, method=metodo), timeout=25)
        c = r.read()
        print(f"   {metodo:4} {ruta[:52]:54} {r.getcode()} {len(c):>7,}B")
        if 0 < len(c) < 1500:
            texto = c.decode("utf-8", "replace")
            print(f"        {texto[:300]}")
        return c
    except Exception as e:
        print(f"   {metodo:4} {ruta[:52]:54} {getattr(e,'code','ERR')}")
        return None


print("=== endpoints que reciben el nombre de la tienda ===")
candidatos = [
    ("POST", "/api/segments", {"country": "ARG", "postalCode": "5501",
                               "salesChannel": "34", "storeName": NOMBRE}),
    ("GET", "/api/segments/store?storeName=" + urllib.parse.quote(NOMBRE), None),
    ("GET", "/api/segments?storeName=" + urllib.parse.quote(NOMBRE), None),
    ("POST", "/api/checkout/pub/regions/store", {"storeName": NOMBRE}),
    ("GET", "/api/checkout/pub/regions/pickupPoint?storeName=" + urllib.parse.quote(NOMBRE), None),
    ("GET", "/api/catalog_system/pub/stores", None),
    ("GET", "/api/logistics/pub/stores", None),
]

for metodo, ruta, cuerpo in candidatos:
    probar(metodo, ruta, cuerpo)

print()
print("=== ¿Y el segmento guarda el nombre? Decodificar el que devuelve /segments ===")
try:
    url = f"https://{HOST}/api/segments?country=ARG&postalCode=5501"
    d = json.loads(urllib.request.urlopen(
        urllib.request.Request(url, headers=UA), timeout=30).read())
    seg = d.get("segment") or d
    print(f"   claves del segmento: {sorted(seg.keys())}")
    for k in ("regionId", "facets", "salesChannel", "channel"):
        v = seg.get(k)
        if v:
            print(f"   {k}: {str(v)[:120]}")
    facets = seg.get("facets") or ""
    print()
    print("   facets desglosados:")
    for parte in str(facets).split(";"):
        if parte:
            print(f"      {parte}")
except Exception as e:
    print(f"   ERR {e}")
