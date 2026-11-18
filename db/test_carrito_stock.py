import json
import time
import random
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")
REGION_ID = CFG.get("vea_regionId", "")
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
CS = "https://www.vea.com.ar/api/catalog_system/pub/products/search"
CHECKOUT_URL = f"https://www.vea.com.ar/api/checkout/pub/orderForms/simulation?RnbBehavior=0&sc={SALES_CHANNEL}&regionId={quote(REGION_ID, safe='')}"

H_NO_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}
H_CON_COOKIE = {
    "User-Agent": "Mozilla/5.0", 
    "Accept": "application/json",
    "Content-Type": "application/json",
    "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
}

def get_sku_id(pid):
    url = f"{CS}?fq=productId:{pid}&sc={SALES_CHANNEL}"
    try:
        with urlopen(Request(url, headers=H_NO_COOKIE), timeout=10) as r:
            data = json.loads(r.read())
            if data:
                return data[0]["items"][0]["itemId"]
    except Exception:
        pass
    return None

def check_cart(sku_id):
    """Analiza el carrito y los SLAs para determinar el stock real en Mendoza."""
    payload = {
        "items": [{"id": sku_id, "quantity": 1, "seller": "1"}],
        "country": "ARG",
        "postalCode": "5501",
        "sc": SALES_CHANNEL,
        "regionId": REGION_ID
    }
    try:
        req = Request(CHECKOUT_URL, data=json.dumps(payload).encode('utf-8'), headers=H_CON_COOKIE, method='POST')
        with urlopen(req, timeout=10) as r:
            res = json.loads(r.read())
            
            if not res.get("items") or len(res["items"]) == 0:
                return False, "Sin stock (Carrito vacío)"
            
            logistics = res.get("logisticsInfo", [])
            if not logistics:
                return False, "Sin logística"
                
            slas = logistics[0].get("slas", [])
            if not slas:
                return False, "Sin opciones de entrega"
                
            # 🚀 LÓGICA ROBUSTA DE SLA
            for sla in slas:
                name = sla.get("name", "").lower()
                channel = sla.get("deliveryChannel", "")
                
                # Si es envío a domicilio, es válido
                if channel == "delivery" and "retiro" not in name:
                    return True, "Envío a Domicilio"
                
                # Si es retiro en tienda, verificamos que sea en MENDOZA
                if "retiro" in name:
                    if "mendoza" in name or "godoy cruz" in name:
                        return True, "Retiro en Mendoza"
                    # Si dice Paso de los Libres, Corrientes, etc., lo ignoramos
                    
            # Si llegamos acá, solo había retiros en otras provincias
            return False, "Solo Retiro (Otra Provincia)"
            
    except Exception as e:
        return False, f"Error HTTP"

def main():
    print("Leyendo catálogo para elegir los 10 productos de prueba...")
    disponibles = []
    no_disponibles = []
    
    with open(JSONL_FILE, "r", encoding="utf-8") as f:
        for line in f:
            p = json.loads(line)
            if p.get("price") and p["price"] > 0:
                if p.get("available") is True:
                    disponibles.append(p)
                elif p.get("available") is False:
                    no_disponibles.append(p)
                    
    random.shuffle(disponibles)
    random.shuffle(no_disponibles)
    test_products = disponibles[:5] + no_disponibles[:5]
    
    print(f"Total disponibles en JSONL: {len(disponibles)} | Total no disponibles: {len(no_disponibles)}")
    print("Iniciando prueba de fuego con el Carrito (Filtrando por Mendoza)...\n")
    
    print(f"{'ID':<10} | {'API Catálogo':<15} | {'Carrito dice':<28} | {'Producto'}")
    print("-" * 85)
    
    for p in test_products:
        pid = p["id"]
        api_status = "Stock (True)" if p.get("available") else "Sin Stock (False)"
        
        sku = get_sku_id(pid)
        if not sku:
            print(f"{pid:<10} | {api_status:<15} | {'Error SKU':<28} | {p['name'][:30]}")
            continue
            
        cart_status, reason = check_cart(sku)
        
        icon = "✅" if cart_status else "❌"
        name = p['name'][:30] + "..." if len(p['name']) > 30 else p['name']
        
        print(f"{pid:<10} | {api_status:<15} | {icon} {reason:<24} | {name}")
        time.sleep(0.5)

if __name__ == "__main__":
    main()