"""Prueba en el navegador de lo nuevo de "Gestionar" (paso 8).

  - el buscador de productos del catálogo
  - cargar un precio sobre un producto que ya existe
  - crear un local propio
  - los 3 switches
  - el precio: que las letras no entren
"""
import json
import sqlite3
import sys
import time

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:3000"
DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"
USER = f"prueba_gestionar_{int(time.time())}"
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
        for t in ("manual_products", "locations", "manual_config", "watchlist",
                  "sessions", "alertas_pendientes"):
            try:
                col = "owner_id" if t in ("manual_products", "locations", "manual_config") else "user_id"
                con.execute(f"DELETE FROM {t} WHERE {col} = ?", (uid,))
            except Exception:
                pass
        con.execute("DELETE FROM users WHERE id = ?", (uid,))
    con.commit()
    con.close()


try:
    limpiar()
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page()
        errores = []
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errores.append(str(e)))

        pg.goto(BASE, wait_until="networkidle")
        pg.evaluate("""async (u) => {
            localStorage.setItem('marketmax_localidad', 'Mendoza Capital');
            for (const id of ['localidad-modal', 'auth-modal']) {
              const d = document.getElementById(id);
              if (d && d.open) d.close();
            }
            const r = await fetch('/api/register', {method:'POST',
              headers:{'Content-Type':'application/json'},
              body: JSON.stringify({username:u, password:'claveprueba123'})});
            const d = await r.json();
            localStorage.setItem('marketmax_token', d.token);
            localStorage.setItem('marketmax_user', u);
        }""", USER)
        pg.reload(wait_until="networkidle")
        # El modal de bienvenida se abre solo la primera vez: se cierra.
        pg.evaluate("""() => {
            for (const id of ['localidad-modal', 'auth-modal']) {
              const d = document.getElementById(id);
              if (d && d.open) d.close();
            }
        }""")
        pg.wait_for_timeout(500)

        print("=== 1. El botón dice Gestionar ===")
        # OJO: "text=Gestionar" matchea DOS cosas (el boton y el titulo del
        # modal). Hay que apuntar al boton, si no el click cae en el titulo.
        BOTON = "button:has-text('Gestionar')"
        chequear("existe el botón", pg.is_visible(BOTON))
        chequear("ya no dice + Producto Manual",
                 not pg.is_visible("text=+ Producto Manual"))
        pg.locator(BOTON).first.click()
        pg.wait_for_timeout(900)
        chequear("abre el modal", pg.is_visible("#manual-modal"))
        chequear("el título es Gestionar",
                 "Gestionar" in pg.inner_text("#manual-modal h2"))

        print("\n=== 2. Las 3 pestañas ===")
        for t in ("Agregar", "Editar", "Configuración"):
            chequear(f"pestaña {t}", pg.is_visible(f"text={t}"))

        print("\n=== 3. El buscador encuentra productos del catálogo ===")
        # `fill` dispara `input`, pero el buscador tiene un debounce: se escribe
        # con `type` para que sea igual que tipear de verdad.
        pg.click("#manual-buscar")
        pg.type("#manual-buscar", "fideos", delay=60)
        pg.wait_for_timeout(2500)
        hay = pg.is_visible(".manual-resultado")
        chequear("aparecen resultados", hay)
        n = pg.locator(".manual-resultado").count()
        chequear("son varios", n >= 2, f"n={n}")
        pg.locator(".manual-resultado").first.click()
        pg.wait_for_timeout(900)
        chequear("queda marcado el elegido", pg.is_visible("#manual-elegido"))
        chequear("se ocultan los campos de producto nuevo",
                 not pg.is_visible("#manual-name"))

        print("\n=== 4. El precio: las letras no entran ===")
        pg.fill("#manual-price", "abc1234xyz")
        pg.wait_for_timeout(200)
        v = pg.input_value("#manual-price")
        chequear("se quitan las letras", v == "1234", f"quedó {v!r}")
        pg.fill("#manual-price", "1500,50")
        pg.wait_for_timeout(200)
        v = pg.input_value("#manual-price")
        chequear("acepta coma decimal", v == "1500.50", f"quedó {v!r}")

        print("\n=== 5. Crear un local propio ===")
        chequear("hay botón para agregar local",
                 pg.is_visible("text=+ Agregar un local propio"))
        pg.click("text=+ Agregar un local propio")
        pg.wait_for_timeout(300)
        pg.fill("#manual-local-nombre", "Dietetica del Barrio")
        pg.click("text=Crear local")
        pg.wait_for_timeout(2600)
        opciones = pg.eval_on_selector_all(
            "#manual-super option", "els => els.map(e => e.textContent)")
        chequear("el local aparece en la lista", "Dietetica del Barrio" in opciones,
                str(opciones))
        sel = pg.input_value("#manual-super") if pg.locator("#manual-super").count() else ""
        chequear("queda seleccionado", "loc_" in sel, f"valor {sel!r}")

        print("\n=== 6. Guardar el precio en ese local ===")
        pg.click("#manual-form button[type=submit]")
        pg.wait_for_timeout(1600)
        pg.click("text=Editar")
        pg.wait_for_timeout(2600)
        txt = pg.inner_text("#manual-editar-lista")
        chequear("aparece en la lista", "Dietetica del Barrio" in txt, txt[:160])
        chequear("con el precio", "1.500,50" in txt, txt[:160])

        print("\n=== 7. Los 3 switches ===")
        pg.click("text=Configuración")
        pg.wait_for_timeout(2600)
        for sid in ("#switch-rankings", "#switch-comparaciones", "#switch-ocultar"):
            chequear(f"existe {sid}", pg.locator(sid).count() == 1)
        chequear("rankings arranca prendido", pg.is_checked("#switch-rankings"))
        chequear("comparaciones arranca prendido", pg.is_checked("#switch-comparaciones"))
        chequear("ocultar arranca apagado", not pg.is_checked("#switch-ocultar"))

        pg.click("label:has(#switch-ocultar) .manual-switch-ui")
        pg.wait_for_timeout(2600)
        aviso = pg.inner_text("#manual-config-aviso")
        chequear("avisa que están ocultos", "no se ven" in aviso.lower(), aviso[:120])
        estado = pg.evaluate("""async () => {
            const t = localStorage.getItem('marketmax_token');
            const r = await fetch('/api/manual_config',
              {headers:{'Authorization':'Bearer '+t}});
            return await r.json(); }""")
        chequear("quedó guardado en el servidor", estado.get("ocultos") is True, str(estado))

        pg.click("label:has(#switch-ocultar) .manual-switch-ui")
        pg.wait_for_timeout(2600)
        estado = pg.evaluate("""async () => {
            const t = localStorage.getItem('marketmax_token');
            const r = await fetch('/api/manual_config',
              {headers:{'Authorization':'Bearer '+t}});
            return await r.json(); }""")
        chequear("se puede volver a mostrar", estado.get("ocultos") is False, str(estado))

        print("\n=== 8. Errores de consola ===")
        reales = [e for e in errores if "favicon" not in e.lower()]
        chequear("sin errores de JS", not reales, str(reales[:3]))

        br.close()
finally:
    limpiar()

print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
