import http.client, re, json

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

st, txt = get("/atomo-ecommerce/833-ofertas")
arts = re.findall(r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>', txt, re.S)

def clasificar(a):
    stock = re.search(r'data-stock="(\d+)"', a)
    # texto de disponibilidad limpio
    md = re.search(r'id="product-availability"[^>]*>(.*?)</div>', a, re.S)
    disp = " ".join(re.sub(r'<[^>]+>',' ', md.group(1)).split()) if md else ""
    precio = re.search(r'<span class="price"[^>]*>([^<]+)</span>', a)
    return (stock.group(1) if stock else None), disp[:40], (precio.group(1).strip() if precio else None)

print("=== clasificacion de 100 (ofertas) ===")
from collections import Counter
cnt = Counter()
for a in arts:
    st_x, disp, pr = clasificar(a)
    if st_x is not None: cnt["CON stock (%s)" % ("0" if st_x=="0" else ">0")] += 1
    elif "Fuera de stock" in disp or "sin stock" in disp.lower(): cnt["FUERA DE STOCK c/precio"] += 1
    elif disp: cnt[f"otro: {disp[:25]}"] += 1
    else: cnt["sin info"] += 1
for k,v in cnt.most_common(): print(f"  {k:<32} {v}")

# los "Fuera de stock": verificar si igual tienen precio
fuera = [a for a in arts if re.search(r'Fuera de stock', a, re.I)]
print(f"\nfuera de stock: {len(fuera)}")
conn = sum(1 for a in fuera if re.search(r'<span class="price"[^>]*>\s*[\d.]', a))
print(f"  de esos, CON precio visible: {conn}  <-- si no se filtran, ensucian los comparables")

# ¿el JSON-LD de la ficha dice OutOfStock?
if fuera:
    a = fuera[0]
    m = re.search(r'href="(https://atomoconviene\.com/atomo-ecommerce/[^"]+\.html)"', a)
    if m:
        url = m.group(1)
        ruta = url.split("atomoconviene.com")[1]
        st2, ficha = get(ruta)
        mm = re.search(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', ficha, re.S)
        print(f"\n  ficha {ruta[-45:]}: HTTP {st2}")
        for m2 in re.finditer(r'"availability"\s*:\s*"([^"]+)"', ficha):
            print("    availability:", m2.group(1))
            break
