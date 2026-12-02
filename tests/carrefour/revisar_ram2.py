"""La RAM: el mismo EAN esta en DOS productId. Que paso al scrapear?

  productId=1760833  "Memoria RAM Adata 16GB 3200Mhz DDR4 SODIMM"
      item=266040 seller=Producteca70438 Price=319946.09   <- el que se guardo
      item=266040 seller=1              Price=0
  productId=1764022  "Memoria sodimm Adata ddr4 16gb 3200mhz (ad4s320016g22-sgn)"
      item=271489 seller=1              Price=0

O sea: por EAN hay DOS productos. Uno lo vende un marketplace a $319.946 (que
la ficha muestra como $3.201.533! -> hay un x10 en el marketplace) y el otro
no tiene precio.

La ficha que se guardo es la del productId 1760833, pero muestra $3.201.533.
Hay que ver que producto es la URL y por que el precio de la ficha es x10.

Hipotesis: el precio del marketplace en la FICHA esta en centavos, o el
marketplace tiene otro precio. Lo que importa para el proyecto: los productos
de marketplace NO son comparables.
"""
import base64
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from playwright.async_api import async_playwright
import asyncio

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
CS = "/api/catalog_system/pub/products/search"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")
LINK = "https://www.carrefour.com.ar/memoria-ram-adata-16gb-3200mhz-ddr4-sodimm-1760833/p"
seg = base64.b64encode(json.dumps({
    "channel": "1", "regionId": REGION_MZ, "currencyCode": "ARS",
    "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
    "channelPrivacy": "public"}).encode()).decode()
H = {"User-Agent": UA, "Accept": "application/json", "Cookie": f"vtex_segment={seg}"}


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        ctx = await b.new_context(locale="es-AR", user_agent=UA)
        pg = await ctx.new_page()
        await pg.goto(LINK, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(4000)

        info = await pg.evaluate("""() => {
            const t = document.body.innerText.replace(/\\s+/g,' ');
            const i = t.indexOf('Memoria RAM Adata');
            return {texto: t.slice(Math.max(0,i-100), i+700)};
        }""")
        print("=== texto de la ficha ===")
        print(f"  {info['texto'][:650]}")

        # JSON-LD completo
        html = await pg.content()
        m = re.search(r'(<script[^>]*application/ld\+json[^>]*>)(.*?)(</script>)', html, re.S)
        if m:
            print("\n=== primer bloque JSON-LD ===")
            try:
                d = json.loads(m.group(2))
                print(json.dumps(d, ensure_ascii=False, indent=1)[:1400])
            except Exception:
                print(f"  {m.group(2)[:600]}")
        await b.close()

    # La API completa de ese producto
    print("\n=== API completa del productId 1760833 ===")
    ruta = (f"{CS}?sc=1&_from=0&_to=4&fq="
            + urllib.parse.quote("productId:1760833", safe=":[]"))
    with urllib.request.urlopen(
            urllib.request.Request(f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
        d = json.loads(r.read())
    for p in d or []:
        for item in p.get("items") or []:
            for s in item.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                print(f"  seller={s.get('sellerId')} sellerName={s.get('sellerName')}")
                print(f"    Price={co.get('Price')} ListPrice={co.get('ListPrice')} "
                      f"PriceWithoutDiscount={co.get('PriceWithoutDiscount')} "
                      f"FullSellingPrice={co.get('FullSellingPrice')}")


asyncio.run(main())
