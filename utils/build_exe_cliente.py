"""Build del .exe de MarketMax con PyInstaller (para la PC de mama).

Un solo archivo ejecutable, sin necesidad de instalar Python.

  python utils\build_exe_cliente.py

Genera `dist\MarketMax.exe`.

OJO con --onefile: PyInstaller extrae el programa a una carpeta TEMPORAL
(%TEMP%\\_MEIxxxx) en cada arranque y la BORRA al salir. Si los datos vivieran
ahi, el historial se perderia todos los dias. Por eso marketmax.py guarda todo
en %LOCALAPPDATA%\\MarketMax, que NO depende de donde este el exe.
"""
import shutil
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CLIENTE = BASE / "cliente" / "marketmax.py"
DIST = BASE / "dist"
NOMBRE = "MarketMax"


def main():
    if not CLIENTE.exists():
        print(f"No existe {CLIENTE}")
        return 1
    if shutil.which("pyinstaller") is None:
        # No esta en el PATH: se invoca como modulo del mismo Python que corre esto.
        cmd_base = [sys.executable, "-m", "PyInstaller"]
    else:
        cmd_base = ["pyinstaller"]

    DIST.mkdir(exist_ok=True)
    cmd = cmd_base + [
        str(CLIENTE),
        "--onefile",
        "--console",
        "--name", NOMBRE,
        "--distpath", str(DIST),
        "--workpath", str(BASE / "build" / "pyinstaller"),
        "--specpath", str(BASE / "build"),
        # El cliente solo usa la libreria estandar: nada de arrastrar numpy
        # solo porque esta instalado en el sistema.
        "--exclude-module", "numpy",
        "--exclude-module", "pandas",
        "--exclude-module", "matplotlib",
        "--exclude-module", "PIL",
        "--exclude-module", "tkinter",
        "--clean",
        "--noconfirm",
    ]
    print("Construyendo", NOMBRE + ".exe ...")
    r = subprocess.run(cmd)
    if r.returncode != 0:
        print("[ERROR] PyInstaller fallo")
        return r.returncode

    exe = DIST / f"{NOMBRE}.exe"
    if not exe.exists():
        print("[ERROR] no salio el exe")
        return 1
    print(f"[OK] {exe}  ({exe.stat().st_size / 1024 / 1024:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
