"""COTO: buscar los hilos que mejor se adapten a su varianza.

Algunas paginas tardan 1s y otras 45s, al azar. Con pocos hilos una pagina
lenta bloquea el avance; con muchos, mas paginas lentas en simultaneo.

Se mide el tiempo TOTAL del catalogo (60 paginas) con 4, 8, 12, 16 y 24 hilos.
Tambien se prueba "cola dinamica": los hilos toman trabajo de una cola comun
(que es lo que hace pedir_varios), vs tandas fijas.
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
    print(f"{len(rutas)} paginas, ~{len(rutas) * 6.5:.0f} MB\n")

    for hilos in (4, 6, 8, 12, 16, 24):
        t0 = time.time()
        cuerpos = pedir_varios(C.HOST, C.H, rutas, hilos=hilos, timeout=150)
        dt = time.time() - t0
        ok = sum(1 for c in cuerpos if c)
        mb = sum(len(c) for c in cuerpos if c) / 1e6
        print(f"  hilos={hilos:<3} {dt:6.2f}s ok={ok}/{len(cuerpos)} {mb:6.1f} MB -> {mb / dt:5.2f} MB/s")
        time.sleep(2)
