"""De donde salian los productos SIN categoria (cats=['/']) del VEA viejo?

Se probo: la suma de las 23 categorias con precio>0 da exactamente el global
con precio>0 (20036), asi que NO estan en ninguna categoria. Pero el scraper
viejo los traia. La diferencia: el viejo usaba `_to=49` y paginaba; quizas
algunas paginas devuelven productos de otras categorias (VTEX a veces mete
"recomendados" o los SKUs sin categoria en la ultima pagina).

Prueba: pedir las paginas de una categoria grande y ver si aparece algun
producto con categories == ['/'].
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


def url(fqs, d=0, h=49):
    p = [f"_from={d}", f"_to={h}", f"sc={SC}",
         "regionId=" + urllib.parse.quote(REGION, safe="")]
    p += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    return CS + "?" + "&".join(p)


if __name__ == "__main__":
    # Un producto sin categoria concreto del JSONL viejo
    objetivo = {"121516", "14027", "24627", "2238", "16151", "15167"}
    with open(BASE / "VEA" / "vea_catalogo_v4.jsonl.bak", encoding="utf-8") as f:
        for l in f:
            o = json.loads(l)
            if o["id"] in objetivo:
                print(f"  objetivo {o['id']:8} {str(o['name'])[:40]:40} cats={o['cats']}")

    print("\n--- barrido de las paginas de Almacen (id 1) con precio ---")
    ses = Sesion("www.vea.com.ar", headers=H, timeout=60)
    try:
        t = ses.total(url(["C:/1/", "P:[1 TO 100000000]"], 0, 4))
        print(f"  total = {t}")
    finally:
        ses.cerrar()

    encontrados = 0
    paginas = range(0, min(t, 4750), 50)
    rutas = [url(["C:/1/", "P:[1 TO 100000000]"], p, p + 49) for p in paginas]
    for c in pedir_varios("www.vea.com.ar", H, rutas, hilos=16, timeout=60):
        if not c:
            continue
        for p in json.loads(c):
            if p["productId"] in objetivo:
                print(f"  ENCONTRADO {p['productId']} en Almacen, cats={p.get('categories')}")
                encontrados += 1
    print(f"  encontrados en Almacen: {encontrados}")
