import json
import builtins
from urllib.request import Request, urlopen
from urllib.parse import quote
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
REGION_ID = CFG.get("vea_regionId", "")
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")
COOKIE = CFG.get("vea_segment_cookie", "")

H = {
    "User-Agent": "Mozilla/5.0", 
    "Accept": "application/json",
    "Cookie": f"vtex_segment={COOKIE}"
}

# Usamos la URL masiva pero buscando por texto para encontrar el Alfajor
url = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?ft=Alfajor%20Santafesino&sc={SALES_CHANNEL}&regionId={quote(REGION_ID, safe='')}"
builtins.print(f"Consultando: {url}")

req = Request(url, headers=H)
with urlopen(req) as r:
    data = json.loads(r.read())

for p in data:
    if p["productId"] == "41911":
        print("\n=== ENCONTRADO ===")
        for item in p.get("items", []):
            print(f"unitMultiplier en item: {item.get('unitMultiplier')}")
            for s in item.get("sellers", []):
                if str(s.get("sellerId")) == "1":
                    off = s.get("commertialOffer", {})
                    print(f"Price: {off.get('Price')}")
                    print(f"ListPrice: {off.get('ListPrice')}")
                    print(f"PriceWithoutDiscount: {off.get('PriceWithoutDiscount')}")
                    
                    inst = off.get("Installments", [])
                    if inst:
                        print(f"Installments[0].Value: {inst[0].get('Value')}")
                        print(f"Installments[0].NumberOfInstallments: {inst[0].get('NumberOfInstallments')}")
                    else:
                        print("Installments: VACÍO")
        break