"""Crea (o recrea) el acceso directo de MarketMax en el Escritorio.

Apunta a D:\\Escritorio\\MARKETMAX\\MarketMax.exe con el icono del propio exe.
Si ya existe uno viejo, se reemplaza para que apunte al lugar correcto.
"""
import os
import subprocess
from pathlib import Path

EXE = Path(r"D:\Escritorio\MARKETMAX\MarketMax.exe")
NOMBRE = "MarketMax.lnk"


def escritorio():
    """Carpeta de escritorio real (puede estar en OneDrive)."""
    cands = []
    try:
        cands.append(Path(os.environ["USERPROFILE"]) / "Desktop")
    except KeyError:
        pass
    cands.append(Path(os.environ.get("OneDrive", "")) / "Desktop")
    try:
        cands.append(Path(os.environ["OneDriveCommercial"]) / "Desktop")
    except KeyError:
        pass
    cands.append(Path(r"D:\Escritorio"))
    for c in cands:
        if c and c.is_dir():
            return c
    return Path(r"D:\Escritorio")


def main():
    if not EXE.exists():
        print(f"[ERROR] no existe {EXE}")
        return 1

    destino = escritorio() / NOMBRE
    ps = f"""
    $ErrorActionPreference = 'Stop'
    $sh = New-Object -ComObject WScript.Shell
    $sc = $sh.CreateShortcut("{destino}")
    $sc.TargetPath = "{EXE}"
    $sc.WorkingDirectory = "{EXE.parent}"
    $sc.IconLocation = "{EXE},0"
    $sc.Description = "MarketMax - comparador de precios (VEA, COTO, Jumbo, Carrefour)"
    $sc.WindowStyle = 1
    $sc.Save()
    """
    r = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                       capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        print(f"[ERROR] {r.stderr[:400]}")
        return 1

    if not destino.exists():
        print(f"[ERROR] no se creo {destino}")
        return 1
    print(f"[OK] acceso directo: {destino}")
    print(f"     apunta a: {EXE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
