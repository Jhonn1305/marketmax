"""Prueba la ruta de recuperación: simula 3 productos que desaparecieron del JSONL."""
import json
import sqlite3

DB = r"D:\Escritorio\MARKETMAX\db\marketmax.db"
con = sqlite3.connect(DB)

# Sacamos del JSONL (en memoria) los 3 fideos y marcamos la base como si hubieran
# quedado fuera: available=1 pero el JSONL no los trae -> dispara recuperación.
EANS = {
    "7798141970346": "Spaghetti",
    "7798141970353": "Tallarin",
    "7798141970360": "Mostachol",
}

# Ponemos un precio deliberadamente incorrecto para ver si se corrige
for ean in EANS:
    con.execute(
        "UPDATE products SET vea_price = 1000.0, vea_unit_price = 1000.0, "
        "vea_available = 1, quarantine = 0, quarantine_reason = NULL WHERE ean = ?",
        (ean,),
    )
con.commit()

print("=== antes (precio forzado a 1000) ===")
for ean, nom in EANS.items():
    r = con.execute("SELECT vea_price FROM products WHERE ean=?", (ean,)).fetchone()
    print(f"  {nom:<10} ${r[0]}")
con.close()
print("\nAhora corré load.py con el JSONL sin esos 3 productos.")
