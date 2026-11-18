import json
import re
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"

# Productos: Sacacorchos (funciona) y Jabón (falla)
productos = {}
with open(JSONL_FILE, "r", encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if p["id"] in ["143118", "1361431"]:
            productos[p["id"]] = p

for pid, p in productos.items():
    print("\n" + "="*70)
    print(f"🔍 {p['name']} (ID: {pid})")
    print("="*70)
    
    r = requests.get(
        p["link"], impersonate="chrome",
        headers={"Accept-Language": "es-AR,es;q=0.9", "Cookie": f"vtex_segment={SEGMENT_COOKIE}"},
        timeout=15
    )
    html = r.text
    
    # 1. Contexto crudo alrededor de "Price" (primera ocurrencia)
    print("\n--- 1. Contexto crudo de la primera aparición de 'Price' ---")
    price_idx = html.find('"Price"')
    if price_idx != -1:
        ctx = html[price_idx:price_idx+300]
        print(ctx)
    else:
        print("   ❌ 'Price' no encontrado")
    
    # 2. Contexto alrededor de "commertialOffer"
    print("\n--- 2. Contexto de 'commertialOffer' (primeras 2 apariciones) ---")
    for i, m in enumerate(re.finditer(r'"commertialOffer"', html)):
        if i >= 2: break
        idx = m.start()
        ctx = html[idx:idx+400]
        print(f"\n   Aparición {i+1}:\n   {ctx}")
    
    # 3. Buscar el badge de descuento (varias formas)
    print("\n--- 3. Buscando badges de descuento ---")
    for patron in [
        r'savings[^"]*"[^>]*>\s*([^<]+)<',
        r'(-[0-9]{1,2}%)\s*<',
        r'class="[^"]*discount[^"]*"[^>]*>([^<]+)<',
        r'"discount"\s*:\s*([^,\}]+)',
        r'"teasers"\s*:\s*\[',
    ]:
        matches = re.findall(patron, html)
        if matches:
            print(f"   ✅ '{patron[:40]}...' → {matches[:5]}")
    
    # 4. Buscar el precio del SKU asociado (usando API de catálogo)
    print("\n--- 4. Buscando el SKU del producto en el HTML ---")
    cs_url = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{pid}&sc=34"
    try:
        cs_data = requests.get(cs_url, impersonate="chrome").json()
        if cs_data:
            sku_id = cs_data[0]["items"][0]["itemId"]
            print(f"   SKU: {sku_id}")
            sku_idx = html.find(f'"{sku_id}"')
            if sku_idx != -1:
                # Dump 1500 chars después del SKU
                ctx = html[sku_idx:sku_idx+1500]
                print(f"   Contexto (primeros 800 chars):\n   {ctx[:800]}")
            else:
                print(f"   ❌ SKU no encontrado en HTML")
    except Exception as e:
        print(f"   Error: {e}")