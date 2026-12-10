# -*- coding: utf-8 -*-
r"""COTO: encontrar como expone las sucursales (es una SPA Angular)."""
import json
import re
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept": "application/json, text/plain, */*",
      "Accept-Language": "es-AR,es;q=0.9"}

print("=== 1) el scraper de COTO usa un storeId: de donde sale? ===")
src = open("D:/Escritorio/MARKETMAX/COTO/COTO.py", encoding="utf-8").read()
i = src.find("COTO_STORE_ID")
print(f"   {src[max(0,i-300):i+200]}")

print()
print("=== 2) endpoints candidatos de COTO ===")
RUTAS = [
    "/api/sucursales?provincia=Mendoza",
    "/api/sucursales-mendoza",
    "/api/tiendas",
    "/api/v1/sucursales",
    "/api/stores?province=Mendoza",
    "/rest/sucursales",
    "/api/sucursal?codigo=500",
]
for ruta in RUTAS:
    url = "https://www.cotodigital.com.ar" + ruta
    h = dict(UA)
    h["Accept"] = "application/json"
    try:
        r = urllib.request.urlopen(
            urllib.request.Request(url, headers=h), timeout=20)
        c = r.read()
        tipo = r.headers.get("Content-Type", "?")
        es_json = "json" in tipo.lower()
        print(f"   {ruta:36} {r.getcode()} {len(c):>7,}B {'JSON!' if es_json else tipo[:24]}")
        if es_json and len(c) < 2000:
            print(f"      {c.decode('utf-8', 'replace')[:400]}")
    except Exception as e:
        print(f"   {ruta:36} {getattr(e,'code','ERR')}")

print()
print("=== 3) ¿el HTML de COTO menciona sucursales? ===")
try:
    html = urllib.request.urlopen(
        urllib.request.Request("https://www.cotodigital.com.ar/", headers=UA),
        timeout=30).read().decode("utf-8", "replace")
    print(f"   home: {len(html):,} bytes")
    for b in ["sucursal", "Mendoza", "tienda", "store"]:
        print(f"      '{b}': {html.lower().count(b.lower())}")
    # buscar scripts que carguen config
    for m in re.finditer(r'src="([^"]*main[^"]*\.js)"', html):
        print(f"      script: {m.group(1)}")
except Exception as e:
    print(f"   ERR {e}")
