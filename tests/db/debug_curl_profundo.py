import json
import re
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"

# Cargamos los productos de prueba
productos = {}
with open(JSONL_FILE, "r", encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if p["id"] in ["12836", "1361431"]:
            productos[p["id"]] = p

for pid, p in productos.items():
    print("\n" + "="*70)
    print(f"🔍 Analizando: {p['name']} (ID: {pid})")
    print(f"   Precio en JSONL: ${p.get('price')}")
    print("="*70)
    
    try:
        r = requests.get(
            p["link"], 
            impersonate="chrome",
            headers={"Accept-Language": "es-AR,es;q=0.9", "Cookie": f"vtex_segment={SEGMENT_COOKIE}"},
            timeout=15
        )
        html = r.text
        print(f"📊 HTML total: {len(html)//1000}K chars")
        
        # 1. ¿Cuántas veces aparece el productId?
        idx_list = [m.start() for m in re.finditer(f'"{pid}"', html)]
        print(f"\n🔢 El ID '{pid}' aparece {len(idx_list)} veces.")
        
        # 2. Para cada aparición, ¿qué hay alrededor?
        for i, idx in enumerate(idx_list[:3]):  # Solo las primeras 3
            chunk = html[max(0, idx-100):idx+500]
            tiene_price = "Price" in chunk or "price" in chunk
            print(f"\n   Aparición {i+1} (pos {idx}): tiene 'Price'? {tiene_price}")
            if tiene_price:
                prices = re.findall(r'"[Pp]rice"\s*:\s*([0-9.]+)', chunk)
                print(f"   Precios cerca: {prices}")
        
        # 3. Buscar patrones de descuento en TODO el HTML
        print(f"\n🎯 Buscando patrones de descuento (en todo el HTML):")
        patrones = {
            "priceTags": r'"priceTags"\s*:\s*\[(.*?)\]',
            "discount": r'"discount"\s*:\s*([0-9.]+)',
            "percentage_off": r'-([0-9]{1,2})%',
            "Cyber": r'[Cc]yber',
            "OFF": r'"OFF"',
        }
        
        for nombre, patron in patrones.items():
            matches = re.findall(patron, html)
            if matches:
                print(f"   ✅ {nombre}: {matches[:5]} (total: {len(matches)})")
            else:
                print(f"   ❌ {nombre}: No encontrado")
        
        # 4. Para el Limpiaparabrisas: buscar el SKU ID y ver los precios asociados
        print(f"\n💰 Buscando precios cerca del SKU ID...")
        # Obtenemos el SKU del catálogo
        cs_url = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{pid}&sc=34"
        cs_data = requests.get(cs_url, impersonate="chrome").json()
        if cs_data:
            sku_id = cs_data[0]["items"][0]["itemId"]
            print(f"   SKU: {sku_id}")
            sku_idx = html.find(f'"{sku_id}"')
            if sku_idx != -1:
                sku_chunk = html[max(0, sku_idx-500):sku_idx+2000]
                prices = re.findall(r'"[Pp]rice"\s*:\s*([0-9.]+)', sku_chunk)
                print(f"   Precios cerca del SKU: {prices[:10]}")
            else:
                print(f"   ❌ SKU no encontrado en HTML")
        
    except Exception as e:
        print(f"❌ Error: {e}")