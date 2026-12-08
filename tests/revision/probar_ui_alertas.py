"""Prueba la UI de alertas: campanita en la tabla y panel de alertas.

Usa el usuario real raderlycampos via su codigo de acceso. Deja el estado
como estaba al terminar.
"""
import json
import sqlite3

from playwright.sync_api import sync_playwright

BASE_DIR = r"D:\Escritorio\MARKETMAX"
URL = "http://127.0.0.1:3000/"
DB = BASE_DIR + r"\db\marketmax.db"

codigo = None
for linea in open(BASE_DIR + r"\para_raderlycampos\config.txt", encoding="utf-8",
                  errors="replace").read().splitlines():
    if linea.strip().upper().startswith("ACCESO="):
        codigo = linea.split("=", 1)[1].strip()
print("codigo:", codigo[:20] + "...")

# Tokens de la API
import urllib.request


def api(metodo, ruta, token=None, cuerpo=None):
    d = json.dumps(cuerpo).encode() if cuerpo is not None else None
    q = urllib.request.Request("http://127.0.0.1:3000" + ruta, data=d, method=metodo)
    q.add_header("Content-Type", "application/json")
    if token:
        q.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(q, timeout=60) as r:
        return json.load(r)


token = api("POST", "/api/acceso", cuerpo={"codigo": codigo})["token"]
con = sqlite3.connect(DB)
antes = [x[0] for x in con.execute("SELECT ean FROM notificaciones WHERE user_id = 3")]
con.close()
print("campanita al empezar:", antes)


def esperar_tabla(p):
    p.wait_for_selector("#rows tr .btn-add", timeout=20000)


try:
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": 1500, "height": 950})
        errores = []
        p.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        p.on("pageerror", lambda e: errores.append(str(e)))
        # Entrar con el token ya canjeado, sin pasar por el dialogo de login.
        p.add_init_script(
            f"localStorage.setItem('marketmax_token', {json.dumps(token)});"
            "localStorage.setItem('marketmax_invitado','1');")
        p.goto(URL, wait_until="networkidle")
        esperar_tabla(p)

        info = p.evaluate("""() => ({
          botonAlertas: !!document.getElementById('alertas-btn'),
          campanas: document.querySelectorAll('#rows .campana').length,
          filas: document.querySelectorAll('#rows tr').length,
          encendidas: document.querySelectorAll('#rows .campana.on').length,
          usuario: (typeof currentUser === 'function' && currentUser()) || null,
          alertasCache: alertasCache.length
        })""")
        print("estado inicial:", info)

        # 1. Prender la campanita de la primera fila.
        ean = p.evaluate("""() => {
            const c = document.querySelector('#rows .campana');
            const ean = c.dataset.campana;
            c.click();
            return ean;
        }""")
        p.wait_for_timeout(1500)
        tras = p.evaluate("ean => ({"
                          "on: document.querySelector(`#rows .campana[data-campana=\"${CSS.escape(ean)}\"]`).classList.contains('on'),"
                          "cache: alertasCache.includes(ean)})", ean)
        print(f"campanita prendida en {ean}:", tras)

        # 2. Abrir el panel.
        p.click("#alertas-btn")
        p.wait_for_timeout(2500)
        panel = p.evaluate("""() => ({
          abierto: document.getElementById('alertas-modal').open,
          pendientes: (alertasPendientes && alertasPendientes.items || []).length,
          lista: document.querySelectorAll('#alertas-lista .alerta-item').length,
          textoPend: document.getElementById('alertas-pendientes').innerText.slice(0, 160),
          textoLista: document.getElementById('alertas-lista').innerText.slice(0, 120)
        })""")
        print("panel:", json.dumps(panel, ensure_ascii=False, indent=1))
        p.screenshot(path=BASE_DIR + r"\tests\revision\alertas_panel.png")

        # 3. La lista de la tabla se refresca: la fila tiene que seguir prendida.
        p.click("#alertas-modal .close-btn")
        p.wait_for_timeout(500)

        # 4. Sacar desde el panel.
        p.click("#alertas-btn")
        p.wait_for_timeout(1500)
        p.click("#alertas-lista .alerta-item .quitar")
        p.wait_for_timeout(2000)
        vacio = p.evaluate("""() => ({
          lista: document.querySelectorAll('#alertas-lista .alerta-item').length,
          encendidas: document.querySelectorAll('#rows .campana.on').length,
          texto: document.getElementById('alertas-lista').innerText.slice(0, 100)
        })""")
        print("despues de quitar:", vacio)
        p.click("#alertas-modal .close-btn")
        b.close()

        ok = (info["botonAlertas"] and info["campanas"] > 0 and tras["on"] and tras["cache"]
              and panel["abierto"] and vacio["lista"] == 0 and vacio["encendidas"] == 0)
        print("\nRESULTADO:", "OK" if ok else "HAY FALLAS")
        print("errores de consola:", errores or "ninguno")
finally:
    # Limpieza: como estaba.
    for ean_actual in api("GET", "/api/alertas", token=token)["eans"]:
        if ean_actual not in antes:
            api("DELETE", "/api/alertas/" + ean_actual, token=token)
    con = sqlite3.connect(DB)
    con.execute("DELETE FROM alertas_pendientes WHERE user_id = 3")
    con.execute("DELETE FROM alertas_enviadas WHERE user_id = 3")
    con.commit()
    print("campanita al terminar:",
          [x[0] for x in con.execute("SELECT ean FROM notificaciones WHERE user_id = 3")])
    con.close()
