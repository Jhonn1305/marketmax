import sqlite3
from pathlib import Path

DB = Path(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
con = sqlite3.connect(DB)
q = """
SELECT ean, name, vea_price, vea_discount, coto_price, vea_available
FROM products
WHERE name LIKE '%Papel Crep%' OR name LIKE '%Cargador De Pared%' OR name LIKE '%Tostador Manual%'
ORDER BY name
"""
for r in con.execute(q):
    print(r)
print("total productos:", con.execute("SELECT COUNT(*) FROM products").fetchone()[0])
print("con descuento VEA:", con.execute(
    "SELECT COUNT(*) FROM products WHERE vea_discount IS NOT NULL").fetchone()[0])
print("cuarentena:", con.execute("SELECT COUNT(*) FROM products WHERE quarantine=1").fetchone()[0])
