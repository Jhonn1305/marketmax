# -*- coding: utf-8 -*-
r"""¿Que necesita cada scraper para correr en un runner limpio de Actions?"""
import json
from pathlib import Path

RAIZ = Path("D:/Escritorio/MARKETMAX")

print("=== archivos que EXISTEN localmente y NO estan en git ===")
import subprocess
GIT = r"D:\Git\cmd\git.exe"
for f in ["config.json", "config.txt", "JUMBO/jumbo_session.json",
          "CARREFOUR/carrefour_sesion.json", "db/marketmax.db",
          "VEA/vea_catalogo_v4.jsonl", "logs/ultima_corrida.json"]:
    p = RAIZ / f
    existe = p.exists()
    try:
        r = subprocess.run([GIT, "check-ignore", "-q", f], cwd=str(RAIZ),
                           capture_output=True)
        ignorado = r.returncode == 0
    except Exception:
        ignorado = None
    try:
        r2 = subprocess.run([GIT, "ls-files", "--error-unmatch", f], cwd=str(RAIZ),
                            capture_output=True)
        en_git = r2.returncode == 0
    except Exception:
        en_git = None
    tam = p.stat().st_size if existe else 0
    print(f"  {f:34} existe={str(existe):5} ignorado={str(ignorado):5} "
          f"en_git={str(en_git):5} {tam:,} bytes")

print()
print("=== ¿que hace VEA si no hay config.json? (linea 52) ===")
print("   CFG = {} -> REGION_ID='' , SALES_CHANNEL='1', SEGMENT_COOKIE=''")
print("   SIN segmento: la API devuelve precios/stock de otra region.")

print()
print("=== ¿que hace Jumbo sin jumbo_session.json? ===")
print("   imprime '[AVISO] sin jumbo_session.json: el stock y los precios NO son de Mendoza'")
print("   y sigue con cabeceras vacias -> stock incorrecto.")

print()
print("=== ¿Carrefour necesita sesion? ===")
cf = (RAIZ / "CARREFOUR" / "Carrefour.py").read_text(encoding="utf-8")
for clave in ["carrefour_sesion", "sesion.json", "cf_clearance", "regions?postalCode"]:
    print(f"   '{clave}': {'SI' if clave in cf else 'no'}")
