import http.client, re, time

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"; BASE = "/atomo-ecommerce"

def get(ruta):
    t0 = time.time()
    c = http.client.HTTPSConnection(h, timeout=60)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t, int((time.time()-t0)*1000)

# probar paginacion explicita
for ruta in ["/atomo-ecommerce/10-acetos?page=2",
             "/atomo-ecommerce/3-almacen",
             "/atomo-ecommerce/107-agua?page=1",
             "/atomo-ecommerce/107-agua?page=2"]:
    st, txt, ms = get(ruta)
    n = len(re.findall(r'class="[^"]*product-miniature', txt))
    m = re.search(r'Mostrando[^<]{0,60}', txt, re.I)
    conteo = m.group(0).strip() if m else "-"
    print(f"{ruta:<45} HTTP {st} art={n:>3} {ms:>5}ms  '{conteo}'")

# la categoria mas grande: buscar la que tenga mas
print("\n--- sondeo de categorias grandes ---")
for cid, slug in [(3,'almacen'), (120,'alimentacion'), (885,'vegetales-frescos'), (600,'')]:
    if not slug: continue
    st, txt, ms = get(f"/atomo-ecommerce/{cid}-{slug}")
    n = len(re.findall(r'class="[^"]*product-miniature', txt))
    m = re.search(r'Mostrando[^<]{0,60}', txt, re.I)
    print(f"  {slug:<22} art={n:>3} '{m.group(0).strip() if m else '-'}'")

# limite de productos por pagina
st, txt, ms = get("/atomo-ecommerce/107-agua")
pags = sorted(set(int(x) for x in re.findall(r'[?&]page=(\d+)', txt)))
print("\n/107-agua:", re.search(r'Mostrando[^<]{0,60}', txt, re.I).group(0).strip() if re.search(r'Mostrando', txt) else '?')
print("  paginas:", pags)
