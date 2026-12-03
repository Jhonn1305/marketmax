import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width":1700,"height":1200})
        errs = []
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errs.append(str(e)))
        await pg.goto("http://127.0.0.1:3000/", wait_until="networkidle", timeout=120000)
        await pg.wait_for_timeout(3000)
        await pg.evaluate("() => { const m=document.querySelector('#auth-modal'); if(m) m.close(); }")
        await pg.wait_for_timeout(400)

        # botones de fila: texto y colores
        btn = await pg.evaluate("""() => {
            const seen = {};
            for (const a of document.querySelectorAll('tr.fila-super .super-link')) {
                const cl = [...a.closest('tr').classList].find(c => c.startsWith('fila-') && c !== 'fila-super');
                if (!cl || seen[cl]) continue;
                const cs = getComputedStyle(a);
                seen[cl] = {texto: a.textContent.trim(), fondo: cs.backgroundColor,
                            color: cs.color, borde: cs.borderTopColor};
            }
            return seen;
        }""")
        print("=== BOTONES DE FILA ===")
        for k, v in btn.items():
            print(f"  {k:<18} '{v['texto']}' fondo={v['fondo']:<22} letras={v['color']:<22} borde={v['borde']}")

        # cabecera Ver mas: grosor de cinta de atomo
        await pg.evaluate("""() => { for (const r of document.querySelectorAll('tr.fila-super')) {
            const b = r.querySelector('.btn-details'); if (b) { b.click(); return; } } }""")
        await pg.wait_for_timeout(1500)
        cab = await pg.evaluate("""() => [...document.querySelectorAll('#metrics-head th')].slice(1).map(th => {
            const sp = th.querySelector('span'); if (!sp) return null;
            const ct = getComputedStyle(th), cs = getComputedStyle(sp);
            return {n: sp.textContent, pad: ct.paddingTop, cinta: ct.backgroundColor,
                    fondo: cs.backgroundColor};})""")
        print("\n=== CABECERA 'Ver mas' (grosor = padding del th) ===")
        for x in cab:
            if x: print(f"  {x['n']:<10} grosor={x['pad']:<6} cinta={x['cinta']:<22} bloque={x['fondo']}")

        print("\nerrores:", len(errs), errs[:3])
        await pg.evaluate("() => { const m=document.querySelector('#modal-details, .modal'); if(m) m.style.display='none'; }")
        await pg.wait_for_timeout(300)
        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\60_botones.png",
                            clip={"x":0,"y":330,"width":1700,"height":560})
        await b.close()

asyncio.run(main())
