import json, re, http.client
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"

f = r"D:\Escritorio\Workstation\MARKETMAX\ATOMO\atomo_catalogo_v1.jsonl"
prods = [json.loads(l) for l in open(f, encoding="utf-8")]
print(f"productos en el JSONL: {len(prods)}")

# integridad
sin_ean = [p for p in prods if not p.get("ean")]
sin_nombre = [p for p in prods if not p.get("name")]
avail_sin_precio = [p for p in prods if p["available"] and not p["price"]]
noavail_con_precio = [p for p in prods if not p["available"] and p["price"]]
print(f"  sin EAN: {len(sin_ean)}")
print(f"  sin nombre: {len(sin_nombre)}")
print(f"  disponible SIN precio: {len(avail_sin_precio)}   <-- debe ser 0")
print(f"  agotado CON precio: {len(noavail_con_precio)}     <-- debe ser 0")
print(f"  agotados: {sum(1 for p in prods if not p['available'])}")

eans = [p["ean"] for p in prods]
print(f"  EAN unicos: {len(set(eans))} de {len(eans)}")

# el "sin dato": recorro la muestra igual que el verificador
muestra = prods[::20]
sin_dato = []
for p in muestra:
    ruta = p["link"].split("atomoconviene.com",1)[1]
    c = http.client.HTTPSConnection("atomoconviene.com", timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA})
    r = c.getresponse(); html = r.read().decode("utf-8","replace"); st = r.status; c.close()
    pj = None; av = None
    for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', html, re.S):
        if '"Product"' not in m.group(1): continue
        try: d = json.loads(m.group(1))
        except ValueError: continue
        off = d.get("offers")
        if isinstance(off, dict):
            pj = off.get("price"); av = off.get("availability")
        elif isinstance(off, list) and off:
            pj = off[0].get("price"); av = off[0].get("availability")
        break
    if pj is None:
        sin_dato.append((p, st, av))
    import time; time.sleep(0.2)

print(f"\n'sin dato' encontrados: {len(sin_dato)}")
for p, st, av in sin_dato:
    print(f"  HTTP {st} | ean={p['ean']} avail={p['available']} stock={p['stock']} price={p['price']} jsonld_avail={av}")
    print(f"    {p['link']}")
