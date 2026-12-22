import json, http.client, time
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
f = r"D:\Escritorio\Workstation\MARKETMAX\ATOMO\atomo_catalogo_v1.jsonl"
prods = [json.loads(l) for l in open(f, encoding="utf-8")]

con_escape = [p for p in prods if "%" in p["link"]]
print(f"links con %-escape: {len(con_escape)}")
sin_ascii = [p for p in prods if any(ord(c) > 127 for c in p["link"])]
print(f"links con caracteres no-ASCII CRUDOS: {len(sin_ascii)}  <-- debe ser 0")

ok = mal = 0
for p in con_escape[:10]:
    ruta = p["link"].split("atomoconviene.com", 1)[1]
    try:
        c = http.client.HTTPSConnection("atomoconviene.com", timeout=45)
        c.request("GET", ruta, headers={"User-Agent": UA})
        r = c.getresponse(); b = r.read(); st = r.status; c.close()
        # debe ser la ficha del producto correcto
        ean_ok = p["ean"].encode() in b
        print(f"  HTTP {st} {'EAN OK' if ean_ok else 'EAN no aparece'}  {ruta[-58:]}")
        ok += 1 if (st == 200 and ean_ok) else 0
        mal += 0 if (st == 200 and ean_ok) else 1
    except Exception as e:
        print(f"  FALLA {type(e).__name__}: {ruta[-50:]}")
        mal += 1
    time.sleep(0.3)
print(f"\nabren bien: {ok} | mal: {mal}")
