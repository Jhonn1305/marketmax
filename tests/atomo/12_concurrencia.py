import http.client, re, time, threading

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

class Ses:
    def __init__(self):
        self.c = None
    def get(self, ruta):
        for _ in range(3):
            try:
                if self.c is None:
                    self.c = http.client.HTTPSConnection(h, timeout=60)
                self.c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
                r = self.c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status
                if r.will_close: self.c.close(); self.c = None
                return st, t
            except Exception as e:
                if self.c: 
                    try: self.c.close()
                    except: pass
                self.c = None
                time.sleep(1)
        return 0, ""

RUTAS = [f"/atomo-ecommerce/3-almacen?page={p}" for p in range(1, 17)]

for hilos in (1, 4, 8):
    res = {}
    ids_lock = threading.Lock()
    t0 = time.time()
    def w(sub):
        s = Ses()
        for r in sub:
            st, txt = s.get(r)
            with ids_lock:
                res[r] = (st, len(txt))
        s.c and s.c.close()
    partes = [RUTAS[i::hilos] for i in range(hilos)]
    ts = [threading.Thread(target=w, args=(p,)) for p in partes]
    [t.start() for t in ts]; [t.join() for t in ts]
    dur = time.time() - t0
    ok = sum(1 for v in res.values() if v[0] == 200)
    print(f"hilos={hilos}: {ok}/{len(RUTAS)} paginas en {dur:.1f}s  ({len(RUTAS)/dur:.2f} pag/s)")
