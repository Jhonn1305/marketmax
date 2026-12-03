import http.client, re, json, time

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"; BASE = "/atomo-ecommerce"

def get(ruta):
    for _ in range(2):
        try:
            c = http.client.HTTPSConnection(h, timeout=60)
            c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
            r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
            return st, t
        except Exception as e:
            time.sleep(2)
    return 0, ""

ROOTS = [(833,"ofertas"),(3,"almacen"),(81,"bebidas"),(226,"lacteos-fiambres"),
         (883,"suplementos-y-dietetica"),(300,"carnes-y-congelados"),(473,"sin-tacc"),
         (83,"perfumeria"),(85,"limpieza"),(82,"mundo-bebe"),(88,"mascotas"),
         (315,"hogar-bazar"),(306,"modanino-y-libreria")]

total_general = 0
for cid, slug in ROOTS:
    t0 = time.time()
    st, txt = get(f"{BASE}/{cid}-{slug}")
    ms = int((time.time()-t0)*1000)
    m = re.search(r'Mostrando\s+1-(\d+)\s+de\s+(\d+)\s+art', txt, re.I)
    tot = int(m.group(2)) if m else 0
    n = len(re.findall(r'class="[^"]*product-miniature', txt))
    pags = (tot + 99)//100 if tot else 0
    total_general += tot
    print(f"  {slug:<26} tot={tot:>5} pag={pags:>2} ({ms}ms)  art_pag1={n}")
print(f"\nSUMA de raices = {total_general}  (con solapamiento entre ellas)")
