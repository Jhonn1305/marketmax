import json
import time
import random
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")
REGION_ID = CFG.get("vea_regionId", "")
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
IS = "https://www.vea.com.ar/api/io/_v/api/intelligent-search/product_search/"

H_CON_COOKIE = {
    "User-Agent": "Mozilla/5.0", 
    "Accept": "application/json",
    "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
}

def check_isearch(ean, pid):
    """Consulta ISearch con el EAN para ver si el producto tiene stock regional."""
    q = {
        "query": ean,
        "count": 1,
        "page": 1,
        "hideUnavailableItems": "true",
        "sc": SALES_CHANNEL,
        "regionId": REGION_ID
    }
    url = IS + "?" + urlencode(q)
    try:
        with urlopen(Request(url, headers=H_CON_COOKIE), timeout=10) as r:
            data = json.loads(r.read())
            for p in data.get("products", []):
                if p["productId"] == pid:
                    return True
    except Exception:
        pass
    return False

def main():
    print("Leyendo catálogo para elegir los 10 productos...")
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
    
    print("Iniciando prueba de fuego con ISearch (hideUnavailableItems=true)...\n")
    
    print(f"{'ID':<10} | {'API Catálogo':<15} | {'ISearch dice':<20} | {'Producto'}")
    print("-" * 85)
    
    for p in test_products:
        pid = p["id"]
        ean = p.get("ean")
        api_status = "Stock (True)" if p.get("available") else "Sin Stock (False)"
        
        if not ean:
            print(f"{pid:<10} | {api_status:<15} | {'Sin EAN':<20} | {p['name'][:30]}")
            continue
            
        isearch_status = check_isearch(ean, pid)
        
        icon = "✅ En Stock" if isearch_status else "❌ Sin Stock"
        name = p['name'][:30] + "..." if len(p['name']) > 30 else p['name']
        
        print(f"{pid:<10} | {api_status:<15} | {icon:<20} | {name}")
        time.sleep(0.3)

if __name__ == "__main__":
    main()