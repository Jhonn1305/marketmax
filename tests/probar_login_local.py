"""El login por la INTERFAZ: escribir usuario y clave y ver el botón."""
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
    # El paquete arranca CON sesion sembrada (seccion 63: siembra en file://).
    # Este test trata de la PANTALLA DE INGRESO, asi que se arranca sin sesion
    # (como hizo un navegador con la version anterior, o tras "Salir").
    pg.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
    pg.goto(H.as_uri(), wait_until="networkidle")
    pg.wait_for_timeout(2500)
    pg.evaluate("() => { for (const x of document.querySelectorAll('dialog[open]')) x.close(); }")
    pg.wait_for_timeout(400)

    antes = pg.evaluate("() => document.getElementById('auth-btn').textContent.trim()")
    print("botón antes:", repr(antes))
    # El paquete arranca con sesion sembrada (seccion 63: login automatico):
    # para probar la PANTALLA DE INGRESO se sale primero, como lo haria ella.
    if "Salir" in antes:
        pg.evaluate("() => logout()")
        pg.wait_for_timeout(700)
        antes = pg.evaluate("() => document.getElementById('auth-btn').textContent.trim()")
        print("botón tras salir:", repr(antes))

    # Abrir el modal de ingreso como lo hace ella
    pg.click("#auth-btn")
    pg.wait_for_timeout(800)
    visible = pg.evaluate("() => document.getElementById('auth-modal').open")
    check("se abre el diálogo de ingreso", visible is True, str(visible))

    pg.fill("#auth-user", "juanserra")
    pg.fill("#auth-pass", "miClave123")
    pg.evaluate("() => { const m = document.getElementById('auth-modal'); m.close(); m.showModal(); }")
    pg.wait_for_timeout(300)

    # Enviar
    pg.evaluate("() => submitAuth('login')")
    pg.wait_for_timeout(2000)

    despues = pg.evaluate("() => document.getElementById('auth-btn').textContent.trim()")
    # OJO: "recordar" viene DESMARCADO por defecto, asi que la sesion se guarda
    # en sessionStorage y no en localStorage. Mirar solo localStorage da null y
    # parece un bug donde no lo hay.
    sesion = pg.evaluate("""() => ({
        ls_user: localStorage.getItem('marketmax_user'),
        ls_token: localStorage.getItem('marketmax_token'),
        ss_user: sessionStorage.getItem('marketmax_user'),
        ss_token: sessionStorage.getItem('marketmax_token'),
    })""")
    print("botón después:", repr(despues))
    print("sesión:", sesion)

    check("NO dice undefined", "undefined" not in despues, despues)
    check("el botón muestra el nombre y Salir",
          "Salir" in despues and len(despues) > 8, despues)
    check("el usuario guardado no es 'undefined'",
          "undefined" not in str(sesion.values()), str(sesion))
    usuario = sesion["ls_user"] or sesion["ss_user"]
    token = sesion["ls_token"] or sesion["ss_token"]
    check("hay una sesión usable", bool(usuario) and bool(token),
          f"user={usuario} token={token}")

    # Y salir tiene que funcionar
    pg.evaluate("() => logout()")
    pg.wait_for_timeout(1500)
    tras_salir = pg.evaluate("() => document.getElementById('auth-btn').textContent.trim()")
    print("botón tras salir:", repr(tras_salir))
    check("salir vuelve a 'Ingresar'", "Ingresar" in tras_salir, tras_salir)

    check("sin errores de JS", not err, str(err[:2]))
    ctx.close()
    br.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
