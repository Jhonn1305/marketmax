"""Lectura real, en copia aparte, de raderlycampos y juanserra. No imprime claves."""
import hashlib
import json
import shutil
import sqlite3
import sys
import zipfile
from pathlib import Path

from playwright.sync_api import sync_playwright

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "tests"))
import prueba_cuentas_local as t  # noqa: E402

DB = RAIZ / "db" / "marketmax.db"
ACCESO = RAIZ / "acceso.txt"
BASE = RAIZ.parent / "marketmax-prueba-real"
DESTINO = BASE / "paquete-real"


def codigos():
    salida = {}
    for linea in ACCESO.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        valor = linea.split("=", 1)[1].strip() if "=" in linea else linea
        for usuario in ("raderlycampos", "juanserra"):
            if valor.lower().startswith(usuario.lower() + "-"):
                salida[usuario] = valor
    return salida


def esperados():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    salida = {}
    try:
        for uid, usuario in con.execute("SELECT id, username FROM users"):
            salida[usuario] = {str(r[0]) for r in con.execute(
                "SELECT ean FROM watchlist WHERE user_id = ?", (uid,))}
    finally:
        con.close()
    return salida


def main():
    finales = sorted((RAIZ / "dist").glob("Carpeta-MarketMax-*.zip"))
    assert finales, "no hay ZIP final armado en la copia"
    zpath = finales[-1]
    huella_zip = hashlib.sha256(zpath.read_bytes()).hexdigest()
    if BASE.exists():
        shutil.rmtree(BASE)
    DESTINO.mkdir(parents=True)
    with zipfile.ZipFile(zpath) as z:
        assert set(z.namelist()) == {"MarketMax.html", "MarketMax.exe", "cuentas.json",
                                    "LEEME.txt", "version.json"}, z.namelist()
        cuentas = json.loads(z.read("cuentas.json"))
        assert not cuentas.get("sessions"), "el ZIP final no debe llevar sesiones abiertas"
        for nombre in z.namelist():
            (DESTINO / nombre).write_bytes(z.read(nombre))
    assert hashlib.sha256(zpath.read_bytes()).hexdigest() == huella_zip
    esperado = esperados()
    claves = codigos()
    assert set(claves) == {"raderlycampos", "juanserra"}, set(claves)
    proc = None
    try:
        with sync_playwright() as p:
            nav = p.chromium.launch()
            ctx = nav.new_context()
            ctx.add_init_script("try{localStorage.setItem('marketmax_localidad','Mendoza Capital')}catch(e){}")
            pagina = ctx.new_page()
            errores = []
            pagina.on("pageerror", lambda e: errores.append(str(e)))
            proc, url = t.iniciar_exe(DESTINO)
            pagina.goto(url, wait_until="networkidle")
            t.esperar(pagina, "() => typeof currentUser === 'function'")
            assert pagina.evaluate("() => document.getElementById('auth-modal').open")
            pagina.evaluate("() => closeAuth()")
            invitado = pagina.evaluate("""async () => {
              const r = await fetch('/api/watchlist');
              return {status:r.status, user:currentUser()};
            }""")
            assert invitado == {"status": 401, "user": ""}, invitado
            for usuario in ("raderlycampos", "juanserra"):
                t.login(pagina, usuario, "clave-incorrecta", bien=False)
                assert pagina.evaluate("() => currentUser()") == ""
                t.login(pagina, usuario, claves[usuario])
                filas = pagina.evaluate("() => fetch('/api/watchlist').then(r => r.json())")
                obtenido = {str(r["ean"]) for r in filas}
                assert obtenido == esperado[usuario], (
                    usuario, len(obtenido), len(esperado[usuario]),
                    len(obtenido - esperado[usuario]), len(esperado[usuario] - obtenido))
                print(f"OK lectura real {usuario}: {len(obtenido)} favorito(s) propios")
                t.salir(pagina)
            assert not errores, errores[:2]
            ctx.close()
            nav.close()
        assert hashlib.sha256(zpath.read_bytes()).hexdigest() == huella_zip
        print("PRUEBA_REAL_CUENTAS_OK", zpath.name)
        return 0
    finally:
        t.cerrar_exe(proc)


if __name__ == "__main__":
    sys.exit(main())
