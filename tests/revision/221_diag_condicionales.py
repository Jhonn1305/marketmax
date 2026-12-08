"""COTO y Carrefour: tienen promos condicionales aplicadas como porcentaje?"""
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

print("=== descuentos guardados por super (texto) ===")
for sid in ["coto", "carrefour", "vea", "jumbo", "atomo"]:
    tot = db.execute(
        "SELECT COUNT(*) FROM store_prices WHERE store_id=? AND discount IS NOT NULL "
        "AND discount!=''", (sid,)).fetchone()[0]
    print(f"\n  {sid.upper()}  ({tot} con descuento)")
    for dto, n in db.execute(
            "SELECT discount, COUNT(*) n FROM store_prices "
            "WHERE store_id=? AND discount IS NOT NULL AND discount!='' "
            "GROUP BY discount ORDER BY n DESC LIMIT 10", (sid,)):
        # Marcar las que parecen condicionales
        marca = ""
        low = str(dto).lower()
        if any(c in low for c in ["x1", "x2", "x3", "2da", "2do", "x4", "x5"]):
            marca = "  <-- CONDICIONAL?"
        print(f"     {str(dto):<14} {n:>6}{marca}")
