"""VEA_promotions.py — aplica descuentos reales via /_v/search-promotions.

Lee vea_catalogo_v4.jsonl (generado por VEA.py), consulta las promociones de los
item_id disponibles y agrega price_final:

    price_final = price_base * (1 - effectiveDiscount)

IMPORTANTE: `price` nunca se modifica; siempre es el precio de lista del
catalog_system. Así el script es idempotente (correrlo N veces da lo mismo) y no
se acumulan descuentos.
"""
import json
import time
from pathlib import Path
from curl_cffi import requests

# Vive en VEA\, pero los datos y el config estan en la raiz del proyecto
# (igual que VEA.py). Si se calcula solo con .parent, busca VEA\VEA\.
BASE_DIR = Path(__file__).resolve().parent.parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
JSONL_TMP = BASE_DIR / "VEA" / "vea_catalogo_v4.tmp"

SELLER = "jumboargentinav171sarmientoyalen"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
URL = "https://www.vea.com.ar/_v/search-promotions"
BATCH = 2000

state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
cookies = [c for c in state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
H = {
    "Accept": "*/*",
    "Accept-Language": "es-AR,es;q=0.9",
    "Content-Type": "application/json",
    "Referer": "https://www.vea.com.ar/",
    "Origin": "https://www.vea.com.ar",
    "User-Agent": UA,
    "Cookie": cookie_header,
}

def get_promos(skus):
    r = requests.post(URL, json={"seller": SELLER, "skus": skus},
                      impersonate="chrome", headers=H, timeout=60)
    if r.status_code == 200:
        return r.json().get("promotions", {}).get("generic", {}).get("promotions", {})
    if len(skus) > 100:
        mid = len(skus) // 2
        print(f"  HTTP {r.status_code}: partiendo {len(skus)} en {mid}+{len(skus)-mid}")
        return {**get_promos(skus[:mid]), **get_promos(skus[mid:])}
    print(f"  HTTP {r.status_code}: {r.text[:120]}")
    return {}

def main():
    productos = []
    with open(JSONL_FILE, encoding="utf-8") as f:
        for line in f:
            productos.append(json.loads(line))

    ids = [str(p["item_id"]) for p in productos if p.get("available") and p.get("item_id")]
    print(f"SKUs a consultar: {len(ids)}")

    promos = {}
    t0 = time.time()
    for i in range(0, len(ids), BATCH):
        promos.update(get_promos(ids[i:i + BATCH]))
        done = min(i + BATCH, len(ids))
        rate = done / (time.time() - t0) if time.time() > t0 else 0
        eta = (len(ids) - done) / rate if rate > 0 else 0
        print(f"  {done}/{len(ids)} | promos={len(promos)} | ETA {int(eta)}s")
        time.sleep(0.2)

    aplicados = 0
    for p in productos:
        base = p.get("price")
        p.pop("price_final", None)
        p["discount"] = None
        p["promo_name"] = None

        if base is None:
            continue

        promo = promos.get(str(p.get("item_id"))) if p.get("available") and p.get("item_id") else None
        eff = None
        if promo and promo.get("effectiveDiscount"):
            try:
                eff = float(promo["effectiveDiscount"])
            except (TypeError, ValueError):
                eff = None

        # Descuentos fuera de (0, 1) son datos basura: dejamos el precio de lista.
        if eff is not None and 0 < eff < 1:
            p["price_final"] = round(base * (1 - eff), 2)
            p["discount"] = f"-{int(round(eff * 100))}%"
            p["promo_name"] = promo.get("name")
            aplicados += 1
        else:
            p["price_final"] = base

    with open(JSONL_TMP, "w", encoding="utf-8") as f:
        for p in productos:
            f.write(json.dumps(p, ensure_ascii=False) + "\n")
    JSONL_TMP.replace(JSONL_FILE)
    print(f"Aplicados {aplicados} descuentos de {len(ids)} SKUs.")

if __name__ == "__main__":
    main()
