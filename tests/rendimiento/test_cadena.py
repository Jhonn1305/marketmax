"""Prueba de la cadena: que haga lo que se pidio.

Se prueba SIN tocar los scrapers reales:
  1. una etapa que falla siempre -> la cadena sigue y la reintenta al final
  2. una etapa que falla 1 vez y despues anda -> se recupera en el reintento
  3. el diagnostico queda escrito con el motivo
"""
import json
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
PY = r"D:\Python\python.exe"
FAKE = BASE / "tests" / "rendimiento" / "_falso_falla.py"
CONTADOR = BASE / "tests" / "rendimiento" / "_contador.txt"

GUION = '''"""Etapa falsa: falla las primeras N veces y despues anda."""
import sys, pathlib
CONT = pathlib.Path(r"{contador}")
n = int(CONT.read_text()) if CONT.exists() else 0
n += 1
CONT.write_text(str(n))
print(f"intento numero {{n}}")
if n <= {fallos}:
    print("simulando un fallo de red")
    sys.exit(1)
print("OK ahora")
'''


def crear(fallos):
    FAKE.write_text(GUION.format(contador=CONTADOR, fallos=fallos), encoding="utf-8")


def limpiar():
    for p in (FAKE, CONTADOR):
        if p.exists():
            p.unlink()


def correr_cadena(etapas, timeout=180):
    """Corre cadena.py con una lista de etapas inyectada."""
    codigo = f'''
import sys, json, time
from pathlib import Path
sys.path.insert(0, r"{BASE / 'utils'}")
import cadena

codigo = cadena.main
etapas_orig = cadena.ETAPAS
cadena.ETAPAS = {etapas!r}

# Reemplazar el sleep de 10-30s por uno corto para que la prueba no tarde.
_orig_sleep = time.sleep
time.sleep = lambda s: _orig_sleep(min(s, 0.5))

sys.exit(codigo())
'''
    t0 = time.time()
    r = subprocess.run([PY, "-u", "-c", codigo], cwd=str(BASE),
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout)
    return r, time.time() - t0


if __name__ == "__main__":
    print("=" * 60)
    print("PRUEBA 1: una etapa que falla SIEMPRE")
    print("=" * 60)
    crear(fallos=99)
    r, dt = correr_cadena([("falsa", str(FAKE.relative_to(BASE)), 2, ())])
    print(r.stdout)
    print(f"codigo de salida de la cadena: {r.returncode} (se espera 1)")
    print(f"veces que corrio la etapa: {CONTADOR.read_text()} (se espera 3 = 1 + 2 reintentos)")
    print()

    print("=" * 60)
    print("PRUEBA 2: una etapa que falla la primera vez y despues anda")
    print("=" * 60)
    limpiar()
    crear(fallos=1)
    r, dt = correr_cadena([("falsa", str(FAKE.relative_to(BASE)), 2, ())])
    print(r.stdout)
    print(f"codigo de salida: {r.returncode} (se espera 0)")

    print()
    print("=" * 60)
    print("PRUEBA 3: dependencia rota (una etapa depende de otra que fallo)")
    print("=" * 60)
    limpiar()
    crear(fallos=99)
    r, dt = correr_cadena([
        ("base", str(FAKE.relative_to(BASE)), 0, ()),
        ("dependiente", "utils/checkpoint.py", 0, ("base",)),
    ])
    print(r.stdout)

    limpiar()
