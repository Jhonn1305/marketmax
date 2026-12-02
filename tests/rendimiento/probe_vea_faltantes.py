"""Por que faltan 76 productos que SI tienen categoria?

Ejemplo: 24627 "Queso Criollo Fermier X Kg." cats=/Quesos y Fiambres/...
Se busca en la categoria Quesos y Fiambres y se ve si aparece con la
paginacion nueva (paginas pedidas de una) vs la vieja (por tramos de precio).

Hipotesis: VTEX no es estable al paginar tan profundo; pedir pagina 40 en
paralelo puede devolver resultados distintos que pedirla en orden. O el
producto esta fuera de los primeros 2400 y la particion por precio cambia.
"""
import json
import sys
import urllib.parse
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "utils"))
from http_rapido import Sesion, pedir_varios  # noqa: E402

CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
SC = CFG["vea_salesChannel"]
REGION = CFG["vea_regionId"]
SEG = CFG["vea_segment_cookie"]
H = {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_segment={SEG}"}
CS = "/api/catalog_system/pub/products/search"
OBJETIVOS = {"121516", "14027", "24627", "2238", "16151", "15167", "14033", "24124"}


def url(fqs, d=0, h=49):
    p = [f"_from={d}", f"_to={h}", f"sc={SC}",
         "regionId=" + urllib.parse.quote(REGION, safe="")]
    p += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    return CS + "?" + "&".join(p)


def rango(fqs, etiqueta):
    ses = Sesion("www.vea.com.ar", headers=H, timeout=60)
    try:
        t = ses.total(url(fqs, 0, 4))
    finally:
        ses.cerrar()
    if t <= 0:
        print(f"  {etiqueta}: total=0")
        return []
    n = min(48, -(-t // 50))
    rutas = [url(fqs, p * 50, p * 50 + 49) for p in range(n)]
    hallados = []
    for c in pedir_varios("www.vea.com.ar", H, rutas, hilos=16, timeout=60):
        if not c:
            continue
        for p in json.loads(c):
            if p["productId"] in OBJETIVOS:
                hallados.append(p["productId"])
    print(f"  {etiqueta}: total={t} paginas={n} hallados={hallados}")
    return hallados


if __name__ == "__main__":
    print("--- Quesos y Fiambres (id 6) ---")
    hall = rango(["C:/6/", "P:[1 TO 100000000]"], "todo Quesos")
    print(f"  -> cat: {set(range(6, 6))}")
    # ahora por los tramos de precio del scraper
    for lo, hi in [(0.01, 500), (500, 1000), (1000, 2000), (2000, 5000),
                   (5000, 10000), (10000, 50000), (50000, 100000)]:
        rango(["C:/6/", f"P:[{lo} TO {hi}]"], f"C6 [{lo}-{hi}]")

    print("\n--- Quesos ya visto? ---")
    print(f"  total hallados: {len(set(hall))}")
