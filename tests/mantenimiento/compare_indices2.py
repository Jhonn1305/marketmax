"""Compara catalog_system vs intelligent-search usando la búsqueda por query."""
import json
import random
import time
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

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"


def de_catalog(pid):
    url = f"{CS}?fq=productId:{pid}&sc={SC}"
    if REG:
        url += "&regionId=" + urllib.parse.quote(REG, safe="")
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=25) as r:
        d = json.loads(r.read())
    if not d:
        return None
    for it in d[0].get("items") or []:
        for s in it.get("sellers") or []:
            if str(s.get("sellerId")) == "1":
                o = s.get("commertialOffer") or {}
                return {"price": o.get("Price"), "list": o.get("ListPrice"),
                        "avail": o.get("IsAvailable"), "name": d[0].get("productName")}
    return None


def de_search(term):
    q = {"query": term, "count": 20, "page": 1, "locale": "es-AR",
         "hideUnavailableItems": "false"}
    if SC:
        q["sc"] = SC
    if REG:
        q["regionId"] = REG
    url = IS + "?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=25) as r:
        return json.loads(r.read())


CASOS = [
    ("fideos tallarin la providencia", "41379"),
    ("fideos spaghetti la providencia", "41367"),
    ("fideos mostachol providencia", "41370"),
    ("agua smart water", None),
    ("empanadas humita zen", None),
]

print(f"{'productId':>10} {'nombre':<40} {'catalog':>10} {'search':>10}  res")
print("-" * 86)
for term, pid_esperado in CASOS:
    try:
        s = de_search(term)
    except Exception as e:
        print(f"  ERROR search {term}: {e}")
        continue

    prods = s.get("products") or []
    if not prods:
        print(f"  {term!r}: sin resultados en search")
        continue

    for p in prods[:3]:
        pid = p.get("productId")
        if pid_esperado and pid != pid_esperado:
            continue
        nombre = p.get("productName", "")
        sp = None
        for it in p.get("items") or []:
            for sel in it.get("sellers") or []:
                if str(sel.get("sellerId")) == "1":
                    sp = (sel.get("commertialOffer") or {}).get("Price")
                    break
            if sp is not None:
                break

        c = de_catalog(pid)
        cp = c.get("price") if c else None
        marca = "OK" if cp == sp else "DIF"
        print(f"{pid:>10} {nombre[:38]:<40} {str(cp):>10} {str(sp):>10}  {marca}")
    time.sleep(0.5)
