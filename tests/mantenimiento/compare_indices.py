"""Compara catalog_system vs intelligent-search para varios productos.

Objetivo: medir cuántos productos tienen precios distintos entre los dos índices
de VEA, y ver cuál coincide con la web. La web se pinta con intelligent-search.
"""
import json
import random
import urllib.parse
import urllib.request
from pathlib import Path

CFG = json.loads(Path(r"D:\Escritorio\Workstation\MARKETMAX\config.json").read_text(encoding="utf-8"))
SC = CFG.get("vea_salesChannel", "34")
REG = CFG.get("vea_regionId", "")
SEG = CFG.get("vea_segment_cookie", "")

H = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
if SEG:
    H["Cookie"] = f"vtex_segment={SEG}"

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/product/"


def de_catalog(pid):
    url = f"{CS}?fq=productId:{pid}&sc={SC}"
    if REG:
        url += "&regionId=" + urllib.parse.quote(REG, safe="")
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=25) as r:
        d = json.loads(r.read())
    if not d:
        return None
    out = []
    for it in d[0].get("items") or []:
        for s in it.get("sellers") or []:
            if str(s.get("sellerId")) == "1":
                o = s.get("commertialOffer") or {}
                out.append({"itemId": it.get("itemId"), "price": o.get("Price"),
                            "avail": o.get("IsAvailable")})
    return out


def de_search(pid):
    q = {"sc": SC, "locale": "es-AR"}
    if REG:
        q["regionId"] = REG
    url = f"{IS}{pid}?" + urllib.parse.urlencode(q)
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=25) as r:
        d = json.loads(r.read())
    out = []
    for it in d.get("items") or []:
        for s in it.get("sellers") or []:
            if str(s.get("sellerId")) == "1":
                o = s.get("commertialOffer") or {}
                out.append({"itemId": it.get("itemId"), "price": o.get("Price"),
                            "avail": o.get("IsAvailable")})
    return out


# Muestra: los 3 fideos + productos random del JSONL
WR = Path(r"D:\Escritorio\Workstation\MARKETMAX\VEA\vea_catalogo_v4.jsonl")
todos = []
with open(WR, encoding="utf-8") as f:
    for line in f:
        d = json.loads(line)
        if d.get("id"):
            todos.append(d)

random.seed(7)
muestra = [p for p in todos if str(p.get("id")) in {"41367", "41379", "41370"}]
muestra += random.sample([p for p in todos if p.get("id") not in {"41367", "41379", "41370"}], 18)

print(f"comparando {len(muestra)} productos...\n")
print(f"{'productId':>10} {'nombre':<42} {'catalog':>9} {'search':>9}  estado")
print("-" * 92)
difs = 0
for p in muestra:
    pid = p.get("id")
    try:
        c = de_catalog(pid)
        s = de_search(pid)
    except Exception as e:
        print(f"{pid:>10} {p.get('name','')[:40]:<42} ERROR {e}")
        continue

    c = c[0] if c else {}
    s = s[0] if s else {}
    cp, sp = c.get("price"), s.get("price")
    igual = "OK" if cp == sp else "DIF"
    if cp != sp:
        difs += 1
    print(f"{pid:>10} {(p.get('name') or '')[:40]:<42} {str(cp):>9} {str(sp):>9}  {igual}")

print("-" * 92)
print(f"diferencias: {difs}/{len(muestra)}")
