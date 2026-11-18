from curl_cffi import requests
import re
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

URL = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"

# curl_cffi con impersonate="chrome" imita el TLS de Chrome exactamente
print(f"Descargando {URL} con curl_cffi (impersonando Chrome)...")

try:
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
    print(f"HTML descargado ({len(html)} caracteres).")
    
    if "8994" in html or "11242" in html:
        print("\n✅ ¡ÉXITO! El precio con descuento está en el HTML.")
        # Buscamos el contexto
        match = re.search(r'"price"\s*:\s*"?([0-9.]+)"?', html)
        if match:
            print(f"Precio crudo encontrado en JSON: {match.group(1)}")
            
        # O buscamos el div directamente
        div_match = re.search(r'<div[^>]*id="priceContainer"[^>]*>(.*?)</div>', html)
        if div_match:
            print(f"Texto en el div #priceContainer: {div_match.group(1)}")
    else:
        print("\n❌ El precio NO está en el HTML. Akamai nos bloqueó igual.")
        print(f"Respuesta: {html[:200]}...")

except Exception as e:
    print(f"❌ Error: {e}")