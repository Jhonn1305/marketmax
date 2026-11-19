import json
import re
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent.parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"
JSONL_FILE = BASE_DIR / "VEA" / "vea_catalogo_v4.jsonl"

# 1. Cargar la sesión LOGUEADA
if not SESSION_FILE.exists():
    print("❌ No existe vea_session.json. Logueate primero con save_vea_session.py")
    exit()

state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
cookies = state.get("cookies", [])

# Solo cookies de VEA (descarta google/tiktok/doubleclick)
vea = [c for c in cookies if "vea.com.ar" in c.get("domain", "")]
cookie_header = "; ".join(f"{c['name']}={c['value']}" for c in vea)

nombres = [c["name"] for c in vea]
print(f"✅ {len(vea)} cookies de vea.com.ar")
print(f"🔑 Login (VtexIdclientAutCookie): {'SÍ' if 'VtexIdclientAutCookie' in nombres else 'NO'}")
print(f"🍪 vtex_segment: {'SÍ' if 'vtex_segment' in nombres else 'NO'}")
print(f"🍪 vtex_session: {'SÍ' if 'vtex_session' in nombres else 'NO'}")

# 2. Producto de prueba: Tostador (tiene descuento)
tostador = None
with open(JSONL_FILE, encoding="utf-8") as f:
    for line in f:
        p = json.loads(line)
        if "Tostador Manual Aluminio 1 Un Ilko" in p.get("name", ""):
            tostador = p
            break

url = tostador["link"]
print(f"\nProducto: {tostador['name']} (ID {tostador['id']})")

# 3. Descargar con curl_cffi + sesión COMPLETA
r = requests.get(
    url,
    impersonate="chrome",
    headers={
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "es-AR,es;q=0.9",
        "Cookie": cookie_header,
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    },
    timeout=25,
)
html = r.text
print(f"HTML: {len(html):,} chars")

# 4. Precios en formato JSON (regular + posible descuento)
prices = sorted(set(re.findall(r'"price"\s*:\s*"?([0-9]+(?:\.[0-9]+)?)"?', html, re.IGNORECASE)))
prices_float = [float(x) for x in prices if float(x) > 100]
print(f"💵 price (JSON): {prices_float[:10]}")

# 5. div priceContainer (lo que renderiza el navegador)
container = re.findall(r'id="priceContainer"[^>]*>([^<]*)<', html)
print(f"🏷️ priceContainer: {container[:5]}")

# 6. Veredicto
if "11242" in html or "11.242" in html:
    print("\n🎉 ¡EL DESCUENTO ESTÁ EN EL SSR CON SESIÓN LOGUEADA!")
    print("   → curl_cffi + cookies completas es el método rápido que buscábamos.")
elif any(0 < p < 14990 for p in prices_float):
    print("\n⚠️ Hay un precio menor a $14.990 en el SSR. Revisá los valores de arriba.")
else:
    print("\n❌ El descuento NO aparece en el SSR ni con sesión logueada.")
    print("   → Es 100% XHR client-side. La vía rápida es C (Playwright on-demand).")