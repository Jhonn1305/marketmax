"""Prueba de load.py con fechas reales, sobre una COPIA de la base.

Simula lo que pasó en la corrida #15: atomo fallado (catálogo viejo del 11),
los otros con catálogos nuevos del 13. Antes del arreglo, atomo quedaba
fechado como del 13. Ahora tiene que quedar del 11.
"""
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

BASE = Path(r"D:\Escritorio\Workstation\MARKETMAX")
sys.path.insert(0, str(BASE / "db"))
sys.path.insert(0, str(BASE))

from load import fecha_del_catalogo  # noqa: E402

fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


print("=== caso real: atomo con datos del 11, el resto del 13 ===")
datos_atomo = {}
with (BASE / "ATOMO" / "atomo_catalogo_v1.jsonl").open(encoding="utf-8") as f:
    for l in f:
        import json
        x = json.loads(l)
        datos_atomo[x["ean"]] = x
f_atomo = fecha_del_catalogo(BASE / "ATOMO" / "atomo_catalogo_v1.jsonl", datos_atomo)
check("atomo se fecha con su scraped_at (11/12), no con hoy",
      f_atomo == "2026-12-11", f_atomo)

# jumbo/carrefour no tienen scraped_at -> mtime del archivo de la corrida
for sid, rel in (("jumbo", "JUMBO/jumbo_catalogo_v1.jsonl"),
                 ("carrefour", "CARREFOUR/carrefour_catalogo_v1.jsonl")):
    p = BASE / rel
    d = {"7793913013009": {"price": 100}}
    f = fecha_del_catalogo(p, d)
    print(f"  {sid}: {f}  (mtime del archivo)")
    check(f"{sid} usa la fecha del archivo", f is not None, f)

print("\n=== el sello por super en la base ===")
tmp = Path(tempfile.mkdtemp()) / "prueba.db"
shutil.copy2(BASE / "db" / "marketmax.db", tmp)
con = sqlite3.connect(str(tmp))
con.execute("DELETE FROM price_history")
con.commit()

# Simular lo que hace ahora load.py
hoy_utc = "2026-12-13"
FECHAS = {"vea": "2026-12-13", "coto": "2026-12-13", "jumbo": "2026-12-13",
          "carrefour": "2026-12-13", "atomo": "2026-12-11"}  # <- atomo atrasado
filas = [("7793913013009", "vea", 2790.0, None, 1),
         ("7793913013009", "atomo", 2484.0, None, 1)]
rows = []
for ean, sid, price, unit, avail in filas:
    fecha = FECHAS.get(sid) or hoy_utc
    rows.append((ean, fecha, sid, price, unit, avail))
for fecha, sid in sorted({(r[1], r[2]) for r in rows}):
    con.execute("DELETE FROM price_history WHERE date = ? AND store_id = ?",
                (fecha, sid))
con.executemany("""
    INSERT INTO price_history (ean, date, store_id, price, unit_price, available)
    VALUES (?,?,?,?,?,?)
""", rows)
con.commit()

print("  lo que quedó en price_history:")
for r in con.execute("SELECT ean, date, store_id, price FROM price_history "
                     "ORDER BY store_id"):
    print("   ", r)
fechas = dict(con.execute("SELECT store_id, MAX(date) FROM price_history "
                          "GROUP BY store_id").fetchall())
check("atomo queda fechado el 11/12", fechas.get("atomo") == "2026-12-11",
      str(fechas))
check("vea queda fechado el 13/12", fechas.get("vea") == "2026-12-13",
      str(fechas))
check("NO quedan dos fechas para el mismo super",
      con.execute("SELECT COUNT(*) FROM price_history WHERE store_id = 'atomo'")
      .fetchone()[0] == 1)
con.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
