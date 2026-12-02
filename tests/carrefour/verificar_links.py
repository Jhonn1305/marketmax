"""Verificar que los links de Carrefour abren el producto correcto.

Para cada link: abrir, leer el JSON-LD y comprobar que
  - el nombre coincide con el del catalogo (por palabras clave)
  - el precio del JSON-LD coincide con el que muestra la pagina

Cubrir varios tipos: almacen, electro, hogar, una oferta fuerte.
"""
import asyncio
import base64
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
HOST = "www.carrefour.com.ar"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")
seg = base64.b64encode(json.dumps({
    "channel": "1", "regionId": REGION_MZ, "currencyCode": "ARS",
    "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
    "channelPrivacy": "public"}).encode()).decode()


def elegir(n=6):
    """Toma productos variados del JSONL: baratos, medios, caros y con oferta."""
    filas = []
    with (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl").open(encoding="utf-8") as f:
        for linea in f:
            if linea.strip():
                o = json.loads(linea)
                if o.get("available") and o.get("link") and o.get("price"):
                    filas.append(o)
    # uno de cada rango de precio
    tramos = [(0, 5000), (5000, 20000), (20000, 100000), (100000, 10 ** 9)]
    sel = []
    for lo, hi in tramos:
        for f in filas:
            if lo <= f["price"] < hi:
                sel.append(f)
                break
    # y uno con descuento fuerte
    for f in filas:
        if f.get("discount") and abs(int(f["discount"].strip("-%"))) >= 25:
            sel.append(f)
            break
    return sel[:n + 2]


async def main():
    muestra = elegir(5)
    print(f"verificando {len(muestra)} links\n")
    ok = mal = 0
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(locale="es-AR",
                                  user_agent=UA + " Safari/537.36")
        pg = await ctx.new_page()
        for f in muestra:
            nombre_esp = f["name"]
            try:
                await pg.goto(f["link"], wait_until="domcontentloaded", timeout=60000)
                await pg.wait_for_timeout(3000)
                html = await pg.content()
                # JSON-LD
                precio_web = None
                nombre_web = None
                import re
                m = re.search(r'"@type"\s*:\s*"Product".{0,3000}?"price"\s*:\s*"?([\d.,]+)"?',
                              html, re.S)
                if m:
                    precio_web = float(m.group(1).replace(".", "").replace(",", "."))
                m2 = re.search(r'"@type"\s*:\s*"Product".{0,600}?"name"\s*:\s*"([^"]{3,80})"',
                               html, re.S)
                if m2:
                    nombre_web = m2.group(1)

                coincide_precio = (precio_web is not None
                                   and abs(precio_web - f["price"]) < 0.02)
                # comparar nombres por palabras significativas
                palabras = [w for w in nombre_esp.lower().replace(",", " ").split()
                            if len(w) > 3][:4]
                coincide_nombre = bool(nombre_web) and any(
                    w in nombre_web.lower() for w in palabras)

                estado = "OK " if (coincide_precio and coincide_nombre) else "REVISAR"
                if estado == "OK ":
                    ok += 1
                else:
                    mal += 1
                print(f"  [{estado}] precio_cat=${f['price']:,.2f} web=${precio_web} "
                      f"nombre_ok={coincide_nombre}")
                print(f"           cat: {nombre_esp[:62]}")
                print(f"           web: {str(nombre_web)[:62]}")
                print(f"           {f['link'][:78]}")
            except Exception as e:
                mal += 1
                print(f"  [ERROR] {type(e).__name__} {f['link'][:60]}")
        await b.close()

    print(f"\nRESULTADO: {ok} OK, {mal} a revisar")


asyncio.run(main())
