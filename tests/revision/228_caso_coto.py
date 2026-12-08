"""Un caso concreto de COTO 2x1 con varios supers para comparar."""
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
db = sqlite3.connect(r"D:\Escritorio\MARKETMAX\db\marketmax.db")

# El alimento de gato Felix es el caso mas claro del diagnostico anterior.
EAN = "7891000120774"
n = db.execute("SELECT name FROM products WHERE ean=?", (EAN,)).fetchone()
print(n[0] if n else "(no esta)")
print(f"EAN {EAN}")
print()
for sid, p, dto in db.execute(
        "SELECT store_id, price, discount FROM store_prices WHERE ean=? "
        "ORDER BY store_id", (EAN,)):
    print(f"  {sid:<10} ${p if p else '-':>9}  dto={dto or '(ninguno)'}")

print()
print("Lectura: COTO muestra $1.600, igual que Carrefour. NO aplico el 2x1")
print("al precio unitario: lo guarda como etiqueta y el carrito lo aplica")
print("solo si te llevas 2.")
