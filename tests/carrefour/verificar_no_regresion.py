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
        # etiquetas de descuento y links de fila (que usan .super-link)
        dto = await pg.evaluate(r"""() => {
            const malas = [], total = [];
            for (const e of document.querySelectorAll('.etq-dto')) {
                const t = e.textContent.trim();
                if (!t) continue;
                total.push(t);
                if (/^-\d/.test(t)) malas.push(t);
            }
            return {n: total.length, malas: malas.slice(0,8)};
        }""")
        print("etiquetas de descuento:", dto["n"], "| con '-' al inicio:", dto["malas"])
        # boton de fila (super-link de la tabla, no del modal)
        fila = await pg.evaluate(r"""() => {
            const a = document.querySelector('tr.fila-super .super-link');
            if (!a) return null;
            const cs = getComputedStyle(a);
            return {clase: a.className, fondo: cs.backgroundColor, letras: cs.color};
        }""")
        print("boton de fila:", fila)
        # contar productos
        n = await pg.evaluate("() => document.querySelectorAll('tr.fila-super').length")
        print("filas en pantalla:", n)
        print("errores:", len(errs), errs[:5])
        await pg.screenshot(path=r"D:\Escritorio\Workstation\MARKETMAX\tests\carrefour\7_pagina_completa.png")
        await b.close()

asyncio.run(main())
