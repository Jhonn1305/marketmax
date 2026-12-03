import http.client, re, json

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

st, txt = get("/atomo-ecommerce/833-ofertas?page=1")
arts = re.findall(r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>', txt, re.S)

en_oferta = [a for a in arts if 'on-sale' in a or '¡En oferta!' in a]
print(f"en oferta: {len(en_oferta)} de {len(arts)}")

# ir a la ficha de uno en oferta y ver TODOS los precios que ofrece
for a in en_oferta[:3]:
    href = re.search(r'href="(https://atomoconviene\.com/atomo-ecommerce/[^"]+\.html)"', a)
    if not href: continue
    ruta_f = href.group(1).split("atomoconviene.com")[1]
    st2, ficha = get(ruta_f)
    print(f"\n=== {ruta_f[-50:]} ===")
    # bloque product-prices completo
    m = re.search(r'<div class="product-prices">(.*?)</div>\s*</div>\s*</div>', ficha, re.S)
    bloque = m.group(1) if m else ""
    # buscar regular/old price
    for pat, nom in [(r'class="regular-price"[^>]*>([^<]+)<', "regular-price"),
                     (r'class="old-price"[^>]*>([^<]+)<', "old-price"),
                     (r'current-price-display[^>]*>([^<]+)<', "current"),
                     (r'discount-percentage[^>]*>([^<]+)<', "dto%"),
                     (r'class="discount[^"]*"[^>]*>([^<]+)<', "discount")]:
        for mm in list(re.finditer(pat, bloque))[:2]:
            print(f"  {nom}: {mm.group(1).strip()!r}")
    # JSON-LD
    for m2 in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', ficha, re.S):
        if '"Product"' in m2.group(1):
            d = json.loads(m2.group(1)); off = d.get("offers", {})
            print(f"  JSON-LD price={off.get('price')}  listPrice={off.get('priceSpecification')}  avail={off.get('availability')}")
    # texto "antes" / "ahora"
    mm = re.search(r'(?:antes|Precio anterior|Ahorr[áa])[^<]{0,60}', ficha, re.I)
    if mm: print("  texto:", mm.group(0)[:90])
