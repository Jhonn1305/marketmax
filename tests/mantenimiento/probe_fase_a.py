"""La prueba clave: ¿la fase A (catalog_system por categoría) incluye sin-stock?

Compara:
  1. catalog_system por categoría SIN filtrar stock  (lo que hace fase A)
  2. catalog_system por categoría, y ver si el pid aparece
  3. intelligent-search CON hideUnavailableItems=true  (lo que hace fase C)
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

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"

# Pastas Secas y Salsas = 26
CAT = "C:/26/"


def paginas_categoria():
    """Recorre la categoría igual que paginate_a."""
    params = ["_from=0", "_to=49", f"sc={SC}"]
    if REG:
        params.append("regionId=" + urllib.parse.quote(REG, safe=""))
    params.append("fq=" + urllib.parse.quote(CAT, safe=""))
    url = CS + "?" + "&".join(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=25) as r:
        total = int(r.headers.get("resources", "0/0").split("/")[-1] or 0)
    print(f"categoría 26 (Pastas Secas): {total} SKUs (cabecera resources)")

    todos = {}
    for page in range(0, (total + 49) // 50 + 1):
        p = [f"_from={page*50}", f"_to={page*50+49}", f"sc={SC}"]
        if REG:
            p.append("regionId=" + urllib.parse.quote(REG, safe=""))
        p.append("fq=" + urllib.parse.quote(CAT, safe=""))
        u = CS + "?" + "&".join(p)
        with urllib.request.urlopen(urllib.request.Request(u, headers=H), timeout=25) as r:
            data = json.loads(r.read())
        for prod in data:
            todos[prod["productId"]] = prod
        if len(data) < 50:
            break
    return todos


print("=== FASE A: catalog_system por categoría ===\n")
todos = paginas_categoria()
print(f"productos devueltos: {len(todos)}")
print()

FIDEOS = {"41367": "Spaghetti", "41379": "Tallarin", "41370": "Mostachol"}
for pid, nom in FIDEOS.items():
    if pid in todos:
        p = todos[pid]
        for it in p["items"]:
            for s in it.get("sellers") or []:
                if str(s.get("sellerId")) == "1":
                    o = s.get("commertialOffer") or {}
                    print(f"  ✓ {nom:<10} presente  Price={o.get('Price')} avail={o.get('IsAvailable')}")
    else:
        print(f"  ✗ {nom:<10} AUSENTE de la categoría")

print()
print("=== FASE C: intelligent-search hideUnavailableItems=true ===\n")
q = {"query": "providencia", "count": 20, "page": 1, "hideUnavailableItems": "true",
     "locale": "es-AR", "sc": SC}
if REG:
    q["regionId"] = REG
url = IS + "?" + urllib.parse.urlencode(q)
with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=25) as r:
    d = json.loads(r.read())
print(f"recordsFiltered: {d.get('recordsFiltered')}")
for p in d.get("products") or []:
    if "providencia" in (p.get("productName") or "").lower():
        print(f"  {p['productId']} {p['productName'][:45]}")
