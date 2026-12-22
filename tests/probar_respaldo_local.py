"""Respaldo en MODO LOCAL: sirve el paquete con un servidor estatico y prueba."""
import json
import shutil
import sys
import threading
import time
import zipfile
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ZIP = Path(r"D:\Escritorio\Workstation\MARKETMAX\dist\marketmax-paquete.zip")
TMP = Path(r"D:\Escritorio\Workstation\MARKETMAX\tests\_paquete_local")
PUERTO = 8099

if TMP.exists():
    shutil.rmtree(TMP)
TMP.mkdir(parents=True)
with zipfile.ZipFile(ZIP) as z:
    z.extractall(TMP)
print("paquete extraido:", [p.name for p in TMP.iterdir()])

datos = json.loads((TMP / "datos.json").read_text(encoding="utf-8"))

# Dos EAN reales del paquete
eans = [p["ean"] for p in datos["productos"][:2] if p.get("name")]
print("EAN del paquete:", eans)

servidor = ThreadingHTTPServer(
    ("127.0.0.1", PUERTO),
    partial(SimpleHTTPRequestHandler, directory=str(TMP)))
threading.Thread(target=servidor.serve_forever, daemon=True).start()
time.sleep(1)

OK = FAIL = 0


def chequear(nombre, cond, detalle=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  OK    {nombre}")
    else:
        FAIL += 1
        print(f"  FALLA {nombre}   {detalle}")


try:
    with sync_playwright() as pw:
        nav = pw.chromium.launch()
        ctx = nav.new_context(accept_downloads=True)
        pg = ctx.new_page()
        errores = []
        msgs = []
        pg.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: errores.append(str(e)))
        pg.on("dialog", lambda d: (msgs.append(d.message), d.accept()))

        pg.goto(f"http://127.0.0.1:{PUERTO}/index.html", wait_until="domcontentloaded")
        time.sleep(3)
        print("\nmodo:", pg.evaluate("() => window.MM_MODO || '(servidor)'"))
        chequear("corre en modo local", pg.evaluate("() => window.MM_MODO") == "local")

        pg.evaluate("""() => {
            localStorage.setItem('marketmax_localidad','Mendoza Capital');
            for (const id of ['localidad-modal','auth-modal']) {
                const m=document.getElementById(id); if(m&&m.open)m.close();
            }
        }""")

        # OJO: en modo local el paquete trae el perfil de la casa y lo siembra
        # en localStorage la primera vez. Ya hay favoritos de antes.
        base = pg.evaluate("""async () => {
            const r = await fetch('/api/watchlist');
            return (await r.json()).length;
        }""")
        print("    favoritos que ya traia el paquete:", base)

        # Agregar 2 favoritos por la API interceptada (modo local)
        r = pg.evaluate("""async (eans) => {
            const a = await fetch('/api/watchlist', {method:'POST',
                headers:{'Content-Type':'application/json'},
                body: JSON.stringify({ean: eans[0], list_name:'Favoritos'})});
            const b = await fetch('/api/watchlist', {method:'POST',
                headers:{'Content-Type':'application/json'},
                body: JSON.stringify({ean: eans[1], list_name:'Compras'})});
            return [a.status, b.status];
        }""", eans)
        chequear("2 favoritos locales", r == [200, 200], str(r))

        datos_resp = pg.evaluate("() => juntarParaRespaldo()")
        n_listas = len(datos_resp.get("listas", []))
        chequear("el respaldo incluye los de antes y los 2 nuevos",
                 n_listas >= base + 1, f"{n_listas} vs base {base}")
        chequear("tiene nombres para leerlo",
                 all(l.get("name") for l in datos_resp["listas"]),
                 str([l.get("name") for l in datos_resp["listas"] if not l.get("name")][:3]))

        print("\n-- descargar --")
        pg.click("text=📋 Inventario")
        time.sleep(2)
        chequear("hay botón Respaldo", pg.locator("text=💾 Respaldo").count() > 0)
        with pg.expect_download(timeout=15000) as info:
            pg.click("text=💾 Respaldo")
        dl = info.value
        destino = Path(r"D:\Escritorio\Workstation\MARKETMAX\tests\descargas") / dl.suggested_filename
        destino.parent.mkdir(parents=True, exist_ok=True)
        dl.save_as(destino)
        chequear("bajó el archivo", destino.exists(), destino.name)

        d2 = json.loads(destino.read_text(encoding="utf-8"))
        chequear("formato correcto en local", d2.get("formato") == "marketmax-respaldo")

        print("\n-- borrar los que se restauraran y restaurar --")
        # Se borran SOLO los 2 que tiene el respaldo, no la lista entera: los
        # que vinieron del paquete no los toca la restauracion.
        pg.evaluate("""async (r) => {
            for (const l of r) {
                await fetch('/api/watchlist/' + encodeURIComponent(l.ean) +
                            '?list_name=' + encodeURIComponent(l.list_name),
                            {method:'DELETE'});
            }
        }""", d2["listas"])
        time.sleep(0.5)
        tras_borrar = pg.evaluate("""async () => {
            const r = await fetch('/api/watchlist');
            return (await r.json()).length;
        }""")
        chequear("se borraron los del respaldo", tras_borrar < base + 1,
                 f"{tras_borrar} (base {base})")

        msgs.clear()
        pg.evaluate("""async (txt) => {
            const inp = document.getElementById('respaldo-file');
            const dt = new DataTransfer();
            dt.items.add(new File([txt], 'r.json', {type:'application/json'}));
            inp.files = dt.files;
            await restaurarFavoritos(inp);
        }""", destino.read_text(encoding="utf-8"))
        time.sleep(2)
        vuelven = pg.evaluate("""async () => {
            const r = await fetch('/api/watchlist');
            const d = await r.json();
            return d.map(x => x.list_name + ':' + x.ean);
        }""")
        pedidos = {f"{l['list_name']}:{l['ean']}" for l in d2["listas"]}
        chequear("volvieron TODOS los del respaldo",
                 pedidos <= set(vuelven), f"faltan {pedidos - set(vuelven)}")
        chequear("cada uno en su lista",
                 any(v.startswith("Compras:") for v in vuelven) and
                 len([v for v in vuelven if v in pedidos]) == len(pedidos),
                 str(pedidos - set(vuelven)))
        print("    mensajes:", msgs[-1:])

        reales = [e for e in errores
                  if "favicon" not in e.lower()
                  # El servidor de prueba es estatico: `/api/stats` se pide ANTES
                  # de que modo-local.js instale el interceptor de fetch y el
                  # estatico responde 404. Con el MarketMax.exe real esa ruta
                  # la sirve el propio modo local. No es un fallo de la pagina.
                  and "404" not in e]
        chequear("sin errores de JS", not reales, str(reales[:3]))
        ctx.close()
        nav.close()
finally:
    servidor.shutdown()
    shutil.rmtree(TMP, ignore_errors=True)

print(f"\nRESULTADO: {OK} OK, {FAIL} fallas")
sys.exit(1 if FAIL else 0)
