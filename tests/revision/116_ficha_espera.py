"""Sonda 37: la ficha tiene que esperar al precio.

La sonda 115 abrio la ficha y encontro 'SIN SELECTOR'. Pero `verificar_web.py`
usa el mismo navegador y funciona. La diferencia tiene que estar en el link o
en la espera. Aca:

  A) el link que da el catalogo vs el link de la ficha de verdad
  B) esperar de verdad a que aparezca `sellingPriceValue` (wait_for_selector)
     con distintos timeouts
  C) ver si la ficha muestra 'sin stock' / 'Agotado' en el texto
"""
import asyncio

LINK_CAT = ("/leche-la-serenisima-liviana-1-1l-651296/p")
LINK_REAL = ("https://www.carrefour.com.ar/"
             "leche-la-serenisima-liviana-1-1l-651296/p")
NESTLE = ("https://www.carrefour.com.ar/"
          "nestle-chocolate-con-mani-90-grs-679742/p")

JS = r"""() => {
    const n = document.querySelector('[class*="sellingPriceValue"]');
    return {
        hay: !!n,
        txt: n ? (n.innerText || '').trim().slice(0, 40) : null,
        body: (document.body.innerText || '').slice(0, 260),
    };
}"""


async def probar(etiqueta, url, esperar=True, ms=15000):
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        try:
            await pg.goto(url, wait_until="domcontentloaded", timeout=90000)
            if esperar:
                try:
                    await pg.wait_for_selector('[class*="sellingPriceValue"]',
                                               timeout=ms)
                except Exception:  # noqa: BLE001
                    pass
            else:
                await pg.wait_for_timeout(3500)
            r = await pg.evaluate(JS)
            print(f"  {etiqueta:<34} hay={r['hay']}  txt={r['txt']!r}")
            if not r["hay"]:
                print(f"      body: {r['body'][:150]!r}")
        except Exception as e:  # noqa: BLE001
            print(f"  {etiqueta:<34} FAIL {type(e).__name__}: {str(e)[:120]}")
        await b.close()


async def main():
    print("=" * 78)
    print("A) el link del catalogo (relativo) vs el completo")
    print("=" * 78)
    await probar("link relativo", LINK_CAT)
    await probar("link completo", LINK_REAL)

    print("\n" + "=" * 78)
    print("B) esperar al selector de verdad")
    print("=" * 78)
    await probar("Nestle wait 15s", NESTLE, ms=15000)
    await probar("leche wait 15s", LINK_REAL, ms=15000)
    await probar("Nestle wait 40s", NESTLE, ms=40000)


asyncio.run(main())
