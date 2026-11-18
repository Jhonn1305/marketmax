from curl_cffi import requests
import re
import json
from pathlib import Path

# --- CONFIGURACIÓN ---
BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

URL = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"

print("Descargando HTML del Tostador...")
response = requests.get(
    URL, 
    impersonate="chrome", 
    headers={"Accept-Language": "es-AR,es;q=0.9", "Cookie": f"vtex_segment={SEGMENT_COOKIE}"},
    timeout=15
)
html = response.text

print(f"HTML descargado ({len(html)} caracteres).\n")

# 1. Analizar los id="priceContainer"
print("=== 1. BUSCANDO id=\"priceContainer\" ===")
matches = re.findall(r'<div[^>]*id="priceContainer"[^>]*>\s*(.*?)\s*</div>', html, re.DOTALL)
print(f"Se encontraron {len(matches)} coincidencias.")
for i, m in enumerate(matches[:5]): # Mostramos las primeras 5
    # Limpiamos un poco el texto
    texto_limpio = re.sub(r'<[^>]+>', ' ', m).strip()
    print(f"  [{i+1}] {texto_limpio[:50]}...")

# 2. Analizar el descuento
print("\n=== 2. BUSCANDO DESCUENTO ===")
# Buscamos cualquier cosa que sea -XX%
discounts = re.findall(r'(-[0-9]{1,2}%)', html)
print(f"Descuentos encontrados (-XX%): {set(discounts)}")

# Buscamos la palabra Cyber o descuentos en clases
cyber_match = re.search(r'([^<>]*[Cc]yber[^<>]*)', html)
if cyber_match:
    print(f"Texto con 'cyber': {cyber_match.group(1).strip()[:100]}")

# 3. Buscar el JSON de VTEX (la fuente de la verdad)
print("\n=== 3. BUSCANDO EN EL JSON DE VTEX ===")
# Buscamos el precio de 11242.5 o 14990 en el JSON
json_price_match = re.findall(r'"price"\s*:\s*([0-9.]+)', html)
print(f"Valores de \"price\" encontrados: {set(json_price_match)}")

json_list_price_match = re.findall(r'"listPrice"\s*:\s*([0-9.]+)', html)
print(f"Valores de \"listPrice\" encontrados: {set(json_list_price_match)}")