"""Prueba el cliente de la PC de mama DE VERDAD, sin tocar el server de produccion.

Hace lo mismo que haria ella:
  1. descomprime el paquete en una carpeta limpia
  2. levanta el mini-servidor local en otro puerto
  3. abre la pagina y comprueba que la tabla, los filtros, la busqueda y el
     inventario funcionan leyendo datos.json (sin servidor Node)
  4. comprueba que los cambios (favoritos) quedan en localStorage

No toca la base ni el usuario real.
"""
import json
import shutil
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(r"D:\Escritorio\MARKETMAX")
PAQUETE = BASE / "dist" / "marketmax-paquete.zip"
PRUEBA = BASE / "tests" / "revision" / "_pc_mama"
PUERTO = 4199


def main():
    if not PAQUETE.exists():
        print("ERROR: no existe el paquete. Corre utils\\build_paquete.py primero.")
        return 1

    # --- 1. carpeta limpia como la de mama ---
    if PRUEBA.exists():
        shutil.rmtree(PRUEBA)
    PRUEBA.mkdir(parents=True)
    with zipfile.ZipFile(PAQUETE) as z:
        z.extractall(PRUEBA)
    print("descomprimido:", sorted(p.name for p in PRUEBA.iterdir()))

    # --- 2. mini-servidor identico al del cliente ---
    srv = subprocess.Popen(
        [sys.executable, "-X", "utf8", "-c",
         "import sys; sys.argv=['x','--no-abrir'];"
         f"sys.path.insert(0, r'{BASE / 'cliente'}');"
         "import marketmax;"
         f"marketmax.DATOS = __import__('pathlib').Path(r'{PRUEBA}');"
         f"marketmax.INDICE_F = marketmax.DATOS / 'index.html';"
         f"marketmax.DATOS_F = marketmax.DATOS / 'datos.json';"
         f"marketmax.VERSION_F = marketmax.DATOS / 'version.json';"
         f"marketmax.PUERTO = {PUERTO};"
         "marketmax.main()"],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
        errors="replace")

    try:
        # esperar el puerto
        for _ in range(60):
            try:
                urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/", timeout=2)
                break
            except Exception:
                time.sleep(0.5)
        else:
            print("ERROR: el servidor local no arranco")
            print(srv.stdout.read()[:2000] if srv.stdout else "")
            return 1

        # --- 3. la pagina en el navegador ---
        from playwright.sync_api import sync_playwright

        ok = []
        with sync_playwright() as pw:
            b = pw.chromium.launch()
            p = b.new_page(viewport={"width": 1500, "height": 950})
            errores = []
            p.on("pageerror", lambda e: errores.append(str(e)))
            p.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
            p.goto(f"http://127.0.0.1:{PUERTO}/", wait_until="networkidle")
            p.wait_for_selector("#rows tr", timeout=30000)
            p.wait_for_timeout(2500)

            info = p.evaluate("""() => ({
              modo: window.MM_MODO || null,
              filas: document.querySelectorAll('#rows .star').length,
              stats: document.getElementById('stats').innerText.slice(0, 80),
              total: typeof totalResultados !== 'undefined' ? totalResultados : null,
              supers: document.querySelectorAll('#health-vea, .health-row').length
            })""")
            print("estado inicial:", json.dumps(info, ensure_ascii=False))
            ok.append(("modo local activo", info["modo"] == "local"))
            ok.append(("tabla con filas", info["filas"] > 0))

            # busqueda
            p.fill("#q", "leche")
            p.press("#q", "Enter")
            p.wait_for_timeout(2500)
            busq = p.evaluate("""() => ({
              total: totalResultados,
              primera: document.querySelector('#rows .col-producto strong') ?
                       document.querySelector('#rows .col-producto strong').innerText.slice(0, 40) : null,
              filas: document.querySelectorAll('#rows .star').length
            })""")
            print("busqueda 'leche':", json.dumps(busq, ensure_ascii=False))
            ok.append(("busqueda funciona", busq["filas"] > 0))

            # EAN
            p.fill("#q", "7795323775348")
            p.press("#q", "Enter")
            p.wait_for_timeout(2500)
            busq_ean = p.evaluate("() => ({total: totalResultados, primera: document.querySelector('#rows .col-producto strong') ? document.querySelector('#rows .col-producto strong').innerText.slice(0,40) : null})")
            print("busqueda por EAN:", json.dumps(busq_ean, ensure_ascii=False))
            ok.append(("busqueda por EAN", busq_ean.get("primera") is not None))

            # vista caidas
            p.fill("#q", "")
            p.press("#q", "Enter")
            p.wait_for_timeout(2000)
            p.click('[data-vista="caida"]')
            p.wait_for_timeout(2500)
            caidas = p.evaluate("() => ({total: totalResultados, filas: document.querySelectorAll('#rows .star').length})")
            print("vista Caidas:", json.dumps(caidas, ensure_ascii=False))
            ok.append(("vista Caidas", caidas["total"] >= 0))

            # inventario
            p.click('[data-vista="diff"]')
            p.wait_for_timeout(1200)
            p.click('[data-pestana="inventario"]')
            p.wait_for_timeout(2500)
            inv = p.evaluate("""() => ({
              listas: [...document.querySelectorAll('.inv-lista-btn')].map(b => b.innerText.replace(/\\n/g,' ')),
              items: document.querySelectorAll('#inv-items .inv-item').length
            })""")
            print("inventario:", json.dumps(inv, ensure_ascii=False))
            ok.append(("inventario con listas", len(inv["listas"]) > 0))

            # favorito se guarda local
            p.click('[data-pestana="comparar"]')
            p.wait_for_timeout(1200)
            p.wait_for_timeout(800)
            antes_fav = p.evaluate("() => Object.keys(JSON.parse(localStorage.getItem('mm_local_favoritos') || '{}')).length")
            p.evaluate("() => { const s = document.querySelector('#rows .star'); if (s) s.click(); }")
            p.wait_for_timeout(1500)
            despues_fav = p.evaluate("() => Object.keys(JSON.parse(localStorage.getItem('mm_local_favoritos') || '{}')).length")
            print(f"favoritos en localStorage: {antes_fav} -> {despues_fav}")
            ok.append(("favorito se guarda local", despues_fav != antes_fav))

            p.screenshot(path=str(BASE / "tests" / "revision" / "pc_mama.png"))
            print("errores de consola:", errores[:5] or "ninguno")
            b.close()

        print()
        for nombre, v in ok:
            print(("  OK   " if v else "  FALLA") + f"  {nombre}")
        todo = all(v for _, v in ok) and not errores
        print("\nRESULTADO:", "TODO OK" if todo else "HAY FALLAS")
        return 0 if todo else 1
    finally:
        srv.terminate()
        try:
            srv.wait(timeout=5)
        except subprocess.TimeoutExpired:
            srv.kill()


if __name__ == "__main__":
    sys.exit(main())
