"""¿Qué devuelve la vista diff DENTRO del .html (adaptador local)?"""
import json
from pathlib import Path

from playwright.sync_api import sync_playwright

HTML = Path(r"D:\Escritorio\Workstation\MARKETMAX\dist\paquete\MarketMax.html")

with sync_playwright() as pw:
    br = pw.chromium.launch()
    pg = br.new_page(viewport={"width": 1400, "height": 1000})
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
    pg.goto(HTML.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")

    for vista in ("diff", "tie", "excl"):
        d = pg.evaluate(
            "async (v) => await (await fetch('/api/products?vista=' + v + '&limit=5')).json()",
            vista)
        rows = d.get("rows") or []
        print(f"\n=== vista {vista} ===  total={d.get('total')} filas={len(rows)}")
        for r in rows[:3]:
            p = {k: round(v["price"]) for k, v in (r.get("prices") or {}).items()
                 if v.get("available") == 1 and v.get("price")}
            print(f"   {r.get('ean')}  {p}  dif={r.get('dif')}")

    # Orden REAL de la tabla al abrir (sin tocar vista): la primera fila
    primero = pg.evaluate("""() => {
        const filas = Array.from(document.querySelectorAll('#tbody tr'));
        return filas.slice(0, 5).map(tr => ({
            texto: (tr.textContent || '').replace(/\\s+/g, ' ').trim().slice(0, 90),
        }));
    }""")
    print("\n=== primeras filas DIBUJADAS ===")
    for f in primero:
        print("   ", f["texto"])

    boton = pg.evaluate("""() => {
        const b = document.querySelector('[data-vista="diff"]');
        return b ? {activo: b.classList.contains('activo') || b.classList.contains('active'),
                    clases: b.className} : null;
    }""")
    print("\n  boton Diferencias:", boton)
    print("  errores JS:", err[:2])
    br.close()
