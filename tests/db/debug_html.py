import json
import re
from urllib.request import Request, urlopen
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"

# Buscamos la URL del Tostador en nuestro JSONL
url_producto = None
with open(JSONL_FILE, "r", encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if "Tostador Manual Aluminio 1 Un Ilko" in p["name"]:
            url_producto = p.get("link")
            break

if not url_producto:
    print("No se encontró la URL del Tostador")
    exit()

print(f"Descargando HTML de: {url_producto}")
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

try:
    with urlopen(Request(url_producto, headers=H), timeout=15) as r:
        html = r.read().decode('utf-8', errors='ignore')
        
    print(f"HTML descargado ({len(html)} caracteres).\n")
    
    # 1. Buscamos en el JSON-LD (lo que lee Google para mostrar el precio)
    print("=== 1. Buscando en JSON-LD ===")
    ld_json_matches = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL)
    for match in ld_json_matches:
        if "Product" in match:
            try:
                data = json.loads(match)
                if data.get("@type") == "Product":
                    offers = data.get("offers", {})
                    print(f"Precio en JSON-LD: ${offers.get('price')}")
            except:
                pass

    # 2. Buscamos en el estado interno de VTEX (__STATE__)
    print("\n=== 2. Buscando en el estado de VTEX (__STATE__) ===")
    # En VTEX, el precio final suele estar en "sellingPrice" o "Price"
    # Buscamos patrones como "sellingPrice":8994 o "Price":8994
    precios = re.findall(r'"sellingPrice":\s*(\d+(?:\.\d+)?)', html)
    if precios:
        print(f"Precios 'sellingPrice' encontrados en el HTML: {set(precios[:5])}")

    # 3. Buscamos si la palabra "8.994" o "8994" está en el HTML
    print("\n=== 3. Búsqueda directa de texto ===")
    if "8.994" in html or "8994" in html:
        print("✅ ¡El precio $8.994 ESTÁ en el HTML!")
    else:
        print("❌ No se encontró $8.994 en el HTML.")
        
except Exception as e:
    print(f"Error: {e}")