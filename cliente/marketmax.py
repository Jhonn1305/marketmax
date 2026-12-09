r"""MarketMax en la PC de mama: baja el paquete y abre la pagina.

Hace todo solo, sin que ella toque nada:

  1. Mira en GitHub cual es el ultimo release de datos.
  2. Si ya tiene esos datos, no baja nada y abre la pagina al instante.
  3. Si hay datos nuevos, baja el zip, lo descomprime y abre la pagina.
  4. Abre el navegador en http://127.0.0.1:3000 con lo que haya.

DONDE SE GUARDA LO QUE LA PERSONA CAMBIA:
en el `localStorage` del navegador, NO en esta carpeta. Eso quiere decir que
los favoritos que agregue sobreviven a cerrar y volver a abrir (probado),
pero viven atados al navegador y al puerto: siempre el mismo 127.0.0.1:3000.
Si un dia cambia el puerto o abre la direccion con otro nombre, el navegador
lo trata como otro sitio y parecen perdidos.

OJO: esta carpeta NO se borra en cada apertura. Un `.exe` envolvente que se
extraiga a una carpeta temporal borraria el historial acumulado cada vez; por
eso se guarda en %LOCALAPPDATA%\MarketMax.

Guarda el historial de precios de las versiones anteriores: el paquete nuevo
trae los ultimos DIAS_HISTORIAL dias, y lo que ya tenia de antes se fusiona
para que el grafico "Ver mas" no pierda el pasado.

POR QUE HAY UN SERVIDOR LOCAL:
un HTML abierto como archivo (file://) NO puede leer un JSON por fetch: el
navegador lo bloquea por seguridad. Con un mini-servidor en 127.0.0.1 si puede.
Son dos rutas, no hace falta nada mas.

Uso:
  python cliente\\marketmax.py            (uso normal)
  python cliente\\marketmax.py --offline  (no busca datos nuevos)
"""
import argparse
import io
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# ------------------------------------------------------------------ config
REPO = "Jhonn1305/marketmax"
PUERTO = 3000
# Donde se guardan los datos en la PC de mama. Si un dia se quiere borrar todo,
# se borra esta carpeta y listo.
DATOS = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "MarketMax"
VERSION_F = DATOS / "version.json"
DATOS_F = DATOS / "datos.json"
HISTORIAL_F = DATOS / "historial-viejo.json"
INDICE_F = DATOS / "index.html"


def log(msg=""):
    print(msg, flush=True)


# ------------------------------------------------------------------ descarga
def ultimo_release():
    """Devuelve (tag, url_del_zip) del ultimo release de datos, o (None, None).

    Marca `sin_permiso` en el llamador cuando GitHub responde 404: en un repo
    publico 404 significa "no hay releases todavia"; en uno privado significa
    "no tengo permiso de leer". El mensaje al usuario cambia segun el caso.
    """
    api = f"https://api.github.com/repos/{REPO}/releases"
    req = urllib.request.Request(api, headers={"User-Agent": "MarketMax"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            releases = json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            log("  GitHub respondió 404.")
            log(f"  Con un repositorio PRIVADO ese 404 significa 'sin permiso'.")
            log(f"  El repo {REPO} tiene que ser PUBLICO, o configurar un token.")
        elif e.code == 403:
            log("  GitHub bloqueó la consulta (límite de pedidos). Probá más tarde.")
        else:
            log(f"  GitHub respondió {e.code}.")
        return None, None
    except (urllib.error.URLError, TimeoutError) as e:
        log(f"  No pude llegar a GitHub: {e}")
        log("  Revisá la conexión a internet.")
        return None, None

    if not releases:
        log("  El repositorio no tiene ningún release publicado todavía.")
        log("  El paquete se publica solo con la actualización diaria.")
        return None, None

    for rel in releases:
        if not rel.get("tag_name", "").startswith("datos-"):
            continue
        for asset in rel.get("assets", []):
            if asset["name"].endswith(".zip"):
                return rel["tag_name"], asset["browser_download_url"]
    log("  Hay releases pero ninguno tiene el paquete (.zip).")
    return None, None


def version_local():
    if not VERSION_F.exists():
        return None
    try:
        return json.loads(VERSION_F.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def bajar(tag, url):
    """Baja el zip a memoria y lo descomprime. Fusiona el historial viejo."""
    log(f"  bajando {tag} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "MarketMax"})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = r.read()
    log(f"  {len(data) / 1024 / 1024:.1f} MB recibidos")

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        nombres = z.namelist()
        if "datos.json" not in nombres:
            raise ValueError("el paquete no tiene datos.json")

        # El historial viejo se guarda ANTES de pisar datos.json: el paquete
        # nuevo solo trae los ultimos dias y el grafico perderia el pasado.
        if DATOS_F.exists():
            try:
                viejo = json.loads(DATOS_F.read_text(encoding="utf-8"))
                hist = viejo.get("historial") or {}
                if hist:
                    HISTORIAL_F.write_text(json.dumps(hist, separators=(",", ":")),
                                           encoding="utf-8")
                    log(f"  historial previo guardado ({len(hist):,} productos)")
            except (OSError, ValueError):
                pass

        for n in nombres:
            destino = DATOS / n
            destino.parent.mkdir(parents=True, exist_ok=True)
            destino.write_bytes(z.read(n))


def fusionar_historial():
    """Suma al historial nuevo los dias que ya tenia de antes. Sin perder nada."""
    if not (HISTORIAL_F.exists() and DATOS_F.exists()):
        return
    try:
        nuevo = json.loads(DATOS_F.read_text(encoding="utf-8"))
        viejo = json.loads(HISTORIAL_F.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return

    hist = nuevo.setdefault("historial", {})
    agregados = 0
    for ean, fechas in viejo.items():
        destino = hist.setdefault(ean, {})
        for fecha, precios in fechas.items():
            if fecha not in destino:          # el dato nuevo manda
                destino[fecha] = precios
                agregados += 1
    if agregados:
        DATOS_F.write_text(json.dumps(nuevo, ensure_ascii=False, separators=(",", ":")),
                           encoding="utf-8")
        log(f"  historial fusionado: +{agregados:,} dias de versiones anteriores")
    # Ya esta adentro: el archivo viejo no hace falta mas.
    HISTORIAL_F.unlink(missing_ok=True)


def actualizar():
    """Deja los datos en DATOS. Devuelve 'actualizado' o 'al_dia'."""
    DATOS.mkdir(parents=True, exist_ok=True)
    tag_remoto, url = ultimo_release()
    if not tag_remoto:
        # Si ya hay datos en esta PC, se abre igual con esos: nunca se deja a la
        # persona sin poder ver nada por un problema de red.
        log("  No hay datos nuevos para bajar.")
        return "al_dia" if DATOS_F.exists() else "sin_datos"

    local = version_local()
    if local and tag_remoto == f"datos-{local.get('fecha_datos')}":
        log(f"  ya tenes los datos del {local.get('fecha_datos')}")
        return "al_dia"

    try:
        bajar(tag_remoto, url)
    except (urllib.error.URLError, urllib.error.HTTPError, ValueError,
            zipfile.BadZipFile, TimeoutError) as e:
        log(f"  no pude bajar los datos nuevos: {e}")
        return "al_dia" if DATOS_F.exists() else "sin_datos"

    fusionar_historial()
    return "actualizado"


# ------------------------------------------------------------------ servidor
class Manejador(BaseHTTPRequestHandler):
    """Sirve index.html y datos.json. Nada mas: no hay API, no hay base."""

    def do_GET(self):
        ruta = self.path.split("?")[0]
        # /api/stats es lo PRIMERO que pide la pagina. Tiene que contestar antes
        # de que se cargue modo-local.js (es lo que distingue "servidor de
        # verdad" de "paquete local"). Por eso el mini-servidor lo responde.
        if ruta == "/api/stats":
            v = version_local() or {}
            corpo = json.dumps({
                "total": v.get("productos", 0), "comparables": 0,
                "updated_at": v.get("fecha_datos"), "stores": [], "modo": "local",
            }).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
            return
        if ruta in ("/", "/index.html"):
            archivo, tipo = INDICE_F, "text/html; charset=utf-8"
        elif ruta == "/datos.json":
            archivo, tipo = DATOS_F, "application/json; charset=utf-8"
        elif ruta == "/modo-local.js":
            archivo, tipo = DATOS / "modo-local.js", "application/javascript; charset=utf-8"
        elif ruta == "/api/version":
            corpo = json.dumps(version_local() or {}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(corpo)))
            self.end_headers()
            self.wfile.write(corpo)
            return
        else:
            self.send_error(404)
            return

        if not archivo.exists():
            self.send_error(404)
            return
        corpo = archivo.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "no-store")   # siempre el dato nuevo
        self.end_headers()
        self.wfile.write(corpo)

    def log_message(self, *_):
        pass   # sin ruido en la consola de mama


class Servidor(ThreadingHTTPServer):
    # En Windows, SO_REUSEADDR permite que DOS procesos escuchen el MISMO
    # puerto. Con eso, si mama hace doble clic dos veces, los dos servidores
    # arrancan y las peticiones van a cualquiera: una instancia puede servir
    # una pagina que apunta a los datos de la otra. Poniendolo en False, la
    # segunda vez falla con "puerto en uso" y se puede detectar.
    allow_reuse_address = False


def puerto_ocupado():
    """True si ya hay algo escuchando en PUERTO (una instancia previa)."""
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", PUERTO)) == 0


def arrancar_servidor():
    srv = Servidor(("127.0.0.1", PUERTO), Manejador)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true", help="no busca datos nuevos")
    ap.add_argument("--no-abrir", action="store_true", help="no abre el navegador")
    a = ap.parse_args()

    log("=" * 52)
    log("  MarketMax")
    log("=" * 52)

    # Si ya hay una instancia abierta, no se levanta otra: se reusa. Si no,
    # mama termina con dos ventanas y dos servidores peleando el puerto.
    if puerto_ocupado():
        url = f"http://127.0.0.1:{PUERTO}/"
        log()
        log("  MarketMax ya estaba abierto.")
        log(f"  Abriendo de nuevo: {url}")
        if not a.no_abrir:
            webbrowser.open(url)
        tiempo = 8
        log(f"  Esta ventana se cierra sola en {tiempo} segundos.")
        time.sleep(tiempo)
        return 0

    if not a.offline:
        log("[1/2] Buscando datos nuevos...")
        estado = actualizar()
    else:
        estado = "al_dia" if DATOS_F.exists() else "sin_datos"

    if estado == "sin_datos":
        log()
        log("  No hay datos en esta PC y no se pudo bajar el paquete.")
        log()
        log("  Si el mensaje de arriba dijo 404 o 'sin permiso':")
        log(f"    el repositorio {REPO} tiene que ser PUBLICO,")
        log("    o pedile a quien lo mantiene un paquete para copiar a mano.")
        log()
        input("  Enter para cerrar...")
        return 1

    if estado == "actualizado":
        v = version_local() or {}
        log(f"[2/2] Datos del {v.get('fecha_datos', '?')} "
            f"({v.get('productos', 0):,} productos). Abriendo...")
    else:
        log("[2/2] Abriendo con los datos que ya tenías...")

    try:
        srv = arrancar_servidor()
    except OSError as e:
        # El puerto estaba ocupado pero la consulta previa dijo que no: es una
        # carrera entre dos doble clics. Se avisa sin traceback crudo.
        log()
        log(f"  No pude abrir el puerto {PUERTO}: {e}")
        log("  Probablemente ya hay otra ventana de MarketMax abierta.")
        input("  Enter para cerrar...")
        return 1

    url = f"http://127.0.0.1:{PUERTO}/"
    if not a.no_abrir:
        webbrowser.open(url)
    log()
    log(f"  Abierto en {url}")
    log("  Para cerrar: cerrá esta ventana.")
    log()
    try:
        srv.serve_forever  # mantiene vivo el proceso
        threading.Event().wait()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
