# -*- coding: utf-8 -*-
r"""Ver el log del scraping y las etapas de la cadena."""
import re
import zipfile
from pathlib import Path

ZIP = Path("D:/Escritorio/MARKETMAX/tests/revision/_logs.zip")

with zipfile.ZipFile(ZIP) as z:
    texto = z.read("actualizar/6_Scraping completo.txt").decode("utf-8", "replace")

# Quitar el prefijo de timestamp de Actions
lineas = [re.sub(r"^\d{4}-\d\d-\d\dT[\d:.]+Z ", "", l) for l in texto.splitlines()]

print("=== ETAPAS / RESUMEN / AVISOS ===")
capturar = False
for l in lineas:
    if any(k in l for k in ("[>]", "RESUMEN", "===", "OK ", "FALLO", "AVISO",
                            "SALTO", "[check]", "TOTAL", "Etapa", "[1/5]")):
        print(l)
