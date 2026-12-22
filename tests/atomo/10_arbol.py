import http.client, re, json

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"; BASE = "/atomo-ecommerce"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=60)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

st, home = get(BASE + "/")
# Cada <a> del menu trae data-depth
items = []
for m in re.finditer(r'href="https://atomoconviene\.com/atomo-ecommerce/(\d+)-([a-z0-9\-]+)"\s+data-depth="(\d+)"', home):
    items.append({"id": int(m.group(1)), "slug": m.group(2), "depth": int(m.group(3))})
print(f"links de menu con depth: {len(items)}")

from collections import Counter
print("por profundidad:", dict(sorted(Counter(i["depth"] for i in items).items())))
d0 = [i for i in items if i["depth"] == 0]
print(f"\nCATEGORIAS RAIZ ({len(d0)}):")
for i in d0: print(f"  {i['id']:>4} {i['slug']}")

json.dump(items, open(r"D:\Escritorio\Workstation\MARKETMAX\_atomo_menu.json","w",encoding="utf-8"), ensure_ascii=False, indent=1)
print("\nguardado _atomo_menu.json")
