"""Sonda 7: leer el precio con la estructura REAL que paso el usuario.

El inspector mostro que el precio esta partido en spans:
  currencyCode ("$") + currencyLiteral (" ") + currencyInteger ("3") +
  currencyGroup (".") + currencyInteger ("465") + currencyDecimal (",") +
  currencyFraction ("00")

Y el contenedor es:
  span.valtech-carrefourar-product-price-0-x-sellingPriceValue
    con data-highlight-name="Exclusivo online 55% Off "

Aca se leen TODOS los precios de la ficha con esos selectores, para saber:
  - cual es el precio de venta (sellingPriceValue)
  - cual el tachado (listPriceValue o similar)
  - si hay un precio "Carrefour" distinto
"""
import asyncio
import json

URL = "https://www.carrefour.com.ar/nestle-chocolate-con-mani-90-grs-679742/p"


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(
            locale="es-AR",
            timezone_id="America/Argentina/Buenos_Aires",
            user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/120.0.0.0 Safari/537.36"),
        )
        pg = await ctx.new_page()
        await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
        await pg.wait_for_timeout(12000)

        # reconstruir el precio desde los pedazos, como dijo el usuario
        r = await pg.evaluate("""() => {
            function dePiezas(cont) {
                if (!cont) return null;
                const q = (c) => cont.querySelector('.' +
                    [...cont.querySelectorAll('span')]
                      .map(s => s.className)
                      .find(x => x && x.includes(c)) ? 'x' : 'x');
                const g = c => {
                    for (const s of cont.querySelectorAll('span')) {
                        if ((s.className||'').includes(c)) return s.textContent;
                    }
                    return '';
                };
                return {
                    entero: g('currencyInteger'),     // puede haber 2 (3 y 465)
                    grupo: g('currencyGroup'),
                    decimal: g('currencyDecimal'),
                    frac: g('currencyFraction')
                };
            }
            const out = [];
            // los elementos que terminan en algo con "price" en la clase
            for (const el of document.querySelectorAll('[class*="product-price"]')) {
                const cls = (el.className || '').toString();
                const txt = (el.innerText || '').replace(/\\s+/g, ' ').trim();
                if (!txt) continue;
                out.push({
                    clase: cls.replace(/valtech-carrefourar-product-price-0-x-/g, '').slice(0, 60),
                    highlight: el.getAttribute('data-highlight-name') || '',
                    texto: txt.slice(0, 50),
                    tag: el.tagName.toLowerCase()
                });
            }
            return out;
        }""")
        print("=" * 78)
        print("ELEMENTOS CON 'product-price' EN LA CLASE")
        print("=" * 78)
        vistos = set()
        for x in r:
            k = (x["clase"], x["texto"])
            if k in vistos:
                continue
            vistos.add(k)
            if x["tag"] in ("span", "div", "p") and len(x["texto"]) < 60:
                print(f"  [{x['clase']:<58}] '{x['texto']}'"
                      + (f"  highlight='{x['highlight']}'" if x["highlight"] else ""))

        # buscar clases que no sean de 'product-price' pero muestren precio
        print("\n" + "=" * 78)
        print("BUSQUEDA DE TODAS LAS CLASES QUE TENGAN 'Price' o 'price'")
        print("=" * 78)
        cls = await pg.evaluate("""() => {
            const set = new Set();
            for (const el of document.querySelectorAll('*')) {
                const c = (el.className || '').toString();
                if (/price/i.test(c)) {
                    for (const p of c.split(/\\s+/)) if (/price/i.test(p)) set.add(p);
                }
            }
            return [...set].sort();
        }""")
        for c in cls:
            print("  ", c.replace("valtech-carrefourar-", ""))

        # leer el precio de venta con el selector exacto
        print("\n" + "=" * 78)
        print("LECTURA CON EL SELECTOR EXACTO")
        print("=" * 78)
        lect = await pg.evaluate("""() => {
            const res = {};
            const sel = '[class*="sellingPriceValue"], [class*="listPriceValue"], [class*="priceValue"]';
            for (const el of document.querySelectorAll(sel)) {
                const cls = (el.className || '').toString();
                const m = cls.match(/x-([a-zA-Z]+)/);
                res[m ? m[1] : cls] = (el.textContent || '').replace(/\\s+/g, ' ').trim();
            }
            return res;
        }""")
        for k, v in lect.items():
            print(f"  {k:<26} = '{v}'")

        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\86_precios.png",
                            clip={"x": 0, "y": 300, "width": 900, "height": 500})
        await ctx.close()
        await b.close()


asyncio.run(main())
