"""Agrega los productos que faltan en el JSONL y limpia los flags viejos en la base."""
import json
import sqlite3
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(r"D:\Escritorio\MARKETMAX")
CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
REG = CFG.get("vea_regionId", "")
SEG = CFG.get("vea_segment_cookie", "")

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if SEG:
    H["Cookie"] = f"vtex_segment={SEG}"

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
JSONL = BASE / "VEA" / "vea_catalogo_v4.jsonl"
DB = BASE / "db" / "marketmax.db"

FALTANTES = ["41367"]  # Spaghetti: está en VEA pero no se había scrapeado


def bajar(pid):
    url = f"{CS}?fq=productId:{pid}&sc={SC}"
    if REG:
        url += "&regionId=" + urllib.parse.quote(REG, safe="")
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=30) as r:
        d = json.loads(r.read())
    return d[0] if d else None


def slim(p):
    ean = None
    best = None
    for item in p.get("items") or []:
        if ean is None and item.get("ean"):
            ean = item["ean"]
        for s in item.get("sellers") or []:
            if str(s.get("sellerId")) != "1":
                continue
            off = s.get("commertialOffer") or {}
            price = off.get("Price")
            if price is None or price <= 0:
                continue
            cand = {
                "available": off.get("IsAvailable") is True,
                "price": float(price),
                "item_id": item.get("itemId"),
                "list_price": round(float(off["ListPrice"]) / 100, 2) if off.get("ListPrice") else None,
            }
            if best is None or (cand["available"], -cand["price"]) > (best["available"], -best["price"]):
                best = cand
    return {
        "id": p["productId"],
        "item_id": best["item_id"] if best else None,
        "name": p.get("productName"),
        "brand": p.get("brand"),
        "link": p.get("link"),
        "cats": p.get("categories", []),
        "price": best["price"] if best else None,
        "list_price": best["list_price"] if best else None,
        "ean": ean,
        "available": best["available"] if best else False,
        "discount": None,
        "promo_name": None,
    }


# 1. Bajar y agregar al JSONL
nuevos = []
for pid in FALTANTES:
    p = bajar(pid)
    if not p:
        print(pid, "sin datos")
        continue
    s = slim(p)
    s["price_final"] = s["price"]
    nuevos.append(s)
    print(f"AGREGAR {pid} {s['name'][:38]} price={s['price']} avail={s['available']} ean={s['ean']}")

if nuevos:
    ids = {n["id"] for n in nuevos}
    lineas = []
    with open(JSONL, encoding="utf-8") as f:
        for line in f:
            d = json.loads(line)
            if str(d.get("id")) not in ids:
                lineas.append(d)
    lineas.extend(nuevos)
    with open(JSONL, "w", encoding="utf-8") as f:
        for d in lineas:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    print(f"JSONL: {len(lineas)} lineas")

# 2. Limpiar en la base los flags de estos productos
con = sqlite3.connect(DB)
for n in nuevos:
    base = n["price"]
    con.execute(
        "UPDATE products SET quarantine = 0, quarantine_reason = NULL, "
        "vea_price = ?, vea_unit_price = ?, vea_discount = NULL, vea_available = 1, "
        "vea_link = ?, cats = ? WHERE ean = ?",
        (base, base, n["link"], json.dumps(n["cats"], ensure_ascii=False), n["ean"]),
    )
    fila = con.execute(
        "SELECT vea_price, vea_available, quarantine, quarantine_reason FROM products WHERE ean=?",
        (n["ean"],),
    ).fetchone()
    print(f"CORREGIDO {n['name'][:34]:<36} -> {fila}")
con.commit()
con.close()
