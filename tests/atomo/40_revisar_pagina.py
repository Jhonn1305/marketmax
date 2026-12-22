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
        await pg.wait_for_timeout(500)

        print("errores de consola:", len(errs))
        for e in errs[:8]: print("  ", e[:150])

        # leyenda: aparecen 5?
        ley = await pg.evaluate("""() => [...document.querySelectorAll('.leyenda .muestra')].map(e => e.textContent)""")
        print("cuadritos de la leyenda:", ley)

        # hay filas de atomo?
        n = await pg.evaluate("() => document.querySelectorAll('tr.fila-atomo').length")
        print("filas atomo visibles:", n)

        # contadores de la cabecera
        cab = await pg.evaluate("""() => {
            const t = document.body.innerText;
            const m = t.match(/([\\d.]+) productos \\u00b7 ([\\d.]+) comparables/);
            return m ? m[0] : '(no encontre el contador)';
        }""")
        print("contador:", cab)

        # un producto de atomo: buscar en el DOM
        info = await pg.evaluate("""() => {
            const f = document.querySelector('tr.fila-atomo');
            if (!f) return null;
            const c = f.querySelector('.col-producto');
            return {texto: c ? c.innerText.slice(0,120) : '', clases: f.className};
        }""")
        print("primera fila atomo:", info)

        await pg.screenshot(path=r"D:\Escritorio\Workstation\MARKETMAX\tests\atomo\40_pagina.png")
        await b.close()

asyncio.run(main())
