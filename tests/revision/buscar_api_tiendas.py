# -*- coding: utf-8 -*-
r"""Encontrar la API que usa /stores de Carrefour para listar las tiendas."""
import json
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "*/*"}

html = urllib.request.urlopen(
    urllib.request.Request("https://www.carrefour.com.ar/stores", headers=UA),
    timeout=60).read().decode("utf-8", "replace")

print("=== requests visibles en el HTML de /stores ===")
# Buscar URLs de api dentro del HTML/JS embebido
patrones = [
    r'https?://[^\s"\'<>]{10,120}/api/[^\s"\'<>]{0,80}',
    r'"/api/[^\s"\'<>]{3,100}"',
    r"apiUrl[\"']?\s*[:=]\s*[\"']([^\"']+)",
    r"storeLocator[^\"']{0,60}[\"']([^\"']+)",
]
vistos = set()
for pat in patrones:
    for m in re.findall(pat, html):
        vistos.add(m.strip('"\''))

for v in sorted(vistos)[:30]:
    print(f"   {v[:110]}")

print()
print("=== ¿hay algun script con 'store' o 'sucursal'? ===")
for m in re.findall(r'src="([^"]{5,120})"', html):
    nombre = m.split("/")[-1].lower()
    if any(k in nombre for k in ("store", "sucursal", "locator", "tienda")):
        print(f"   {m}")

print()
print("=== ¿el HTML menciona 'Mendoza'? ===")
print(f"   'Mendoza': {html.lower().count('mendoza')} veces")
print(f"   'sucursal': {html.lower().count('sucursal')} veces")
print(f"   'tienda': {html.lower().count('tienda')} veces")

print()
print("=== buscar el endpoint tipico de store locator VTEX ===")
CANDIDATOS = [
    "/api/checkout/pub/pickuppoints?page=1&pageSize=100",
    "/api/logistics-pvt/pickuppoints?page=1&pageSize=100",
    "/api/stores-locator",
    "/api/store-locator/stores",
    "/api/checkout/pub/regions/?country=ARG&postalCode=5501",
]
for ruta in CANDIDATOS:
    url = "https://www.carrefour.com.ar" + ruta
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=20)
        c = r.read()
        print(f"   {ruta[:58]:60} {r.getcode()} {len(c):>8,}B")
    except Exception as e:
        print(f"   {ruta[:58]:60} {getattr(e,'code','ERR')}")
