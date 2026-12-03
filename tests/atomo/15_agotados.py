import http.client, re, json

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

# Buscar una categoria con productos AGOTADOS para ver como se marcan
encontrados = 0
for ruta in ["/atomo-ecommerce/833-ofertas", "/atomo-ecommerce/83-perfumeria?page=1"]:
    st, txt = get(ruta)
    arts = re.findall(r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>', txt, re.S)
    sin = [a for a in arts if not re.search(r'data-stock=', a)]
    print(f"{ruta}: {len(arts)} arts, {len(sin)} sin data-stock")
    if sin and encontrados < 2:
        print("\n--- EJEMPLO SIN data-stock ---")
        a = sin[0]
        ean = re.search(r'-(\d{8,14})\.html', a)
        print("EAN:", ean.group(1) if ean else "?")
        # mostrar la zona de precio y disponibilidad
        for bloque in re.findall(r'<div class="product-price-and-shipping[^"]*".*?</div>', a, re.S):
            print("PRECIO-BLOQUE:", " ".join(re.sub(r'\s+',' ',bloque).split())[:300])
        m = re.search(r'id="product-availability"[^>]*>(.*?)</span>', a, re.S)
        print("DISP:", " ".join(re.sub(r'<[^>]+>',' ', m.group(1)).split())[:160] if m else "-")
        m2 = re.search(r'product-flags"?[^>]*>(.*?)</ul>', a, re.S)
        print("FLAGS:", " ".join(re.sub(r'<[^>]+>',' ', m2.group(1)).split())[:160] if m2 else "-")
        # hay boton de comprar?
        print("BOTON add-to-cart:", "SI" if 'data-button-action="add-to-cart"' in a else "NO")
        encontrados += 1
