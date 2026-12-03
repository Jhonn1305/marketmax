import http.client, time, json, re

h = "atomoconviene.com"
t0 = time.time()
c = http.client.HTTPSConnection(h, timeout=30)
c.request("GET", "/", headers={
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml",
    "Accept-Language": "es-AR,es;q=0.9",
})
r = c.getresponse()
cuerpo = r.read()
ms = int((time.time()-t0)*1000)
print(f"HTTP {r.status} | {len(cuerpo)} bytes | {ms}ms")
for hk, hv in r.getheaders():
    print(f"  {hk}: {hv[:200]}")
txt = cuerpo.decode("utf-8", "replace")
print("\n--- TITULO ---")
m = re.search(r"<title[^>]*>(.*?)</title>", txt, re.S|re.I)
print(m.group(1).strip() if m else "(sin titulo)")

print("\n--- SENALES DE PLATAFORMA ---")
senales = {
    "PrestaShop": ["prestashop", "var prestashop", "ps_", "/modules/",
                   "prestashop.page", "controller=category"],
    "VTEX": ["vtex", "catalog_system", "__RUNTIME__", "vtexassets"],
    "Magento": ["magento", "mage/", "require-config", "Magento_"],
    "WooCommerce": ["woocommerce", "wp-content"],
    "Shopify": ["shopify", "cdn.shopify"],
    "Cloudflare": ["cloudflare", "cf-"],
}
bajo = txt.lower()
for nombre, claves in senales.items():
    hits = [k for k in claves if k in bajo]
    print(f"  {nombre:<12} {hits if hits else '-'}")

print("\n--- JSON-LD ---")
for m in re.finditer(r'<script[^>]+type=["\']application/ld\+json["\'][^>]*>(.*?)</script>', txt, re.S|re.I):
    try:
        d = json.loads(m.group(1))
        tipo = d.get("@type") if isinstance(d, dict) else type(d).__name__
        print(f"  @type={tipo}  claves={list(d.keys())[:10] if isinstance(d, dict) else ''}")
    except Exception as e:
        print(f"  no parsea: {e}")

print("\n--- LINKS DE CATEGORIA (muestra) ---")
cats = sorted(set(re.findall(r'href="(https?://[^"]*?/categoria[^"]*)"', txt)))[:15]
for u in cats:
    print("  ", u[:130])
