import http.client, re, json

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

def a_numero(t):
    s = t.replace("\xa0"," ").strip(); s = re.sub(r"[^\d,.\-]", "", s)
    if not s: return None
    if "," in s: s = s.replace(".","").replace(",",".")
    else: s = s.replace(".","")
    try: return float(s)
    except: return None

# El precio REAL dentro de la ficha esta en .product-prices (no en modulos de cuotas)
def precio_ficha(txt):
    m = re.search(r'class="product-prices?"(.*?)</div>\s*</div>', txt, re.S)
    if not m: return None
    d = re.search(r'<span class="price"[^>]*itemprop="price"[^>]*content="([\d.]+)"', m.group(1))
    if d: return float(d.group(1))
    d = re.search(r'content="([\d.]+)"', m.group(1))
    if d: return float(d.group(1))
    d = re.search(r'class="price"[^>]*>([^<]+)<', m.group(1))
    return a_numero(d.group(1)) if d else None

def precio_jsonld(txt):
    for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', txt, re.S):
        if '"Product"' in m.group(1):
            try:
                d = json.loads(m.group(1))
                off = d.get("offers")
                if isinstance(off, dict) and off.get("price") is not None:
                    return float(off["price"]), off.get("availability")
                if isinstance(off, list) and off and off[0].get("price"):
                    return float(off[0]["price"]), off[0].get("availability")
            except Exception:
                pass
    return None, None

st, txt = get("/atomo-ecommerce/3-almacen?page=1")
arts = re.findall(r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>', txt, re.S)

print("=== LISTADO vs JSON-LD vs bloque de precios de la ficha ===")
ok = dif = 0
for a in arts[:8]:
    href = re.search(r'href="(https://atomoconviene\.com/atomo-ecommerce/[^"]+\.html)"', a)
    pr = re.search(r'<span class="price"[^>]*>([^<]+)</span>', a)
    if not href or not pr: continue
    lista = a_numero(pr.group(1))
    ruta_f = href.group(1).split("atomoconviene.com")[1]
    st2, ficha = get(ruta_f)
    jl, av = precio_jsonld(ficha)
    pf = precio_ficha(ficha)
    coincide = (lista == jl == pf)
    ok += 1 if coincide else 0
    dif += 0 if coincide else 1
    print(f"  lista={lista:>9}  jsonld={jl}  bloque={pf}  {'OK' if coincide else '<-- DIFIERE'}  {av.split('/')[-1] if av else '-'}")
print(f"\ncoinciden {ok}/{ok+dif}")
