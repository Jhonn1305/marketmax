"""Seccion 75: renombrar listas del inventario (en el paquete, file://)."""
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
    ctx = br.new_context(viewport={"width": 1400, "height": 900})
    pg = ctx.new_page()
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.on("dialog", lambda d: d.accept())
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(1500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")

    # Preparar: una lista "Prueba" con un producto
    ean = pg.evaluate("""() => { const d = JSON.parse(document.getElementById('mm-datos').textContent);
        return d.productos[0].ean; }""")
    pg.evaluate("""(ean) => {
        const f = JSON.parse(localStorage.getItem('mm_local_favoritos') || '{}');
        f[ean] = 'Prueba';
        localStorage.setItem('mm_local_favoritos', JSON.stringify(f));
        localStorage.setItem('marketmax_listas_vacias', JSON.stringify(['Prueba']));
    }""", ean)
    pg.evaluate("() => setPestana('inventario')")
    pg.wait_for_timeout(900)
    pg.evaluate("() => elegirLista('Prueba')")
    pg.wait_for_timeout(700)

    existe = pg.evaluate("() => !!Array.from(document.querySelectorAll('#inv-listas-botones .inv-lista-btn')).find(b => b.textContent.includes('Prueba'))")
    check("la lista Prueba aparece", existe)

    # renombrar via la funcion (window.prompt devuelve el valor de prompt)
    pg.evaluate("() => { window.prompt = () => 'Renombrada'; }")
    pg.evaluate("() => renombrarLista('Prueba')")
    pg.wait_for_timeout(900)

    favs = pg.evaluate("() => JSON.parse(localStorage.getItem('mm_local_favoritos') || '{}')")
    check("los productos quedaron en la lista nueva", any(v == 'Renombrada' for v in favs.values()), favs)
    check("la lista vieja ya no esta", not any(v == 'Prueba' for v in favs.values()), favs)
    textos = pg.evaluate("() => document.getElementById('inv-listas-botones').textContent")
    check("se ve el nombre nuevo", "Renombrada" in textos, textos)
    check("no se ve el viejo", "Prueba" not in textos, textos)

    # Favoritos no se renombra
    pg.evaluate("() => renombrarLista('Favoritos')")
    pg.wait_for_timeout(300)
    check("Favoritos no se renombra",
          any(v == 'Renombrada' for v in pg.evaluate("() => JSON.parse(localStorage.getItem('mm_local_favoritos') || '{}')").values()))

    check("sin errores de JS", not err, err[:2])
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
