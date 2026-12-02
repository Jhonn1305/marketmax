"""Captura la pagina con los 4 supers y verifica que no haya errores."""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

OUT = Path(__file__).resolve().parent / "captura_carrefour.png"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1600, "height": 1050})
        errores = []
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errores.append(f"pageerror: {e}"))
        await pg.goto("http://127.0.0.1:3000/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(3000)

        # cerrar el modal si esta abierto, para ver la tabla
        try:
            await pg.click("#auth-cerrar, button:has-text('Cerrar')", timeout=3000)
            await pg.wait_for_timeout(800)
        except Exception:
            pass

        await pg.screenshot(path=str(OUT))
        filas = await pg.eval_on_selector_all("table tbody tr", "e => e.length")
        cabecera = await pg.eval_on_selector(".metrics, header, h1", "e => e.innerText")
        print(f"filas en la tabla: {filas}")
        print(f"cabecera: {str(cabecera)[:120]}")
        print(f"errores de consola: {len(errores)}")
        for e in errores[:5]:
            print("  ", str(e)[:160])

        # Cuantos productos tienen boton de Carrefour
        n = await pg.eval_on_selector_all(
            ".link-carrefour", "e => e.length")
        print(f"botones/enlaces de Carrefour visibles: {n}")
        await b.close()


asyncio.run(main())
