"""Consulta la búsqueda de VEA (la que alimenta la web) para los fideos La Providencia.

La web muestra $990; catalog_system devuelve 1000/avail=False. Queremos ver qué
dice el índice de búsqueda, que es lo que realmente pinta la página.
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

CFG = json.loads(Path(r"D:\Escritorio\MARKETMAX\config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
REG = CFG.get("vea_regionId", "")
SEG = CFG.get("vea_segment_cookie", "")

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if SEG:
    H["Cookie"] = f"vtex_segment={SEG}"

BASE = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"


def buscar(query, extra_qs=None):
    q = {
        "query": query,
        "count": 10,
        "page": 1,
        "locale": "es-AR",
        "hideUnavailableItems": "false",
    }
    if SC:
        q["sc"] = SC
    if REG:
        q["regionId"] = REG
    url = BASE + "?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=30) as r:
        return json.loads(r.read())


for term in ("fideos tallarin la providencia", "fideos spaghetti la providencia"):
    print("=" * 72)
    print("QUERY:", term)
    try:
        d = buscar(term)
    except Exception as e:
        print("  ERROR:", e)
        continue

    print("  recordsFiltered:", d.get("recordsFiltered"))
    for p in (d.get("products") or [])[:5]:
        nombre = p.get("productName", "")
        if "providencia" not in nombre.lower():
            continue
        items = p.get("items") or []
        print(f"  - {nombre}  (productId={p.get('productId')})")
        for it in items:
            for s in it.get("sellers") or []:
                if str(s.get("sellerId")) != "1":
                    continue
                o = s.get("commertialOffer") or {}
                print(f"      itemId={it.get('itemId')} Price={o.get('Price')} "
                      f"List={o.get('ListPrice')} avail={o.get('IsAvailable')}")
