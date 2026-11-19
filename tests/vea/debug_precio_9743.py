"""debug_precio_9743.py — de donde sale el 9743.5 en el SSR del Tostador.

Imprime el contexto alrededor de cada "price" para ver si 9743.5 es el
descuento del Tostador o el precio de un producto recomendado.
"""
import json
import re
from pathlib import Path
from curl_cffi import requests

BASE_DIR = Path(__file__).resolve().parent
SESSION_FILE = BASE_DIR / "VEA" / "vea_session.json"

state = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
cookies = [c for c in state.get("cookies", []) if "vea.com.ar" in c.get("domain", "")]
header = "; ".join(f"{c['name']}={c['value']}" for c in cookies)

url = "https://www.vea.com.ar/tostador-ilko-121001-aluminio-negro-y-plateado/p"
r = requests.get(url, impersonate="chrome", headers={
    "Cookie": header,
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "es-AR,es;q=0.9",
}, timeout=25)
html = r.text

for m in re.finditer(r'"price"\s*:\s*"?([0-9.]+)"?', html, re.IGNORECASE):
    val = m.group(1)
    start = max(0, m.start() - 140)
    end = min(len(html), m.end() + 140)
    ctx = html[start:end].replace("\n", " ")
    print(f"\nprice = {val}  @ pos {m.start()}")
    print(f"  ...{ctx}...")
