"""El visor regenerado abre, marca y exporta."""
from pathlib import Path

from playwright.sync_api import sync_playwright

H = Path(r"D:\Escritorio\Herramientas Marketmax\Revisar productos invalidos MarketMax.html")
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
    pg = br.new_page(viewport={"width": 1400, "height": 900})
    err = []
    pg.on("pageerror", lambda e: err.append(str(e)))
    pg.goto(H.as_uri(), wait_until="domcontentloaded")
    pg.wait_for_timeout(800)

    sub = pg.evaluate("() => document.querySelector('.sub').innerText")
    print("encabezado:", sub[:160])

    check("dice la fecha de HOY (14/12)", "14/12/2026" in sub, sub[:80])
    check("dice cuántos productos", "42,076" in sub or "42076" in sub, sub[:120])

    grupos = pg.evaluate("""() => Array.from(document.querySelectorAll('.panel'))
        .map(p => ({g: p.dataset.grupo,
                    t: p.querySelector('h3').innerText.split('\\n')[0].trim(),
                    n: p.querySelectorAll('.prod').length}))""")
    print("\ngrupos:")
    for g in grupos:
        print(f"   {g['n']:6,}  {g['t']}")
    check("hay grupos con productos", len(grupos) > 0, len(grupos))
    check("el grupo de nombres (EAN cruzados) existe",
          any(g["g"] == "nombres" for g in grupos), str([g["g"] for g in grupos]))

    # El botón "Es el mismo" tiene que estar SOLO en el grupo de nombres.
    botones = pg.evaluate("""() => ({
        en_nombres: document.querySelectorAll(
            '[data-grupo="nombres"] button.mismo').length,
        en_total: document.querySelectorAll('button.mismo').length,
    })""")
    print("botones 'Es el mismo':", botones)
    check("hay botón 'Es el mismo' en el grupo de nombres",
          botones["en_nombres"] > 0, str(botones))
    check("y sólo en ese grupo",
          botones["en_nombres"] == botones["en_total"], str(botones))

    if botones["en_nombres"]:
        btn = pg.locator('[data-grupo="nombres"] button.mismo').first
        btn.click()
        pg.wait_for_timeout(300)
        g = pg.evaluate("() => localStorage.getItem('mm_invalidos')")
        print("tras 'Es el mismo':", g)
        check("'Es el mismo' guarda veredicto", g and "mismo" in g, str(g))

    # Marcar uno y ver que queda guardado
    pg.locator(".prod").first.locator("button.mal").click()
    pg.wait_for_timeout(300)
    guardado = pg.evaluate("() => localStorage.getItem('mm_invalidos')")
    print("\nguardado tras marcar:", guardado)
    check("marcar guarda el veredicto", guardado and "mal" in guardado, str(guardado))

    cuenta = pg.evaluate("() => document.getElementById('cuenta').innerText")
    check("muestra cuántos marcaste", "1 marcado" in cuenta, cuenta)

    pg.reload(wait_until="domcontentloaded")
    pg.wait_for_timeout(600)
    cuenta2 = pg.evaluate("() => document.getElementById('cuenta').innerText")
    check("el marcado sobrevive a recargar", "1 marcado" in cuenta2, cuenta2)

    check("sin errores de JS", not err, str(err[:2]))
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
