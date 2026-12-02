"""Zoom de la cabecera para juzgar el grosor real del borde fino."""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

AQUI = Path(__file__).resolve().parent


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        # deviceScaleFactor 3: la captura queda al triple para ver el pixel.
        pg = await b.new_page(viewport={"width": 1700, "height": 1050},
                              device_scale_factor=3)
        await pg.goto("http://127.0.0.1:3000/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(2000)
        await pg.evaluate("() => { const m=document.querySelector('#auth-modal'); if(m) m.close(); }")
        await pg.wait_for_timeout(400)
        await pg.evaluate("""() => {
            for (const f of document.querySelectorAll('tr.fila-super')) {
                const btn = f.querySelector('.btn-details');
                if (btn) { btn.click(); return; }
            }
        }""")
        await pg.wait_for_timeout(1800)
        caja = await pg.evaluate("""() => {
            const h = document.querySelector('#metrics-head').getBoundingClientRect();
            return {x: h.left, y: h.top - 2, width: Math.min(900, h.width), height: h.height + 4};
        }""")
        await pg.screenshot(path=str(AQUI / "6_zoom_cabecera.png"), clip=caja)
        # Y los botones
        caja2 = await pg.evaluate("""() => {
            const tds = [...document.querySelectorAll('#metrics-body td[id^="m-link-"]')];
            if (!tds.length) return null;
            const r = tds[0].getBoundingClientRect();
            return {x: tds[0].getBoundingClientRect().left - 5,
                    y: Math.min(...tds.map(t => t.getBoundingClientRect().top)) - 5,
                    width: Math.min(900, document.querySelector('#metrics-body').getBoundingClientRect().width),
                    height: 46};
        }""")
        if caja2:
            await pg.screenshot(path=str(AQUI / "6_zoom_botones.png"), clip=caja2)
        print("ok")
        await b.close()


asyncio.run(main())
