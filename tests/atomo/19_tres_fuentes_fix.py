import http.client, re, json

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

def a_numero(t):
    s = re.sub(r"[^\d,.\-]", "", t.replace("\xa0"," ").strip())
    if not s: return None
    s = s.replace(".","").replace(",",".") if "," in s else s.replace(".","")
    try: return float(s)
    except: return None

def precio_jsonld(txt):
    for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', txt, re.S):
        if '"Product"' in m.group(1):
            try:
                d = json.loads(m.group(1)); off = d.get("offers")
                if isinstance(off, dict):  return float(off["price"]), off.get("availability")
                if isinstance(off, list) and off: return float(off[0]["price"]), off[0].get("availability")
            except Exception: pass
    return None, None

def precio_bloque(txt):
    m = re.search(r'class="product-prices"(.{0,1500})', txt, re.S)
    if not m: return None
    d = re.search(r'current-price-display[^>]*>([^<]+)<', m.group(1))
    return a_numero(d.group(1)) if d else None

st, txt = get("/atomo-ecommerce/3-almacen?page=1")
arts = re.findall(r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>', txt, re.S)

print("=== TRES FUENTES: listado | JSON-LD | bloque de la ficha ===")
ok = 0; tot = 0
for a in arts[:10]:
    href = re.search(r'href="(https://atomoconviene\.com/atomo-ecommerce/[^"]+\.html)"', a)
    pr = re.search(r'<span class="price"[^>]*>([^<]+)</span>', a)
    if not href or not pr: continue
    lista = a_numero(pr.group(1))
    ruta_f = href.group(1).split("atomoconviene.com")[1]
    st2, ficha = get(ruta_f)
    jl, av = precio_jsonld(ficha)
    bl = precio_bloque(ficha)
    tot += 1
    mismo = (lista == jl == bl)
    ok += 1 if mismo else 0
    print(f"  lista={lista:>9}  jsonld={str(jl):>9}  bloque={str(bl):>9}  {'OK' if mismo else '<-- DIFIERE'}  {av.split('/')[-1] if av else '-'}")
print(f"\nCOINCIDEN {ok}/{tot} en las tres fuentes")
