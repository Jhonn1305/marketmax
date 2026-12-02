"""Verificar que TODAS las etiquetas de descuento en pantalla usen X%Dto.

Recorre la tabla real, junta las etiquetas visibles y comprueba el formato.
Las condicionales (2x1, 3x2, 70% 2da, 1 Pago N%) se listan aparte porque no
son un porcentaje de la unidad y se muestran tal cual a proposito.
"""
import asyncio
import re
from pathlib import Path

from playwright.async_api import async_playwright

API = "http://127.0.0.1:3000"


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1700, "height": 1100})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        await pg.goto(API + "/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(3000)
        await pg.evaluate("() => { const m=document.querySelector('#auth-modal'); if(m) m.close(); }")
        await pg.wait_for_timeout(800)

        # Recorrer varias paginas para juntar etiquetas de los 4 supers
        todas = set()
        por_super = {}
        for pagina in range(1, 5):
            await pg.evaluate("(n) => irPagina(n)", pagina - 1)
            await pg.wait_for_timeout(2200)
            etqs = await pg.evaluate("""() => {
                const out = [];
                for (const tr of document.querySelectorAll('#rows tr')) {
                    const et = tr.querySelector('.etq-dto');
                    const badge = tr.querySelector('.super-link, .badge-super, .winner');
                    if (et) out.push({texto: et.innerText.trim(),
                                      titulo: et.getAttribute('title') || ''});
                }
                return out;
            }""")
            for e in etqs:
                todas.add(e["texto"])
                tipo = "condicional" if "condicional" in e["titulo"].lower() else "directo"
                por_super.setdefault(tipo, set()).add(e["texto"])

        print(f"=== etiquetas encontradas en 4 paginas: {len(todas)} distintas ===")
        directos = sorted(t for t in por_super.get("directo", set()))
        condic = sorted(t for t in por_super.get("condicional", set()))

        print(f"\n  DIRECTOS ({len(directos)}): tienen que terminar en %Dto")
        malos = []
        for t in directos:
            ok = bool(re.match(r"^\d+(?:[.,]\d+)?%Dto$", t))
            if not ok:
                malos.append(t)
            print(f"    [{'OK ' if ok else 'MAL'}] {t}")
        print(f"  -> {len(malos)} mal formateados")

        print(f"\n  CONDICIONALES ({len(condic)}): se muestran tal cual (no son % de la unidad)")
        for t in condic:
            print(f"    {t}")

        print(f"\nerrores de consola: {len(errores)}")
        for e in errores[:3]:
            print("  ", str(e)[:130])
        await b.close()


asyncio.run(main())
