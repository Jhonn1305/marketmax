from curl_cffi import requests
import re
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

URL = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"

print("Descargando HTML...")
response = requests.get(
    URL, 
    impersonate="chrome", 
    headers={
        "Accept-Language": "es-AR,es;q=0.9",
        "Cookie": f"vtex_segment={SEGMENT_COOKIE}"
    },
    timeout=15
)
html = response.text
print(f"HTML descargado ({len(html)} caracteres).\n")

# Buscamos todos los patrones posibles de precio
patrones = {
    "sellingPrice (JSON)": r'"sellingPrice"\s*:\s*"?([0-9.]+)"?',
    "Price (JSON)": r'"Price"\s*:\s*"?([0-9.]+)"?',
    "price (JSON minúscula)": r'"price"\s*:\s*"?([0-9.]+)"?',
    "priceContainer (HTML)": r'id="priceContainer"[^>]*>([^<]+)<',
    "sellingPriceValue (HTML)": r'class="[^"]*sellingPriceValue[^"]*"[^>]*>([^<]+)<',
}

for nombre, patron in patrones.items():
    matches = re.findall(patron, html)
    if matches:
        print(f"✅ {nombre}: {matches[:10]}")  # Mostramos los primeros 10
    else:
        print(f"❌ {nombre}: No encontrado")