"""Prueba la busqueda en la pagina real: escribe, espera, cuenta filas."""
import asyncio

URL = "http://127.0.0.1:3000/"


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1500, "height": 900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)

        await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(5000)

        cajas = await pg.evaluate(
            "() => [...document.querySelectorAll('input')].map(i => i.id + ':' + i.type)")
        print("inputs:", cajas)

        sel = await pg.query_selector("#buscador") or await pg.query_selector(
            "input[type=search]") or await pg.query_selector("input[type=text]")
        if not sel:
            print("NO se encontro el buscador")
            await b.close()
            return

        for consulta in ["queso crema", "queso untable", "pure de tomate"]:
            await sel.fill("")
            await sel.type(consulta, delay=40)
            await pg.wait_for_timeout(2500)
            n = await pg.evaluate(
                "() => document.querySelectorAll('table tbody tr').length")
            txt = await pg.evaluate(
                "() => (document.body.innerText.match(/\\d+\\s*resultado/i) || ['(sin texto)'])[0]")
            pag = await pg.evaluate(
                "() => [...document.querySelectorAll('button')]"
                ".filter(b => /p\\u00e1gina|siguiente|anterior/i.test(b.innerText))"
                ".map(b => b.innerText.trim() + (b.disabled ? '[off]' : ''))")
            print(f"{consulta:<18} filas={n:<4} {txt:<22} pag={pag}")

        print("\nerrores:", errs[:5] if errs else "(ninguno)")
        await b.close()


asyncio.run(main())
