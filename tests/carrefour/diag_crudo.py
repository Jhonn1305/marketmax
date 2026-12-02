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
        d = await pg.evaluate("""() => { const th = document.querySelectorAll('#metrics-head th')[1];
            const sp = th.querySelector('span');
            const rt = th.getBoundingClientRect(), rs = sp.getBoundingClientRect();
            return {thTop: rt.top, thBottom: rt.bottom, thH: rt.height,
                    spTop: rs.top, spBottom: rs.bottom, spH: rs.height,
                    arr: +(rs.top - rt.top).toFixed(2), aba: +(rt.bottom - rs.bottom).toFixed(2)};}""")
        print(d)
        await b.close()

asyncio.run(main())
