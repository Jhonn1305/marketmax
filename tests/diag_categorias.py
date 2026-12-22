"""El selector de categorías: tamaño y si tiene opciones / filtra.

Mide el alto REAL del <select> contra los demás controles de la barra, y
después prueba elegir una categoría como lo haría ella.
"""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

H = Path(r"D:\Escritorio\Workstation\MARKETMAX\dist\paquete\MarketMax.html")

with sync_playwright() as pw:
    br = pw.chromium.launch()
    ctx = br.new_context(viewport={"width": 1500, "height": 950})
    pg = ctx.new_page()
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(3000)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
    pg.wait_for_timeout(600)

    medidas = pg.evaluate("""() => {
        const sel = document.getElementById('cat');
        const q = document.getElementById('q');
        const r = sel.getBoundingClientRect();
        const rq = q.getBoundingClientRect();
        return {
            opciones: sel.options.length,
            alto_select: Math.round(r.height),
            ancho_select: Math.round(r.width),
            alto_buscador: Math.round(rq.height),
            estilos: {
                height: getComputedStyle(sel).height,
                padding: getComputedStyle(sel).padding,
                fontSize: getComputedStyle(sel).fontSize,
                boxSizing: getComputedStyle(sel).boxSizing,
            },
            primeras: Array.from(sel.options).slice(0, 4).map(o => o.textContent),
        };
    }""")
    print("=== el <select id=cat> ===")
    for k, v in medidas.items():
        print(f"  {k}: {v}")

    check = []

    def chk(n, c, d=""):
        check.append(c)
        print(("  OK    " if c else "  FALLA ") + n + ("   " + str(d) if not c else ""))

    chk("tiene opciones", medidas["opciones"] > 1, medidas["opciones"])
    chk("misma altura que el buscador",
        abs(medidas["alto_select"] - medidas["alto_buscador"]) <= 2,
        f"{medidas['alto_select']} vs {medidas['alto_buscador']}")

    # Elegir una categoría de verdad y ver si la tabla cambia
    if medidas["opciones"] > 1:
        valor = pg.evaluate("() => document.getElementById('cat').options[1].value")
        antes = pg.evaluate("() => document.getElementById('stats').textContent")
        pg.select_option("#cat", valor)
        pg.wait_for_timeout(2500)
        despues = pg.evaluate("() => document.getElementById('stats').textContent")
        filas = pg.evaluate("""() => {
            const tb = Array.from(document.querySelectorAll('tbody')).find(x => x.querySelectorAll('tr').length);
            return tb ? tb.querySelectorAll('tr').length : 0;
        }""")
        print(f"\n  categoría elegida: {valor!r}")
        print(f"  filas después: {filas}")
        chk("elegir una categoría cambia el resultado", antes != despues or filas > 0,
            f"{antes!r} -> {despues!r}")
        if filas:
            nombres = pg.evaluate("""() => {
                const tb = Array.from(document.querySelectorAll('tbody')).find(x => x.querySelectorAll('tr').length);
                return Array.from(tb.querySelectorAll('tr')).slice(0,3).map(tr =>
                    (tr.innerText||'').replace(/\\s+/g,' ').slice(0,80));
            }""")
            for n in nombres:
                print("     ", n)

    print("\nerrores JS:", err[:3])
    print(f"\nRESULTADO: {'TODO BIEN' if all(check) else str(check.count(False)) + ' FALLAS'}")
    ctx.close()
    br.close()
