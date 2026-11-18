import sqlite3
from pathlib import Path

# Ruta absoluta a la base de datos (usando el directorio donde está este script)
DB_FILE = Path(__file__).resolve().parent / "marketmax.db"

if not DB_FILE.exists():
    print(f"❌ No se encontró la base de datos en: {DB_FILE}")
    print("Asegurate de haber ejecutado load.py primero.")
    exit(1)

con = sqlite3.connect(DB_FILE)

# Esto quita la cuarentena de los que fueron baneados injustamente por "Sin stock"
con.execute("UPDATE products SET quarantine=0 WHERE quarantine_reason = 'Sin stock en uno o ambos'")

con.commit()
print("✅ Base de datos parchada para testeo inmediato.")
con.close()