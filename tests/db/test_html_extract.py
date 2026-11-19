import json
import re
from urllib.request import Request, urlopen
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

# URL del Tostador
URL = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"

# Headers con la cookie para asegurar que nos dé el precio de Mendoza
H = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
}

print(f"Descargando HTML de: {URL}")
try:
    with urlopen(Request(URL, headers=H), timeout=15) as r:
        html = r.read().decode('utf-8', errors='ignore')
        
    print(f"HTML descargado ({len(html)} caracteres).")
    
    # Buscamos patrones de "price" o "Price" con el número 8994
    # Buscamos variaciones como "price":8994, "price": "8994", etc.
    print("\nBuscando el precio en el HTML...")
    
    # Patrón 1: Buscar "price" seguido de dos puntos y el número
    match = re.search(r'"price"\s*:\s*"?([0-9.]+)"?', html)
    
    if match:
        precio_encontrado = match.group(1)
        print(f"✅ ¡Éxito! Precio crudo encontrado en el HTML: {precio_encontrado}")
        
        # Mostramos un pedacito de contexto para verificar
        inicio = max(0, match.start() - 50)
        fin = min(len(html), match.end() + 50)
        print(f"\nContexto en el HTML:\n...{html[inicio:fin]}...")
    else:
        print("❌ No se encontró el patrón de precio.")
        # Plan B: buscar el número 8994 directamente
        if "8994" in html:
            print("⚠️ El número 8994 sí está en el HTML, pero con otro formato. Buscando contexto...")
            idx = html.find("8994")
            print(f"Contexto: ...{html[max(0, idx-50):idx+50]}...")
        else:
            print("❌ El número 8994 no está en el HTML.")

except Exception as e:
    print(f"Error: {e}")