# -*- coding: utf-8 -*-
r"""Ver en el navegador que la pagina muestre la fecha por super."""
import sys

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:3000/"

with sync_playwright() as p:
    navegador = p.chromium.launch()
    pagina = navegador.new_page()
    errores = []
    pagina.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    pagina.on("pageerror", lambda e: errores.append(str(e)))

    pagina.goto(URL, wait_until="networkidle", timeout=60000)
    pagina.wait_for_timeout(2500)

    print("=== chips de supermercado en pantalla ===")
    chips = pagina.query_selector_all(".chip-super")
    print(f"   {len(chips)} chips")
    for c in chips:
        texto = " ".join(c.inner_text().split())
        fecha = c.query_selector(".chip-fecha")
        clase = fecha.get_attribute("class") if fecha else "(sin fecha)"
        color = ""
        if fecha:
            color = fecha.evaluate("e => getComputedStyle(e).backgroundColor")
        print(f"   {texto:32} | {clase:22} | fondo={color}")

    print()
    print("=== errores de consola ===")
    if errores:
        for e in errores[:8]:
            print(f"   {e[:150]}")
    else:
        print("   ninguno")

    pagina.screenshot(path="D:/Escritorio/MARKETMAX/tests/revision/fechas_chips.png",
                      clip={"x": 0, "y": 0, "width": 1280, "height": 400})
    print()
    print("captura: tests/revision/fechas_chips.png")
    navegador.close()
