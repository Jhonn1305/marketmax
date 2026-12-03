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

# Tomar productos CON descuento de la categoria ofertas
st, txt = get("/atomo-ecommerce/833-ofertas?page=1")
arts = re.findall(r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>', txt, re.S)
print(f"articulos: {len(arts)}")

con_desc = []
for a in arts:
    regular = re.search(r'class="regular-price"[^>]*>([^<]+)<', a)
    precio = re.search(r'<span class="price"[^>]*>([^<]+)</span>', a)
    dto = re.search(r'class="(?:discount|discount-percentage|discount-amount)[^"]*"[^>]*>\s*([^<]+)<', a)
    if regular or dto:
        con_desc.append((regular.group(1).strip() if regular else None,
                         precio.group(1).strip() if precio else None,
                         dto.group(1).strip() if dto else None, a))

print(f"con marca de descuento: {len(con_desc)}")
for reg, pre, dt, _ in con_desc[:10]:
    r, p = a_numero(reg) if reg else None, a_numero(pre) if pre else None
    calc = round((1 - p/r)*100) if (r and p and r > 0) else None
    print(f"  regular={str(reg):>14} precio={str(pre):>14} marca={str(dt):>10}  -> desc real={calc}%")

# ¿como aparecen los descuentos? buscar clases
print("\nclases con discount/oferta/spar:", )
for m in list(re.finditer(r'class="([^"]*(?:discount|offer|spar|rebaj|oferta)[^"]*)"', txt, re.I))[:15]:
    print("  ", m.group(1))

# El bloque de precio completo de un producto en oferta
if arts:
    for a in arts:
        if 'regular-price' in a:
            print("\n=== ARTICLE EN OFERTA (bloque precio) ===")
            m = re.search(r'<div class="product-price-and-shipping[^>]*>.*?</div>\s*</div>', a, re.S)
            if m: print(" ".join(m.group(0).split())[:700])
            break
