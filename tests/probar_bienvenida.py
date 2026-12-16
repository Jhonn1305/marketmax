"""Seccion 72: mensaje de bienvenida del bot (top 5 diferencias).

No habla con Telegram: comprueba la regla del ranking y el texto.
"""
import sqlite3
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "utils"))
sys.path.insert(0, str(BASE / "db"))
import bot_bienvenida as B  # noqa: E402
from esquema import crear  # noqa: E402

fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


with sqlite3.connect(":memory:") as con:
    con.row_factory = sqlite3.Row
    crear(con)
    # tres productos: el 2 tiene mas diferencia; el 3 esta en cuarentena.
    con.execute("INSERT INTO products (ean, name, updated_at) VALUES ('111','Uno','x')")
    con.execute("INSERT INTO products (ean, name, updated_at) VALUES ('222','Dos','x')")
    con.execute("INSERT INTO products (ean, name, updated_at, quarantine) VALUES ('333','Cuarentena','x',1)")
    for ean, a, b in (("111", 90, 100), ("222", 10, 100), ("333", 1, 100)):
        con.execute("INSERT INTO store_prices (ean, store_id, price, available) VALUES (?,?,?,1)", (ean, "coto", a))
        con.execute("INSERT INTO store_prices (ean, store_id, price, available) VALUES (?,?,?,1)", (ean, "vea", b))

    filas = B.top_diferencias(con, 5)
    check("ordena por diferencia de mayor a menor",
          filas[0]["ean"] == "222" and filas[1]["ean"] == "111",
          [f["ean"] for f in filas])
    check("no entra un producto en cuarentena", "333" not in [f["ean"] for f in filas])
    check("solo productos con 2+ supers", all(f["n_supers"] >= 2 for f in filas))

    texto = B.mensaje_bienvenida(con)
    check("el texto tiene nombre y %", "Dos" in texto and "−90%" in texto, texto[:200])
    check("el texto menciona MarketMax", "MarketMax" in texto)
    check("no muestra la cuarentena", "Cuarentena" not in texto)

# La funcion de parseo del offset (seccion 72): guardar y leer.
import tempfile
with tempfile.TemporaryDirectory() as td:
    B.OFFSET = Path(td) / "u.json"
    check("sin archivo -> None", B.leer_offset() is None)
    B.guardar_offset(42)
    check("guarda y lee el offset", B.leer_offset() == 42)

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(0 if not fallas else 1)
