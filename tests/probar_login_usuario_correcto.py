"""Entrar como juanserra tiene que mostrar juanserra, no raderlycampos."""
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
    pg.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
    pg.wait_for_timeout(400)

    print("botón inicial:", repr(pg.evaluate(
        "() => document.getElementById('auth-btn').textContent.trim()")))
    # El paquete arranca con sesion sembrada (seccion 63: login automatico).
    # Para probar la PANTALLA DE INGRESO se sale primero.
    if "Salir" in pg.evaluate("() => document.getElementById('auth-btn').textContent"):
        pg.evaluate("() => logout()")
        pg.wait_for_timeout(700)

    # 1. Entrar como juanserra
    pg.click("#auth-btn")
    pg.wait_for_timeout(600)
    pg.fill("#auth-user", "juanserra")
    pg.fill("#auth-pass", "x")
    pg.evaluate("() => submitAuth('login')")
    pg.wait_for_timeout(1500)
    btn = pg.evaluate("() => document.getElementById('auth-btn').textContent.trim()")
    print("botón tras entrar como juanserra:", repr(btn))
    check("el botón dice juanserra", "juanserra" in btn, btn)
    check("NO dice raderlycampos", "raderlycampos" not in btn, btn)

    # 2. Salir y entrar como raderlycampos
    pg.evaluate("() => logout()")
    pg.wait_for_timeout(1200)
    pg.click("#auth-btn")
    pg.wait_for_timeout(600)
    pg.fill("#auth-user", "raderlycampos")
    pg.fill("#auth-pass", "x")
    pg.evaluate("() => submitAuth('login')")
    pg.wait_for_timeout(1500)
    btn2 = pg.evaluate("() => document.getElementById('auth-btn').textContent.trim()")
    print("botón tras entrar como raderlycampos:", repr(btn2))
    check("el botón dice raderlycampos", "raderlycampos" in btn2, btn2)

    # 3. Un usuario que no está en el paquete: avisa, no entra como otro
    pg.evaluate("() => logout()")
    pg.wait_for_timeout(1200)
    pg.click("#auth-btn")
    pg.wait_for_timeout(600)
    pg.fill("#auth-user", "noexiste")
    pg.fill("#auth-pass", "x")
    pg.evaluate("() => submitAuth('login')")
    pg.wait_for_timeout(1200)
    msg = pg.evaluate("""() => {
        const m = document.getElementById('auth-modal');
        const out = document.getElementById('auth-msg');
        return {abierto: m && m.open, msg: out ? out.textContent : ''};
    }""")
    print("con usuario inexistente:", msg)
    check("avisa que no está en el paquete",
          "no viene en este paquete" in msg["msg"], msg)
    btn3 = pg.evaluate("() => document.getElementById('auth-btn').textContent.trim()")
    check("NO quedó logueado como otro", "Salir" not in btn3, btn3)

    check("sin errores de JS", not err, str(err[:2]))
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
