"""Un navegador que YA tiene 'undefined' guardado tiene que recuperarse solo."""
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
    # Se simula el estado roto que dejaba el bug
    pg.add_init_script("""
        try {
            localStorage.setItem('marketmax_localidad', 'Mendoza Capital');
            localStorage.setItem('marketmax_user', 'undefined');
            localStorage.setItem('marketmax_token', 'undefined');
        } catch (e) {}
    """)
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(3000)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
    pg.wait_for_timeout(500)

    boton = pg.evaluate("() => document.getElementById('auth-btn').textContent.trim()")
    ls = pg.evaluate("""() => ({
        user: localStorage.getItem('marketmax_user'),
        token: localStorage.getItem('marketmax_token')})""")
    print("botón con 'undefined' guardado:", repr(boton))
    print("después de cargar:", ls)

    check("el botón NO muestra undefined", "undefined" not in boton, boton)
    check("la basura se limpió sola", ls["user"] != "undefined" and ls["token"] != "undefined", str(ls))
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
