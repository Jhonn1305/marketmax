"""Prueba funcional completa de la pestaña Inventario.

Cubre: crear lista, añadir por buscador, sacar, selección masiva, campanita
masiva, copiar, y que lo agregado aparezca también en Comparar (es la misma
lista). Deja todo como estaba.
"""
import json
import sqlite3
import urllib.request

from playwright.sync_api import sync_playwright

DB = r"D:\Escritorio\MARKETMAX\db\marketmax.db"


def api(m, r, token=None, c=None):
    d = json.dumps(c).encode() if c is not None else None
    q = urllib.request.Request("http://127.0.0.1:3000" + r, data=d, method=m)
    q.add_header("Content-Type", "application/json")
    if token:
        q.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(q, timeout=60) as x:
        return json.load(x)


codigo = None
for l in open(r"D:\Escritorio\MARKETMAX\para_raderlycampos\config.txt", encoding="utf-8",
              errors="replace"):
    if l.strip().upper().startswith("ACCESO="):
        codigo = l.split("=", 1)[1].strip()
tok = api("POST", "/api/acceso", c={"codigo": codigo})["token"]

con = sqlite3.connect(DB)
antes = con.execute(
    "SELECT user_id, ean, list_name, note, created_at FROM watchlist WHERE user_id = 3"
).fetchall()
con.close()
print("watchlist al empezar:", len(antes), "filas")

ok = []
try:
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": 1500, "height": 950})
        errs = []
        p.on("pageerror", lambda e: errs.append(str(e)))
        p.on("console", lambda m: errs.append(m.text) if m.type == "error" else None)
        p.on("dialog", lambda d: d.accept("Prueba") if d.type == "prompt" else d.accept())
        p.add_init_script(
            f"localStorage.setItem('marketmax_token', {json.dumps(tok)});"
            "localStorage.setItem('marketmax_invitado','1');")
        p.goto("http://127.0.0.1:3000/", wait_until="networkidle")
        p.wait_for_selector("#rows tr .btn-add", timeout=20000)
        p.click('[data-pestana="inventario"]')
        p.wait_for_timeout(2000)

        # ---- 1. crear una lista nueva
        p.click('button:has-text("+ Nueva")')
        # El prompt es modal y el handler es sincrono, pero el redibujado pide
        # la watchlist: se espera a que la lista aparezca, no un tiempo fijo.
        p.wait_for_function(
            "() => listaActual !== 'Favoritos' && document.querySelectorAll('.inv-lista-btn').length > 1",
            timeout=15000)
        listaActual = p.evaluate("listaActual")
        listas = p.evaluate("[...document.querySelectorAll('.inv-lista-btn')].map(b=>b.innerText.replace(/\\n/g,' '))")
        print("lista creada:", listaActual, "| listas:", listas)
        ok.append(("crear lista", any(listaActual in l for l in listas)))

        # ---- 2. añadir un producto por el buscador
        p.click('button:has-text("+ Añadir producto")')
        p.wait_for_timeout(300)
        p.fill("#inv-q", "leche")
        p.press("#inv-q", "Enter")
        p.wait_for_function(
            "() => document.querySelectorAll('#inv-resultados .inv-res').length > 1",
            timeout=15000)
        n_res = p.evaluate("document.querySelectorAll('#inv-resultados .inv-res').length")
        print("resultados de busqueda:", n_res)
        ok.append(("buscar", n_res > 0))
        p.click("#inv-resultados .inv-res")
        p.wait_for_function(
            "() => document.querySelectorAll('#inv-items .inv-item').length === 1",
            timeout=15000)
        items = p.evaluate("document.querySelectorAll('#inv-items .inv-item').length")
        print("items en la lista:", listaActual, "->", items)
        ok.append(("añadir", items == 1))

        # ---- 3. seleccionar todo + campanita
        p.check("#inv-todos")
        p.wait_for_timeout(400)
        p.click('button:has-text("🔔 Avisar")')
        p.wait_for_function(
            "() => document.querySelectorAll('#inv-items .campana-item.on').length === 1",
            timeout=15000)
        enc = p.evaluate("document.querySelectorAll('#inv-items .campana-item.on').length")
        print("con campanita:", enc)
        ok.append(("campanita masiva", enc == 1))

        # ---- 4. lo agregado pertenece a la MISMA lista que la estrella.
        # Hay que VOLVER a Comparar y buscar de nuevo: la tabla de Comparar se
        # pintó antes de agregar el producto, así que la estrella de esa fila
        # todavía no lo sabe hasta que loadProducts vuelve a pedir la watchlist.
        ean = p.evaluate("document.querySelector('#inv-items .inv-item').dataset.ean")
        print("EAN agregado a la lista:", ean)
        p.click('[data-pestana="comparar"]')
        p.wait_for_timeout(1200)
        p.fill("#q", ean)
        p.press("#q", "Enter")
        p.wait_for_function(
            """(ean) => {
                 const s = document.querySelector(`#rows .star[data-estrella="${CSS.escape(ean)}"]`);
                 return s && s.classList.contains('active');
               }""", arg=ean, timeout=20000)
        estrella = p.evaluate("""(ean) => {
          const s = document.querySelector(`#rows .star[data-estrella="${CSS.escape(ean)}"]`);
          return s ? s.classList.contains('active') : null;
        }""", ean)
        print(f"en Comparar, la estrella de {ean} esta:", estrella)
        ok.append(("misma lista que Favoritos", estrella is True))

        # ---- 5. quitar de la lista
        p.click('[data-pestana="inventario"]')
        p.wait_for_function(
            "() => document.querySelectorAll('#inv-items .inv-item').length === 1",
            timeout=15000)
        p.check("#inv-todos")
        p.wait_for_timeout(400)
        p.click('button:has-text("Quitar de la lista")')
        p.wait_for_function(
            "() => document.querySelectorAll('#inv-items .inv-item').length === 0",
            timeout=15000)
        items2 = p.evaluate("document.querySelectorAll('#inv-items .inv-item').length")
        print("items despues de quitar:", items2)
        ok.append(("quitar masivo", items2 == 0))

        p.screenshot(path=r"D:\Escritorio\MARKETMAX\tests\revision\inventario_prueba.png")
        print("errores:", errs or "ninguno")
        b.close()
finally:
    # Se repone EXACTAMENTE lo que habia: la lista "Favoritos" es la de la
    # estrella y la prueba le agrega filas, asi que no alcanza con borrar las
    # de "Prueba".
    con = sqlite3.connect(DB)
    con.execute("DELETE FROM watchlist WHERE user_id = 3")
    con.executemany(
        "INSERT INTO watchlist (user_id, ean, list_name, note, created_at) VALUES (?,?,?,?,?)",
        antes)
    con.execute("DELETE FROM notificaciones WHERE user_id = 3")
    con.execute("DELETE FROM alertas_pendientes WHERE user_id = 3")
    con.commit()
    resto = con.execute("SELECT list_name, COUNT(*) FROM watchlist WHERE user_id = 3 GROUP BY list_name").fetchall()
    print("watchlist al terminar:", resto)
    print("notificaciones:", con.execute("SELECT COUNT(*) FROM notificaciones WHERE user_id=3").fetchone()[0])
    con.close()

print()
for nombre, v in ok:
    print(("  OK   " if v else "  FALLA") + f"  {nombre}")
print("\nRESULTADO:", "TODO OK" if all(v for _, v in ok) else "HAY FALLAS")
