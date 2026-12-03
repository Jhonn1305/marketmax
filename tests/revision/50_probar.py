import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width":1100,"height":1400})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        await pg.goto("file:///D:/Escritorio/Revisar%20productos%20MarketMax.html")
        await pg.wait_for_timeout(700)
        n = await pg.evaluate("() => document.querySelectorAll('.nom').length")
        secs = await pg.evaluate("() => [...document.querySelectorAll('h2')].map(h => h.innerText.replace(/\\n/g,' '))")
        print("productos en la pagina:", n)
        for s in secs: print("  ", s)
        print("errores:", len(errs), errs[:3])

        # probar el clic: selecciona y llena el buscador
        await pg.click(".nom")
        v = await pg.evaluate("() => document.getElementById('q').value")
        sel = await pg.evaluate("() => window.getSelection().toString()")
        print("\nclic -> buscador:", repr(v))
        print("clic -> seleccionado:", repr(sel))
        print("coinciden:", v.strip() == sel.strip())
        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\50_archivo.png",
                            clip={"x":0,"y":0,"width":1100,"height":700})
        await b.close()

asyncio.run(main())
