# -*- coding: utf-8 -*-
r"""Ver los errores de vea_promos, coto y atomo en el log de Actions."""
import re
import zipfile
from pathlib import Path

ZIP = Path("D:/Escritorio/MARKETMAX/tests/revision/_logs.zip")

with zipfile.ZipFile(ZIP) as z:
    texto = z.read("actualizar/6_Scraping completo.txt").decode("utf-8", "replace")

lineas = [re.sub(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ", "", l) for l in texto.splitlines()]

for objetivo in ["vea_promos", "coto", "atomo"]:
    print("=" * 70)
    print(f"=== {objetivo} ===")
    print("=" * 70)
    dentro = False
    mostradas = 0
    for l in lineas:
        if re.search(rf"\[>\] {objetivo}:", l):
            dentro = True
            mostradas = 0
            print(l)
            continue
        if dentro:
            if re.match(r"\[>\] \w+:", l) or "RESUMEN" in l:
                break
            if l.strip():
                print(l)
                mostradas += 1
            if mostradas > 22:
                print("   ...")
                break
    print()
