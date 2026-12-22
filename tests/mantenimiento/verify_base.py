import json, sys
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

ROOT = Path(r"D:\Escritorio\Workstation\MARKETMAX")
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
REGION_ID = CFG.get("vea_regionId", "")
SC = CFG.get("vea_salesChannel", "1")
SEG = CFG.get("vea_segment_cookie", "")

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if SEG:
    H["Cookie"] = f"vtex_segment={SEG}"

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"

def fetch(pid, sc=None):
    q = [f"fq=productId:{pid}"]
    q.append(f"sc={sc if sc is not None else SC}")
    if REGION_ID:
        q.append("regionId=" + quote(REGION_ID, safe=""))
    url = CS + "?" + "&".join(q)
    with urlopen(Request(url, headers=H), timeout=30) as r:
        return json.loads(r.read())

for pid in sys.argv[1:]:
    try:
        data = fetch(pid)
    except Exception as e:
        print(pid, "ERR", e); continue
    if not data:
        print(pid, "sin datos"); continue
    p = data[0]
    print(f"productId={pid} {p.get('productName','')[:45]}")
    for item in p.get("items") or []:
        for s in item.get("sellers") or []:
            off = s.get("commertialOffer") or {}
            if str(s.get("sellerId")) == "1":
                print(f"   item={item.get('itemId')} Price={off.get('Price')} "
                      f"ListPrice={off.get('ListPrice')} avail={off.get('IsAvailable')}")
