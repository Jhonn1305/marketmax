"""Muestra el panel de alertas CON avisos pendientes, como se veria un dia normal.

Pone en la campanita 8 productos que de verdad bajaron mas del 15% respecto de
la foto anterior, abre el panel, saca la foto y limpia todo.
"""
import json
import sqlite3
import urllib.request

from playwright.sync_api import sync_playwright

BASE_DIR = r"D:\Escritorio\MARKETMAX"
DB = BASE_DIR + r"\db\marketmax.db"


def api(metodo, ruta, token=None, cuerpo=None):
    d = json.dumps(cuerpo).encode() if cuerpo is not None else None
    q = urllib.request.Request("http://127.0.0.1:3000" + ruta, data=d, method=metodo)
    q.add_header("Content-Type", "application/json")
    if token:
        q.add_header("Authorization", "Bearer " + token)
    with urllib.request.urlopen(q, timeout=60) as r:
        return json.load(r)


codigo = None
for linea in open(BASE_DIR + r"\para_raderlycampos\config.txt", encoding="utf-8",
                  errors="replace").read().splitlines():
    if linea.strip().upper().startswith("ACCESO="):
        codigo = linea.split("=", 1)[1].strip()
token = api("POST", "/api/acceso", cuerpo={"codigo": codigo})["token"]

con = sqlite3.connect(DB)
antes = [x[0] for x in con.execute("SELECT ean FROM notificaciones WHERE user_id = 3")]
# Productos con baja fuerte entre la ultima foto y la anterior.
cands = [r[0] for r in con.execute("""
  SELECT sp.ean FROM store_prices sp
  JOIN (SELECT ean, MIN(price) mn FROM store_prices WHERE available=1 AND price>0 GROUP BY ean) m
    ON m.ean=sp.ean AND m.mn=sp.price
  JOIN price_history a ON a.ean=sp.ean AND a.store_id=sp.store_id AND a.date='2026-12-06'
  WHERE sp.available=1 AND sp.price>0
    AND (a.price - sp.price) / a.price > 0.20
  GROUP BY sp.ean ORDER BY (a.price - sp.price) / a.price DESC LIMIT 8
""")]
con.close()
print("productos de muestra:", len(cands))

try:
    for ean in cands:
        api("POST", "/api/alertas", token=token, cuerpo={"ean": ean, "activo": True})
    pend = api("GET", "/api/alertas/pendientes?forzar=1", token=token)
    print("avisaria hoy:", pend["total"], "| dias sin foto:", pend["dias_sin_foto"])

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        p = b.new_page(viewport={"width": 1500, "height": 950})
        errores = []
        p.on("pageerror", lambda e: errores.append(str(e)))
        p.add_init_script(
            f"localStorage.setItem('marketmax_token', {json.dumps(token)});"
            "localStorage.setItem('marketmax_invitado','1');")
        p.goto("http://127.0.0.1:3000/", wait_until="networkidle")
        p.wait_for_selector("#rows tr .btn-add", timeout=20000)
        p.click("#alertas-btn")
        p.wait_for_timeout(3000)
        info = p.evaluate("""() => ({
          encendidas: document.querySelectorAll('#rows .campana.on').length,
          pendientes: document.querySelectorAll('#alertas-pendientes .alerta-item').length,
          lista: document.querySelectorAll('#alertas-lista .alerta-item').length,
          texto: document.getElementById('alertas-pendientes').innerText.slice(0, 300)
        })""")
        print(json.dumps(info, ensure_ascii=False, indent=1))
        p.screenshot(path=BASE_DIR + r"\tests\revision\alertas_con_avisos.png")
        print("errores:", errores or "ninguno")
        b.close()
finally:
    for ean in cands:
        api("DELETE", "/api/alertas/" + ean, token=token)
    con = sqlite3.connect(DB)
    con.execute("DELETE FROM alertas_pendientes WHERE user_id = 3")
    con.commit()
    print("campanita al terminar:",
          [x[0] for x in con.execute("SELECT ean FROM notificaciones WHERE user_id = 3")])
    con.close()
