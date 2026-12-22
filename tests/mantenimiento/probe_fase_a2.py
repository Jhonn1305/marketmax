"""La prueba definitiva: ¿fase A captura productos sin stock?

El fq de categoría necesita el path completo. Lo buscamos en el árbol y
comparamos fase A vs fase C para el mismo producto.
"""
import json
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
TREE = "https://www.vea.com.ar/api/catalog_system/pub/category/tree/4"


def cs_una_page(fqs, sc=SC):
    params = ["_from=0", "_to=49"]
    if sc:
        params.append(f"sc={sc}")
    if REG:
        params.append("regionId=" + urllib.parse.quote(REG, safe=""))
    params += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    url = CS + "?" + "&".join(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=25) as r:
        body = r.read()
        total = int(r.headers.get("resources", "0/0").split("/")[-1] or 0)
    return json.loads(body), total


with urllib.request.urlopen(urllib.request.Request(TREE, headers=H), timeout=25) as r:
    tree = json.loads(r.read())


def caminar(nodos, path=""):
    for n in nodos:
        p = path + "/" + n.get("name", "")
        yield n.get("id"), p, n
        for ch in n.get("children") or []:
            yield from caminar([ch], p)


print("=== categorías de fideos ===\n")
for cid, path, n in caminar(tree):
    if "fideo" in path.lower() or "pasta" in path.lower():
        print(f"  id={cid}  {path}")

print()
print("=== ¿fase A devuelve el producto sin stock? ===\n")

# Prueba: buscar por categoría los 3 fideos
for cid, path, n in caminar(tree):
    nombre = (n.get("name") or "").lower()
    if nombre in ("fideos", "fideos secos", "pastas secas"):
        fq = f"C:/{cid}/"
        data, total = cs_una_page([fq])
        ids = {p["productId"] for p in data}
        print(f"categoría {cid} ({n.get('name')}): {total} SKUs, página 1 tiene {len(data)}")
        for pid in ("41367", "41379", "41370"):
            print(f"    {pid}: {'SI' if pid in ids else 'no (puede estar en otra página)'}")

print()
print("=== La prueba clave: mismo producto, con y sin stock ===")
# Consultamos por productId (no por categoría) y vemos qué dice la cabecera
for pid in ("41367", "41379", "41370"):
    data, total = cs_una_page([f"productId:{pid}"])
    if not data:
        print(f"  {pid}: NO DEVUELTO por catalog_system")
        continue
    p = data[0]
    for it in p["items"]:
        for s in it.get("sellers") or []:
            if str(s.get("sellerId")) == "1":
                o = s.get("commertialOffer") or {}
                print(f"  {pid} {p['productName'][:35]:<37} Price={o.get('Price')} avail={o.get('IsAvailable')}")

print()
print("=== ¿La fase A (sin cookie) los ve? ===")
for pid in ("41367", "41379", "41370"):
    params = ["_from=0", "_to=49"]
    if REG:
        params.append("regionId=" + urllib.parse.quote(REG, safe=""))
    params.append("fq=" + urllib.parse.quote(f"productId:{pid}", safe=""))
    url = CS + "?" + "&".join(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=25) as r:
        data = json.loads(r.read())
    if not data:
        print(f"  {pid}: NO DEVUELTO")
        continue
    for it in data[0]["items"]:
        for s in it.get("sellers") or []:
            if str(s.get("sellerId")) == "1":
                o = s.get("commertialOffer") or {}
                print(f"  {pid} Price={o.get('Price')} avail={o.get('IsAvailable')}")
