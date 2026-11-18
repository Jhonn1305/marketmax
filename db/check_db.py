import sqlite3
from pathlib import Path

DB_FILE = Path(__file__).resolve().parent / "marketmax.db"
con = sqlite3.connect(DB_FILE)
con.row_factory = sqlite3.Row

# Buscamos el Alfajor por EAN
row = con.execute("SELECT * FROM products WHERE ean = '7791696011113'").fetchone()

if row:
    print("=== DATOS EN LA BASE DE DATOS ===")
    print(f"Nombre:      {row['name']}")
    print(f"Precio VEA:  ${row['vea_price']}")
    print(f"Precio COTO: ${row['coto_price']}")
    print(f"Stock VEA:   {row['vea_available']}")
    print(f"Stock COTO:  {row['coto_available']}")
    print(f"Link COTO:   {row['coto_link']}")
else:
    print("❌ El Alfajor no está en la base de datos.")

con.close()