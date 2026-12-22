"""Prueba de las 3 pestañas del Producto Manual en el navegador."""
import json
import sqlite3
import sys
import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3000"
DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"
USER = f"prueba_tabs_{int(time.time())}"

OK = FAIL = 0


def chequear(nombre, cond, detalle=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FAIL += 1
        print(f"  FALLA {nombre}   {detalle}")


def limpiar():
    con = sqlite3.connect(DB)
    ids = [r[0] for r in con.execute(
        "SELECT id FROM users WHERE username = ?", (USER,))]
    for uid in ids:
        eans = [r[0] for r in con.execute(
            "SELECT ean FROM manual_products WHERE owner_id = ?", (uid,))]
        con.execute("DELETE FROM manual_products WHERE owner_id = ?", (uid,))
        for e in eans:
            if not con.execute("SELECT 1 FROM manual_products WHERE ean = ?",
                               (e,)).fetchone():
                for t in ("store_prices", "price_history", "watchlist",
                          "notificaciones"):
                    con.execute(f"DELETE FROM {t} WHERE ean = ?", (e,))
                con.execute("DELETE FROM products WHERE ean = ?", (e,))
        for t in ("watchlist", "notificaciones", "sessions"):
            con.execute(f"DELETE FROM {t} WHERE user_id = ?", (uid,))
        con.execute("DELETE FROM users WHERE id = ?", (uid,))
    con.commit()
    con.close()


limpiar()

with sync_playwright() as pw:
    nav = pw.chromium.launch()
    ctx = nav.new_context()
    pg = ctx.new_page()
    errores = []
    msgs = []
    pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.on("dialog", lambda d: (msgs.append(d.message), d.accept()))

    pg.goto(BASE, wait_until="domcontentloaded")
    time.sleep(2)
    pg.evaluate("""() => {
        localStorage.setItem('marketmax_localidad','Mendoza Capital');
        for (const id of ['localidad-modal','auth-modal']) {
            const m=document.getElementById(id); if(m&&m.open)m.close();
        }
    }""")

    print("=== 1. Crear cuenta ===")
    tok = pg.evaluate("""async (u) => {
        const r = await fetch('/api/register', {method:'POST',
            headers:{'Content-Type':'application/json'},
            body: JSON.stringify({username:u, password:'probando123'})});
        const d = await r.json();
        localStorage.setItem('marketmax_token', d.token);
        return d.token;
    }""", USER)
    chequear("cuenta creada", bool(tok))
    pg.reload(wait_until="domcontentloaded")
    time.sleep(2)
    pg.evaluate("""() => {
        for (const id of ['localidad-modal','auth-modal']) {
            const m=document.getElementById(id); if(m&&m.open)m.close();
        }
    }""")

    print("\n=== 2. Abrir el modal ===")
    pg.click("text=Gestionar")
    time.sleep(1)
    chequear("el modal se abre", pg.evaluate(
        "() => document.getElementById('manual-modal').open") is True)
    chequear("hay 3 pestañas", pg.locator("[data-tab-manual]").count() == 3)
    chequear("arranca en Agregar", pg.evaluate(
        "() => !document.getElementById('manual-panel-agregar').hidden"))
    for p in ('editar', 'config'):
        chequear(f"'{p}' arranca oculta", pg.evaluate(
            f"() => document.getElementById('manual-panel-{p}').hidden"))

    print("\n=== 3. Agregar un producto ===")
    pg.fill("#manual-name", "Fideos Oscar David")
    pg.fill("#manual-brand", "Oscar David")
    pg.fill("#manual-price", "1500.50")
    pg.select_option("#manual-super", "coto")
    pg.click("#manual-form button[type=submit]")
    time.sleep(2)
    chequear("después de guardar pasa a Editar", pg.evaluate(
        "() => !document.getElementById('manual-panel-editar').hidden"))
    filas = pg.locator(".manual-fila").count()
    chequear("aparece 1 fila", filas == 1, str(filas))
    chequear("se ve el nombre", "Fideos Oscar David" in pg.inner_text(".manual-fila"))
    chequear("se ve el precio", "$1.500" in pg.inner_text(".manual-fila"),
             pg.inner_text(".manual-fila"))
    chequear("se ve el súper", "COTO" in pg.inner_text(".manual-fila"))
    chequear("la pestaña muestra (1)", "(1)" in pg.inner_text("[data-tab-manual=editar]"),
             pg.inner_text("[data-tab-manual=editar]"))

    print("\n=== 4. Editar ===")
    pg.click(".manual-fila button:has-text('Editar')")
    time.sleep(1)
    chequear("se abre el formulario", pg.evaluate(
        "() => document.getElementById('manual-form-editar').style.display") == "block")
    chequear("trae el nombre", pg.input_value("#manual-edit-name") == "Fideos Oscar David")
    pg.fill("#manual-edit-name", "Fideos Oscar David 500g")
    pg.fill("#manual-edit-price", "1750")
    pg.select_option("#manual-edit-super", "jumbo")
    pg.click("#manual-form-editar button[type=submit]")
    time.sleep(2)
    texto = pg.inner_text(".manual-fila")
    chequear("el nombre nuevo se ve", "500g" in texto, texto)
    chequear("el precio nuevo se ve", "$1.750" in texto, texto)
    chequear("el súper nuevo se ve", "Jumbo" in texto, texto)
    chequear("el formulario se cierra", pg.evaluate(
        "() => document.getElementById('manual-form-editar').style.display") == "none")

    print("\n=== 5. Agregar uno con EAN repetido del súper ===")
    con = sqlite3.connect(DB)
    real = con.execute(
        "SELECT ean FROM store_prices WHERE link IS NOT NULL LIMIT 1").fetchone()[0]
    con.close()
    pg.click("[data-tab-manual=agregar]")
    time.sleep(0.5)
    pg.fill("#manual-name", "Prueba pisar")
    pg.fill("#manual-ean", real)
    pg.fill("#manual-price", "10")
    pg.click("#manual-form button[type=submit]")
    time.sleep(1.5)
    err = pg.inner_text("#manual-error-agregar")
    chequear("muestra el error en el modal (no un alert)", "ya es un producto" in err, err)
    pg.fill("#manual-ean", "")

    print("\n=== 6. Agregar otro sin EAN ===")
    pg.fill("#manual-name", "Pan del barrio")
    pg.fill("#manual-price", "800")
    pg.select_option("#manual-super", "vea")
    pg.click("#manual-form button[type=submit]")
    time.sleep(2)
    chequear("ahora hay 2", pg.locator(".manual-fila").count() == 2,
             str(pg.locator(".manual-fila").count()))

    print("\n=== 7. Borrar uno ===")
    msgs.clear()
    pg.click(".manual-fila:first-child button:has-text('✕')")
    time.sleep(2)
    chequear("preguntó antes de borrar", any("Borrar" in m for m in msgs), str(msgs))
    chequear("queda 1", pg.locator(".manual-fila").count() == 1,
             str(pg.locator(".manual-fila").count()))

    print("\n=== 8. Configuración ===")
    pg.click("[data-tab-manual=config]")
    time.sleep(1.5)
    chequear("la pestaña abre", pg.evaluate(
        "() => !document.getElementById('manual-panel-config').hidden"))
    ph = pg.get_attribute("#manual-borrar-confirmar", "placeholder")
    chequear("pide confirmar con el número", "Escribí 1" in (ph or ""), str(ph))

    # Confirmación incorrecta
    pg.fill("#manual-borrar-confirmar", "5")
    pg.click("#manual-borrar-todos")
    time.sleep(1)
    errc = pg.inner_text("#manual-error-config")
    chequear("rechaza un número equivocado", "Escribí 1" in errc, errc)

    # Confirmación correcta
    pg.fill("#manual-borrar-confirmar", "1")
    msgs.clear()
    pg.click("#manual-borrar-todos")
    # Se espera al alert de verdad: el borrado hace DOS pedidos en serie
    # (listar y después borrar). Se mira el input, que la función vacía justo
    # antes del alert, y recién ahí se lee msgs.
    for _ in range(60):
        time.sleep(0.25)
        if msgs or pg.evaluate(
                "() => document.getElementById('manual-borrar-confirmar').value") == "":
            break
    time.sleep(0.5)
    chequear("avisa cuántos borró",
             any("borraron 1" in m for m in msgs), str(msgs[-1:]))
    pg.click("[data-tab-manual=editar]")
    time.sleep(1.5)
    chequear("la lista quedó vacía", pg.locator(".manual-fila").count() == 0,
             str(pg.locator(".manual-fila").count()))
    chequear("muestra el mensaje de vacío",
             "no cargaste" in pg.inner_text("#manual-editar-lista").lower(),
             pg.inner_text("#manual-editar-lista")[:100])

    print("\n=== 9. El producto manual aparece en la tabla principal ===")
    # Se vuelve a crear uno y se busca
    pg.click("[data-tab-manual=agregar]")
    time.sleep(0.5)
    pg.fill("#manual-name", "Producto Visible")
    pg.fill("#manual-price", "4321")
    pg.select_option("#manual-super", "coto")
    pg.click("#manual-form button[type=submit]")
    time.sleep(2)
    pg.evaluate("() => document.getElementById('manual-modal').close()")
    time.sleep(1)
    pg.fill("#q", "Producto Visible")
    pg.keyboard.press("Enter")
    time.sleep(3)
    tabla = pg.inner_text("body")
    chequear("sale en la búsqueda", "Producto Visible" in tabla, tabla[:200])

    print("\n=== 10. Errores de consola ===")
    # El 409 es el de la prueba 5 (EAN repetido): el navegador loguea cualquier
    # respuesta de error como "Failed to load resource" aunque el codigo la
    # maneje bien. Solo se cuentan los errores de verdad.
    reales = [e for e in errores
              if "favicon" not in e.lower()
              and "404" not in e
              and "409" not in e]
    chequear("sin errores de JS", not reales, str(reales[:3]))

    ctx.close()
    nav.close()

limpiar()
print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
