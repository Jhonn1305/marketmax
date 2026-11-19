"""debug_teasers_ssr.py — busca "teasers", "art coccion", "-25%" en el SSR del Tostador.

Si hay un `teasers` NO vacio embebido en el HTML, ahi esta la regla y la sacamos sin Playwright.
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
html = requests.get(url, impersonate="chrome", headers={
    "Cookie": header,
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "es-AR,es;q=0.9",
}, timeout=25).text

print(f"HTML: {len(html):,} chars")
for term in ['"teasers"', "art coccion", "ofertas trafico", "PercentualDiscount", "-25%", "promotional"]:
    idxs = [m.start() for m in re.finditer(re.escape(term), html, re.IGNORECASE)]
    print(f"\n=== {term} ({len(idxs)} apariciones) ===")
    for i in idxs[:2]:
        print(f"  ...{html[max(0, i-120):i+200]}...")
