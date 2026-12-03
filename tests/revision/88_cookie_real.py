"""Sonda 9: LA PREGUNTA DEFINITIVA.

La misma URL de la API devuelve:
  sin cookie vtex_segment -> 3465   (lo que muestra la web)
  con cookie de Mendoza   -> 1887   (lo que guardamos)

Entonces: cuando un cliente REAL de Mendoza entra a la web, que precio le
aparece? Si Carrefour le setea la cookie del regionId al entrar, veria 1887.
Si la web no usa regionId para el precio, veria 3465.

Prueba: abrir la ficha en el navegador y leer la cookie vtex_segment que la
propia web deja, y el precio que muestra en el HTML.
"""
import asyncio
import base64
import json

URL = "https://www.carrefour.com.ar/nestle-chocolate-con-mani-90-grs-679742/p"


async def main():
    from playwright.async_api import async_playwright

    async with async_playwright() as pw:
        b = await pw.chromium.launch()

        # --- caso A: navegador limpio, sin elegir nada ---
        for etq, geo in (("A) navegador limpio", None),
                         ("B) GPS en Godoy Cruz", {"latitude": -32.8895,
                                                   "longitude": -68.8458})):
            args = dict(
                locale="es-AR",
                timezone_id="America/Argentina/Buenos_Aires",
                user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                            "AppleWebKit/537.36 (KHTML, like Gecko) "
                            "Chrome/120.0.0.0 Safari/537.36"),
            )
            if geo:
                args["geolocation"] = geo
                args["permissions"] = ["geolocation"]
            ctx = await b.new_context(**args)
            pg = await ctx.new_page()
            await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
            await pg.wait_for_timeout(12000)

            print("\n" + "=" * 74)
            print(etq)
            print("=" * 74)

            # cookie vtex_segment que dejo la web
            cks = await ctx.cookies()
            seg = next((c["value"] for c in cks if c["name"] == "vtex_segment"), None)
            if seg:
                try:
                    dec = base64.b64decode(seg + "==").decode()
                    d = json.loads(dec)
                    print(f"  cookie vtex_segment: regionId={str(d.get('regionId'))[:60]}")
                    print(f"                       channel={d.get('channel')}")
                except Exception as e:
                    print(f"  cookie vtex_segment (no decodifica): {seg[:50]}")
            else:
                print("  cookie vtex_segment: NO existe")

            # precio con el selector del usuario
            precio = await pg.evaluate("""() => {
                const g = (cont, c) => {
                    if (!cont) return '';
                    for (const s of cont.querySelectorAll('span'))
                        if ((s.className||'').includes(c)) return s.textContent;
                    return '';
                };
                const sp = document.querySelector('[class*="sellingPriceValue"]');
                const lp = document.querySelector('[class*="listPriceValue"]');
                const ent = t => t ? t.replace(/\\s+/g,' ').trim() : null;
                return {venta: ent(sp && sp.textContent),
                        lista: ent(lp && lp.textContent)};
            }""")
            print(f"  sellingPriceValue: {precio['venta']}")
            print(f"  listPriceValue:    {precio['lista']}")

            # que dice el body sobre la sucursal
            txt = await pg.evaluate("() => document.body.innerText.slice(0,1500)")
            for kw in ("Mendoza", "Godoy", "Azul", "Sucursal", "elegí", "Elegí",
                       "código postal", "Código postal"):
                if kw in txt:
                    print(f"  la pagina menciona {kw!r}")

            await ctx.close()
        await b.close()


asyncio.run(main())
