import http.client, re, json
from urllib.parse import urlparse

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"; BASE = "/atomo-ecommerce"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=60)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

st, home = get(BASE + "/")
# Categorias: el menu las trae todas
cats = {}
for m in re.finditer(r'href="https://atomoconviene\.com/atomo-ecommerce/(\d+)-([a-z0-9\-]+)"', home):
    cats[int(m.group(1))] = m.group(2)
print(f"categorias visibles en el menu: {len(cats)}")
print("  primeros:", dict(list(sorted(cats.items()))[:8]))
print("  ultimos :", dict(list(sorted(cats.items()))[-8:]))

# Hay un arbol de categorias en var prestashop?
m = re.search(r'var\s+prestashop\s*=\s*(\{.*?\});\s*\n', home, re.S)
if m:
    try:
        d = json.loads(m.group(1))
        print("\nvar prestashop: claves =", list(d.keys()))
    except Exception as e:
        print("\nvar prestashop no parsea:", e)

# paginacion en una categoria grande
st, txt = get(f"{BASE}/120-alimentacion")
m = re.search(r'Mostrando[^<]{0,80}', txt, re.I)
print("\n/alimentacion:", m.group(0).strip() if m else "?")
pags = sorted(set(int(x) for x in re.findall(r'[?&]page=(\d+)', txt)))
print("  paginas enlazadas:", pags[:12], "max:", max(pags) if pags else None)
print("  articulos en pagina 1:", len(re.findall(r'class="[^"]*product-miniature', txt)))
