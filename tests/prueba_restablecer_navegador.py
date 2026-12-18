"""Prueba el modo --restablecer con EXE real y navegador, usando cuentas ficticias."""
import json
import subprocess
import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "tests"))
import prueba_cuentas_local as t  # noqa: E402


def main():
    t.crear_fixture()
    ruta = t.CARPETA / "cuentas.json"
    antes = json.loads(ruta.read_text(encoding="utf-8"))
    proc = subprocess.Popen(
        [str(t.RAIZ / "dist" / "MarketMax.exe"), "--carpeta", str(t.CARPETA),
         "--restablecer", "cuenta_ana", "--no-abrir"],
        cwd=str(t.CARPETA), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace")
    url = None
    limite = time.time() + 30
    try:
        while time.time() < limite:
            linea = proc.stdout.readline()
            if linea.strip().startswith("http://127.0.0.1:"):
                url = linea.strip()
                break
        assert url, "el modo restablecer no anunció URL"
        nueva = "Clave-web-ficticia-2026"
        with sync_playwright() as p:
            nav = p.chromium.launch()
            page = nav.new_page()
            page.goto(url, wait_until="networkidle")
            assert "Restablecer contraseña" in page.title()
            page.fill("#nueva", nueva)
            page.fill("#repetir", nueva)
            page.click("#guardar")
            page.wait_for_function(
                "() => document.getElementById('aviso').textContent.includes('Contraseña restablecida')",
                timeout=10000)
            nav.close()
        proc.wait(timeout=10)
        despues = json.loads(ruta.read_text(encoding="utf-8"))
        cuenta = despues["accounts"]["cuenta_ana"]
        assert t.mm.verificar_clave("cuenta_ana", nueva, cuenta)
        assert not t.mm.verificar_clave("cuenta_ana", "Clave-ficticia-cuenta_ana", cuenta)
        assert cuenta["estado"] == antes["accounts"]["cuenta_ana"]["estado"]
        assert not [v for v in despues["sessions"].values()
                    if v.get("usuario") == "cuenta_ana"]
        print("PRUEBA_RESTABLECER_NAVEGADOR_OK")
        return 0
    finally:
        if proc.poll() is None:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           capture_output=True)


if __name__ == "__main__":
    sys.exit(main())
