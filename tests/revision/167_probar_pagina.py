"""Abre la pagina, captura los errores de consola y cuenta las filas pintadas."""
import asyncio

URL = "http://127.0.0.1:3000/"


async def main():
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page()
        errores = []
        pg.on("console", lambda m: errores.append(f"[{m.type}] {m.text}")
              if m.type in ("error", "warning") else None)
        pg.on("pageerror", lambda e: errores.append(f"[pageerror] {e}"))

        await pg.goto(URL, wait_until="domcontentloaded", timeout=60000)
        await pg.wait_for_timeout(6000)

        filas = await pg.evaluate(
            "() => document.querySelectorAll('table tbody tr').length")
        tds = await pg.evaluate(
            "() => document.querySelectorAll('table tbody tr td').length")
        bodytxt = await pg.evaluate(
            "() => (document.body.innerText || '').slice(0, 200)")

        print(f"filas en la tabla : {filas}")
        print(f"celdas            : {tds}")
        print(f"primeros 200 chars: {bodytxt[:200]!r}")
        print("\nerrores de consola:")
        if not errores:
            print("  (ninguno)")
        for e in errores[:15]:
            print(f"  {e[:200]}")

        await b.close()


asyncio.run(main())
