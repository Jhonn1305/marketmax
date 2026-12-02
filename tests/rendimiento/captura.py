"""Captura la pagina principal para verificar que se ve bien tras el cambio."""
import asyncio
import sys
from pathlib import Path

from playwright.async_api import async_playwright

OUT = Path(__file__).resolve().parent.parent.parent / "tests" / "rendimiento" / "captura.png"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1500, "height": 1000})
        errores = []
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errores.append(f"pageerror: {e}"))
        await pg.goto("http://127.0.0.1:3000/", wait_until="networkidle", timeout=60000)
        await pg.wait_for_timeout(3000)
        await pg.screenshot(path=str(OUT), full_page=False)
        # contar filas y ver si trae productos
        filas = await pg.eval_on_selector_all(
            "table tbody tr", "els => els.length")
        print(f"filas en la tabla: {filas}")
        print(f"errores de consola: {len(errores)}")
        for e in errores[:5]:
            print("  ", e[:150])
        await b.close()


asyncio.run(main())
