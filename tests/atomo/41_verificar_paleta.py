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

        # leyenda
        ley = await pg.evaluate("""() => [...document.querySelectorAll('.leyenda .muestra')].map(e => {
            const cs = getComputedStyle(e);
            return {letra: e.textContent, fondo: cs.backgroundColor, color: cs.color, borde: cs.boxShadow};})""")
        print("=== LEYENDA ===")
        for x in ley: print(" ", x)

        # fila atomo
        f = await pg.evaluate("""() => {
            const tr = document.querySelector('tr.fila-atomo'); if (!tr) return null;
            const cs = getComputedStyle(tr);
            const nom = tr.querySelector('.col-producto strong');
            const precio = tr.querySelector('td.price');
            return {bg: cs.getPropertyValue('--fila-bg'), texto: cs.getPropertyValue('--fila-texto'),
                    barra: cs.getPropertyValue('--fila-barra'),
                    nombreColor: nom ? getComputedStyle(nom).color : null,
                    precioColor: precio ? getComputedStyle(precio).color : null};}""")
        print("\n=== FILA ATOMO ===")
        print(" ", f)

        # abrir Ver mas y ver la cabecera
        await pg.evaluate("""() => { for (const r of document.querySelectorAll('tr.fila-super')) {
            const b = r.querySelector('.btn-details'); if (b) { b.click(); return; } } }""")
        await pg.wait_for_timeout(1500)
        cab = await pg.evaluate("""() => [...document.querySelectorAll('#metrics-head th')].slice(1).map(th => {
            const sp = th.querySelector('span'); if (!sp) return null;
            const cs = getComputedStyle(sp), ct = getComputedStyle(th);
            return {n: sp.textContent, fondo: cs.backgroundColor, letras: cs.color,
                    cinta: ct.backgroundColor, borde: cs.boxShadow};})""")
        print("\n=== CABECERA 'Ver mas' ===")
        for x in cab:
            if x: print(" ", x)

        print("\nerrores:", len(errs), errs[:3])
        await pg.screenshot(path=r"D:\Escritorio\Workstation\MARKETMAX\tests\atomo\41_paleta.png")
        await b.close()

asyncio.run(main())
