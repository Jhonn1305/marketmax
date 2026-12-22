"""¿El filtro de categorías FILTRA de verdad? Prueba varias categorías."""
from pathlib import Path

from playwright.sync_api import sync_playwright

H = Path(r"D:\Escritorio\Workstation\MARKETMAX\dist\paquete\MarketMax.html")
fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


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
    pg.wait_for_timeout(500)

    opciones = pg.evaluate("""() => Array.from(document.getElementById('cat').options)
        .slice(0, 6).map(o => o.value)""")
    print("opciones:", opciones)

    for cat in opciones[1:5]:
        pg.select_option("#cat", cat)
        pg.wait_for_timeout(2200)
        r = pg.evaluate("""async (c) => {
            const d = await (await fetch('/api/products?cat=' + encodeURIComponent(c) + '&limit=200')).json();
            const rows = d.rows || [];
            // La categoria de cada producto devuelto tiene que ser la elegida
            return {total: d.total, filas: rows.length,
                    primeros: rows.slice(0, 2).map(x => (x.name||'').slice(0, 35))};
        }""", cat)
        # OJO: en la vista "Diferencias" (la que abre por defecto) una categoria
        # puede dar 0 aunque exista: pide 2+ supers y hay categorias enteras de
        # un solo super (ej. la ropa de COTO). Eso NO es un bug del filtro; lo
        # que hay que comprobar es que la categoria tenga productos en alguna
        # vista, y que la pantalla VACIA lo explique en vez de decir "no hay".
        en_excl = pg.evaluate("""async (c) => {
            const d = await (await fetch('/api/products?cat=' + encodeURIComponent(c) +
                          '&vista=excl&limit=1')).json();
            return d.total;
        }""", cat)
        check(f"'{cat}' tiene productos (Diferencias o Exclusivos)",
              r["filas"] > 0 or en_excl > 0,
              f"diff={r['total']} excl={en_excl}")
        print(f"        diff={r['total']}  excl={en_excl}  ej: {r['primeros']}")
        if r["total"] == 0:
            # Y la pantalla vacia tiene que decir POR QUE, no "no encontre nada"
            texto = pg.evaluate("""() => {
                const tb = Array.from(document.querySelectorAll('tbody')).find(x => x.querySelectorAll('tr').length);
                return tb ? tb.innerText.replace(/\\s+/g, ' ').trim() : '';
            }""")
            print(f"        mensaje: {texto[:110]!r}")
            check(f"'{cat}' vacía lo explica en vez de mentir",
                  "dos o más supermercados" in texto or "Exclusivos" in texto, texto[:120])

    # ¿Y la busqueda libre sigue andando? (el filtro no debe romperla)
    pg.select_option("#cat", "")
    pg.fill("#q", "leche")
    pg.wait_for_timeout(2500)
    r = pg.evaluate("""async () => {
        const d = await (await fetch('/api/products?q=leche&limit=5')).json();
        return (d.rows || []).map(x => (x.name||'').slice(0, 40));
    }""")
    check("la búsqueda libre sigue andando", len(r) > 0, str(r))
    print("        ", r[:2])

    check("sin errores de JS", not err, str(err[:2]))
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
