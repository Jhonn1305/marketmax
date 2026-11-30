"""reconsultar_flags.py — vuelve a preguntarle a VEA por los productos marcados.

Cuando un producto sale del catalogo de VEA, load.py lo deja en cuarentena con
el motivo "Flag: ...". Si despues vuelve a estar en stock, nadie lo saca de ahi
hasta el proximo scrape completo. Este script hace solo esa consulta puntual.

Uso:
    python scripts/reconsultar_flags.py            # pregunta y muestra, no toca la base
    python scripts/reconsultar_flags.py --aplicar  # ademas guarda los cambios

Sin --aplicar es seguro: sirve para ver cuantos volverian antes de decidir.
"""
import json
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB = BASE_DIR / "db" / "marketmax.db"
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}


def fmt(precio):
    return "$" + f"{int(round(precio)):,}".replace(",", ".")


def precio_vea(ean):
    """Precio y disponibilidad en VEA. None si no lo encuentra."""
    url = f"{CS}?fq=alternateIds_Ean:{ean}&sc={SC}"
    datos = None
    for _ in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=20) as r:
                datos = json.loads(r.read())
            break
        except Exception:
            time.sleep(2)
    if not datos:
        return None

    p = datos[0]
    mejor = None
    for item in p.get("items") or []:
        for s in item.get("sellers") or []:
            if str(s.get("sellerId")) != "1":
                continue
            off = s.get("commertialOffer") or {}
            precio = off.get("Price")
            if precio and precio > 0:
                cand = {
                    "price": float(precio),
                    "available": off.get("IsAvailable") is True,
                }
                # Preferimos el disponible; si hay varios, el mas barato.
                if mejor is None or (cand["available"], -cand["price"]) > (
                    mejor["available"], -mejor["price"]
                ):
                    mejor = cand
    return mejor


def main():
    aplicar = "--aplicar" in sys.argv

    if not DB.exists():
        print(f"[ERROR] No encuentro la base: {DB}")
        return 1

    con = sqlite3.connect(DB)
    try:
        marcados = con.execute(
            "SELECT ean, name FROM products WHERE quarantine_reason LIKE 'Flag:%'"
        ).fetchall()
        print(f"productos marcados: {len(marcados)}")
        if not aplicar:
            print("(modo consulta: no se guarda nada. Agregá --aplicar para guardar)")
        print()

        volvieron = siguen = sin_respuesta = 0
        for ean, nombre in marcados:
            info = precio_vea(ean)
            if not info:
                sin_respuesta += 1
                continue

            if info["available"]:
                volvieron += 1
                print(f"  VUELVE: {nombre[:45]} -> {fmt(info['price'])}")
                if aplicar:
                    con.execute(
                        "UPDATE products SET quarantine = 0, quarantine_reason = NULL, "
                        "vea_price = ?, vea_unit_price = ?, vea_discount = NULL, "
                        "vea_available = 1 WHERE ean = ?",
                        (info["price"], info["price"], ean),
                    )
            else:
                siguen += 1
                if aplicar:
                    con.execute(
                        "UPDATE products SET quarantine = 1, quarantine_reason = ?, "
                        "vea_price = ?, vea_unit_price = ?, vea_discount = NULL, "
                        "vea_available = 0 WHERE ean = ?",
                        (f"Flag: VEA {fmt(info['price'])} (sin stock)",
                         info["price"], info["price"], ean),
                    )
            time.sleep(0.15)  # no pasarle el trapo a VEA

        if aplicar:
            con.commit()

        print()
        print(f"volvieron a stock : {volvieron}")
        print(f"siguen sin stock  : {siguen}")
        print(f"sin respuesta     : {sin_respuesta}")
        if volvieron and not aplicar:
            print("\nPara guardarlos: python scripts/reconsultar_flags.py --aplicar")
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
