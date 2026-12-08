"""Click y flechas para elegir un producto, desde una pagina recien cargada."""
import asyncio
import sys

sys.stdout.reconfigure(encoding="utf-8")
URL = "http://127.0.0.1:3000/"


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()

        async def nueva_pagina():
            ctx = await b.new_context(viewport={"width": 1600, "height": 1000})
            await ctx.add_init_script(
                "localStorage.setItem('marketmax_invitado','1')")
            pg = await ctx.new_page()
            errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)))
            await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
            await pg.wait_for_function(
                "() => document.querySelectorAll('#rows tr').length > 0",
                timeout=30000)
            await pg.wait_for_timeout(400)
            return ctx, pg, errs

        # --- CLICK ---
        ctx, pg, errs = await nueva_pagina()
        estado = lambda: pg.evaluate("""() => ({
            filas: document.querySelectorAll('#rows tr').length,
            primero: ((document.querySelector('#rows .col-producto')||{})
                        .innerText || '').split('\\n')[0].slice(0,36),
        })""")
        print("CLICK:")
        print("   antes:", await estado())
        await pg.click("#q")
        await pg.wait_for_timeout(1000)
        await pg.type("#q", "caramelos mogul", delay=40)
        await pg.wait_for_timeout(2000)
        print("   escribiendo (tabla intacta):", await estado())
        elegido = await pg.evaluate("""() => {
            const it = document.querySelector('#sugerencias .sug-item');
            if (!it) return null;
            const n = it.querySelector('.sug-nombre').innerText;
            it.dispatchEvent(new MouseEvent('mousedown', {bubbles:true, cancelable:true}));
            return n;
        }""")
        await pg.wait_for_timeout(3000)
        print(f"   click en {elegido!r}")
        print("   resultado:", await estado())
        print("   errores:", errs[:2] if errs else "(ninguno)")
        await ctx.close()

        # --- FLECHAS + ENTER ---
        ctx, pg, errs = await nueva_pagina()
        print("\nFLECHAS + ENTER:")
        print("   antes:", await estado())
        await pg.click("#q")
        await pg.wait_for_timeout(1200)
        await pg.keyboard.press("ArrowDown")
        await pg.keyboard.press("ArrowDown")
        resaltado = await pg.evaluate(
            "() => (document.querySelector('#sugerencias .sug-item.sel .sug-nombre')||{}).innerText || null")
        print(f"   resaltado: {resaltado!r}")
        print("   antes de Enter (tabla intacta):", await estado())
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(3000)
        print("   resultado:", await estado())
        print("   errores:", errs[:2] if errs else "(ninguno)")
        await ctx.close()

        await b.close()


asyncio.run(main())
