from curl_cffi import requests
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

# Probamos una URL de producto real
URL = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"

print("Haciendo petición de prueba a VEA...")
response = requests.get(
    URL, 
    impersonate="chrome", 
    headers={"Accept-Language": "es-AR,es;q=0.9", "Cookie": f"vtex_segment={SEGMENT_COOKIE}"},
    timeout=15
)

html = response.text
print(f"Caracteres descargados: {len(html)}")

if len(html) > 2000000:
    print("✅ ¡ÉXITO! Parece que la página cargó completa (más de 2 millones de caracteres).")
elif "akamai" in html.lower() or "denied" in html.lower() or len(html) < 300000:
    print("❌ BLOQUEO DETECTADO. VEA nos está rebotando con una página de error o verificación.")
    print("Solución: Apagá el router 5 minutos o usá datos móviles.")
else:
    print("⚠️ La página cargó, pero está incompleta.")