import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width":1700,"height":1200})
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto("http://127.0.0.1:3000/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(2500)
        await pg.evaluate("() => { const m=document.querySelector('#auth-modal'); if(m) m.close(); }")
        await pg.wait_for_timeout(400)

        ley = await pg.evaluate("""() => [...document.querySelectorAll('.leyenda .muestra')].map(e => {
            const cs = getComputedStyle(e);
            return {letra: e.textContent, caja: cs.boxShadow, ancho: Math.round(e.getBoundingClientRect().width),
                    alto: Math.round(e.getBoundingClientRect().height)};})""")
        print("=== LEYENDA (22x16 px) ===")
        for d in ley: print(" ", d)

        await pg.evaluate("""() => { for (const f of document.querySelectorAll('tr.fila-super')) {
            const b = f.querySelector('.btn-details'); if (b) { b.click(); return; } } }""")
        await pg.wait_for_timeout(1800)

        cab = await pg.evaluate("""() => [...document.querySelectorAll('#metrics-head th')].slice(1).map(th => {
            const sp = th.querySelector('span'); if (!sp) return null;
            const cs = getComputedStyle(sp), r = sp.getBoundingClientRect();
            const cth = getComputedStyle(th);
            return {n: sp.textContent, caja: cs.boxShadow, cinta: cth.backgroundColor,
                    ancho: Math.round(r.width), alto: Math.round(r.height)};})""")
        print("\n=== CABECERA ===")
        for d in cab:
            if d: print(f"  {d['n']:<10} cinta={d['cinta']:<20} caja={d['caja']}  {d['ancho']}x{d['alto']}")

        bot = await pg.evaluate("""() => [...document.querySelectorAll('#metrics-body td[id^="m-link-"]')].map(td => {
            const a = td.querySelector('.link-super'); if (!a) return {sid: td.id, txt: td.textContent.trim()};
            const cs = getComputedStyle(a), r = a.getBoundingClientRect();
            return {sid: td.id.replace('m-link-',''), txt: a.textContent.trim(), caja: cs.boxShadow,
                    w: Math.round(r.width), h: Math.round(r.height)};})""")
        print("\n=== BOTONES ===")
        for d in bot: print(" ", d)

        caja = await pg.evaluate("""() => { const h=document.querySelector('#metrics-head').getBoundingClientRect();
            const b=document.querySelector('#metrics-body').getBoundingClientRect();
            return {x: h.left, y: h.top-2, width: Math.min(1100, h.width), height: Math.min(320, b.bottom-h.top+4)};}""")
        await pg.screenshot(path=r"D:\Escritorio\Workstation\MARKETMAX\tests\carrefour\8_grosor5.png", clip=caja)
        await pg.evaluate("() => { const m=document.querySelector('#modal-details, .modal'); if(m) m.style.display='none'; }")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=r"D:\Escritorio\Workstation\MARKETMAX\tests\carrefour\8_leyenda5.png",
                            clip={"x":0,"y":255,"width":900,"height":70})
        print("\nerrores:", len(errs), errs[:5])
        await b.close()

asyncio.run(main())
