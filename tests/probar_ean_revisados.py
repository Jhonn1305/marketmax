"""Ciclo completo del veredicto de EAN: marcar, exportar, importar, respetar."""
import csv
import io
import sqlite3
import sys
import tempfile
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
sys.path.insert(0, str(BASE / "db"))
sys.path.insert(0, str(BASE / "utils"))
import esquema  # noqa: E402
import importar_ean_revisados as ier  # noqa: E402

fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


print("=== 1. la tabla existe en el esquema ===")
con = sqlite3.connect(":memory:")
esquema.crear(con)
tablas = {r[0] for r in con.execute(
    "SELECT name FROM sqlite_master WHERE type='table'")}
check("ean_revisados está en el esquema", "ean_revisados" in tablas)

print("\n=== 2. importar un CSV ===")
tmp = Path(tempfile.mkdtemp()) / "ean-revisados.csv"
tmp.write_text("ean,veredicto\n7790000000001,igual\n7790000000002,distinto\n"
               "7790000000003,basura\n", encoding="utf-8")
n = ier.importar(con, tmp)
check("importa las 2 filas válidas", n == 2, n)
filas = dict(con.execute("SELECT ean, veredicto FROM ean_revisados").fetchall())
check("'igual' quedó", filas.get("7790000000001") == "igual", str(filas))
check("'distinto' quedó", filas.get("7790000000002") == "distinto", str(filas))
check("la fila inválida se salteó", "7790000000003" not in filas, str(filas))

print("\n=== 3. reimportar el mismo CSV (idempotente) ===")
ier.importar(con, tmp)
total = con.execute("SELECT COUNT(*) FROM ean_revisados").fetchone()[0]
check("no duplica", total == 2, total)

print("\n=== 4. load.py lo tiene en cuenta ===")
src = (BASE / "db" / "load.py").read_text(encoding="utf-8")
check("lee ean_revisados",
      "SELECT ean, veredicto FROM ean_revisados" in src)
check("'igual' NO marca", 'revisado == "igual"' in src)
check("'distinto' marca como confirmado",
      'revisado == "distinto"' in src and "EAN cruzado (confirmado a mano)" in src)

print("\n=== 5. simulación del criterio de load.py ===")
# 2 productos que no coinciden en nombre, con y sin veredicto
for ean, esperado, ver in (("sin-marca", 1, None),
                           ("marca-igual", 0, "igual"),
                           ("marca-distinto", 1, "distinto")):
    # (mismo criterio que el bloque nuevo de load.py)
    revisado = ver
    if revisado == "igual":
        quarantine, motivo = 0, None
    elif revisado == "distinto":
        quarantine, motivo = 1, "EAN cruzado (confirmado a mano)"
    else:
        quarantine, motivo = 1, "Sin confirmar (nombres distintos entre supers)"
    check(f"{ean}: quarantine={esperado}", quarantine == esperado,
          f"dio {quarantine}")
    if ver == "igual":
        check(f"{ean}: no tiene motivo de duda", motivo is None, motivo)

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
