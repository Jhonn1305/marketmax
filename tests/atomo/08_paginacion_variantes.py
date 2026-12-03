import http.client, re, time

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

def get(ruta):
    t0 = time.time()
    c = http.client.HTTPSConnection(h, timeout=60)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t, int((time.time()-t0)*1000)

VARIANTES = [
    "/atomo-ecommerce/3-almacen?page=2",
    "/atomo-ecommerce/3-almacen?p=2",
    "/atomo-ecommerce/3-almacen/page/2",
    "/atomo-ecommerce/3-almacen?p=2&n=100",
    "/atomo-ecommerce/3-almacen?n=100&page=2",
    "/atomo-ecommerce/3-almacen?resultsPerPage=100&page=2",
    "/atomo-ecommerce/3-almacen?order=product.position.desc&page=2",
]
vistos = {}
for ruta in VARIANTES:
    st, txt, ms = get(ruta)
    n = len(re.findall(r'class="[^"]*product-miniature', txt))
    ids = re.findall(r'data-id-product="(\d+)"', txt)
    m = re.search(r'Mostrando[^<]{0,60}', txt, re.I)
    print(f"{ruta:<55} {st} art={n:>3} {ms:>5}ms  '{m.group(0).strip() if m else '-'}'")
    if ids: vistos[ruta] = ids[:5]
for k, v in vistos.items():
    print(f"  {k} -> primeros ids {v}")
