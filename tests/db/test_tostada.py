import json
import re
from pathlib import Path
from urllib.parse import urlencode
from curl_cffi import requests

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")
REGION_ID = CFG.get("vea_regionId", "")

# Buscamos el Tostador para sacar su EAN
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
tostador = None
with open(JSONL_FILE, "r", encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if "Tostador Manual Aluminio 1 Un Ilko" in p.get("name", ""):
            tostador = p
            break

ean = tostador["ean"]
print(f"Buscando en ISearch por EAN: {ean}")

# API de ISearch
IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"
q = {
    "query": ean,
    "count": 1,
    "page": 1,
    "hideUnavailableItems": "true",
    "sc": SALES_CHANNEL,
    "regionId": REGION_ID
}
url = IS + "?" + urlencode(q)

H_CON_COOKIE = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "application/json",
    "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
}

try:
    response = requests.get(url, headers=H_CON_COOKIE, impersonate="chrome")
    data = response.json()
    
    print("\n=== RESULTADO DE ISEARCH ===")
    for p in data.get("products", []):
        if p["productId"] == tostador["id"]:
            for item in p.get("items", []):
                for s in item.get("sellers", []):
                    if str(s.get("sellerId")) == "1":
                        off = s.get("commertialOffer", {})
                        print(f"Price: ${off.get('Price')}")
                        print(f"ListPrice: ${off.get('ListPrice')}")
                        print(f"PriceWithoutDiscount: ${off.get('PriceWithoutDiscount')}")
                        break

except Exception as e:
    print(f"Error: {e}")