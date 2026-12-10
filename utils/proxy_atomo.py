"""proxy_atomo.py — deja que GitHub Actions lea Átomo usando la IP de casa.

EL PROBLEMA
Átomo bloquea las IPs de datacenter: GitHub Actions corre en Azure y el sitio
corta el puerto 443 por 3 a 19 minutos. Medido el 10/12: la etapa `atomo` falló
en 2 de 3 corridas completas (1192 s de esperas para nada).

LA SOLUCIÓN
Un proxy HTTP en esta PC (que tiene IP de casa, y Átomo la deja pasar) expuesto
por el túnel de Cloudflare que el proyecto ya usa para la PC de mama. Actions
manda el pedido por el túnel, este proceso lo reenvía a Átomo desde la IP de
casa, y devuelve la respuesta.

    Actions  --HTTPS-->  Cloudflare  -->  esta PC (proxy)  -->  Átomo

Cómo lo usa el scraper: `Atomo.py` no se toca. `utils/http_rapido.py` ya
respeta las variables `HTTPS_PROXY`/`HTTP_PROXY`... no las respeta (usa
`http.client` a mano), así que en su lugar este proxy ESCUCHA como si fuera
Átomo y el scraper se apunta ahí con `ATOMO_HOST_ESPEJO`.

Es un proxy de un solo sitio: solo reenvía a `atomoconviene.com`. No es un
proxy abierto (si alguien encuentra la URL, no puede navegar por ahí).

SEGURIDAD
- Solo acepta pedidos con el token en la ruta (`/t/<TOKEN>/...`).
- Solo reenvía a atomoconviene.com; cualquier otro host se rechaza.
- No guarda nada: es un pasamanos.

Uso:
    python utils\\proxy_atomo.py                    # en esta PC
    python utils\\proxy_atomo.py --puerto 8099
    python utils\\proxy_atomo.py --probar           # un pedido de prueba

Ver utils/TUNEL_ATOMO.md para conectarlo con Actions.
"""
import argparse
import http.client
import http.server
import json
import os
import secrets
import ssl
import sys
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
TOKEN_FILE = BASE / "logs" / "proxy_atomo_token.txt"
LOG = BASE / "logs" / "proxy_atomo.log"

DESTINO = "atomoconviene.com"
PUERTO_DEFECTO = 8099
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

# Cabeceras que NO se copian: son de la conexión, no del pedido.
SALTAR = {
    "host", "connection", "keep-alive", "proxy-authenticate",
    "proxy-authorization", "te", "trailers", "transfer-encoding", "upgrade",
    "accept-encoding",      # se pide sin comprimir: mas simple y menos CPU
    "if-none-match", "if-modified-since",
}


def token_de_la_pc():
    """El token compartido. Se genera una vez y queda en logs/ (gitignored)."""
    if TOKEN_FILE.exists():
        t = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if t:
            return t
    t = secrets.token_urlsafe(24)
    TOKEN_FILE.parent.mkdir(exist_ok=True)
    TOKEN_FILE.write_text(t, encoding="utf-8")
    return t


class Manejador(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "MarketMaxAtomoProxy"

    def log_message(self, formato, *args):
        # Al log del proyecto, no a la consola: la ventana queda limpia.
        try:
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} "
                        f"{self.client_address[0]} {formato % args}\n")
        except OSError:
            pass

    def do_GET(self):
        self._atender("GET")

    def do_POST(self):
        self._atender("POST")

    def _atender(self, metodo):
        tok = self.server.token
        ruta = self.path

        # 1. La ruta tiene que traer el token: /t/<token>/atomo-ecommerce/...
        prefijo = f"/t/{tok}"
        if not ruta.startswith(prefijo):
            self._responder(403, b'{"error":"token invalido"}', "application/json")
            return
        resto = ruta[len(prefijo):]
        if not resto.startswith("/"):
            resto = "/" + resto

        # 2. Cuerpo (para el POST que usa VTEX en otros supers; Átomo es GET).
        largo = int(self.headers.get("Content-Length") or 0)
        cuerpo = self.rfile.read(largo) if largo else None

        # 3. Copiar cabeceras, salteando las de conexión.
        cab = {k: v for k, v in self.headers.items() if k.lower() not in SALTAR}
        cab["Host"] = DESTINO
        cab["User-Agent"] = cab.get("User-Agent") or UA
        cab["Accept-Encoding"] = "identity"

        # 4. Reenviar. Se usa una conexión nueva por pedido: son pocos y así no
        #    queda una conexión rota arrastrándose.
        try:
            ctx = ssl.create_default_context()
            con = http.client.HTTPSConnection(DESTINO, timeout=60, context=ctx)
            con.request(metodo, resto, body=cuerpo, headers=cab)
            r = con.getresponse()
            datos = r.read()
            estado = r.status
            cab_res = {k: v for k, v in r.getheaders()
                       if k.lower() not in ("transfer-encoding", "connection",
                                            "content-encoding", "content-length")}
            con.close()
        except Exception as e:  # noqa: BLE001
            self._responder(502, json.dumps(
                {"error": f"no se pudo llegar a {DESTINO}: {type(e).__name__}"}
            ).encode(), "application/json")
            return

        self._responder(estado, datos, cab_res.get("Content-Type",
                                                   "text/html; charset=utf-8"),
                        cab_res)

    def _responder(self, estado, datos, tipo, cab_extra=None):
        self.send_response(estado)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        for k, v in (cab_extra or {}).items():
            if k.lower() not in ("content-type", "content-length"):
                try:
                    self.send_header(k, v)
                except Exception:  # noqa: BLE001
                    pass
        self.end_headers()
        if datos:
            self.wfile.write(datos)


def probar(puerto, tok, ruta="/atomo-ecommerce/"):
    """Hace un pedido al proxy como lo haría Actions."""
    print(f"probando http://127.0.0.1:{puerto}/t/<token>{ruta}")
    req = urllib.request.Request(f"http://127.0.0.1:{puerto}/t/{tok}{ruta}",
                                 headers={"User-Agent": UA})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            datos = r.read()
            print(f"  HTTP {r.status} en {time.time()-t0:.2f}s ({len(datos)} bytes)")
            if b"product-miniature" in datos:
                print("  la página trae productos: el proxy anda")
            return True
    except Exception as e:  # noqa: BLE001
        print(f"  FALLO: {type(e).__name__}: {e}")
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--puerto", type=int, default=PUERTO_DEFECTO)
    ap.add_argument("--probar", action="store_true",
                    help="solo prueba el proxy que ya esta corriendo")
    ap.add_argument("--token", action="store_true", help="muestra el token")
    a = ap.parse_args()

    tok = token_de_la_pc()

    if a.token:
        print(tok)
        return 0
    if a.probar:
        return 0 if probar(a.puerto, tok) else 1

    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", a.puerto), Manejador)
    servidor.token = tok
    print(f"proxy de Átomo escuchando en http://127.0.0.1:{a.puerto}")
    print(f"token: {tok[:8]}... (completo en {TOKEN_FILE})")
    print(f"log: {LOG}")
    print("Ctrl+C para cortar.")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\ncortado")
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
