"""El Guardián no puede confundir el servidor con el .exe de mamá.

EL INCIDENTE (10/12, 22:10)
  Durante la prueba del paquete para mamá se quedó abierto el `MarketMax.exe`
  desde %TEMP%. Ese .exe también escucha en el 3000, y responde /api/stats.

  El Guardián preguntaba "¿hay algo escuchando en el 3000?". Sí: el .exe.
  Conclusión: "Servidor ya estaba corriendo" y no levantaba `server.js`.

  La página siguió andando, pero con el paquete ESTÁTICO:
    - el semáforo de arriba mostraba solo a VEA (el paquete no dice qué
      supers hay: `"stores":[]`)
    - no estaban Jumbo, Carrefour ni Átomo
    - no había productos con diferencia de precio (`"comparables":0`)

  Se ve igual que "la base se rompió", pero la base estaba perfecta.

LA REGLA
  No alcanza con que algo conteste: tiene que contestar el servidor de verdad.
  /api/stats del paquete trae `"modo":"local"`; el del servidor, no.
"""
import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))

import encender  # noqa: E402

# Puerto de prueba: el servidor de verdad ocupa el 3000 y no se puede mover.
PUERTO = 3001

fallas = 0
oks = 0


def check(nombre, obtenido, esperado):
    global fallas, oks
    if obtenido == esperado:
        oks += 1
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}: esperado {esperado!r}, obtenido {obtenido!r}")


class Falso(BaseHTTPRequestHandler):
    cuerpo = b"{}"

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(self.cuerpo)))
        self.end_headers()
        self.wfile.write(self.cuerpo)

    def log_message(self, *_):
        pass


def levantar(cuerpo):
    clase = type("H", (Falso,), {"cuerpo": cuerpo})
    srv = HTTPServer(("127.0.0.1", PUERTO), clase)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


print("=== el .exe de mamá: modo local -> NO es el servidor ===")
exe = json.dumps({"total": 51949, "comparables": 0, "updated_at": "2026-12-11",
                  "stores": [], "modo": "local"}).encode()
srv = levantar(exe)
check("lo rechaza", encender.servidor_activo(PUERTO), False)
srv.shutdown()
srv.server_close()

print("\n=== con espacios distintos también lo detecta ===")
srv = levantar(b'{"modo": "local", "stores": []}')
check("lo rechaza igual", encender.servidor_activo(PUERTO), False)
srv.shutdown()
srv.server_close()

print("\n=== el servidor de verdad -> sí es el servidor ===")
real = json.dumps({"total": 103486, "comparables": 10475,
                   "updated_at": "2026-12-10T09:51:50+00:00",
                   "stores": [{"id": "vea"}, {"id": "coto"}, {"id": "jumbo"},
                              {"id": "carrefour"}, {"id": "atomo"}]}).encode()
srv = levantar(real)
check("lo acepta", encender.servidor_activo(PUERTO), True)
srv.shutdown()
srv.server_close()

print("\n=== nada escuchando -> False ===")
check("puerto vacío", encender.servidor_activo(PUERTO), False)

print("\n=== algo que no es JSON no rompe ===")
srv = levantar(b"<html>otra cosa</html>")
check("no revienta y no lo da por bueno", encender.servidor_activo(PUERTO), True)
srv.shutdown()
srv.server_close()

print(f"\nRESULTADO: {oks} OK, {fallas} fallas")
sys.exit(1 if fallas else 0)
