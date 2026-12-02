"""Probar la normalizacion de etiquetas de descuento con los datos reales.

La funcion etqNormalizada() tiene que:
  "-30%"    -> "30%Dto"
  "60%Dto"  -> "60%Dto"
  "3x2"     -> "3x2"   (condicional, NO es un porcentaje de la unidad)
  "70% 2da" -> "70% 2da"
  "-7%"     -> "7%Dto"
Se listan TODOS los formatos distintos que hay en la base para no dejar
ninguno sin cubrir.
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent.parent
DB = BASE / "db" / "marketmax.db"


def etq_normalizada(etq):
    if etq is None:
        return ""
    s = str(etq).strip()
    m = re.match(r"^-?\s*(\d+(?:[.,]\d+)?)\s*%\s*(?:dto\.?)?$", s, re.I)
    if m:
        return f"{m.group(1).replace(',', '.')}%Dto"
    return s


con = sqlite3.connect(DB)
filas = con.execute("SELECT DISTINCT discount FROM store_prices "
                    "WHERE discount IS NOT NULL AND discount != ''").fetchall()
con.close()

formatos = sorted({f[0] for f in filas})
print(f"=== {len(formatos)} formatos distintos en la base ===\n")

convertidos = sin_cambios = 0
grupos = {}
for f in formatos:
    n = etq_normalizada(f)
    grupos.setdefault(n, []).append(f)
    if n != f:
        convertidos += 1
    else:
        sin_cambios += 1

print(f"{'formato guardado':22} {'como se muestra':22}")
print("-" * 46)
for n, orig in sorted(grupos.items()):
    print(f"{', '.join(orig)[:22]:22} {n:22}")

print(f"\n  formatos convertidos: {convertidos}")
print(f"  formatos sin cambios: {sin_cambios}")

print("\n=== resultados que quedan con %Dto ===")
dto = [n for n in grupos if n.endswith("%Dto")]
resto = [n for n in grupos if not n.endswith("%Dto")]
print(f"  {len(dto)} formatos terminan en %Dto: {sorted(dto)[:12]}")
print(f"  {len(resto)} condicionales quedan como estan: {sorted(resto)[:12]}")

print("\n=== casos de prueba ===")
for caso, esperado in [("-30%", "30%Dto"), ("60%Dto", "60%Dto"), ("3x2", "3x2"),
                       ("70% 2da", "70% 2da"), ("-7%", "7%Dto"), ("25%Dto", "25%Dto"),
                       ("2x1", "2x1"), ("1 Pago 20%", "1 Pago 20%"),
                       ("-35", "-35"), (None, "")]:
    got = etq_normalizada(caso)
    ok = "OK " if got == esperado else "MAL"
    print(f"  [{ok}] {str(caso):14} -> {got!r:14} (esperado {esperado!r})")
