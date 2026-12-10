# -*- coding: utf-8 -*-
r"""Probar el paquete servido como archivo local (modo mama)."""
import http.server
import json
import shutil
import socketserver
import threading
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = Path("D:/Escritorio/MARKETMAX")
SITIO = BASE / "tests" / "revision" / "_paquete"
if SITIO.exists():
    shutil.rmtree(SITIO)
SITIO.mkdir(parents=True)

with zipfile.ZipFile(BASE / "dist" / "marketmax-paquete.zip") as z:
    z.extractall(SITIO)


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(SITIO), **kw)

    def log_message(self, *a):
        pass


srv = socketserver.TCPServer(("127.0.0.1", 0), Handler)
puerto = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
print(f"sirviendo el paquete en http://127.0.0.1:{puerto}/")

with sync_playwright() as p:
    nav = p.chromium.launch()
    pg = nav.new_page(viewport={"width": 1400, "height": 800})
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    pg.goto(f"http://127.0.0.1:{puerto}/index.html", wait_until="networkidle",
            timeout=60000)
    pg.wait_for_timeout(3000)

    modo = pg.evaluate("() => window.MM_MODO_LOCAL || (typeof MM !== 'undefined' && MM.modo) || null")
    print(f"modo detectado: {modo}")

    info = pg.evaluate("""async () => {
      const r = await fetch('/api/actualizacion');
      return await r.json();
    }""")
    print(f"/api/actualizacion (local): {json.dumps(info)[:200]}")

    chips = pg.query_selector_all(".chip-super")
    print(f"\n{len(chips)} chips:")
    for c in chips:
        f = c.query_selector(".chip-fecha")
        print(f"   {' '.join(c.inner_text().split()):24} "
              f"| {f.get_attribute('class') if f else '(sin fecha)'}")

    print()
    print("errores JS:", errores[:5] if errores else "ninguno")
    pg.evaluate("() => { document.querySelectorAll('[class*=modal]').forEach(m => m.style.display='none'); }")
    pg.wait_for_timeout(300)
    ley = pg.query_selector(".leyenda")
    if ley:
        ley.screenshot(path=str(BASE / "tests" / "revision" / "fechas_local.png"))
        print("captura: tests/revision/fechas_local.png")
    nav.close()

srv.shutdown()
shutil.rmtree(SITIO)
