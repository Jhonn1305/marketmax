"""Verificar los 5 ajustes de estilo pedidos (bordes finos y botones).

Mide en el navegador real:
  1. El borde de cada cabecera de "Ver mas" es ~0.5px (un cuarto de los 2px).
  2. Los colores de borde: VEA verde, Carrefour rojo, COTO rojo, Jumbo verde.
  3. COTO y Jumbo tienen letras BLANCAS (con delineado).
  4. Los botones "Abrir" tienen el mismo formato que la cabecera.
  5. El centrado de las letras en los cuadritos de la leyenda sigue en 0.
"""
import asyncio
import json
from pathlib import Path

from playwright.async_api import async_playwright

AQUI = Path(__file__).resolve().parent
API = "http://127.0.0.1:3000"

MUESTRA_CSS = ["verde=#3f9a48", "rojo=#e02424 / #e0001b"]


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        pg = await b.new_page(viewport={"width": 1700, "height": 1050})
        errores = []
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await pg.goto(API + "/", wait_until="networkidle", timeout=90000)
        await pg.wait_for_timeout(2500)
        await pg.evaluate("() => { const m=document.querySelector('#auth-modal'); if(m) m.close(); }")
        await pg.wait_for_timeout(500)

        # --- leyenda: bordes y centrado de las letras ---
        leyenda = await pg.evaluate("""() => {
            return [...document.querySelectorAll('.leyenda .muestra')].map(el => {
                const cs = getComputedStyle(el);
                const r = el.getBoundingClientRect();
                let dx = null, dy = null;
                if (el.firstChild && el.firstChild.nodeType === 3) {
                    const rg = document.createRange(); rg.selectNodeContents(el);
                    const rr = rg.getBoundingClientRect();
                    dx = Math.round(rr.left + rr.width/2 - (r.left + r.width/2));
                    dy = Math.round(rr.top + rr.height/2 - (r.top + r.height/2));
                }
                return { letra: el.textContent, color: cs.color, fondo: cs.backgroundColor,
                         bordeAncho: cs.borderTopWidth, bordeColor: cs.borderTopColor,
                         sombra: cs.textShadow, caja: cs.boxShadow, dx, dy };
            });
        }""")
        print("=== LEYENDA (cuadritos) ===")
        for d in leyenda:
            print(f"  '{d['letra']}'  letras={d['color']:<20} fondo={d['fondo']:<20} "
                  f"desvio=({d['dx']},{d['dy']})")
            print(f"      borde={d['caja']}")
            print(f"      sombra={d['sombra']}")

        # --- abrir el "Ver mas" del primer producto con 4 supers ---
        abierto = await pg.evaluate("""async () => {
            const filas = [...document.querySelectorAll('tr.fila-super')];
            for (const f of filas) {
                const btn = f.querySelector('.btn-details');
                if (btn) { btn.click(); return true; }
            }
            return false;
        }""")
        print(f"\nabrio 'Ver mas': {abierto}")
        await pg.wait_for_timeout(1800)

        cab = await pg.evaluate("""() => {
            const ths = [...document.querySelectorAll('#metrics-head th')].slice(1);
            return ths.map(th => {
                const sp = th.querySelector('span');
                if (!sp) return {nombre: th.textContent, sinEstilo: true};
                const cs = getComputedStyle(sp);
                return { nombre: sp.textContent, fondo: cs.backgroundColor, letras: cs.color,
                         bordeAncho: cs.borderTopWidth, bordeColor: cs.borderTopColor,
                         sombra: cs.textShadow, caja: cs.boxShadow, ancho: Math.round(sp.getBoundingClientRect().width) };
            });
        }""")
        print("\n=== CABECERA de 'Ver mas' ===")
        for d in cab:
            if d.get("sinEstilo"):
                print(f"  {d['nombre']}: sin estilo propio"); continue
            print(f"  {d['nombre']:<10} fondo={d['fondo']:<20} letras={d['letras']:<20}")
            print(f"      borde={d['caja']}   ancho={d['ancho']}px")
            print(f"      sombra={d['sombra']}")

        bot = await pg.evaluate("""() => {
            const tds = [...document.querySelectorAll('#metrics-body td[id^="m-link-"]')];
            return tds.map(td => {
                const a = td.querySelector('.link-super');
                if (!a) return {sid: td.id.replace('m-link-',''), texto: td.textContent.trim(), sinBoton: true};
                const cs = getComputedStyle(a);
                return { sid: td.id.replace('m-link-',''), texto: a.textContent.trim(),
                         fondo: cs.backgroundColor, letras: cs.color,
                         bordeAncho: cs.borderTopWidth, bordeColor: cs.borderTopColor, caja: cs.boxShadow,
                         sombra: cs.textShadow };
            });
        }""")
        print("\n=== BOTONES del 'Ver mas' ===")
        for d in bot:
            if d.get("sinBoton"):
                print(f"  {d['sid']:<10} (sin boton: '{d['texto']}')"); continue
            print(f"  {d['sid']:<10} '{d['texto']}' fondo={d['fondo']:<20} letras={d['letras']:<20}")
            print(f"      borde={d['caja']}")
            print(f"      sombra={d['sombra']}")

        # captura recortada del encabezado + fila de links
        caja = await pg.evaluate("""() => {
            const h = document.querySelector('#metrics-head');
            const b = document.querySelector('#metrics-body');
            if (!h || !b) return null;
            const r1 = h.getBoundingClientRect(), r2 = b.getBoundingClientRect();
            return {x: Math.max(0, r1.left - 6), y: Math.max(0, r1.top - 6),
                    width: Math.min(1500, r1.width + 12), height: Math.min(400, r2.bottom - r1.top + 12)};
        }""")
        if caja:
            await pg.screenshot(path=str(AQUI / "5_metricas_turno152.png"), clip=caja)
            print(f"\ncaptura metricas: {AQUI / '5_metricas_turno152.png'}")
        await pg.screenshot(path=str(AQUI / "5_leyenda_turno152.png"),
                            clip={"x": 0, "y": 265, "width": 900, "height": 70})

        print(f"\nerrores de consola: {len(errores)}")
        for e in errores[:10]:
            print("  ", e)
        await b.close()


asyncio.run(main())

