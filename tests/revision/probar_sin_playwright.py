# -*- coding: utf-8 -*-
r"""¿La cadena diaria funciona SIN playwright instalado?

El runner de Actions no instala playwright (solo curl_cffi). Lo usan
verificar_web.py y VEA_prices_playwright.py, que NO son parte de la cadena.
"""
import subprocess
import sys
from pathlib import Path

RAIZ = Path("D:/Escritorio/MARKETMAX")
PY = sys.executable


def corre(etiqueta, codigo):
    """Ejecuta codigo en un subproceso que NO puede importar playwright."""
    return subprocess.run(
        [PY, "-X", "utf8", "-c", codigo],
        cwd=str(RAIZ), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=120)


# Truco: se mete un finder que hace fallar import playwright, como en el runner.
BLOQUEO = """
import sys
class Bloquea:
    def find_module(self, name, path=None):
        if name == 'playwright' or name.startswith('playwright.'):
            raise ImportError("playwright NO instalado (simula el runner)")
        return None
    def find_spec(self, name, path=None, target=None):
        if name == 'playwright' or name.startswith('playwright.'):
            raise ImportError("playwright NO instalado (simula el runner)")
        return None
sys.meta_path.insert(0, Bloquea())
"""

print("=== 1) ¿cadena.py importa playwright al arrancar? ===")
r = corre("cadena", BLOQUEO + """
import importlib.util
spec = importlib.util.spec_from_file_location('cadena', 'utils/cadena.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
print('OK: cadena.py importa sin playwright')
print('   etapas:', len(m.ETAPAS))
""")
print(r.stdout or r.stderr)

print("=== 2) ¿Carrefour.py importa playwright al arrancar? ===")
r = corre("carrefour", BLOQUEO + """
import importlib.util, sys
sys.path.insert(0, 'CARREFOUR')
sys.path.insert(0, 'utils')
spec = importlib.util.spec_from_file_location('CF', 'CARREFOUR/Carrefour.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
print('OK: Carrefour.py importa sin playwright')
""")
print(r.stdout or r.stderr)

print("=== 3) ¿verificar_web falla si se usa sin playwright? (esperado) ===")
r = corre("verificar_web", BLOQUEO + """
import sys
sys.path.insert(0, 'CARREFOUR')
try:
    import verificar_web
    print('importo (inesperado)')
except ImportError as e:
    print('ImportError esperado:', e)
""")
print(r.stdout or r.stderr)

print("=== 4) ¿verificar_catalogo corre sin playwright? ===")
r = corre("verificar", BLOQUEO + """
import sys
sys.path.insert(0, 'utils')
import verificar_catalogo as v
print('OK: verificar_catalogo importa sin playwright')
print('   MIN_VERDULERIA:', v.MIN_VERDULERIA)
""")
print(r.stdout or r.stderr)
