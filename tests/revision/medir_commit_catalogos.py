# -*- coding: utf-8 -*-
r"""¿Que implica commitear los catalogos? Medir pesos y crecimiento real."""
import json
import subprocess
from pathlib import Path

RAIZ = Path("D:/Escritorio/MARKETMAX")
GIT = r"D:\Git\cmd\git.exe"

CATALOGOS = [
    "VEA/vea_catalogo_v4.jsonl",
    "COTO/coto_catalogo_v1.jsonl",
    "JUMBO/jumbo_catalogo_v1.jsonl",
    "CARREFOUR/carrefour_catalogo_v1.jsonl",
    "ATOMO/atomo_catalogo_v1.jsonl",
    "db/marketmax.db",
]

print("=== tamaños actuales ===")
total = 0
for c in CATALOGOS:
    p = RAIZ / c
    if p.exists():
        mb = p.stat().st_size / 1024 / 1024
        total += mb
        print(f"  {c:38} {mb:8.1f} MB")
    else:
        print(f"  {c:38} (no existe)")
print(f"  {'TOTAL':38} {total:8.1f} MB")

print()
print("=== ¿que se versiona hoy? ===")
r = subprocess.run([GIT, "count-objects", "-vH"], cwd=str(RAIZ),
                   capture_output=True, text=True)
for linea in r.stdout.splitlines():
    if linea.startswith("size-pack") or linea.startswith("count"):
        print(f"  {linea}")

print()
print("=== cuantos commits por dia haria ===")
print("  El cron corre 1 vez por dia -> 1 commit/dia con 5 catalogos")

print()
print("=== ¿cuanto crece un commit de catalogos? ===")
print("  Gzip de los catalogos (asi los comprime git):")
import gzip
for c in CATALOGOS[:5]:
    p = RAIZ / c
    if not p.exists():
        continue
    crudo = p.read_bytes()
    comp = gzip.compress(crudo, 6)
    print(f"  {c.split('/')[-1]:32} {len(crudo)/1024/1024:7.1f} MB -> "
          f"{len(comp)/1024/1024:6.1f} MB comprimido")

print()
print("=== ¿el paquete de la PC de mama que contiene? ===")
pk = RAIZ / "utils" / "build_paquete.py"
if pk.exists():
    src = pk.read_text(encoding="utf-8")
    import re
    m = re.search(r"datos\.json|def armar|PAQUETE", src)
    print(f"  build_paquete.py existe ({len(src):,} chars)")
    for pat in ["datos.json", "index.html", "modo-local.js", "version.json",
                "zip", "Release"]:
        print(f"     usa {pat}: {'SI' if pat in src else 'no'}")
