"""test_teasers.py — ¿catalog_system devuelve el teaser -25% (la regla, no el precio) con la sesión?

El inspect mostró que el -25% es un `vtex-promotional-flag`, que VTEX renderiza desde
`commertialOffer.teasers`. El SSR trae `teasers: []`, pero quizá una llamada directa a
catalog_system (con la cookie/region fresca) sí devuelve la regla.
"""
import json
from pathlib import Path
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if CFG.get("vea_segment_cookie"):
    H["Cookie"] = f"vtex_segment={CFG['vea_segment_cookie']}"

url = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:142027&sc={SC}"
data = json.loads(urlopen(Request(url, headers=H), timeout=20).read())

for p in data:
    print(f"Producto: {p.get('productName')}")
    for item in p.get("items", []):
        for s in item.get("sellers", []):
            off = s.get("commertialOffer", {})
            print(f"\nsellerId={s.get('sellerId')}")
            print(f"  Price={off.get('Price')}  ListPrice={off.get('ListPrice')}  spotPrice={off.get('spotPrice')}")
            teasers = off.get("teasers") or []
            print(f"  teasers={json.dumps(teasers, ensure_ascii=False)}")
            if not teasers:
                print("  (teasers VACIO -> la regla -25% no viene por catalog_system)")
