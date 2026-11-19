"""Re-scrape puntual de los 3 fideos La Providencia y actualiza el JSONL.

Usa exactamente la misma configuración que VEA.py (cookie de segmento incluida).
"""
import json
import urllib.request
import urllib.parse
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

PIDS = ["41367", "41379", "41370"]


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
    }


nuevos = {}
for pid in PIDS:
    p = bajar(pid)
    if not p:
        print(pid, "sin datos")
        continue
    s = slim(p)
    nuevos[s["id"]] = s
    print(f"{pid} {s['name'][:38]:<40} price={s['price']} avail={s['available']} ean={s['ean']}")

# reescribir el JSONL con los 3 corregidos
lineas = []
cambiados = 0
with open(JSONL, encoding="utf-8") as f:
    for line in f:
        d = json.loads(line)
        pid = str(d.get("id"))
        if pid in nuevos:
            n = nuevos[pid]
            if d.get("price") != n["price"] or d.get("available") != n["available"]:
                cambiados += 1
                print(f"  ACTUALIZADO {pid}: price {d.get('price')} -> {n['price']}, "
                      f"avail {d.get('available')} -> {n['available']}")
            d.update(n)
            d.setdefault("discount", None)
            d.setdefault("promo_name", None)
            d["price_final"] = n["price"]
        lineas.append(d)

tmp = JSONL.with_suffix(".jsonl.tmp2")
with open(tmp, "w", encoding="utf-8") as f:
    for d in lineas:
        f.write(json.dumps(d, ensure_ascii=False) + "\n")
tmp.replace(JSONL)
print(f"\ncambiados: {cambiados} | total lineas: {len(lineas)}")
