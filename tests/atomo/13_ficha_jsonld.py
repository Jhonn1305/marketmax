import http.client, re, json, time

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

URL = "/atomo-ecommerce/acetos/88016-aceto-balsamico-millan-italiano-250-ml---7798430090038.html"
st, txt = get(URL)
print(f"FICHA: HTTP {st} | {len(txt)} bytes")

print("\n--- JSON-LD ---")
for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', txt, re.S|re.I):
    try:
        d = json.loads(m.group(1))
        if isinstance(d, dict):
            print(f"  @type={d.get('@type')}")
            for k in ("gtin13","gtin","sku","mpn","name","brand"):
                if k in d: print(f"    {k} = {d[k]}")
            off = d.get("offers")
            if isinstance(off, dict):
                print(f"    offers.price={off.get('price')} cur={off.get('priceCurrency')} avail={off.get('availability')}")
            elif isinstance(off, list):
                print(f"    offers (lista {len(off)}): {[{kk:o.get(kk) for kk in ('price','availability')} for o in off[:3]]}")
        else:
            print(f"  lista de {len(d)} elementos")
    except Exception as e:
        print("  no parsea:", str(e)[:60])

print("\n--- STOCK ---")
for m in list(re.finditer(r'data-stock="(\d+)"', txt))[:3]:
    print("  data-stock:", m.group(1))
m = re.search(r'id="product-availability"[^>]*>(.*?)</span>\s*</div>', txt, re.S)
if m:
    v = re.sub(r'<[^>]+>', ' ', m.group(1))
    print("  texto disponibilidad:", " ".join(v.split())[:140])
for pat in (r'"availability"\s*:\s*"([^"]+)"', r'"quantity"\s*:\s*"?(\d+)'):
    for m in list(re.finditer(pat, txt))[:2]:
        print(f"  {pat[:20]}...: {m.group(1)}")
