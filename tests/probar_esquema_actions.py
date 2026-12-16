"""Seccion 71: la base que arma Actions (db/esquema.py) tiene que tener TODAS
las columnas que usan las etapas.

El 15 y 16/12 la corrida diaria dejo el "Resumen final" en rojo con
"falta paquete de datos". La causa: `build_paquete.py` hacia
`SELECT id, username, access_hash FROM users`, pero en Actions la tabla
`users` la crea `db/esquema.py`, que NO tenia `access_hash` (la crea
`app/server.js` en la PC). El paso 4 moria con "no such column", quedaba
VERDE por `continue-on-error`, no habia zip, y el resumen final gritaba.

Esta prueba crea la base como lo hace Actions y verifica que existan las
columnas que usa el build del paquete.
"""
import sqlite3
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "db"))
import esquema  # noqa: E402

fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


con = sqlite3.connect(":memory:")
esquema.crear(con)
cols = {d[1] for d in con.execute("PRAGMA table_info(users)")}
check("users tiene access_hash (lo usa build_paquete)", "access_hash" in cols, sorted(cols))
check("users tiene grupo_id (lo usa build_paquete)", "grupo_id" in cols, sorted(cols))
try:
    con.execute("SELECT id, username, access_hash FROM users")
    con.execute("SELECT grupo_id FROM users WHERE id = ?", (1,))
    check("las consultas de build_paquete pasan", True)
except sqlite3.Error as e:
    check("las consultas de build_paquete pasan", False, e)

# La tabla que la PC ya tenia (con las columnas) no se toca: crear() no rompe.
check("las 5 supers estan sembradas",
      con.execute("SELECT COUNT(*) FROM stores").fetchone()[0] == 5)
con.close()

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(0 if not fallas else 1)
