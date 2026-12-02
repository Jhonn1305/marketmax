"""COTO: el servidor nos esta frenando. Se recupera con pausa?

Antes (13:00-17:00) COTO daba 18 MB/s con 8 hilos. Ahora da 3,3 MB/s. Misma PC,
misma red, mismo codigo. Es throttling del servidor por insistir.

Se prueba:
  a) pausa larga (60s) y ver si el primer pedido vuelve a ser rapido
  b) pocos pedidos de a uno
  c) si una sola pagina grande es lenta o solo en conjunto
"""
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "utils"))

import importlib.util  # noqa: E402
spec = importlib.util.spec_from_file_location("COTO", BASE / "COTO" / "COTO.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

from http_rapido import Sesion  # noqa: E402

if __name__ == "__main__":
    ses = Sesion(C.HOST, headers=C.H, timeout=120)
    try:
        print("--- 3 paginas una atras de otra (sin pausa) ---")
        for k in range(3):
            t0 = time.time()
            d = ses.json(C._url(None, None, k * 1000))
            dt = time.time() - t0
            n = len(C.extract_records(d)) if d else 0
            print(f"  pag {k}: {dt:6.2f}s registros={n}")

        print("\n--- esperando 60s para ver si se recupera ---")
        time.sleep(60)

        print("--- 3 paginas despues de la pausa ---")
        for k in range(3):
            t0 = time.time()
            d = ses.json(C._url(None, None, k * 1000))
            dt = time.time() - t0
            n = len(C.extract_records(d)) if d else 0
            print(f"  pag {k}: {dt:6.2f}s registros={n}")
    finally:
        ses.cerrar()
