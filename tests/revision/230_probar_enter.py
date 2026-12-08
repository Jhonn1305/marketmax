"""Escribir NO toca la tabla; Enter busca; click elige un producto."""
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
        await pg.wait_for_timeout(500)

        # Filas iniciales y su primer nombre, para detectar si la tabla cambia.
        estado = lambda: pg.evaluate("""() => ({
            filas: document.querySelectorAll('#rows tr').length,
            primero: (document.querySelector('#rows .col-producto')||{})
                        .innerText?.split('\\n')[0]?.slice(0,34) || '',
        })""")
        inicial = await estado()
        print("0) tabla inicial:", inicial)

        # 1. Escribir: la tabla NO debe cambiar.
        await pg.click("#q")
        await pg.wait_for_timeout(900)
        await pg.type("#q", "caramelos mogul", delay=45)
        await pg.wait_for_timeout(2000)
        tras_escribir = await estado()
        ayuda = await pg.evaluate(
            "() => (document.querySelector('#sugerencias .sug-ayuda')||{}).textContent || null")
        sug = await pg.evaluate(
            "() => document.querySelectorAll('#sugerencias .sug-item').length")
        igual = tras_escribir["filas"] == inicial["filas"] and \
                tras_escribir["primero"] == inicial["primero"]
        print(f"1) tras escribir: {tras_escribir}  sugerencias={sug}  "
              f"tabla intacta={igual}")
        print(f"   ayuda en el dropdown: {ayuda!r}")

        # 2. Enter: ahora si busca.
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(3000)
        tras_enter = await estado()
        print(f"2) tras Enter: {tras_enter}")

        # 3. Elegir del dropdown: muestra ese producto.
        await pg.fill("#q", "")
        await pg.wait_for_timeout(500)
        await pg.click("#q")
        await pg.wait_for_timeout(1200)
        await pg.type("#q", "caramelos mogul", delay=35)
        await pg.wait_for_timeout(1800)
        antes_click = await estado()
        elegido = await pg.evaluate("""() => {
            const it = document.querySelector('#sugerencias .sug-item');
            if (!it) return null;
            const nombre = it.querySelector('.sug-nombre').innerText;
            it.dispatchEvent(new MouseEvent('mousedown',
              {bubbles:true, cancelable:true}));
            return nombre;
        }""")
        await pg.wait_for_timeout(2500)
        tras_click = await estado()
        print(f"3) antes del click: {antes_click}  (no cambio al escribir)")
        print(f"   click en {elegido!r}")
        print(f"   resultado: {tras_click}")

        # 4. Flechas + Enter elige la sugerencia resaltada.
        await pg.fill("#q", "")
        await pg.wait_for_timeout(400)
        await pg.click("#q")
        await pg.wait_for_timeout(1200)
        await pg.keyboard.press("ArrowDown")
        await pg.keyboard.press("ArrowDown")
        resaltado = await pg.evaluate(
            "() => (document.querySelector('#sugerencias .sug-item.sel .sug-nombre')||{}).innerText || null")
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(2500)
        tras_flecha = await estado()
        print(f"4) flechas hasta {resaltado!r} + Enter -> {tras_flecha}")

        print("\nerrores:", errs[:4] if errs else "(ninguno)")
        await b.close()


asyncio.run(main())
