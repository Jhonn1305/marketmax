import http.client, re, json

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

def a_numero(t):
    """'7.500,00 $' -> 7500.0 | '848,00 $' -> 848.0 | '1.234.567,89 $' -> 1234567.89"""
    s = t.replace("\xa0", " ").strip()
    s = re.sub(r"[^\d,.\-]", "", s)
    if not s: return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(".", "")
    try: return float(s)
    except: return None

print("=== PRUEBA DE PARSEO DE PRECIO ===")
casos = ["7.500,00 $", "848,00 $", "1.613,00 $", "971,00 $", "1.234.567,89 $",
         "1000,00 $", "25.000 $", "3.194,00\xa0$"]
for c in casos:
    print(f"  {c!r:<24} -> {a_numero(c)}")

# Verificar contra el JSON-LD de varias fichas: el precio del listado debe coincidir
print("\n=== LISTADO vs JSON-LD (3 productos) ===")
for ruta in ["/atomo-ecommerce/3-almacen?page=1", "/atomo-ecommerce/83-perfumeria?page=1"]:
    st, txt = get(ruta)
    arts = re.findall(r'<article[^>]*class="[^"]*product-miniature[^"]*"[^>]*>.*?</article>', txt, re.S)
    hechos = 0
    for a in arts:
        if hechos >= 3: break
        href = re.search(r'href="(https://atomoconviene\.com/atomo-ecommerce/[^"]+\.html)"', a)
        pr = re.search(r'<span class="price"[^>]*>([^<]+)</span>', a)
        if not href or not pr: continue
        lista = a_numero(pr.group(1))
        ruta_f = href.group(1).split("atomoconviene.com")[1]
        st2, ficha = get(ruta_f)
        m = re.search(r'"gtin13"\s*:\s*"(\d+)"', ficha)
        mp = re.search(r'"price"\s*:\s*([\d.]+)', ficha)
        av = re.search(r'"availability"\s*:\s*"([^"]+)"', ficha)
        ficha_p = float(mp.group(1)) if mp else None
        ok = "OK" if lista == ficha_p else "DIFIERE"
        print(f"  lista={lista:>9}  ficha={ficha_p:>9}  {ok}  ean={m.group(1) if m else '?'}  {av.group(1).split('/')[-1] if av else '?'}")
        hechos += 1
