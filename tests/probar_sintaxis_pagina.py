"""Revisa el JS inline de index.html y que los onclick apunten a algo real.

Se corre antes de commitear: un error de sintaxis en el bloque grande deja la
pagina en blanco y no se nota hasta abrirla.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HTML = Path(r"D:\Escritorio\Workstation\MARKETMAX\app\public\index.html")
NODE = r"D:\NodeJS\node.exe"

txt = HTML.read_text(encoding="utf-8")
bloques = re.findall(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", txt, re.S)
print(f"bloques de script inline: {len(bloques)}")

fallas = 0
for i, b in enumerate(bloques, 1):
    if not b.strip():
        continue
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False,
                                     encoding="utf-8") as f:
        f.write(b)
        ruta = f.name
    r = subprocess.run([NODE, "--check", ruta], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    Path(ruta).unlink()
    if r.returncode == 0:
        print(f"  bloque {i}: OK ({len(b)} bytes)")
    else:
        fallas += 1
        print(f"  bloque {i}: ERROR ({len(b)} bytes)")
        print((r.stderr or "").strip()[:2000])

# Funciones llamadas desde onclick/onchange/onsubmit y declaradas.
declaradas = set(re.findall(r"function\s+(\w+)\s*\(", txt))
declaradas |= set(re.findall(r"(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?\(", txt))
# Funciones que la página publica explícitamente para los onclick generados
# por JavaScript (por ejemplo mmCardAdd y mmToggleVista).
declaradas |= set(re.findall(r"window\.(\w+)\s*=\s*(?:async\s*)?function\s*\(", txt))
llamadas = set(re.findall(r'on(?:click|change|input|submit)="\s*(\w+)\(', txt))
# Las que se usan dentro de plantillas (onclick="...${...}...") no se detectan
# aca; se listan solo las que de verdad faltan.
faltan = sorted(llamadas - declaradas)
print("\nllamadas en onclick sin declarar:", faltan or "ninguna")

# Que los data-tab-manual y los paneles coincidan.
tabs = set(re.findall(r'data-tab-manual="(\w+)"', txt))
paneles = set(re.findall(r'id="manual-panel-(\w+)"', txt))
print(f"pestañas del modal: {sorted(tabs)} | paneles: {sorted(paneles)}")
if tabs != paneles:
    fallas += 1
    print("  ERROR: las pestañas y los paneles no coinciden")

sys.exit(1 if (fallas or faltan) else 0)
