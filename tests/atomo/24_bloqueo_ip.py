import socket, time, http.client
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"

print("--- DNS ---")
for h in ("atomoconviene.com", "www.atomoconviene.com"):
    try:
        t0=time.time(); ip = socket.gethostbyname(h)
        print(f"  {h} -> {ip}  ({int((time.time()-t0)*1000)}ms)")
    except Exception as e:
        print(f"  {h} -> {type(e).__name__}")

print("\n--- TCP 443 ---")
t0 = time.time()
try:
    s = socket.create_connection(("atomoconviene.com", 443), timeout=15)
    print(f"  conecta en {int((time.time()-t0)*1000)}ms")
    s.close()
except Exception as e:
    print(f"  {type(e).__name__} {int((time.time()-t0)*1000)}ms  <-- NO ABRE EL SOCKET")

print("\n--- otro sitio de control (coto) ---")
t0 = time.time()
try:
    c = http.client.HTTPSConnection("www.coto.com.ar", timeout=15)
    c.request("GET", "/", headers={"User-Agent": UA})
    r = c.getresponse(); r.read(); c.close()
    print(f"  coto HTTP {r.status} en {int((time.time()-t0)*1000)}ms  (la red anda)")
except Exception as e:
    print(f"  coto {type(e).__name__}")

print("\n--- HTTP puerto 80 (sin TLS) ---")
t0 = time.time()
try:
    c = http.client.HTTPConnection("atomoconviene.com", timeout=15)
    c.request("GET", "/atomo-ecommerce/10-acetos", headers={"User-Agent": UA})
    r = c.getresponse(); b = r.read(); c.close()
    print(f"  HTTP {r.status} {len(b)}b en {int((time.time()-t0)*1000)}ms")
except Exception as e:
    print(f"  {type(e).__name__} {int((time.time()-t0)*1000)}ms")
