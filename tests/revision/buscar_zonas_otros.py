# -*- coding: utf-8 -*-
r"""¿Coto, Jumbo, Carrefour y Atomo tienen zonas/sucursales por API?"""
import base64
import json
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
      "Accept": "application/json"}
JUMBO_SEG = json.load(open("D:/Escritorio/MARKETMAX/JUMBO/jumbo_session.json",
                           encoding="utf-8")) if __import__("os").path.exists(
    "D:/Escritorio/MARKETMAX/JUMBO/jumbo_session.json") else {}


def probar(etiqueta, url, headers=None, cuerpo=None, metodo="GET"):
    h = dict(UA)
    if headers:
        h.update(headers)
    datos = json.dumps(cuerpo).encode() if cuerpo else None
    if datos:
        h["Content-Type"] = "application/json"
    try:
        r = urllib.request.urlopen(urllib.request.Request(
            url, data=datos, headers=h, method=metodo), timeout=25)
        c = r.read()
        txt = c.decode("utf-8", "replace")
        tiene = any(k in txt.lower() for k in
                    ["mendoza", "sucursal", "tienda", "pickup", "store"])
        print(f"   {etiqueta:52} {r.getcode()} {len(c):>8,}B "
              f"{'RELEVANTE' if tiene else ''}")
        if 0 < len(c) < 400:
            print(f"      {txt[:200]}")
        return c
    except Exception as e:
        print(f"   {etiqueta:52} {getattr(e,'code','ERR')}")
        return None


print("=== COTO ===")
for ruta in ["https://www.cotodigital.com.ar/api/sucursales",
             "https://www.cotodigital.com.ar/sucursales",
             "https://www.cotodigital.com.ar/api/stores"]:
    probar(ruta.replace("https://www.cotodigital.com.ar", "COTO"), ruta)

print()
print("=== JUMBO (VTEX, igual que VEA) ===")
for ruta in ["/api/checkout/pub/regions?country=ARG&postalCode=5501&sc=32",
             "/api/segments?country=ARG&postalCode=5501"]:
    probar("Jumbo" + ruta[:40], "https://www.jumbo.com.ar" + ruta)

print()
print("=== CARREFOUR (VTEX) ===")
for ruta in ["/api/checkout/pub/regions?country=ARG&postalCode=5501",
             "/api/checkout/pub/regions?country=ARG&postalCode=5501&sc=1"]:
    probar("Carrefour" + ruta[:40], "https://www.carrefour.com.ar" + ruta)

print()
print("=== ATOMO (PrestaShop) ===")
for ruta in ["/atomo-ecommerce/", "/atomo-ecommerce/sucursales",
             "/atomo-ecommerce/?controller=stores"]:
    probar("Atomo" + ruta[:40], "https://atomoconviene.com" + ruta)
