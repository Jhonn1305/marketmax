import json
import re
import time
import random
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"

# Sacamos 10 productos aleatorios
productos = []
with open(JSONL_FILE, "r", encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if p.get("available") is True and p.get("link"):
            productos.append(p)

random.shuffle(productos)
sample = productos[:10]

print("="*70)
print(f"🧪 TEST CURL_CFFI con {len(sample)} productos")
print("="*70)

for i, p in enumerate(sample, 1):
    print(f"\n[{i}/10] {p['name'][:50]}")
    print(f"   ID: {p['id']} | Price actual en JSONL: ${p.get('price')}")
    
    url = p["link"]
    pid = p["id"]
    
    try:
        # 1. Descargamos con curl_cffi
        r = requests.get(
            url, 
            impersonate="chrome", 
            headers={
                "Accept-Language": "es-AR,es;q=0.9",
                "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
            },
            timeout=15
        )
        html = r.text
        html_size = len(html)
        
        if html_size < 500000:
            print(f"   ⚠️ HTML pequeño ({html_size} chars) - Probable bloqueo o error")
            continue
        
        # 2. Aislamos el bloque del producto
        idx = html.find(f'"productId":"{pid}"')
        if idx == -1:
            idx = html.find(f'"productId": "{pid}"')
        
        if idx == -1:
            print(f"   ❌ ProductId no encontrado en HTML")
            continue
        
        chunk = html[idx:idx+20000]
        
        # 3. Buscamos precios y listPrices
        prices = re.findall(r'"[Pp]rice"\s*:\s*([0-9.]+)', chunk)
        list_prices = re.findall(r'"[Ll]ist[Pp]rice"\s*:\s*([0-9.]+)', chunk)
        
        # Limpiamos
        prices_float = [float(x) for x in prices if float(x) > 50]
        lists_float = [float(x) for x in list_prices if float(x) > 50]
        
        print(f"   📊 HTML: {html_size//1000}K chars | Ventana: 20K chars")
        print(f"   💰 Precios encontrados: {prices_float[:5]}")
        print(f"   🏷️ ListPrices encontrados: {lists_float[:5]}")
        
        # 4. Aplicamos lógica
        if prices_float:
            # Filtro de cordura: ignorar precios absurdos (> 5M)
            prices_valid = [x for x in prices_float if x < 5000000]
            
            if prices_valid:
                min_price = min(prices_valid)
                max_price = max(prices_valid)
                
                # El precio de venta es el mínimo
                selling_price = min_price
                
                # El listPrice es el máximo de las listas que no sean absurdas
                list_price = selling_price
                for lp in lists_float:
                    if lp > selling_price and lp < (selling_price * 5):
                        list_price = max(list_price, lp)
                
                # Calculamos descuento
                if list_price > selling_price:
                    descuento = int(((list_price - selling_price) / list_price) * 100)
                    print(f"   🎉 DESCUENTO: ${selling_price} (lista ${list_price}) → -{descuento}%")
                else:
                    print(f"   ⚪ Sin descuento detectado: ${selling_price}")
            else:
                print(f"   ⚠️ Todos los precios son > 5M (probablemente basura)")
        else:
            print(f"   ❌ No se encontraron precios en la ventana")
            
    except Exception as e:
        print(f"   ❌ Error: {e}")
    
    time.sleep(1) # Pausa entre productos

print("\n" + "="*70)
print("✅ Test completado")
print("="*70)