"""probe_coto_navs.py — extrae las URLs de categorías reales del HTML de COTO."""
import re
from urllib.request import Request, urlopen
from urllib.error import URLError

H = {"User-Agent": "Mozilla/5.0", "Accept": "text/html"}
BASE = "https://www.cotodigital3.com.ar"

urls_a_probar = [
    f"{BASE}/sitios/cdigi/",
    f"{BASE}/sitios/cdigi/browse/catalogo-almacen/_/N-1z141z3",
    f"{BASE}/sitios/cdigi/browse/catalogo-almacen/_/N-1z141z3?Nrpp=20&No=0",
]

navs = set()
for url in urls_a_probar:
    try:
        with urlopen(Request(url, headers=H), timeout=20) as r:
            html = r.read().decode("utf-8", "ignore")
    except URLError as e:
        print(f"ERR {url}: {e.reason}")
        continue
    encontrados = set(re.findall(r"browse/catalogo-[^\"'\s]+/_/N-[a-z0-9]+", html))
    print(f"{url}\n  → {len(encontrados)} enlaces de categoría")
    navs |= encontrados

print(f"\nTotal únicos: {len(navs)}")
for n in sorted(navs)[:40]:
    print(f"  {n}")