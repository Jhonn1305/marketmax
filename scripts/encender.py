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
import http.client
import json
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PUERTO = 8765
LOG_FILE = BASE_DIR / "logs" / "encender.log"
APP_DIR = BASE_DIR / "app"
METRICAS = ("127.0.0.1", 20241)


def log(msg):
    """Escribe en logs/encender.log. NUNCA levanta excepcion.

    Este proceso corre con pythonw.exe (sin consola), asi que sys.stdout es
    None. Un print() ahi explota con AttributeError y se lleva puesto al
    guardian entero. El archivo es lo que importa; la consola es un extra.
    """
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    linea = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    try:
        if sys.stdout is not None:
            print(linea, flush=True)
    except Exception:
        pass
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
    except Exception:
        pass


def servidor_activo(puerto=3000):
    """True si sobre el puerto responde el servidor de MarketMax DE VERDAD.

    POR QUE NO ALCANZA CON "hay algo escuchando"
      El 10/12 se quedo abierto el `MarketMax.exe` de una prueba. Tambien usa el
      3000, asi que el Guardian lo dio por bueno y no levanto `server.js`. La
      pagina siguio andando... con el paquete estatico del .exe: sin semaforo
      arriba (solo VEA), sin Jumbo/Carrefour/Atomo, y sin productos con
      diferencia de precio. Ese `.exe` contesta `"modo":"local"`.

    La diferencia es chica pero alcanza: el servidor de MarketMax nunca dice
    `"modo":"local"` en /api/stats (lo agregaria el adaptador del paquete).
    """
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/stats",
                                    timeout=4) as r:
            cuerpo = r.read().decode("utf-8", "replace")
    except Exception:  # noqa: BLE001
        return False
    if '"modo":"local"' in cuerpo.replace(" ", ""):
        log("[AVISO] el 3000 lo ocupa OTRO MarketMax (el paquete .exe), no el"
            " servidor: la pagina no tendria semaforo ni comparaciones")
        return False
    return True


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

    Se llama de vez en cuando, no en bucle: el socket se cierra siempre abajo.
    """
    conn = None
    try:
        conn = http.client.HTTPConnection(*METRICAS, timeout=3)
        conn.request("GET", "/ready")
        return conn.getresponse().status == 200
    except Exception:
        return False
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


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
        # 127.0.0.1 y NO localhost: en Windows, localhost resuelve primero a
        # ::1 (IPv6). Node escucha solo en IPv4, asi que cloudflared intentaba
        # [::1]:3000, fallaba, y el tunel devolvia 502 aunque estuviera sano.
        subprocess.Popen(
            [cf, "tunnel", "--url", "http://127.0.0.1:3000", "--no-autoupdate",
             "--metrics", "127.0.0.1:20241"],
            stdout=out, stderr=out,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )

    # cloudflared publica la URL en su endpoint de metricas. Se le pregunta
    # hasta que responde, pero de a UNA conexion por vez y cerrándola siempre.
    # El bucle viejo quedaba con sockets colgados y se comia los errores.
    t0 = time.time()
    intentos = 0
    ultimo_error = None
    while time.time() - t0 < 80:
        if cloudflared_murio():
            log("[AVISO] cloudflared se cerro solo. Revisar logs/cloudflared-descartado.log")
            return {"estado": "cloudflared-murio", "url": None}

        intentos += 1
        host, error = _preguntar_metricas("/quicktunnel")
        if host:
            url = f"https://{host}"
            urlfile.write_text(url, encoding="utf-8")
            log(f"Tunel arriba: {url} (intento {intentos})")
            return {"estado": "levantado", "url": url}

        # Un error distinto al de "todavia no esta" merece quedar en el log:
        # antes se perdia y parecia que el tunel no habia arrancado.
        if error != ultimo_error:
            log(f"[INFO] cloudflared todavia no publico la URL ({error})")
            ultimo_error = error
        time.sleep(2)

    log(f"[AVISO] cloudflared no publico URL en 80s ({intentos} intentos, ultimo error: {ultimo_error}).")
    return {"estado": "timeout", "url": None}


def cloudflared_murio():
    """True si cloudflared ya no esta vivo (no tiene sentido seguir esperando)."""
    return not cloudflared_corriendo()


def _preguntar_metricas(ruta):
    """Pide una ruta al servidor de metricas de cloudflared. (dato, error).

    Usa http.client y cierra la conexion SIEMPRE en finally. Con
    urllib.request.urlopen dentro de un bucle, Windows acumula sockets sin
    cerrar hasta agotar los handles, y entonces todo falla en silencio.
    """
    conn = None
    try:
        conn = http.client.HTTPConnection(*METRICAS, timeout=3)
        conn.request("GET", ruta)
        r = conn.getresponse()
        if r.status != 200:
            return None, f"HTTP {r.status}"
        datos = json.loads(r.read().decode("utf-8", "replace"))
        if not isinstance(datos, dict):
            return None, "respuesta no es un objeto JSON"
        return datos.get("hostname"), None
    except ConnectionRefusedError:
        # Lo normal los primeros segundos: cloudflared todavia no abrio el puerto.
        return None, "puerto de metricas cerrado"
    except (TimeoutError, socket.timeout):
        return None, "sin respuesta (timeout)"
    except json.JSONDecodeError:
        return None, "respuesta no es JSON"
    except OSError as e:
        return None, f"error de red: {e}"
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass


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

    # TÚNEL DE ÁTOMO, en segundo plano.
    # Atomo le bloquea la IP a GitHub Actions. Este tunel deja que Actions lea
    # Atomo saliendo por esta PC (IP de casa). Se levanta aca porque el guardian
    # ya arranca al iniciar sesion, y ademas deja la URL nueva en los secretos
    # del repo: la URL del quick tunnel cambia en cada reinicio.
    # Si falla (por ejemplo, Cloudflare devuelve 429), no rompe nada: el
    # workflow sigue funcionando con Atomo directo.
    try:
        import subprocess
        subprocess.Popen(
            [sys.executable, "-X", "utf8", str(BASE_DIR / "utils" / "tunel_atomo.py")],
            cwd=str(BASE_DIR),
            stdout=open(BASE_DIR / "logs" / "tunel_atomo_stdout.log", "a",
                        encoding="utf-8"),
            stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        log("Tunel de Atomo lanzado en segundo plano")
    except Exception as e:  # noqa: BLE001
        log(f"[AVISO] no se pudo lanzar el tunel de Atomo: {e}")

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


if __name__ == "__main__":
    # Un solo proceso, sin supervisor. Se probo que el guardian sobrevive a la
    # suspension (14 reanudaciones seguidas), asi que no hay nada que vigilar.
    #
    # El viejo modo --para-siempre lanzaba al guardian como hijo y lo relanzaba
    # si moria, pero: (1) abria una ventana de consola, (2) si el padre moria
    # dejaba al hijo huerfano sin supervisor, y (3) no resolvia nada, porque el
    # proceso nunca muere. La tarea "MarketMax - Guardian" lo arranca al iniciar
    # sesion y con eso alcanza.
    raise SystemExit(main())
