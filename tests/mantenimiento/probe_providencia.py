"""Compara lo que dice la API pública de VEA contra la página del producto.

La API catalog_system devuelve Price=1000, avail=False, pero la web muestra $990
con stock. Este script mira el HTML y el payload del VTEX Intelligent Search para
entender de dónde sale cada número.
"""
import json
import re
import urllib.request
from pathlib import Path

H = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                   "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "es-AR,es;q=0.9",
}

CFG = json.loads(Path(r"D:\Escritorio\Workstation\MARKETMAX\config.json").read_text(encoding="utf-8"))
SEG = CFG.get("vea_segment_cookie", "")
if SEG:
    H["Cookie"] = f"vtex_segment={SEG}"

LINKS = {
    "spaghetti": "https://www.vea.com.ar/fideos-spaghetti-la-providencia/p",
    "tallarin": "https://www.vea.com.ar/fideos-tallarin-la-providencia/p",
}

for nombre, url in LINKS.items():
    print("=" * 70)
    print(nombre, url)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=40) as r:
            html = r.read().decode("utf-8", "replace")
    except Exception as e:
        print("  ERROR:", e)
        continue

    print(f"  tamaño: {len(html):,} bytes")

    # JSON-LD
    for m in re.finditer(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S):
        try:
            ld = json.loads(m.group(1))
        except Exception:
            continue
        for node in (ld if isinstance(ld, list) else [ld]):
            if isinstance(node, dict) and node.get("@type") == "Product":
                offers = node.get("offers") or {}
                if isinstance(offers, list):
                    offers = offers[0] if offers else {}
                print("  JSON-LD offers:", json.dumps({
                    "price": offers.get("price"),
                    "lowPrice": offers.get("lowPrice"),
                    "availability": offers.get("availability"),
                }, ensure_ascii=False))

    # __STATE__ de VTEX (render server-side)
    m = re.search(r'__STATE__\s*=\s*(\{.*?\})\s*[;<]', html, re.S)
    if m:
        try:
            state = json.loads(m.group(1))
            ap = state.get("apolloState") or state
            print("  claves __STATE__:", list(ap.keys())[:12])
        except Exception:
            print("  __STATE__ presente pero no parsea")

    # precios sueltos
    precios = sorted({float(x) for x in re.findall(r'"price"\s*:\s*"?([0-9]+(?:\.[0-9]+)?)"?', html, re.I) if float(x) > 100})
    print("  precios en JSON inline:", precios[:10])

    # marca de stock
    low = html.lower()
    for marca in ("sin stock", "agotado", "no disponible", "outofstock",
                  "in stock", "instock", "disponible"):
        if marca in low:
            print(f"  HTML contiene: {marca!r}")
