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

        self._responder(404, {"ok": False, "error": "ruta desconocida"})

    def log_message(self, fmt, *args):
        pass  # silencio: ya logueamos nosotros


def main():
    log(f"Escuchando en el puerto {PUERTO}...")
    srv = ThreadingHTTPServer(("0.0.0.0", PUERTO), Handler)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        log("Detenido por el usuario.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
