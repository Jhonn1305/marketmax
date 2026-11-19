"""test_batch_size.py — mide hasta qué tamaño acepta /_v/search-promotions.

Prueba batches crecientes con los primeros item_id disponibles y reporta HTTP 200/error.
"""
import json
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
SELLER = "jumboargentinav171sarmientoyalen"

state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
cookies = [c for c in state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)
H = {
    "Accept": "*/*", "Content-Type": "application/json", "Cookie": header,
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Origin": "https://www.vea.com.ar", "Referer": "https://www.vea.com.ar/",
}
URL = "https://www.vea.com.ar/_v/search-promotions"

ids = []
with open(JSONL_FILE, encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if p.get("available") and p.get("item_id"):
            ids.append(str(p["item_id"]))
print(f"SKUs disponibles: {len(ids)}")

for n in [3000, 4000, 5000, 6000]:
    if n > len(ids):
        print(f"batch {n}: (no hay suficientes SKUs)")
        break
    r = requests.post(URL, json={"seller": SELLER, "skus": ids[:n]},
                      impersonate="chrome", headers=H, timeout=30)
    if r.status_code == 200:
        g = r.json().get("promotions", {}).get("generic", {}).get("promotions", {})
        print(f"batch {n}: HTTP 200 | promos={len(g)}")
    else:
        print(f"batch {n}: HTTP {r.status_code} | {r.text[:100]}")
