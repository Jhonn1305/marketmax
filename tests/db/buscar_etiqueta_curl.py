import re
import json
from pathlib import Path
from urllib.request import Request, urlopen

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

# Usamos el Tostador
URL = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"

print("Descargando HTML con curl_cffi...")
request = Request(
    URL,
    headers={
        "Accept-Language": "es-AR,es;q=0.9",
        "Cookie": f"vtex_segment={SEGMENT_COOKIE}",
    },
)
with urlopen(request, timeout=15) as response:
    encoding = response.headers.get_content_charset() or "utf-8"
    html = response.read().decode(encoding, errors="replace")

print(f"HTML descargado ({len(html)} caracteres).\n")

# Buscamos patrones de descuento (porcentaje, palabras clave, clases CSS)
patrones = {
    "Porcentaje (-XX%)": r'(-[0-9]{1,2}%)',
    "Texto CYBER": r'([^<>]*[Cc]yber[^<>]*)',
    "Texto AHORRO/DESCUENTO": r'([^<>]*[Aa]horro[^<>]*)',
    "Clase de descuento (CSS)": r'class="[^"]*(?:discount|savings|price-saving)[^"]*"[^>]*>([^<]+)<',
    "Texto del badge (ej. 25%)": r'<span[^>]*class="[^"]*(?:badge|flag)[^"]*"[^>]*>([^<]+)<',
}

for nombre, patron in patrones.items():
    matches = re.findall(patron, html, re.IGNORECASE)
    if matches:
        unicos = list(set([m.strip() for m in matches if m.strip()]))
        print(f"✅ {nombre}: {unicos[:5]}")
    else:
        print(f"❌ {nombre}: No encontrado")