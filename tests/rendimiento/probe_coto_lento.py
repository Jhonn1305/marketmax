"""Por que COTO tardo 120s ahora y 8s antes?

Misma consulta, mismo numero de paginas (60 pedidos, 8 hilos). La diferencia
puede ser:
  a) throttling temporal del servidor (estamos pidiendo mucho seguido)
  b) el estado del checkpoint forzando algo
  c) simple varianza
Se repite el barrido de descarga 3 veces para ver si se estabiliza.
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

from http_rapido import pedir_varios  # noqa: E402

if __name__ == "__main__":
    rutas = C._bloques(None)
    print(f"{len(rutas)} rutas")

    for intento in range(3):
        for hilos in (8, 16):
            t0 = time.time()
            cuerpos = pedir_varios(C.HOST, C.H, rutas, hilos=hilos, timeout=90)
            dt = time.time() - t0
            ok = sum(1 for c in cuerpos if c)
            mb = sum(len(c) for c in cuerpos if c) / 1e6
            print(f"  intento {intento} hilos={hilos:<3} {dt:6.2f}s ok={ok}/{len(cuerpos)} "
                  f"{mb:6.1f} MB -> {mb / dt:5.2f} MB/s")
        time.sleep(3)
