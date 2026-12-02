import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width":1400,"height":900})
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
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
            return {n: sp.textContent, pad: cth.paddingTop,
                    izq: Math.round(rs.left - rt.left), der: Math.round(rt.right - rs.right),
                    arr: Math.round(rs.top - rt.top), aba: Math.round(rt.bottom - rs.bottom),
                    cinta: cth.backgroundColor, fondo: csp.backgroundColor,
                    borde: csp.boxShadow};})""")
        print("=== CABECERA: marco de cinta (px a cada lado) ===")
        for x in d:
            if not x: continue
            print(f"  {x['n']:<10} cinta={x['cinta']:<20} fondo={x['fondo']:<20}")
            print(f"      marco: izq={x['izq']} der={x['der']} arriba={x['arr']} abajo={x['aba']}  borde_propio={x['borde']}")
        print("\nerrores:", len(errs), errs[:5])
        await b.close()

asyncio.run(main())
