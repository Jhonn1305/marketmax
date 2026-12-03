import http.client, time, json, re

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
ruta = "/atomo-ecommerce/"
h = "atomoconviene.com"
t0 = time.time()
c = http.client.HTTPSConnection(h, timeout=30)
c.request("GET", ruta, headers={"User-Agent": UA, "Accept": "text/html", "Accept-Language": "es-AR,es;q=0.9"})
r = c.getresponse()
cuerpo = r.read()
txt = cuerpo.decode("utf-8", "replace")
print(f"HTTP {r.status} | {len(cuerpo)} bytes | {int((time.time()-t0)*1000)}ms")
for hk, hv in r.getheaders():
    print(f"  {hk}: {hv[:200]}")
m = re.search(r"<title[^>]*>(.*?)</title>", txt, re.S|re.I)
print("TITULO:", m.group(1).strip() if m else "(sin titulo)")

bajo = txt.lower()
print("\n--- PLATAFORMA ---")
for nombre, claves in {
    "PrestaShop": ["prestashop", "var prestashop", "ps_"],
    "VTEX": ["vtex", "catalog_system", "__runtime__"],
    "Magento": ["magento", "mage/"],
    "WooCommerce": ["woocommerce", "wp-content"],
    "Shopify": ["shopify"],
    "Nuxt/Next": ["__nuxt", "__next", "_nuxt"],
    "React": ["react", "root"],
    "Vue": ["vue"],
}.items():
    hits = [k for k in claves if k in bajo]
    if hits: print(f"  {nombre:<12} {hits}")

print("\n--- SCRIPTS (src) ---")
sr = re.findall(r'<script[^>]+src=["\']([^"\']+)["\']', txt)
for s in sr[:25]: print("  ", s[:140])
print(f"  ({len(sr)} en total)")

print("\n--- API / ENDPOINTS en el HTML ---")
for pat in [r'["\'](/[a-z0-9_\-/]*(?:api|graphql|rest|ajax)[a-z0-9_\-/]*)["\']',
            r'baseURL["\']?\s*[:=]\s*["\']([^"\']+)["\']',
            r'apiUrl["\']?\s*[:=]\s*["\']([^"\']+)["\']']:
    for m2 in list(re.finditer(pat, txt, re.I))[:10]:
        print("  ", m2.group(1)[:140])

print("\n--- LINKS INTERNOS (muestra) ---")
links = sorted(set(re.findall(r'href=["\']([^"\'#]+)["\']', txt)))
internos = [l for l in links if l.startswith("/") or "atomoconviene" in l][:40]
for l in internos: print("  ", l[:140])
