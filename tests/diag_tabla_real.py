"""Lee la tabla REAL que se dibuja: nombres, precios y la columna diferencia."""
from pathlib import Path

from playwright.sync_api import sync_playwright

HTML = Path(r"D:\Escritorio\Workstation\MARKETMAX\dist\paquete\MarketMax.html")

with sync_playwright() as pw:
    br = pw.chromium.launch()
    pg = br.new_page(viewport={"width": 1500, "height": 1100})
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
    pg.goto(HTML.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(3500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
    pg.wait_for_timeout(1200)

    info = pg.evaluate("""() => {
        const tablas = Array.from(document.querySelectorAll('table'));
        const t = tablas.map(tb => ({id: tb.id, clase: tb.className,
            filas: tb.querySelectorAll('tbody tr').length})).filter(x => x.filas > 0);
        return {tablas: t,
                filas_total: document.querySelectorAll('tbody tr').length};
    }""")
    print("tablas con filas:", info)

    filas = pg.evaluate("""() => {
        const tb = Array.from(document.querySelectorAll('tbody')).find(x => x.querySelectorAll('tr').length);
        if (!tb) return [];
        return Array.from(tb.querySelectorAll('tr')).slice(0, 6).map(tr =>
            (tr.innerText || '').replace(/\\s+/g, ' ').trim().slice(0, 140));
    }""")
    print("\n=== primeras filas dibujadas ===")
    for f in filas:
        print("   ", f)

    print("\nerrores JS:", err[:3])
    br.close()

    # captura para mirar la pantalla
    pg2 = None
