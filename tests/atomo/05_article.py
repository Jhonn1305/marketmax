import http.client, re

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"; BASE = "/atomo-ecommerce"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=60)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

st, txt = get(f"{BASE}/10-acetos")
arts = re.findall(r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>', txt, re.S)
print(f"{len(arts)} articulos\n")
print("=== ARTICLE COMPLETO (indice 0) ===")
print(arts[0])
print("\n=== FIN ===\n")

# comparar: hay precios distintos? hay "no disponible"?
print("=== DETECCION DE ESTADOS (en los 7) ===")
for i, a in enumerate(arts):
    idp = re.search(r'data-id-product="(\d+)"', a)
    ean = re.search(r'-(\d{8,14})\.html', a)
    precios = re.findall(r'<span class="price"[^>]*>([^<]+)</span>', a)
    regular = re.findall(r'class="regular-price"[^>]*>([^<]+)<', a)
    agot = bool(re.search(r'(agotado|out-of-stock|unavailable|sin stock)', a, re.I))
    print(f"  id={idp.group(1) if idp else '?':>6} ean={ean.group(1) if ean else '?':>14} "
          f"precio={precios} regular={regular} agotado={agot}")
