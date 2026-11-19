"""Restaura los precios de los 68 productos que quedaron en NULL tras el primer intento.

Toma el JSONL como fuente de verdad y sólo marca el flag de catálogo.
"""
import json
import sqlite3
from pathlib import Path

DB = Path(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
VEA = Path(r"D:\Escritorio\MARKETMAX\VEA\vea_catalogo_v4.jsonl")

# EANs con el flag viejo
con = sqlite3.connect(DB)
flagged = [r[0] for r in con.execute(
    "SELECT ean FROM products WHERE quarantine_reason LIKE 'Ya no%'"
)]
print(f"flaggeados a restaurar: {len(flagged)}")

# Precios desde el JSONL (por EAN)
precios = {}
with open(VEA, encoding="utf-8") as f:
    for line in f:
        d = json.loads(line)
        ean = d.get("ean")
        if ean in set(flagged):
            precios[ean] = d

print(f"encontrados en el JSONL: {len(precios)}")

# Restaurar
FLAG = "Flag: salió del catálogo (precio a verificar)"
restaurados = 0
for ean in flagged:
    d = precios.get(ean)
    if not d:
        # Sin datos en el JSONL: queda con el flag, sin precios
        con.execute(
            "UPDATE products SET quarantine = 1, quarantine_reason = ?, "
            "vea_discount = NULL WHERE ean = ?",
            (FLAG, ean),
        )
        continue

    base = d.get("price")
    final = d.get("price_final")
    if final is None:
        final = base
    disc = d.get("discount")

    con.execute(
        "UPDATE products SET quarantine = 1, quarantine_reason = ?, "
        "vea_price = ?, vea_unit_price = ?, vea_discount = ? "
        "WHERE ean = ?",
        (FLAG, final, final, disc, ean),
    )
    restaurados += 1

con.commit()

print(f"restaurados: {restaurados}")
print("con flag nuevo:", con.execute(
    "SELECT COUNT(*) FROM products WHERE quarantine_reason LIKE 'Flag:%'"
).fetchone()[0])
print("reportado:", con.execute(
    "SELECT vea_price, vea_discount, quarantine, quarantine_reason "
    "FROM products WHERE ean = '7798141970346'"
).fetchone())
con.close()
