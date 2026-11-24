"""encender.py — escucha una peticion de encendido y despierta la PC.

Corre en ESTA PC y escucha en la red local el endpoint /encender. Cuando llega
una peticion desde MiMama.bat, hace dos cosas:

  1. Si el servidor MarketMax no esta corriendo, lo levanta.
  2. Si la PC esta suspendida, el simple hecho de recibir trafico ya la despierta
     (gracias a "Descarga ARP" + Wake on Magic Packet activados en la placa).

Importante: esto solo funciona si la PC esta suspendida (S3), no apagada del
todo. Para encender una PC apagada hace falta que el router mande un magic
packet, que es otro mecanismo (ver README, seccion Encendido remoto).

Uso:
    D:\\Python\\python.exe scripts\\encender.py

Queda escuchando en el puerto 8765. Probar desde otra PC de la red:
    curl http://192.168.1.46:8765/ping
"""
import json
import os
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PUERTO = 8765
LOG_FILE = BASE_DIR / "logs" / "encender.log"
APP_DIR = BASE_DIR / "app"


def log(msg):
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    linea = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(linea, flush=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(linea + "\n")


def servidor_activo():
    """True si algo escucha en el 3000."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", 3000)) == 0


def levantar_servidor():
    """Arranca node server.js en segundo plano si no esta corriendo."""
    if servidor_activo():
        log("Servidor ya estaba corriendo.")
        return "ya-estaba"

    log("Servidor apagado: levantandolo...")
    logf = LOG_FILE.parent / "server.log"
    with open(logf, "a", encoding="utf-8") as out:
        subprocess.Popen(
            ["node", "server.js"],
            cwd=str(APP_DIR),
            stdout=out,
            stderr=out,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )

    import time
    for _ in range(30):
        time.sleep(1)
        if servidor_activo():
            log("Servidor arriba en http://localhost:3000")
            return "levantado"

    log("[AVISO] El servidor no respondio en 30s. Revisar logs/server.log")
    return "fallo"


def url_publica_actual():
    """Lee la URL del tunel publicada por arrancar.bat. None si no hay."""
    f = BASE_DIR / "logs" / "url_publica.txt"
    try:
        texto = f.read_text(encoding="utf-8").strip()
        return texto or None
    except Exception:
        return None


def cloudflared_corriendo():
    """True si el proceso cloudflared esta vivo."""
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq cloudflared.exe", "/NH"],
            capture_output=True, text=True, timeout=10,
        ).stdout.lower()
        return "cloudflared.exe" in out
    except Exception:
        return False


def tunel_conectado():
    """True solo si cloudflared esta REALMENTE conectado a Cloudflare.

    Estar vivo no alcanza: el proceso puede quedar zombi (conexion caida,
    hostname ya borrado por Cloudflare, PC que desperto mal). En ese estado
    tasklist lo ve, /quicktunnel devuelve una URL vieja, y el .exe falla
    igual. /ready es el unico que dice la verdad: 200 = conectado, 503 = no.
    """
    import urllib.request
    try:
        with urllib.request.urlopen("http://127.0.0.1:20241/ready", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def matar_cloudflared():
    """Termina todos los cloudflared vivos (para reemplazarlos por uno sano)."""
    try:
        subprocess.run(["taskkill", "/F", "/IM", "cloudflared.exe"],
                       capture_output=True, timeout=15)
        time.sleep(1)
        return True
    except Exception:
        return False


def levantar_tunel():
    """Arranca cloudflared y espera a que publique una URL nueva."""
    if cloudflared_corriendo():
        url = url_publica_actual()
        if url and tunel_conectado():
            log("El tunel ya estaba corriendo y responde.")
            return {"estado": "ya-estaba", "url": url}
        # Proceso vivo pero sordo: hay que matarlo, si no el puerto 20241
        # queda tomado por el zombi y el nuevo cloudflared no puede publicar.
        log("cloudflared esta vivo pero NO conectado. Reiniciandolo...")
        matar_cloudflared()

    cf = localizar_cloudflared()
    if not cf:
        log("[ERROR] No encuentro cloudflared.exe")
        return {"estado": "sin-cloudflared", "url": None}

    log("Levantando tunel...")
    logs = BASE_DIR / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    urlfile = logs / "url_publica.txt"

    # Borramos la URL vieja para no devolver una que ya no sirve
    try:
        urlfile.unlink()
    except FileNotFoundError:
        pass

    with open(logs / "cloudflared-descartado.log", "a", encoding="utf-8") as out:
        subprocess.Popen(
            [cf, "tunnel", "--url", "http://localhost:3000", "--no-autoupdate",
             "--metrics", "127.0.0.1:20241"],
            stdout=out, stderr=out,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )

    # cloudflared publica la URL en su endpoint de metricas
    import json as _json
    import urllib.request
    for _ in range(40):
        time.sleep(2)
        try:
            with urllib.request.urlopen(
                "http://127.0.0.1:20241/quicktunnel", timeout=2
            ) as r:
                host = _json.loads(r.read()).get("hostname")
            if host:
                url = f"https://{host}"
                urlfile.write_text(url, encoding="utf-8")
                log(f"Tunel arriba: {url}")
                return {"estado": "levantado", "url": url}
        except Exception:
            continue

    log("[AVISO] cloudflared no publico URL en 80s.")
    return {"estado": "timeout", "url": None}


def localizar_cloudflared():
    for p in (
        r"C:\Program Files (x86)\cloudflared\cloudflared.exe",
        r"C:\Program Files\cloudflared\cloudflared.exe",
    ):
        if Path(p).exists():
            return p
    return None


class Handler(BaseHTTPRequestHandler):
    def _responder(self, codigo, payload):
        cuerpo = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        origen = self.client_address[0]

        if self.path == "/ping":
            self._responder(200, {
                "ok": True,
                "servidor": servidor_activo(),
                "host": socket.gethostname(),
            })
            return

        if self.path.startswith("/encender"):
            log(f"Peticion de encendido desde {origen}")
            estado = levantar_servidor()
            self._responder(200, {
                "ok": estado in ("levantado", "ya-estaba"),
                "estado": estado,
                "url_local": "http://192.168.1.46:3000",
            })
            return

        if self.path.startswith("/tunel"):
            log(f"Peticion de tunel desde {origen}")
            info = levantar_tunel()
            self._responder(200, {"ok": info["url"] is not None, **info})
            return

        self._responder(404, {"ok": False, "error": "ruta desconocida"})

    def log_message(self, fmt, *args):
        pass  # silencio: ya logueamos nosotros


def puerto_ocupado():
    """True si otra instancia ya esta escuchando en PUERTO."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", PUERTO)) == 0


def main():
    # Si ya hay un guardian corriendo, no arrancamos otro: dos instancias
    # pelearian por el puerto y la segunda quedaria colgada.
    if puerto_ocupado():
        log(f"Ya hay un guardian escuchando en {PUERTO}. Salgo.")
        return 0

    log(f"Escuchando en el puerto {PUERTO}...")
    try:
        srv = ThreadingHTTPServer(("0.0.0.0", PUERTO), Handler)
    except OSError as e:
        log(f"No pude abrir el puerto {PUERTO}: {e}. Salgo.")
        return 1
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        log("Detenido por el usuario.")
        return 0


# ---------------------------------------------------------------------------
#  Modo superviviente: envuelve al guardian y lo relanza si muere.
#
#  La PC se suspende por inactividad y al despertar Windows cierra los procesos
#  sin ventana (0xC000013A). El guardian moria a las pocas horas y ahi quedaba:
#  nadie podia pedir el tunel hasta el proximo inicio de sesion.
#
#  Este bucle corre al guardian como hijo y lo levanta de nuevo si desaparece.
# ---------------------------------------------------------------------------

def vigilar_para_siempre():
    """Corre el guardian y lo relanza cada vez que muere.

    Un solo proceso: si el hijo muere, se levanta otro. Si este proceso muriera
    (Windows lo cierra al suspender la PC), la tarea "MarketMax - Guardian" lo
    vuelve a arrancar en el proximo inicio de sesion.

    Se espera mas si el hijo salio con 0 (puerto ya tomado por otro sano):
    reintentar rapido solo consumiria CPU y llenaria el log.
    """
    log("Modo superviviente activo.")
    while True:
        espera = 10
        try:
            p = subprocess.Popen(
                [sys.executable, str(Path(__file__).resolve())],
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
            )
            p.wait()
            codigo = p.returncode
        except Exception as e:
            log(f"[AVISO] No pude lanzar el guardian: {e}")
            codigo = -1

        if codigo == 0:
            # Otro guardian ya estaba sano escuchando. No competimos: esperamos
            # a que ese muera (o a que Windows cierre todo al suspender).
            espera = 60
        log(f"El guardian termino (codigo {codigo}). Reintento en {espera}s...")
        time.sleep(espera)


if __name__ == "__main__":
    if "--para-siempre" in sys.argv:
        try:
            raise SystemExit(vigilar_para_siempre())
        except KeyboardInterrupt:
            pass
    else:
        raise SystemExit(main())
