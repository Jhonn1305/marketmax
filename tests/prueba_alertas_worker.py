"""Prueba el envío de alertas del EXE a un Worker local simulado."""
import hashlib
import json
import shutil
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from cliente import marketmax as mm  # noqa: E402


class WorkerFalso(BaseHTTPRequestHandler):
    recibidos = []

    def log_message(self, *_):
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        cuerpo = json.loads(self.rfile.read(n).decode("utf-8"))
        WorkerFalso.recibidos.append((self.path, cuerpo))
        salida = json.dumps({"ok": True, "usuario": "cuenta_ana",
                             "alertas": len(cuerpo.get("alertas") or [])}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(salida)))
        self.end_headers()
        self.wfile.write(salida)


def main():
    base = RAIZ.parent / "marketmax-prueba-alertas"
    if base.exists():
        shutil.rmtree(base)
    base.mkdir()
    worker = ThreadingHTTPServer(("127.0.0.1", 0), WorkerFalso)
    hilo = threading.Thread(target=worker.serve_forever, daemon=True)
    hilo.start()
    try:
        url = f"http://127.0.0.1:{worker.server_address[1]}"
        token = "token-ficticio-alertas"
        cuentas = {
            "version": 1,
            "config": {"worker_url": url + "/alertas",
                       "accesos": {"cuenta_ana": "cuenta_ana-codigo-ficticio"}},
            "accounts": {
                "cuenta_ana": {"estado": {"alertas": ["7790001", "7790002"]}},
                "cuenta_bruno": {"estado": {"alertas": ["7799999"]}},
            },
            "sessions": {hashlib.sha256(token.encode()).hexdigest():
                         {"usuario": "cuenta_ana", "expira": 9999999999}},
        }
        ruta = base / "cuentas.json"
        ruta.write_text(json.dumps(cuentas), encoding="utf-8")
        mm.CUENTAS = ruta
        status, datos = mm.publicar_alertas(token)
        assert status == 200 and datos == {"ok": True, "usuario": "cuenta_ana", "alertas": 2}, (status, datos)
        assert WorkerFalso.recibidos == [
            ("/alertas", {"codigo": "cuenta_ana-codigo-ficticio",
                          "alertas": ["7790001", "7790002"]})
        ], WorkerFalso.recibidos
        status, _ = mm.publicar_alertas("token-invalido")
        assert status == 401
        print("PRUEBA_ALERTAS_WORKER_OK")
        return 0
    finally:
        worker.shutdown()
        worker.server_close()


if __name__ == "__main__":
    sys.exit(main())
