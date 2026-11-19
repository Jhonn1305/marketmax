import json
from urllib.request import Request, urlopen
from pathlib import Path
from urllib.parse import quote

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
REGION_ID = CFG.get("vea_regionId", "")
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")
PID = "41911"

H = {
    "User-Agent": "Mozilla/5.0", 
    "Accept": "application/json",
    "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
}

url1 = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{PID}&sc=34"
url2 = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{PID}&sc=34&regionId={quote(REGION_ID, safe='')}"

def test_url(url, name):
    print(f"\nProbando {name}:")
    req = Request(url, headers=H)
    try:
        with urlopen(req) as r:
            data = json.loads(r.read())
            if data:
                for item in data[0].get("items", []):
                    for s in item.get("sellers", []):
                        if str(s.get("sellerId")) == "1":
                            price = s.get('commertialOffer', {}).get('Price')
                            print(f"  -> Precio devuelto: ${price}")
            else:
                print("  -> Sin datos")
    except Exception as e:
        print(f"  -> Error: {e}")

test_url(url1, "SIN regionId en la URL (Solo Cookie)")
test_url(url2, "CON regionId en la URL")