"""Volcar el HTML crudo de la cabecera de metricas para ver que se genero."""
import asyncio

from playwright.async_api import async_playwright


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1700, "height": 1050})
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
        html = await pg.evaluate("() => document.querySelector('#metrics-head').innerHTML")
        print(html[:2500])
        est = await pg.evaluate("""() => {
            const sp = document.querySelectorAll('#metrics-head th span');
            return [...sp].map(e => ({t: e.textContent, sh: e.style.textShadow,
                                      bs: e.style.boxShadow, col: e.style.color}));
        }""")
        for e in est:
            print(e)
        await b.close()


asyncio.run(main())
