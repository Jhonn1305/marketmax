import json
from pathlib import Path
from urllib.request import Request, urlopen

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SALES_CHANNEL = CFG.get("vea_salesChannel", "34")

VEA_JSONL = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"
PRODUCT_ID = "41911"

H_NO_COOKIE = {"User-Agent": "Mozilla/5.0", "Accept": "application/json"}

def fetch_price():
    url = f"https://www.vea.com.ar/api/catalog_system/pub/products/search?fq=productId:{PRODUCT_ID}&sc={SALES_CHANNEL}"
    try:
        with urlopen(Request(url, headers=H_NO_COOKIE), timeout=15) as r:
            data = json.loads(r.read())
            if data:
                for item in data[0].get("items", []):
                    for s in item.get("sellers", []):
                        if str(s.get("sellerId")) == "1":
                            p_val = s.get("commertialOffer", {}).get("Price")
                            if p_val: return p_val
    except Exception as e:
        print(f"Error precio: {e}")
    return None

def main():
    print("1. Obteniendo precio real...")
    price = fetch_price()
    print(f"   -> Precio extraído: ${price}")

    if not price:
        print("❌ No se pudo extraer el precio. Abortando.")
        return

    print("2. Modificando archivo JSONL...")
    lines = VEA_JSONL.read_text(encoding="utf-8").splitlines()
    new_lines = []
    found = False
    
    for line in lines:
        p = json.loads(line)
        if p["id"] == PRODUCT_ID:
            p["price"] = price
            p["available"] = True # FORZAMOS EL STOCK A TRUE PARA LA PRUEBA VISUAL
            found = True
        new_lines.append(json.dumps(p, ensure_ascii=False))
        
    VEA_JSONL.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
    
    if found:
        print(f"   -> Producto {PRODUCT_ID} actualizado en el JSONL (precio y stock).")
    else:
        print(f"   -> ⚠️ No se encontró el producto en el JSONL.")

    print("\n✅ Test finalizado.")
    print("Ahora ejecutá load.py, luego reiniciá Node y recargá la página (Ctrl+F5).")

if __name__ == "__main__":
    main()