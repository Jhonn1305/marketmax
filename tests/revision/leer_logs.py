# -*- coding: utf-8 -*-
r"""Lee los logs de la corrida y muestra el resumen de catalogos."""
import zipfile
from pathlib import Path

ZIP = Path("D:/Escritorio/MARKETMAX/tests/revision/_logs.zip")

with zipfile.ZipFile(ZIP) as z:
    nombres = z.namelist()
    print(f"{len(nombres)} archivos en el zip")
    for n in nombres:
        print(f"   {n}")

    # El resumen de catalogos
    for n in nombres:
        if "Resumen" in n or "catalogos" in n.lower():
            print()
            print("=" * 70)
            print(n)
            print("=" * 70)
            print(z.read(n).decode("utf-8", "replace")[:3000])
