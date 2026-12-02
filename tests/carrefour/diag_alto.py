import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width":1400,"height":900})
        await pg.goto("http://127.0.0.1:3000/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(2500)
        await pg.evaluate("() => { const m=document.querySelector('#auth-modal'); if(m) m.close(); }")
        await pg.wait_for_timeout(400)
        await pg.evaluate("""() => { for (const f of document.querySelectorAll('tr.fila-super')) {
            const b = f.querySelector('.btn-details'); if (b) { b.click(); return; } } }""")
        await pg.wait_for_timeout(1800)
        d = await pg.evaluate("""() => [...document.querySelectorAll('#metrics-head th')].slice(0,5).map(th => {
            const cs = getComputedStyle(th); const r = th.getBoundingClientRect();
            const sp = th.querySelector('span');
            return {n: sp ? sp.textContent : '(vacio)', h: +r.height.toFixed(1),
                    padT: cs.paddingTop, padB: cs.paddingBottom,
                    lh: cs.lineHeight, fs: cs.fontSize, va: cs.verticalAlign,
                    hijos: [...th.children].map(c => c.tagName + ':' + +c.getBoundingClientRect().height.toFixed(1)),
                    texto: +th.textContent.length};})""")
        for x in d: print(x)
        # altura que necesita una celda de datos
        d2 = await pg.evaluate("""() => { const td = document.querySelector('#metrics-body td:nth-child(2)');
            const cs = getComputedStyle(td); return {h: +td.getBoundingClientRect().height.toFixed(1), padT: cs.paddingTop, padB: cs.paddingBottom};}""")
        print("celda de datos:", d2)
        await b.close()

asyncio.run(main())
