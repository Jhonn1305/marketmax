"""test_search_promotions_post.py — POST /_v/search-promotions con varios bodies."""
import json
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))

state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
cookies = [c for c in state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)

SC = CFG.get("vea_salesChannel", "34")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
H = {"Accept": "application/json", "Content-Type": "application/json",
     "User-Agent": UA, "Cookie": header}
URL = "https://www.vea.com.ar/_v/search-promotions"

bodies = [
    {"skuIds": ["138938"]},
    {"skus": [{"skuId": "138938", "quantity": 1}]},
    {"items": [{"skuId": "138938", "quantity": 1}]},
    {"skuId": "138938"},
    {"query": "", "skus": ["138938"]},
]

for body in bodies:
    try:
        r = requests.post(URL + f"?sc={SC}", json=body, impersonate="chrome", headers=H, timeout=20)
        print(f"\nBODY {json.dumps(body)}")
        print(f"HTTP {r.status_code} | {len(r.text)} chars")
        print(r.text[:700])
    except Exception as e:
        print(f"\nBODY {json.dumps(body)} -> ERR {e}")
