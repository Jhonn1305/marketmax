"""Captura final: los 4 supers juntos, sin modal, para revisar las paletas."""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

OUT = Path(__file__).resolve().parent / "final_4supers.png"


async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1700, "height": 1000})
        errores = []
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errores.append(f"pageerror: {e}"))
        await pg.goto("http://127.0.0.1:3000/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(3000)
        # cerrar el modal por JS (no por click, que puede fallar por overlay)
        await pg.evaluate("""() => {
            const m = document.querySelector('#auth-modal, #modal-auth, .modal');
            if (m) m.style.display = 'none';
            const btn = [...document.querySelectorAll('button')]
                .find(b => b.innerText.trim() === 'Cerrar');
            if (btn) btn.click();
        }""")
        await pg.wait_for_timeout(1200)
        await pg.screenshot(path=str(OUT))
        filas = await pg.eval_on_selector_all("table tbody tr", "e => e.length")
        print(f"filas: {filas} | errores: {len(errores)}")
        for e in errores[:3]:
            print("  ", str(e)[:120])
        await b.close()


asyncio.run(main())
