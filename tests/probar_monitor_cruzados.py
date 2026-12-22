"""El monitor con el panel de EAN cruzados abre y marca."""
from pathlib import Path

from playwright.sync_api import sync_playwright

H = Path(r"D:\Escritorio\Workstation\MARKETMAX\monitor\monitor.html")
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
    pg = br.new_page(viewport={"width": 1400, "height": 950})
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.goto(H.as_uri(), wait_until="domcontentloaded")
    pg.wait_for_timeout(1200)

    h2 = pg.evaluate("""() => Array.from(document.querySelectorAll('h2'))
        .map(h => h.innerText.trim())""")
    print("secciones:", h2)

    check("si el panel está", any("EAN cruzados" in x for x in h2), str(h2))

    filas = pg.evaluate("""() => {
        const t = Array.from(document.querySelectorAll('h2'))
            .find(h => h.innerText.includes('EAN cruzados'));
        if (!t) return 0;
        return document.querySelectorAll('tr[data-ean]').length;
    }""")
    print("productos sospechosos:", filas)
    check("hay productos para revisar", filas > 0, filas)

    if filas:
        pg.locator("tr[data-ean]").first.locator("button.mal").click()
        pg.wait_for_timeout(300)
        g = pg.evaluate("() => localStorage.getItem('mm_ean_cruzado')")
        print("guardado:", g)
        check("marcar guarda", g and "mal" in g, str(g))
        pg.reload(wait_until="domcontentloaded")
        pg.wait_for_timeout(1000)
        sel = pg.evaluate("""() => document.querySelectorAll('button.mk.mal.sel').length""")
        check("el marcado sobrevive a recargar", sel >= 1, sel)

    # El monitor de siempre sigue andando
    check("el intervalo por súper sigue", "espera" in pg.evaluate(
        "() => document.body.innerText").lower())
    check("sin errores de JS", not err, str(err[:2]))
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
