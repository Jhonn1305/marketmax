import http.client, re, json, time

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

st, txt = get("/atomo-ecommerce/3-almacen?page=1")
arts = re.findall(r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>', txt, re.S)
print(f"articulos: {len(arts)}\n")

def parse_art(a):
    ean = re.search(r'-(\d{8,14})\.html', a)
    idp = re.search(r'data-id-product="(\d+)"', a)
    nombre = re.search(r'class="h3 product-title"[^>]*><a[^>]*>([^<]+)</a>', a)
    precio = re.search(r'<span class="price"[^>]*>([^<]+)</span>', a)
    regular = re.search(r'class="regular-price"[^>]*>([^<]+)<', a)
    stock = re.search(r'data-stock="(\d+)"', a)
    oosp = re.search(r'data-allow-oosp="(\d)"', a)
    # estados de disponibilidad que usa PrestaShop
    disp = None
    md = re.search(r'id="product-availability"[^>]*>(.*?)</span>', a, re.S)
    if md:
        disp = " ".join(re.sub(r'<[^>]+>', ' ', md.group(1)).split())[:60]
    bandera = re.findall(r'product-flag[^>]*>\s*([^<]{2,40})', a)
    return dict(ean=ean.group(1) if ean else None, id=idp.group(1) if idp else None,
                nombre=nombre.group(1).strip() if nombre else None,
                precio=precio.group(1).strip() if precio else None,
                regular=regular.group(1).strip() if regular else None,
                stock=stock.group(1) if stock else None,
                oosp=oosp.group(1) if oosp else None,
                disp=disp, flags=bandera)

for a in arts[:12]:
    d = parse_art(a)
    print(f"  {d['id']:>6} {str(d['ean']):>14} stock={str(d['stock']):>4} oosp={str(d['oosp']):>4} "
          f"precio={str(d['precio']):>14} reg={str(d['regular'])}")
    print(f"         disp='{d['disp']}' flags={d['flags']}")

# cuantos de los 100 tienen stock=0 o sin data-stock
ceros = sum(1 for a in arts if re.search(r'data-stock="0"', a))
sinstock = sum(1 for a in arts if not re.search(r'data-stock=', a))
print(f"\nde 100: data-stock=0 -> {ceros} | sin atributo -> {sinstock}")
