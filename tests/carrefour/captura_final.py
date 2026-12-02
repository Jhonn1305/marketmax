"""Captura la pagina real filtrando filas donde GANA Carrefour.

Asi se ve la paleta nueva en contexto, con las otras filas alrededor.
Tambien verifica que el link de Carrefour sea clickeable y apunte bien.
"""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

OUT = Path(__file__).resolve().parent / "pagina_carrefour.png"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1600, "height": 1100})
        errores = []
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errores.append(f"pageerror: {e}"))

        # Filtrar por Carrefour: destildar los otros
        await pg.goto("http://127.0.0.1:3000/?supers=carrefour", wait_until="networkidle",
                      timeout=90000)
        await pg.wait_for_timeout(3500)

        # Cerrar el modal de login si aparece
        for sel in ("#auth-cerrar", "button:has-text('Cerrar')"):
            try:
                await pg.click(sel, timeout=2500)
                await pg.wait_for_timeout(600)
                break
            except Exception:
                continue

        await pg.screenshot(path=str(OUT))

        filas = await pg.eval_on_selector_all("table tbody tr", "e => e.length")
        cf = await pg.eval_on_selector_all("tr.fila-carrefour", "e => e.length")
        links = await pg.eval_on_selector_all(
            "tr.fila-carrefour .super-link",
            "e => e.slice(0,3).map(a => a.getAttribute('href') || a.dataset.href || 'SIN HREF')")
        print(f"filas: {filas} | filas Carrefour: {cf}")
        print(f"links de Carrefour (muestra): {links}")
        print(f"errores de consola: {len(errores)}")
        for e in errores[:5]:
            print("  ", str(e)[:150])
        await b.close()


asyncio.run(main())
