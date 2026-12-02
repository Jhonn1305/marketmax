"""Renderiza las 3 paletas viables para verlas con los ojos, no solo por número.

Muestra una fila real de la tabla con el nombre del producto, la marca, el
precio y el botón de Carrefour, para cada candidata.
"""
import asyncio
from pathlib import Path

from playwright.async_api import async_playwright

OUT = Path(__file__).resolve().parent / "paletas.png"

CANDIDATAS = [
    ("A (tu idea): azul oscuro + letras rojas + realce blanco",
     {"bg": "#0d3a6b", "texto": "#ffffff", "nombre": "#ff5a5a", "realce": "#ffffff",
      "barra": "#e0001b", "btn_bg": "#ffffff", "btn_tx": "#e0001b"}),
    ("B: azul oscuro + letras blancas + realce rojo",
     {"bg": "#0d3a6b", "texto": "#ffffff", "nombre": "#ffffff", "realce": "#e0001b",
      "barra": "#e0001b", "btn_bg": "#ffffff", "btn_tx": "#e0001b"}),
    ("C: azul muy oscuro + letras blancas + realce azul brillante",
     {"bg": "#08243f", "texto": "#ffffff", "nombre": "#ffffff", "realce": "#1c6fb8",
      "barra": "#e0001b", "btn_bg": "#ffffff", "btn_tx": "#0057a0"}),
    ("E: blanco + letras azul + realce rojo suave",
     {"bg": "#ffffff", "texto": "#00427a", "nombre": "#00427a", "realce": "#ffd6d9",
      "barra": "#e0001b", "btn_bg": "#e6eefa", "btn_tx": "#0d3559"}),
    ("ACTUAL: celeste claro + letras azul + resaltado casi invisible",
     {"bg": "#e6eefa", "texto": "#0d3559", "nombre": "#0d3559", "realce": "#dbe6f5",
      "barra": "#2f6ea8", "btn_bg": "#e6eefa", "btn_tx": "#0d3559"}),
]


def fila_html(nombre_paleta, c):
    return f"""
    <div style="margin-bottom:6px;font:12px system-ui;color:#444">{nombre_paleta}</div>
    <table style="border-collapse:collapse;width:1180px;margin-bottom:26px;
                  font:14px system-ui">
      <tr>
        <td style="width:34px;background:#fff;box-shadow:inset 6px 0 0 {c['barra']}"></td>
        <td style="background:{c['bg']};padding:9px 12px;
                   text-shadow:-1px -1px 0 {c['realce']},1px -1px 0 {c['realce']},
                               -1px 1px 0 {c['realce']},1px 1px 0 {c['realce']},
                               0 -2px 0 {c['realce']},0 2px 0 {c['realce']},
                               -2px 0 0 {c['realce']},2px 0 0 {c['realce']};">
          <strong style="color:{c['nombre']}">Hermético Plástico Rosa Flor Sanremo</strong><br>
          <small style="color:{c['nombre']};font-weight:700">• SANREMO</small>
        </td>
        <td style="background:{c['bg']};padding:9px 12px;text-align:right;
                   color:{c['texto']};white-space:nowrap">
          <b>$ 1.750</b>
          <span style="background:{c['btn_tx']};color:#fff;padding:1px 6px;
                       border-radius:4px;font-size:11px">-30%</span>
        </td>
        <td style="background:{c['bg']};padding:9px 12px;text-align:center">
          <span style="background:{c['btn_bg']};color:{c['btn_tx']};
                       border:1px solid {c['btn_tx']};padding:4px 12px;
                       border-radius:5px;font-weight:700;font-size:12px">Carrefour</span>
        </td>
        <td style="background:{c['bg']};padding:9px 12px;text-align:center;
                   color:{c['texto']}">-65%</td>
      </tr>
    </table>"""


async def main():
    cuerpo = "".join(fila_html(n, c) for n, c in CANDIDATAS)
    html = f"""<!doctype html><html><head><meta charset="utf-8">
      <style>body{{margin:18px;background:#f7f7f7}}</style></head>
      <body>{cuerpo}</body></html>"""
    async with async_playwright() as p:
        b = await p.chromium.launch()
        pg = await b.new_page(viewport={"width": 1240, "height": 900})
        await pg.set_content(html)
        await pg.wait_for_timeout(500)
        await pg.screenshot(path=str(OUT), full_page=True)
        await b.close()
    print(f"guardado {OUT}")


asyncio.run(main())
