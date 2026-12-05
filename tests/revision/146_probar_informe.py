"""Prueba del informe: simula un sello "de ayer" distinto y comprueba
que el changelog detecte los cambios y que la integridad falle cuando debe.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

BASE = Path(r"D:\Escritorio\MARKETMAX")
SELLO = BASE / "db" / "sello_antes.json"
PY = sys.executable

original = json.loads(SELLO.read_text(encoding="utf-8"))

print("=" * 70)
print("PRUEBA 1: un sello con diferencias inventadas")
print("=" * 70)
falso = json.loads(json.dumps(original))
falso["fecha"] = "2026-12-03T08:00:00"

# le saco 3 descuentos a VEA -> deberian aparecer como "nuevos"
vea = falso["supers"]["vea"]
quitados = list(vea["descuentos"].keys())[:3]
for e in quitados:
    vea["descuentos"].pop(e, None)

# le agrego 2 descuentos -> deberian aparecer como "vencidos"
vea["descuentos"]["0000000000011"] = "-50%"
vea["descuentos"]["0000000000012"] = "-30%"

# le saco 4 productos con stock -> "volvieron a tener stock"
sin_stock = list(vea["stock"].keys())[:4]
for e in sin_stock:
    vea["stock"].pop(e, None)

# le agrego 2 con stock -> "se quedaron sin stock"
vea["stock"]["0000000000013"] = 1
vea["stock"]["0000000000014"] = 1

# cambio 3 precios: uno sube, uno baja, uno se multiplica por 5
con_precio = [e for e, p in vea["precios"].items() if p]
p0, p1, p2 = con_precio[0], con_precio[1], con_precio[2]
vea["precios"][p0] = vea["precios"][p0] * 1.20      # sube
vea["precios"][p1] = vea["precios"][p1] * 0.80      # baja
vea["precios"][p2] = vea["precios"][p2] * 5         # sospechoso

SELLO.write_text(json.dumps(falso, ensure_ascii=False), encoding="utf-8")

r = subprocess.run([PY, "-X", "utf8", str(BASE / "utils" / "informe.py")],
                   capture_output=True, text=True, encoding="utf-8")
print(r.stdout)
if r.stderr:
    print("STDERR:", r.stderr[:400])

print("=" * 70)
print("PRUEBA 2: un super con muy pocos productos -> integridad debe FALLAR")
print("=" * 70)
roto = json.loads(json.dumps(falso))
roto["supers"]["atomo"]["con_stock"] = 10
SELLO.write_text(json.dumps(roto, ensure_ascii=False), encoding="utf-8")

r2 = subprocess.run([PY, "-X", "utf8", str(BASE / "utils" / "informe.py")],
                    capture_output=True, text=True, encoding="utf-8")
print(r2.stdout)
print(f"codigo de salida: {r2.returncode}  "
      f"(tiene que ser 1 = fallo de integridad)")

# restaurar
SELLO.write_text(json.dumps(original, ensure_ascii=False), encoding="utf-8")
print("\nsello restaurado")
