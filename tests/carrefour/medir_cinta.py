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
        d = await pg.evaluate("""() => [...document.querySelectorAll('#metrics-head th')].slice(1).map(th => {
            const sp = th.querySelector('span'); if (!sp) return null;
            const rt = th.getBoundingClientRect(), rs = sp.getBoundingClientRect();
            const cth = getComputedStyle(th), csp = getComputedStyle(sp);
            return {n: sp.textContent, th: [Math.round(rt.width), Math.round(rt.height)],
                    sp: [Math.round(rs.width), Math.round(rs.height)],
                    cinta: cth.backgroundColor, fondo: csp.backgroundColor,
                    borde: csp.boxShadow};})""")
        print("th = caja exterior (la cinta) | span = bloque de adentro")
        for x in d:
            if not x: continue
            sobX = x["th"][0] - x["sp"][0]; sobY = x["th"][1] - x["sp"][1]
            print(f"  {x['n']:<10} th={x['th']} span={x['sp']}  cinta sobra {sobX}x{sobY}px")
            print(f"      cinta={x['cinta']}  fondo={x['fondo']}")
        await b.close()

asyncio.run(main())
