import sqlite3
from pathlib import Path

# Ruta absoluta correcta
DB_FILE = Path(__file__).resolve().parent / "marketmax.db" 

if not DB_FILE.exists():
    print(f"❌ No se encontró la DB en {DB_FILE}")
    exit()

con = sqlite3.connect(DB_FILE)
print("=== AUDITORÍA DE LA BASE DE DATOS ===\n")
# ... (el resto del código es igual)

# 1. Totales generales
total = con.execute("SELECT COUNT(*) FROM products").fetchone()[0]
print(f"Total en base de datos: {total}")

# 2. ¿Cuántos tienen stock en VEA y cuántos en COTO?
vea_true = con.execute("SELECT COUNT(*) FROM products WHERE vea_available = 1").fetchone()[0]
coto_true = con.execute("SELECT COUNT(*) FROM products WHERE coto_available = 1").fetchone()[0]
ambos_true = con.execute("SELECT COUNT(*) FROM products WHERE vea_available = 1 AND coto_available = 1").fetchone()[0]
print(f"VEA con stock: {vea_true}")
print(f"COTO con stock: {coto_true}")
print(f"Con stock en AMBOS: {ambos_true}\n")

# 3. ¿Por qué están baneados?
print("Motivos de Cuarentena:")
motivos = con.execute("SELECT quarantine_reason, COUNT(*) FROM products WHERE quarantine = 1 GROUP BY quarantine_reason").fetchall()
for motivo, cant in motivos:
    print(f"  - {motivo}: {cant}")

# 4. ¿Cuántos son "Solo en COTO" y "Solo en VEA"?
solo_coto = con.execute("SELECT COUNT(*) FROM products WHERE vea_price IS NOT NULL AND coto_price IS NULL").fetchone()[0]
solo_vea = con.execute("SELECT COUNT(*) FROM products WHERE coto_price IS NOT NULL AND vea_price IS NULL").fetchone()[0]
print(f"\nProductos SOLO en catálogo VEA: {solo_vea}")
print(f"Productos SOLO en catálogo COTO: {solo_coto}")

con.close()