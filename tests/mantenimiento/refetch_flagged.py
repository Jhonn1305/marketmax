"""Reconsulta el estado de los 68 flaggeados y normaliza el formato.

VEA puede devolver available=True aunque el catálogo principal lo haya dejado afuera
(productos que vuelven a estar en stock). En ese caso, los dejamos disponibles y
sin flag, para que aparezcan en la lista con el precio correcto.
"""
import json
import sqlite3
import time
import urllib.parse
import urllib.request
from pathlib import Path

DB = Path(r"D:\Escritorio\MARKETMAX\db\marketmax.db")
CFG = json.loads(Path(r"D:\Escritorio\MARKETMAX\config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def formato(n):
    """$1.234.567.890 (es-AR)."""
    return "$" + f"{int(round(n)):,}".replace(",", ".")


def precio_vea(ean):
    url = f"{CS}?fq=alternateIds_Ean:{ean}&sc={SC}"
    for _ in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=20) as r:
                data = json.loads(r.read())
            break
        except Exception:
            time.sleep(2)
    else:
        return None

    if not data:
        return None

    p = data[0]
    best = None
    for item in p.get("items") or []:
        for s in item.get("sellers") or []:
            if str(s.get("sellerId")) != "1":
                continue
            off = s.get("commertialOffer") or {}
            price = off.get("Price")
            if price and price > 0:
                cand = {
                    "price": float(price),
                    "available": off.get("IsAvailable") is True,
                    "name": p.get("productName"),
                }
                if best is None or (cand["available"], -cand["price"]) > (best["available"], -best["price"]):
                    best = cand
    return best


con = sqlite3.connect(DB)
flagged = con.execute(
    "SELECT ean, name FROM products WHERE quarantine_reason LIKE 'Flag:%'"
).fetchall()
print(f"a reconsultar: {len(flagged)}")

volvieron = siguen_sin_stock = 0
for ean, name in flagged:
    info = precio_vea(ean)
    if not info:
        continue

    if info["available"]:
        # Vuelve a estar disponible: sale del flag y entra a la lista.
        con.execute(
            "UPDATE products SET quarantine = 0, quarantine_reason = NULL, "
            "vea_price = ?, vea_unit_price = ?, vea_discount = NULL, vea_available = 1 "
            "WHERE ean = ?",
            (info["price"], info["price"], ean),
        )
        volvieron += 1
        print(f"  VUELVE: {name[:45]} -> {formato(info['price'])}")
    else:
        con.execute(
            "UPDATE products SET quarantine = 1, "
            "quarantine_reason = ?, vea_price = ?, vea_unit_price = ?, "
            "vea_discount = NULL, vea_available = 0 WHERE ean = ?",
            (f"Flag: VEA {formato(info['price'])} (sin stock)", info["price"], info["price"], ean),
        )
        siguen_sin_stock += 1

con.commit()
print(f"\nvolvieron al catálogo: {volvieron}")
print(f"siguen sin stock:      {siguen_sin_stock}")
print()
print("reportado:", con.execute(
    "SELECT vea_price, vea_discount, vea_available, quarantine, quarantine_reason "
    "FROM products WHERE ean='7798141970346'"
).fetchone())
con.close()
