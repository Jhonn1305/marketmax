import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width":1400,"height":900}, device_scale_factor=4)
        await pg.goto("http://127.0.0.1:3000/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(2500)
        await pg.evaluate("() => { const m=document.querySelector('#auth-modal'); if(m) m.close(); }")
        await pg.wait_for_timeout(400)
        info = await pg.evaluate("""() => [...document.querySelectorAll('.leyenda .muestra')].map(el => {
            const r = el.getBoundingClientRect(); const cs = getComputedStyle(el);
            const rg = document.createRange(); rg.selectNodeContents(el);
            const tr = rg.getBoundingClientRect();
            return {letra: el.textContent, x: Math.round(r.left), y: Math.round(r.top),
                    caja: [Math.round(r.width), Math.round(r.height)],
                    texto: [+tr.width.toFixed(1), +tr.height.toFixed(1)]};})""")
        print("espacio para la letra dentro del borde de 5px (22x16):")
        for x in info:
            luzX = x["caja"][0] - 10 - x["texto"][0]
            luzY = x["caja"][1] - 10 - x["texto"][1]
            print(f"  '{x['letra']}': caja {x['caja']} letra {x['texto']} -> sobra {luzX:.1f}x{luzY:.1f} px")
        if info:
            x0 = min(i["x"] for i in info); y0 = min(i["y"] for i in info)
            await pg.screenshot(path=r"D:\Escritorio\Workstation\MARKETMAX\tests\carrefour\8_leyenda_zoom.png",
                                clip={"x": max(0,x0-30), "y": max(0,y0-10), "width": 560, "height": 40})
            print("captura ok")
        await b.close()

asyncio.run(main())
