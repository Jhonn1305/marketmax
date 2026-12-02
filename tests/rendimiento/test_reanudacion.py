"""Prueba de reanudacion: se simula un fallo a la mitad de COTO.

Se ejecuta COTO pero matando el proceso tras unos segundos (como si se cayera la
luz o el sitio cortara). Despues se verifica:
  1. el JSONL bueno NO se toco (sigue con los 38753 de antes)
  2. el estado quedo abierto, con tareas pendientes
  3. la segunda corrida reanuda SOLO lo pendiente y termina bien
"""
import json
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
PY = r"D:\Python\python.exe"
JSONL = BASE / "COTO" / "coto_catalogo_v1.jsonl"
ESTADO = Path(str(JSONL) + ".estado.json")


def lineas(p):
    with open(p, encoding="utf-8") as f:
        return sum(1 for _ in f)


if __name__ == "__main__":
    antes = lineas(JSONL)
    print(f"1) JSONL antes: {antes} lineas")

    # Limpiar el estado para forzar corrida desde cero
    if ESTADO.exists():
        ESTADO.unlink()
    parcial = Path(str(JSONL) + ".parcial")
    if parcial.exists():
        parcial.unlink()

    print("2) lanzando COTO y matandolo a los 6s (simula una caida)...")
    p = subprocess.Popen([PY, "-u", str(BASE / "COTO" / "COTO.py")],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(6)
    p.kill()
    p.wait()
    time.sleep(1)

    despues = lineas(JSONL)
    print(f"3) JSONL despues de la caida: {despues} lineas "
          f"({'INTACTO (correcto)' if despues == antes else 'SE TOCO (MAL)'})")

    if not ESTADO.exists():
        print("   [MAL] no quedo estado: no se podria reanudar")
        sys.exit(1)
    st = json.loads(ESTADO.read_text(encoding="utf-8"))
    print(f"4) estado: terminado={st.get('terminado')} "
          f"completadas={len(st.get('completadas', []))} "
          f"pendientes={len(st.get('pendientes', []))}")
    print(f"   parcial existe: {parcial.exists()}")

    print("\n5) segunda corrida (deberia reanudar)...")
    t0 = time.time()
    r = subprocess.run([PY, "-u", str(BASE / "COTO" / "COTO.py")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    dt = time.time() - t0
    for l in (r.stdout or "").splitlines():
        if any(k in l for k in ("reanud", "pendientes", "paginas a pedir", "FINAL", "checkpoint")):
            print("   ", l)
    print(f"   segunda corrida: {dt:.1f}s, codigo={r.returncode}")
    final = lineas(JSONL)
    print(f"6) JSONL final: {final} lineas ({'OK' if final >= antes else 'PERDIO DATOS'})")
