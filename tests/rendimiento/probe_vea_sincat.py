"""Sonda VEA: los productos sin categoria no los devuelve ninguna categoria.

En el JSONL viejo hay productos con cats=['/'] (categoria raiz vacia) y precio
> 0. No aparecen al recorrer las 23 categorias de nivel 1. Hay que ver si se
pueden pedir aparte: ¿un `fq=P:` sin `fq=C:` los trae?
Total con precio > 0 en todo el sitio, y cuanto de eso no esta en las categorias.
"""
import json
import sys
import urllib.parse
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(BASE / "utils"))
from http_rapido import Sesion  # noqa: E402

CFG = json.loads((BASE / "config.json").read_text(encoding="utf-8"))
SC = CFG["vea_salesChannel"]
REGION = CFG["vea_regionId"]
SEG = CFG["vea_segment_cookie"]
H = {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_segment={SEG}"}
CS = "/api/catalog_system/pub/products/search"


def url(fqs, d=0, h=4):
    p = [f"_from={d}", f"_to={h}", f"sc={SC}",
         "regionId=" + urllib.parse.quote(REGION, safe="")]
    p += ["fq=" + urllib.parse.quote(f, safe="") for f in fqs]
    return CS + "?" + "&".join(p)


if __name__ == "__main__":
    ses = Sesion("www.vea.com.ar", headers=H, timeout=60)
    try:
        print("total global (sin filtros):", ses.total(url([])))
        print("con precio > 0 (P:[1 TO max]):", ses.total(url(["P:[1 TO 100000000]"])))

        print("\n--- suma de las 23 categorias (con precio >0) ---")
        with open(BASE / "config.json", encoding="utf-8") as f:
            pass
        import urllib.request
        s2 = Sesion("www.vea.com.ar", headers=H, timeout=60)
        arbol = s2.json("/api/catalog_system/pub/category/tree/3") or []
        tot_cat = 0
        for n in arbol:
            if not n.get("id"):
                continue
            t = ses.total(url([f"C:/{n['id']}/", "P:[1 TO 100000000]"]))
            if t > 0:
                tot_cat += t
        print(f"  suma categorias con precio>0 = {tot_cat}")
        print(f"  global con precio>0          = {ses.total(url(['P:[1 TO 100000000]']))}")
        print("  -> la diferencia son los productos SIN categoria")

        print("\n--- los sin categoria, pidiendo por rango de precio sin fq=C ---")
        for lo, hi in [(1, 5000), (5000, 50000), (50000, 100000000)]:
            t = ses.total(url([f"P:[{lo} TO {hi}]"]))
            print(f"  P:[{lo} TO {hi}] = {t}")
    finally:
        ses.cerrar()
