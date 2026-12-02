"""El mouse Logitech: catalogo dice $20.900, la web dice $19.000.

Hay que saber cual es el bueno y por que difieren:
  a) el precio cambio entre el scrape y ahora (oferta nueva)
  b) el JSON-LD de la ficha trae un precio distinto al de la gondola
  c) hay varias variantes del producto y el JSON-LD toma una

Se comparan 4 fuentes para ESE producto:
  1. catalog_system con region de Mendoza
  2. catalog_system sin region
  3. el JSON-LD de la ficha
  4. el texto visible de la ficha (lo que ve el usuario)
"""
import asyncio
import base64
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
CS = "/api/catalog_system/pub/products/search"
LINK = "https://www.carrefour.com.ar/mouse-logitech-wir-m170-blue-grey-910-006863/p"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")


def seg(region):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


def cat(region, fq):
    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_segment={seg(region)}"}
    ruta = f"{CS}?sc=1&_from=0&_to=9&fq=" + urllib.parse.quote(fq, safe=":[]")
    with urllib.request.urlopen(
            urllib.request.Request(f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
        return json.loads(r.read())


async def main():
    print("=== catalog_system CON region Mendoza ===")
    d = cat(REGION_MZ, "alternateIds_Ean:097855147713")
    if not d:
        # buscar por el id del link
        d = cat(REGION_MZ, "productId:1775533")
    for p in d or []:
        print(f"  {p.get('productName')}")
        for item in p.get("items") or []:
            s = (item.get("sellers") or [{}])[0]
            co = s.get("commertialOffer") or {}
            print(f"    item={item.get('itemId')} ean={item.get('ean')} "
                  f"Price={co.get('Price')} ListPrice={co.get('ListPrice')} "
                  f"PriceWithoutDiscount={co.get('PriceWithoutDiscount')}")

    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(locale="es-AR",
                                  user_agent=UA + " Safari/537.36")
        pg = await ctx.new_page()
        await pg.goto(LINK, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(4000)
        html = await pg.content()

        print("\n=== JSON-LD de la ficha ===")
        for m in re.finditer(r'"@type"\s*:\s*"Product".{0,3000}?"price"\s*:\s*"?([\d.,]+)"?',
                             html, re.S):
            print(f"  price = {m.group(1)}")
            break
        for clave in ("listPrice", "priceValidUntil", "availability"):
            m = re.search(rf'"{clave}"\s*:\s*"?([^",}}]+)', html)
            if m:
                print(f"  {clave} = {m.group(1)[:60]}")

        print("\n=== texto visible de la ficha ===")
        try:
            texto = await pg.eval_on_selector(
                "body", "e => e.innerText.replace(/\\s+/g,' ').slice(0,700)")
            print(f"  {texto[:600]}")
        except Exception as e:
            print(f"  error: {e}")
        await b.close()


asyncio.run(main())
