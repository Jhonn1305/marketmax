import http.client, ssl, time, json

HOSTS = ["www.atomoconviene.com.ar", "atomoconviene.com.ar", "atomo.com.ar", "www.atomo.com.ar"]

for h in HOSTS:
    for intento in range(1):
        try:
            t0 = time.time()
            c = http.client.HTTPSConnection(h, timeout=20)
            c.request("GET", "/", headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "es-AR,es;q=0.9",
            })
            r = c.getresponse()
            cuerpo = r.read()
            ms = int((time.time()-t0)*1000)
            print(f"{h}: HTTP {r.status}  {len(cuerpo)} bytes  {ms}ms")
            hdrs = dict(r.getheaders())
            for k in ("server", "location", "content-type", "set-cookie"):
                for hk, hv in hdrs.items():
                    if hk.lower() == k:
                        print(f"    {hk}: {hv[:160]}")
            c.close()
        except Exception as e:
            print(f"{h}: FALLA {type(e).__name__}: {e}")
