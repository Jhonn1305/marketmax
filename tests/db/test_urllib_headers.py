import json
import re
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
CFG = json.loads((BASE_DIR / "config.json").read_text(encoding="utf-8"))
SEGMENT_COOKIE = CFG.get("vea_segment_cookie", "")

URL = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"

# Usamos SOLO la cookie vtex_segment, que sabemos que está limpia
H = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:159.0) Gecko/20100101 Firefox/159.0",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-AR,es;q=0.9,en-US;q=0.8,en;q=0.7",
    "Referer": "http://localhost:3000/",
    "Cookie": f"vtex_segment={SEGMENT_COOKIE}",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "cross-site",
    "Upgrade-Insecure-Requests": "1"
}

print(f"Descargando {URL} con headers de navegador...")

try:
    req = Request(URL, headers=H)
    with urlopen(req, timeout=15) as r:
        html = r.read().decode('utf-8', errors='ignore')
        
    print(f"HTML descargado ({len(html)} caracteres).")
    
    if "8994" in html:
        print("\n✅ ¡ÉXITO! El precio 8994 está en el HTML descargado.")
        idx = html.find("8994")
        print(f"Contexto: ...{html[max(0, idx-50):idx+50]}...")
    else:
        print("\n❌ El número 8994 NO está en el HTML. VEA detectó que somos un bot.")
        if "Tostador" in html:
            print("   (Llegó el HTML, pero el precio está oculto por JavaScript)")
        else:
            print("   (Nos bloqueó y devolvió una página genérica)")

except Exception as e:
    print(f"❌ Error: {e}")
    