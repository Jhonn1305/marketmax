from urllib.request import Request, urlopen
import re
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

# Usamos el Tostador que sabemos que tiene -25% o -40%
URL = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"

print("Descargando HTML...")
request = Request(
    URL,
    headers={
        "Accept-Language": "es-AR,es;q=0.9",
        "Cookie": f"vtex_segment={SEGMENT_COOKIE}",
    },
)
with urlopen(request, timeout=15) as response:
    html = response.read().decode("utf-8", errors="replace")

print(f"HTML descargado ({len(html)} caracteres).\n")

# Buscamos palabras clave que suelen aparecer en las etiquetas de descuento
patrones = {
    "Texto CYBER": r'([^<>]*[Cc]yber[^<>]*)',
    "Texto OFF o DESCUENTO": r'([^<>]*[Oo][Ff][Ff][^<>]*)',
    "Texto PROMO": r'([^<>]*[Pp]romo[^<>]*)',
    "Porcentaje (-XX%)": r'(-[0-9]{1,2}%)',
    "Clase de etiqueta (span)": r'<span[^>]*class="[^"]*(?:discount|promo|badge|flag|sticker)[^"]*"[^>]*>([^<]+)<',
    "Data-testid": r'data-testid="[^"]*(?:discount|promo|badge)[^"]*"[^>]*>([^<]+)<',
}

for nombre, patron in patrones.items():
    matches = re.findall(patron, html, re.IGNORECASE)
    if matches:
        # Limpiamos los resultados duplicados y vacíos
        unicos = list(set([m.strip() for m in matches if m.strip()]))
        print(f"✅ {nombre}: {unicos[:5]}") # Mostramos los primeros 5
    else:
        print(f"❌ {nombre}: No encontrado")