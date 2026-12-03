import http.client, re, time

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"; BASE = "/atomo-ecommerce"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=60)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

# Las categorias RAIZ: la home lista el arbol. Buscamos cuales son "top".
st, home = get(BASE + "/")
# En el menu de PrestaShop las de primer nivel suelen estar en un <ul> con "top-menu" o depth 0
m = re.search(r'<ul[^>]*id="top-menu"[^>]*>(.*?)</ul>', home, re.S|re.I)
print("top-menu:", "SI" if m else "no")

# Contar por categoria: 'Mostrando 1-100 de N articulo(s)'
def total(cid_slug):
    st, txt = get(f"{BASE}/{cid_slug}")
    m = re.search(r'Mostrando\s+1-(\d+)\s+de\s+(\d+)\s+art', txt, re.I)
    if m: return int(m.group(2)), int(m.group(1))
    n = len(re.findall(r'class="[^"]*product-miniature', txt))
    return (n if n else 0), n

cats = {}
for m in re.finditer(r'href="https://atomoconviene\.com/atomo-ecommerce/(\d+)-([a-z0-9\-]+)"', home):
    cats[int(m.group(1))] = m.group(2)
print(f"\ncategorias: {len(cats)}")
print("prueba de totales en 6 categorias distintas:")
for cid in [3, 4, 5, 6, 7, 120]:
    if cid in cats:
        tot, pag1 = total(f"{cid}-{cats[cid]}")
        print(f"  {cid:>4} {cats[cid]:<28} total={tot:>5} (pag1={pag1})")
