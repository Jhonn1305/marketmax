import json, http.client, urllib.parse, time
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
f = r"D:\Escritorio\Workstation\MARKETMAX\ATOMO\atomo_catalogo_v1.jsonl"
prods = [json.loads(l) for l in open(f, encoding="utf-8")]
esc = [p for p in prods if "%" in p["link"]]
print(f"probando los {len(esc)} links con %-escape:\n")

ok = 0
malos = []
for p in esc:
    ruta = p["link"].split("atomoconviene.com", 1)[1]
    try:
        c = http.client.HTTPSConnection("atomoconviene.com", timeout=45)
        c.request("GET", ruta, headers={"User-Agent": UA})
        r = c.getresponse(); b = r.read(); st = r.status; c.close()
    except Exception:
        st = 0; b = b""
    bien = (st == 200 and p["ean"].encode() in b)
    if bien: ok += 1
    else:
        malos.append((p["ean"], st, p["link"][-70:]))
    time.sleep(0.25)

print(f"abren bien: {ok}/{len(esc)}")
print(f"fallan: {len(malos)}")
for ean, st, l in malos:
    print(f"  HTTP {st}  {ean}  {l}")
