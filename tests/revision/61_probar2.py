import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width":1150,"height":900})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        await pg.goto("file:///D:/Escritorio/Revisar%20productos%20MarketMax.html")
        await pg.wait_for_timeout(800)
        print("errores JS:", len(errs), errs[:3])

        n = await pg.evaluate("() => document.querySelectorAll('li.prod').length")
        print("productos en pantalla:", n)

        # 1) OTRA TANDA de VEA
        antes = await pg.evaluate("""() => [...document.querySelectorAll('section[data-sid=vea] li.prod .txt')].map(e=>e.textContent)""")
        await pg.click("section[data-sid=vea] .otra")
        await pg.wait_for_timeout(400)
        despues = await pg.evaluate("""() => [...document.querySelectorAll('section[data-sid=vea] li.prod .txt')].map(e=>e.textContent)""")
        print(f"\nOTRA TANDA vea: {len(despues)} productos, distintos de la anterior: {set(antes) != set(despues)}")
        print("  primera nueva:", despues[0][:60])

        # 2) MARCAR dos como mal
        await pg.click("section[data-sid=vea] li.prod:nth-child(1) .mark")
        await pg.click("section[data-sid=coto] li.prod:nth-child(2) .mark")
        await pg.wait_for_timeout(200)
        prog = await pg.evaluate("() => document.getElementById('prog').textContent")
        res = await pg.evaluate("() => document.getElementById('res').textContent")
        print(f"\nMARCAR: contador='{prog}' | resumen='{res}'")
        nac = await pg.evaluate("() => document.querySelectorAll('li.prod.mal').length")
        print("  marcados en el DOM:", nac)

        # 3) REPORTE: interceptar la descarga
        async with pg.expect_download() as dl:
            await pg.click(".reporte")
        d = await dl.value
        destino = r"D:\Escritorio\MARKETMAX\tests\revision\reporte_prueba.txt"
        await d.save_as(destino)
        print(f"\nREPORTE descargado: {d.suggested_filename}")

        # 4) clic en nombre selecciona y llena el buscador
        await pg.click("section[data-sid=jumbo] li.prod:nth-child(3) .nom")
        v = await pg.evaluate("() => document.getElementById('q').value")
        sel = await pg.evaluate("() => window.getSelection().toString()")
        print(f"\nCLIC NOMBRE: coincide={v.strip()==sel.strip()} | '{v[:50]}'")

        await pg.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\61_archivo2.png",
                            clip={"x":0,"y":0,"width":1150,"height":760})
        print("\nerrores JS finales:", len(errs), errs[:3])
        await b.close()

asyncio.run(main())
