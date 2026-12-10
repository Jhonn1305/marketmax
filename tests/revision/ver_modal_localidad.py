# -*- coding: utf-8 -*-
r"""Ver el modal de localidad en el navegador."""
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    nav = p.chromium.launch()
    pg = nav.new_page(viewport={"width": 1400, "height": 900})
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)

    # Primera visita: sin localidad guardada
    pg.goto("http://127.0.0.1:3000/", wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(3500)

    print("=== ¿se abrio el modal? ===")
    modal = pg.query_selector("#localidad-modal")
    print(f"   modal visible: {modal.is_visible() if modal else 'no existe'}")

    if modal and modal.is_visible():
        opciones = pg.query_selector_all("#localidad-select option")
        print(f"   {len(opciones)} localidades en el select")
        for o in opciones[:5]:
            print(f"      · {o.inner_text()}")

        detalle = pg.query_selector("#localidad-detalle")
        print(f"\n   detalle por defecto: {' '.join(detalle.inner_text().split())[:150]}")

        # elegir Godoy Cruz
        pg.select_option("#localidad-select", "Godoy Cruz")
        pg.wait_for_timeout(2000)
        print(f"\n   detalle con Godoy Cruz: {' '.join(detalle.inner_text().split())[:150]}")

        pg.evaluate("() => { document.querySelectorAll('.modal-header').forEach(m => m.style.display='none'); }")
        pg.wait_for_timeout(300)
        pg.query_selector("#localidad-modal").screenshot(
            path="D:/Escritorio/MARKETMAX/tests/revision/modal_localidad.png")

        # guardar
        pg.click("button:has-text('Guardar')")
        pg.wait_for_timeout(1500)
        print(f"\n   modal despues de guardar: {pg.query_selector('#localidad-modal').is_visible()}")
        btn = pg.query_selector("#btn-localidad")
        print(f"   boton ahora dice: {btn.inner_text() if btn else '?'}")

    print()
    print("errores JS:", errores[:5] if errores else "ninguno")
    nav.close()
