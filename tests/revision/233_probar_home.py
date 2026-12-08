"""El boton Home vuelve al listado inicial desde cualquier estado."""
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

        async def estado():
            return await pg.evaluate("""() => ({
                q: document.getElementById('q').value,
                fijo: eansFijo,
                vista: vistaActual,
                cat: document.getElementById('cat').value,
                favoritos: showWatchlistOnly,
                homeOff: document.getElementById('home-btn').disabled,
                filas: document.querySelectorAll('#rows tr').length,
            })""")

        inicial = await estado()
        print("0) inicio:", inicial)
        assert inicial["homeOff"] is True, "el boton deberia estar apagado al inicio"
        print("   -> boton Home APAGADO en el inicio (correcto)")

        # 1. Buscar con Enter, despues Home.
        await pg.click("#q")
        await pg.wait_for_timeout(800)
        await pg.type("#q", "caramelos mogul", delay=35)
        await pg.wait_for_timeout(1800)
        print("\n1) escribiendo:", await estado())
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(2800)
        buscado = await estado()
        print("   tras Enter:", buscado)
        await pg.click("#home-btn")
        await pg.wait_for_timeout(2800)
        print("   tras Home:", await estado())

        # 2. Elegir un producto del dropdown, despues Home.
        await pg.click("#q")
        await pg.wait_for_timeout(1000)
        await pg.evaluate("""() => {
            const it = document.querySelector('#sugerencias .sug-item');
            it.dispatchEvent(new MouseEvent('mousedown', {bubbles:true, cancelable:true}));
        }""")
        await pg.wait_for_timeout(2800)
        print("\n2) producto elegido:", await estado())
        await pg.click("#home-btn")
        await pg.wait_for_timeout(2800)
        print("   tras Home:", await estado())

        # 3. Cambiar de vista, despues Home.
        await pg.evaluate("""() => {
            const b=[...document.querySelectorAll('.vista-tabs button')]
              .find(x=>x.textContent.trim()==='Caídas'); if(b) b.click();
        }""")
        await pg.wait_for_timeout(3000)
        print("\n3) vista Caidas:", await estado())
        await pg.click("#home-btn")
        await pg.wait_for_timeout(2800)
        print("   tras Home:", await estado())

        print("\nerrores:", errs[:4] if errs else "(ninguno)")
        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\home.png")
        await b.close()


asyncio.run(main())
