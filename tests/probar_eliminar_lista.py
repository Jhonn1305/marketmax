"""Seccion 78: botones de renombrar/eliminar la lista actual en la cabecera."""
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

    # Preparar lista "Prueba" con un producto
    ean = pg.evaluate("""() => JSON.parse(document.getElementById('mm-datos').textContent).productos[0].ean""")
    pg.evaluate("""(ean) => {
        const f = JSON.parse(localStorage.getItem('mm_local_favoritos') || '{}');
        f[ean] = 'Prueba';
        localStorage.setItem('mm_local_favoritos', JSON.stringify(f));
        localStorage.setItem('marketmax_listas_vacias', JSON.stringify(['Prueba', 'Vacia']));
    }""", ean)
    pg.evaluate("() => setPestana('inventario')")
    pg.wait_for_timeout(900)
    pg.evaluate("() => elegirLista('Prueba')")
    pg.wait_for_timeout(700)

    # 1. Los botones estan en la cabecera, junto a Respaldo
    cab = pg.evaluate("() => Array.from(document.querySelectorAll('.inv-cabecera button')).map(b => b.textContent.trim())")
    check("boton Renombrar en la cabecera", any('Renombrar' in c for c in cab), cab)
    check("boton Eliminar en la cabecera", any('Eliminar' in c for c in cab), cab)
    # El antiguo icono por lista ya no esta
    per = pg.evaluate("() => document.querySelectorAll('.inv-lista-renombrar').length")
    check("no queda el icono por lista", per == 0, per)

    # 2. Renombrar desde la cabecera
    pg.evaluate("() => { window.prompt = () => 'Renombrada'; }")
    pg.evaluate("() => document.getElementById('btn-renombrar-lista').click()")
    pg.wait_for_timeout(900)
    favs = pg.evaluate("() => JSON.parse(localStorage.getItem('mm_local_favoritos') || '{}')")
    check("renombro la lista actual", any(v == 'Renombrada' for v in favs.values()), favs)

    # 3. Eliminar: abre la ventana de confirmacion (no borra hasta confirmar)
    pg.evaluate("() => document.getElementById('btn-eliminar-lista').click()")
    pg.wait_for_timeout(400)
    abierta = pg.evaluate("() => document.getElementById('confirmar-eliminar-lista-modal').open")
    check("se abre la ventana de confirmacion", abierta)
    txt = pg.evaluate("() => document.getElementById('eliminar-lista-texto').textContent")
    check("la ventana dice el nombre", "Renombrada" in txt, txt)

    # 4. Cancelar: no borra
    pg.evaluate("() => cerrarConfirmarEliminarLista()")
    pg.wait_for_timeout(300)
    check("cancelar no borra", any(v == 'Renombrada' for v in pg.evaluate(
        "() => JSON.parse(localStorage.getItem('mm_local_favoritos') || '{}')").values()))

    # 5. Confirmar: borra
    pg.evaluate("() => document.getElementById('btn-eliminar-lista').click()")
    pg.wait_for_timeout(300)
    pg.evaluate("() => confirmarEliminarLista()")
    pg.wait_for_timeout(900)
    favs2 = pg.evaluate("() => JSON.parse(localStorage.getItem('mm_local_favoritos') || '{}')")
    check("confirmar elimina los productos de la lista",
          not any(v == 'Renombrada' for v in favs2.values()), favs2)
    textos = pg.evaluate("() => document.getElementById('inv-listas-botones').textContent")
    check("la lista ya no aparece", "Renombrada" not in textos, textos)
    check("se vuelve a Favoritos", pg.evaluate("() => listaActual") == 'Favoritos')

    # 6. Favoritos no se puede eliminar
    pg.evaluate("() => elegirLista('Favoritos')")
    pg.wait_for_timeout(400)
    pg.evaluate("() => pedirEliminarLista()")
    pg.wait_for_timeout(300)
    check("Favoritos no abre la ventana", not pg.evaluate(
        "() => document.getElementById('confirmar-eliminar-lista-modal').open"))

    check("sin errores de JS", not err, err[:2])
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
