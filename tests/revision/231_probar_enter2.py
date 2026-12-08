"""Escribir NO toca la tabla; Enter busca; click/flechas eligen un producto."""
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
        await pg.wait_for_timeout(400)

        async def estado():
            return await pg.evaluate("""() => ({
                filas: document.querySelectorAll('#rows tr').length,
                primero: ((document.querySelector('#rows .col-producto')||{})
                            .innerText || '').split('\\n')[0].slice(0,34),
            })""")

        async def limpiar():
            # Vaciar el campo y volver a disparar el foco para que el dropdown
            # se abra. Sin el click, el input queda sin foco y no hay lista.
            await pg.evaluate("""() => {
                const i = document.getElementById('q');
                i.value = '';
                i.dispatchEvent(new Event('input', {bubbles: true}));
            }""")
            await pg.wait_for_timeout(400)
            await pg.click("#q")
            await pg.wait_for_timeout(1200)

        inicial = await estado()
        print("0) tabla inicial:", inicial)

        # 1. Escribir: la tabla NO cambia y aparece la ayuda de Enter.
        await pg.click("#q")
        await pg.wait_for_timeout(900)
        await pg.type("#q", "caramelos mogul", delay=45)
        await pg.wait_for_timeout(2200)
        tras_escribir = await estado()
        sug = await pg.evaluate(
            "() => document.querySelectorAll('#sugerencias .sug-item').length")
        ayuda = await pg.evaluate(
            "() => (document.querySelector('#sugerencias .sug-ayuda')||{}).textContent || null")
        intacta = (tras_escribir["filas"] == inicial["filas"]
                   and tras_escribir["primero"] == inicial["primero"])
        print(f"1) escribiendo: {tras_escribir}  sugerencias={sug}  TABLA INTACTA={intacta}")
        print(f"   ayuda: {ayuda!r}")

        # 2. Enter: busca.
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(3000)
        print(f"2) tras Enter: {await estado()}")

        # 3. Elegir con el mouse.
        await limpiar()
        await pg.type("#q", "caramelos mogul", delay=35)
        await pg.wait_for_timeout(2000)
        antes = await estado()
        elegido = await pg.evaluate("""() => {
            const it = document.querySelector('#sugerencias .sug-item');
            if (!it) return null;
            const n = it.querySelector('.sug-nombre').innerText;
            it.dispatchEvent(new MouseEvent('mousedown', {bubbles:true, cancelable:true}));
            return n;
        }""")
        await pg.wait_for_timeout(2800)
        print(f"3) click en {elegido!r}")
        print(f"   antes (solo escribiendo): {antes}")
        print(f"   resultado: {await estado()}")

        # 4. Flechas + Enter.
        await limpiar()
        await pg.wait_for_timeout(1500)
        await pg.keyboard.press("ArrowDown")
        await pg.keyboard.press("ArrowDown")
        resaltado = await pg.evaluate(
            "() => (document.querySelector('#sugerencias .sug-item.sel .sug-nombre')||{}).innerText || null")
        antes4 = await estado()
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(2800)
        print(f"4) flechas -> {resaltado!r} + Enter")
        print(f"   antes: {antes4}")
        print(f"   resultado: {await estado()}")

        print("\nerrores:", errs[:4] if errs else "(ninguno)")
        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\enter_ayuda.png")
        await b.close()


asyncio.run(main())
