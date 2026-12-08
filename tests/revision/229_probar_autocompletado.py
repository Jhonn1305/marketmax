"""Prueba el autocompletado: al enfocar aparece, al clickear filtra a ese."""
import asyncio
import sys

sys.stdout.reconfigure(encoding="utf-8")
URL = "http://127.0.0.1:3000/"


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        ctx = await b.new_context(viewport={"width": 1600, "height": 1000})
        await ctx.add_init_script(
            "localStorage.setItem('marketmax_invitado','1')")
        pg = await ctx.new_page()
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)

        await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_function(
            "() => document.querySelectorAll('#rows tr').length > 0", timeout=30000)

        # 1. Enfocar el buscador vacio: debe aparecer la lista.
        await pg.click("#q")
        await pg.wait_for_timeout(1500)
        r = await pg.evaluate("""() => {
            const c = document.getElementById('sugerencias');
            return {visible: c.style.display !== 'none',
                    items: c.querySelectorAll('.sug-item').length,
                    primero: (c.querySelector('.sug-nombre')||{}).innerText || ''};
        }""")
        print("1) al enfocar vacio:", r)

        # 2. Escribir y ver que se filtra.
        await pg.type("#q", "caramelos mogul", delay=35)
        await pg.wait_for_timeout(2000)
        r2 = await pg.evaluate("""() => {
            const c = document.getElementById('sugerencias');
            return {items: c.querySelectorAll('.sug-item').length,
                    nombres: [...c.querySelectorAll('.sug-nombre')]
                        .slice(0,4).map(e=>e.innerText.slice(0,42))};
        }""")
        print("2) escribiendo 'caramelos mogul':", r2)

        # 3. Click en el primero: el campo se completa y la tabla muestra 1.
        elegido = await pg.evaluate("""() => {
            const c = document.getElementById('sugerencias');
            const it = c.querySelector('.sug-item');
            const nombre = it.querySelector('.sug-nombre').innerText;
            it.dispatchEvent(new MouseEvent('mousedown', {bubbles:true, cancelable:true}));
            return nombre;
        }""")
        await pg.wait_for_timeout(2500)
        r3 = await pg.evaluate("""() => {
            const trs = [...document.querySelectorAll('#rows tr')];
            return {campo: document.getElementById('q').value,
                    filas: trs.length,
                    nombres: trs.slice(0,3).map(tr =>
                        tr.querySelector('.col-producto').innerText.split('\\n')[0].slice(0,46)),
                    dropdown: document.getElementById('sugerencias').style.display};
        }""")
        print(f"3) click en '{elegido}':")
        print("   ", r3)

        # 4. Escribir de nuevo suelta el producto fijado.
        await pg.type("#q", "s", delay=40)
        await pg.wait_for_timeout(2500)
        r4 = await pg.evaluate("""() => ({
            filas: document.querySelectorAll('#rows tr').length,
            fijo: eansFijo,
        })""")
        print("4) al volver a escribir, se suelta el fijado:", r4)

        print("\nerrores:", errs[:4] if errs else "(ninguno)")
        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\autocompletado.png")
        await b.close()


asyncio.run(main())
