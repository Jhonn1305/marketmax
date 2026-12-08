"""Cantidades grandes: que la promo se aplique por grupos completos."""
import asyncio
import sys

sys.stdout.reconfigure(encoding="utf-8")


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        await pg.goto("http://127.0.0.1:3000/", wait_until="domcontentloaded",
                      timeout=60000)
        await pg.wait_for_timeout(4000)
        r = await pg.evaluate("""() => {
            const out = [];
            for (const [etq, cant] of [['3x2',6], ['70% 2da',4], ['2x1',4],
                                       ['3x2',9], ['4x3',7]]) {
                const e = evaluarPromo(etq, cant, 1000);
                out.push({etq, cant,
                          pct: Math.round(e.descuento * 1000) / 10,
                          paga: Math.round((1 - e.descuento) * cant * 1000)});
            }
            return out;
        }""")
        for x in r:
            print(f"  {x['etq']:<10} x{x['cant']} -> {x['pct']:>5}% desc"
                  f"   paga ${x['paga']}")
        await b.close()


asyncio.run(main())
