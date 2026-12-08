"""Captura la leyenda de supers (los botones-filtro) para revisar la cinta de VEA."""
import asyncio

URL = "http://127.0.0.1:3000/"
SALIDA = r"D:\Escritorio\MARKETMAX\tests\revision\leyenda_vea.png"


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1400, "height": 800},
                              device_scale_factor=2)
        await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(5000)
        caja = pg.locator(".leyenda").first
        await caja.screenshot(path=SALIDA)
        # Estilos computados del cuadrito y del chip de VEA.
        est = await pg.evaluate("""() => {
            const chip = [...document.querySelectorAll('.chip-super')]
                .find(c => c.innerText.trim().startsWith('VEA'));
            if (!chip) return 'no encontrado';
            const m = chip.querySelector('.muestra');
            const s = getComputedStyle(m);
            return { outline: s.outlineColor + ' ' + s.outlineWidth + ' ' + s.outlineStyle,
                     shadow: s.boxShadow, fondo: s.backgroundColor,
                     texto: s.color, offset: s.outlineOffset };
        }""")
        print(est)
        await b.close()


asyncio.run(main())
