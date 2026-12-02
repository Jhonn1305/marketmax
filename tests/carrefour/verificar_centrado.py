"""Verificar el centrado de las letras en los cuadritos de la leyenda.

Se mide la posicion REAL del texto dentro del cuadrito: la distancia desde el
centro del texto al centro del cuadro tiene que ser ~0 en ambos ejes.
"""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

AQUI = Path(__file__).resolve().parent
API = "http://127.0.0.1:3000"


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1700, "height": 1050})
        await pg.goto(API + "/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(2500)
        await pg.evaluate("() => { const m=document.querySelector('#auth-modal'); if(m) m.close(); }")
        await pg.wait_for_timeout(500)

        # Geometria de cada muestra
        datos = await pg.evaluate("""() => {
            const out = [];
            for (const el of document.querySelectorAll('.leyenda .muestra')) {
                const r = el.getBoundingClientRect();
                const cs = getComputedStyle(el);
                // rango del texto para saber donde cae la letra
                let tx = null, ty = null;
                if (el.firstChild && el.firstChild.nodeType === 3) {
                    const rg = document.createRange();
                    rg.selectNodeContents(el);
                    const rr = rg.getBoundingClientRect();
                    tx = rr.left + rr.width / 2;
                    ty = rr.top + rr.height / 2;
                }
                out.push({
                    texto: el.textContent,
                    caja: {w: Math.round(r.width), h: Math.round(r.height)},
                    centroCaja: {x: Math.round(r.left + r.width/2), y: Math.round(r.top + r.height/2)},
                    centroTexto: tx != null ? {x: Math.round(tx), y: Math.round(ty)} : null,
                    display: cs.display, lineHeight: cs.lineHeight,
                    align: cs.alignItems, justify: cs.justifyContent,
                });
            }
            return out;
        }""")

        print("=== cuadritos de la leyenda ===")
        for d in datos:
            caja, txt = d["centroCaja"], d["centroTexto"]
            if txt:
                dx, dy = txt["x"] - caja["x"], txt["y"] - caja["y"]
                ok = "OK " if abs(dx) <= 1 and abs(dy) <= 1 else "DESC"
            else:
                dx = dy = None
                ok = "?"
            print(f"  [{ok}] '{d['texto']}'  caja={d['caja']}  "
                  f"desvio=({dx},{dy}) px  display={d['display']}")
        await pg.screenshot(path=str(AQUI / "4_leyenda.png"), clip={"x": 0, "y": 270, "width": 800, "height": 60})
        print(f"\ncaptura: {AQUI / '4_leyenda.png'}")
        await b.close()


asyncio.run(main())
