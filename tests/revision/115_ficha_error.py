"""Sonda 36: por que falla la lectura de la ficha desde un script nuevo.

`sonda 114` devolvio 'ERR Error' en las 12 fichas. El navegador arranca bien,
asi que el problema es el contexto o la navegacion. Se prueba:

  A) abrir una sola ficha y mostrar el error completo
  B) sin timezone_id / sin locale
  C) con `channel="chrome"` (el navegador real, que es el que usa
     verificar_web.py y funciona)
"""
import asyncio
import traceback

URL = ("https://www.carrefour.com.ar/"
       "leche-la-serenisima-liviana-1-1l-651296/p")


async def intento(etiqueta, **kw):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        try:
            b = await pw.chromium.launch(**kw.pop("launch", {}))
            ctx = await b.new_context(**kw)
            pg = await ctx.new_page()
            await pg.goto(URL, wait_until="domcontentloaded", timeout=90000)
            await pg.wait_for_timeout(3500)
            t = await pg.evaluate(r"""() => {
                const n = document.querySelector('[class*="sellingPriceValue"]');
                if (!n) return 'SIN SELECTOR';
                return n.innerText.slice(0, 60);
            }""")
            print(f"  {etiqueta:<28} OK -> {t!r}")
            await b.close()
        except Exception as e:  # noqa: BLE001
            print(f"  {etiqueta:<28} FAIL {type(e).__name__}: {str(e)[:180]}")


async def main():
    await intento("basico")
    await intento("con locale+tz", locale="es-AR",
                  timezone_id="America/Argentina/Buenos_Aires")
    await intento("channel=chrome", launch={"channel": "chrome"})
    await intento("headless=False?", launch={"headless": True},
                  user_agent=("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                              "AppleWebKit/537.36 (KHTML, like Gecko) "
                              "Chrome/120.0.0.0 Safari/537.36"))


asyncio.run(main())
