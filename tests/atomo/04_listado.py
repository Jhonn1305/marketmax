import http.client, re, json, time

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"
BASE = "/atomo-ecommerce"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=60)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html",
                                    "Accept-Language": "es-AR,es;q=0.9"})
    r = c.getresponse()
    t = r.read().decode("utf-8", "replace")
    st = r.status
    c.close()
    return st, t

# categoria chica: acetos (id 10)
t0 = time.time()
st, txt = get(f"{BASE}/10-acetos")
ms = int((time.time()-t0)*1000)
print(f"HTTP {st} | {len(txt)} bytes | {ms}ms")

# Cuantos productos hay en la pagina
prods = re.findall(r'class="[^"]*product-miniature[^"]*"', txt)
print("nodos product-miniature:", len(prods))

# data-id-product?
ids = re.findall(r'data-id-product="?(\d+)"?', txt)
print("data-id-product:", len(set(ids)), list(set(ids))[:10])

# Buscar el bloque JSON de productos (PrestaShop mete un JSON en algunos temas)
for pat, nom in [
    (r'var\s+prestashop\s*=\s*(\{.*?\});', 'var prestashop'),
    (r'window\.__NUXT__', '__NUXT__'),
    (r'productList\s*[:=]', 'productList'),
]:
    m = re.search(pat, txt, re.S)
    print(f"{nom}: {'SI' if m else 'no'}")

# Total de resultados / paginacion
for m in re.finditer(r'(?:page=(\d+))', txt):
    pass
pags = sorted(set(int(x) for x in re.findall(r'[?&]page=(\d+)', txt)))
print("paginas enlazadas:", pags[:10], "max:", max(pags) if pags else None)

m = re.search(r'(?:Showing|Mostrando)[^<]{0,120}', txt, re.I)
print("texto de conteo:", m.group(0)[:140] if m else "(no)")

# Un producto de ejemplo
m = re.search(r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>', txt, re.S)
if m:
    print("\n--- PRIMER <article> (1500 chars) ---")
    print(m.group(0)[:1500])
else:
    print("\n(no hay <article>)")
    i = txt.find('product-miniature')
    print(txt[max(0,i-400):i+1200])
