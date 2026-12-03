import http.client, re, json

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
h = "atomoconviene.com"

def get(ruta):
    c = http.client.HTTPSConnection(h, timeout=45)
    c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html"})
    r = c.getresponse(); t = r.read().decode("utf-8","replace"); st = r.status; c.close()
    return st, t

# La home: buscar selector de sucursal / provincia / retiro
st, home = get("/atomo-ecommerce/")
print(f"home: {len(home)} bytes")

print("\n=== SENALES DE SUCURSAL / ZONA ===")
for pat, nom in [
    (r'(mendoza)', 'mendoza'),
    (r'(sucursal[es]?)', 'sucursal'),
    (r'(provincia)', 'provincia'),
    (r'(retiro|pickup|tienda)', 'retiro'),
    (r'(codigo postal|codigopostal|postalCode)', 'codigo postal'),
    (r'(carrier|transportista|envio)', 'envio'),
]:
    hits = re.findall(pat, home, re.I)
    print(f"  {nom:<15} {len(hits)} apariciones")

# el modulo de ciudades de carriers
for m in list(re.finditer(r'idxrcarriercities|cdp|city', home, re.I))[:6]:
    i = m.start()
    frag = " ".join(re.sub(r'\s+',' ', home[max(0,i-80):i+160]).split())
    print(f"  ...{frag[:200]}")

# ¿hay API de carrito/cotizador que devuelva precios por zona?
print("\n=== ENDPOINTS AJAX ===")
for m in list(re.finditer(r'["\']([^"\']*(?:ajax|carrier|city|zone)[^"\']*)["\']', home, re.I))[:20]:
    u = m.group(1)
    if len(u) > 8 and "/" in u: print("  ", u[:140])
