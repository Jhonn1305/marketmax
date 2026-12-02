"""Diagnostico: por que el UPDATE de precios muertos no afecto ninguna fila."""
import sqlite3
from pathlib import Path

DB = Path(__file__).resolve().parent.parent.parent / "db" / "marketmax.db"
con = sqlite3.connect(DB)

print("tipos de available:")
for r in con.execute(
        "SELECT available, typeof(available), COUNT(*) FROM store_prices "
        "GROUP BY available, typeof(available)"):
    print("  ", r)

print("\nfilas sin stock con precio, por super:")
for r in con.execute(
        "SELECT store_id, COUNT(*) FROM store_prices "
        "WHERE available = 0 AND price IS NOT NULL GROUP BY store_id"):
    print("  ", r)

print("\ncuantas filas tienen available como texto?")
for r in con.execute(
        "SELECT store_id, available, COUNT(*) FROM store_prices "
        "WHERE typeof(available) = 'text' GROUP BY store_id, available"):
    print("  ", r)

print("\ntotal filas:", con.execute("SELECT COUNT(*) FROM store_prices").fetchone())
con.close()
