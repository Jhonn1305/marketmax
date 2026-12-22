"""Prueba REAL contra el .exe: qué responde cada ruta que pide la página.

Monta el paquete en la caché, levanta el .exe y consulta las rutas desde un
navegador (donde modo-local.js intercepta fetch) y por HTTP (donde contesta el
mini-servidor del .exe). Así se ve qué está roto de verdad.
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
import zipfile
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
PAQUETE = BASE / "dist" / "paquete"
ZIP = BASE / "dist" / "marketmax-paquete.zip"
PUERTO = 3000
CACHE = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MarketMax"


def libre():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", PUERTO)) != 0


def main():
    if not ZIP.exists():
        print(f"falta {ZIP}: corré armar_paquete.py primero")
        return 1
    subprocess.run(["taskkill", "/F", "/IM", "MarketMax.exe"],
                   capture_output=True)
    time.sleep(2)
    if not libre():
        print(f"el puerto {PUERTO} está ocupado")
        return 1

    if CACHE.exists():
        shutil.rmtree(CACHE, ignore_errors=True)
    CACHE.mkdir(parents=True)
    with zipfile.ZipFile(ZIP) as z:
        z.extractall(CACHE)
    # OJO: el .exe, si no encuentra los datos, los BAJA del Release de GitHub
    # pisando los del zip. Para probar ESTE paquete hay que dejarlos en la
    # caché (arriba) y comprobar después que el .exe no los reemplazó.
    esperado = (ZIP.stat().st_size, len((CACHE / "modo-local.js").read_bytes()))
    print(f"paquete local: adaptador de {(CACHE / 'modo-local.js').stat().st_size} bytes")

    exe = PAQUETE / "MarketMax.exe"
    if not exe.exists():
        exe = BASE / "dist" / "MarketMax.exe"
    p = subprocess.Popen([str(exe), "--offline"], cwd=str(PAQUETE),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        for _ in range(60):
            time.sleep(2)
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PUERTO}/api/stats",
                                            timeout=4) as r:
                    if r.status == 200:
                        break
            except Exception:
                pass
        else:
            print("el .exe no arrancó")
            return 1

        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            pg = br.new_page()
            pg.goto(f"http://127.0.0.1:{PUERTO}", wait_until="networkidle")
            pg.evaluate("""() => {
                localStorage.setItem('marketmax_localidad', 'Mendoza Capital');
                for (const id of ['localidad-modal','auth-modal']) {
                  const d = document.getElementById(id); if (d && d.open) d.close(); }
            }""")
            pg.wait_for_timeout(600)

            # Un EAN real del paquete.
            ean = pg.evaluate("""async () => {
                const d = await fetch('/api/products?limit=1').then(r => r.json());
                return (d.rows && d.rows[0]) ? d.rows[0].ean : null;
            }""")
            print(f"EAN de prueba: {ean}\n")

            rutas = [
                "/api/stats", "/api/stores", "/api/health", "/api/actualizacion",
                "/api/categories", "/api/me", "/api/watchlist", "/api/alertas",
                "/api/alertas/pendientes", "/api/manual_config", "/api/location",
                "/api/manual_product", "/api/localidades",
                f"/api/history/{ean}",
                f"/api/product_links/{ean}",
                f"/api/manual_product/precios/{ean}",
                f"/api/sepa/checks?eans={ean}",
            ]
            print(f"{'ruta':42s} {'status':7s} {'bytes':8s} resultado")
            for r in rutas:
                res = pg.evaluate("""async (ruta) => {
                    try {
                        const r = await fetch(ruta);
                        const t = await r.text();
                        return {st: r.status, n: t.length, cuerpo: t.slice(0, 120)};
                    } catch (e) { return {st: 0, n: 0, cuerpo: String(e)}; }
                }""", r)
                st = res["st"]
                marca = "OK   " if st == 200 else "FALLA"
                corto = res["cuerpo"].replace("\n", " ")[:52]
                print(f"{r:42s} {st:<7d} {res['n']:<8d} {marca} {corto}")
            br.close()
    finally:
        try:
            p.terminate()
            p.wait(timeout=10)
        except Exception:
            pass
        subprocess.run(["taskkill", "/F", "/IM", "MarketMax.exe"],
                       capture_output=True)
        time.sleep(2)
        shutil.rmtree(CACHE, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
