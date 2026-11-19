import json
import time
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")
REGION_ID = CFG.get("vea_regionId", "")
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")

# IDs de prueba: Tostador, Favinco, Alfajor, Turrón
PRODUCTOS_PRUEBA = {
    "142027": "Tostador Ilko",
    "344810": "Jugo Favinco",
    "41911": "Alfajor Santafesino",
    "48869": "Turrón Arcor (Sin descuento)"
}

CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
SIM = f"https://www.vea.com.ar/api/checkout/pub/orderForms/simulation?RnbBehavior=0&sc={SALES_CHANNEL}&regionId={REGION_ID}"

H = {
    "User-Agent": "Mozilla/5.0", 
    "Content-Type": "application/json",
    "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
}

for pid, name in PRODUCTOS_PRUEBA.items():
    print(f"\n--- Analizando: {name} (ID: {pid}) ---")
    
    # 1. Obtener SKU ID y precio de catálogo
    try:
        r = requests.get(f"{CS}?fq=productId:{pid}&sc={SALES_CHANNEL}", impersonate="chrome", timeout=10)
        data = r.json()
        if not data:
            print("❌ No encontrado en catálogo.")
            continue
            
        sku_id = data[0]["items"][0]["itemId"]
        catalog_price = data[0]["items"][0]["sellers"][0]["commertialOffer"]["Price"]
        print(f"  Catálogo: SKU ID={sku_id} | Price=${catalog_price}")
    except Exception as e:
        print(f"  ❌ Error en catálogo: {e}")
        continue

    # 2. Simular Carrito
    payload = {
        "items": [{"id": sku_id, "quantity": 1, "seller": "1"}],
        "country": "ARG",
        "postalCode": "5501",
        "sc": SALES_CHANNEL
    }
    
    try:
        r_sim = requests.post(SIM, json=payload, impersonate="chrome", headers=H, timeout=10)
        sim_data = r_sim.json()
        
        if sim_data.get("items"):
            item = sim_data["items"][0]
            # Los precios de la simulación vienen en centavos
            selling_price = item.get("sellingPrice", 0) / 100
            list_price = item.get("listPrice", 0) / 100
            
            tags = [t.get("name") for t in item.get("priceTags", [])]
            
            print(f"  Simulación: Price=${selling_price} | ListPrice=${list_price}")
            print(f"  Etiquetas: {tags}")
            
            # 3. Detectar descuento
            if selling_price < catalog_price:
                desc_pct = int(((catalog_price - selling_price) / catalog_price) * 100)
                print(f"  🎉 ¡DESCUENTO DETECTADO! -{desc_pct}%")
            else:
                print(f"  ⚪ Sin descuento (o el precio de catálogo ya lo tiene).")
        else:
            print(f"  ❌ Carrito vacío (sin stock o bloqueado).")
    except Exception as e:
        print(f"  ❌ Error en simulación: {e}")
        
    time.sleep(1)