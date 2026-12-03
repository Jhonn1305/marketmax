import http.client, re, json

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

# 1) ¿todos los productos del listado tienen EAN en la URL?
st, txt = get("/atomo-ecommerce/3-almacen?page=1")
arts = re.findall(r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>', txt, re.S)
sin_ean, con_ean = [], []
for a in arts:
    href = re.search(r'href="(https://atomoconviene\.com/atomo-ecommerce/[^"]+\.html)"', a)
    idp = re.search(r'data-id-product="(\d+)"', a)
    e = re.search(r'-(\d{8,14})\.html', href.group(1)) if href else None
    if e: con_ean.append((idp.group(1) if idp else None, e.group(1)))
    else: sin_ean.append(href.group(1) if href else "sin href")

print(f"con EAN: {len(con_ean)} | SIN EAN: {len(sin_ean)}")
for s in sin_ean[:6]: print("   sin ean:", s[-90:])

# 2) ¿EAN repetidos? (mismo producto en 2 categorias o variantes)
eans = [e for _, e in con_ean]
dup = {e for e in eans if eans.count(e) > 1}
print(f"\nEAN repetidos en esta pagina: {len(dup)} {list(dup)[:5]}")

# 3) ¿el EAN de la URL == gtin13 del JSON-LD?
print("\n=== EAN de URL vs gtin13 ===")
ok = 0; mal = 0
for idp, ean in con_ean[:6]:
    m = re.search(r'href="(https://atomoconviene\.com/atomo-ecommerce/[^"]+\.html)"', arts[con_ean.index((idp,ean))])
    ruta_f = m.group(1).split("atomoconviene.com")[1]
    st2, ficha = get(ruta_f)
    g = re.search(r'"gtin13"\s*:\s*"(\d+)"', ficha)
    igual = g and g.group(1) == ean
    ok += 1 if igual else 0
    mal += 0 if igual else 1
    print(f"  url={ean}  gtin13={g.group(1) if g else '?'}  {'OK' if igual else 'DIFIERE'}")
print(f"coinciden {ok}/{ok+mal}")

# 4) variantes: data-id-product-attribute
variantes = re.findall(r'data-id-product-attribute="(\d+)"', txt)
n_variantes = sum(1 for v in variantes if v != "0")
print(f"\nproductos con atributo (variante): {n_variantes} de {len(variantes)}")
