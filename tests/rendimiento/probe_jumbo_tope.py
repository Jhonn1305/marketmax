"""Sonda JUMBO: tope REAL de paginacion (el comentario del codigo dice 5000,
otras notas dicen 1000). Medirlo de una vez, junto con el filtro de stock.

Si el tope es ~1000 por consulta, cada categoria necesita partirse por precio
y eso multi^Hplica las peticiones: es el motivo real de los 1269s.
"""
import base64
import json
import urllib.parse
import urllib.request
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent.parent
S = "https://www.jumbo.com.ar/api/catalog_system/pub/products/search"

ses = json.loads((BASE / "JUMBO" / "jumbo_session.json").read_text(encoding="utf-8"))
vtex = next(c["value"] for c in ses["cookies"] if c["name"] == "vtex_session")
seg = base64.b64encode(json.dumps({
    "channel": "32", "regionId": "U1cjanVtYm9hcmdlbnRpbmFqNTIyMm1lbmRvemE=",
    "currencyCode": "ARS", "countryCode": "ARG"}).encode()).decode()
H = {"User-Agent": "Mozilla/5.0", "Cookie": f"vtex_session={vtex}; vtex_segment={seg}"}


def pedir(fqs, desde, hasta):
    qs = "&".join("fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs)
    url = f"{S}?{qs}&sc=32&_from={desde}&_to={hasta}"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=H), timeout=60) as r:
            b = r.read()
            res = r.headers.get("resources", "")
        return len(json.loads(b)), res
    except Exception as e:
        return f"ERROR {getattr(e, 'code', type(e).__name__)}", ""


if __name__ == "__main__":
    fqs_on = ["P:[1 TO 99999999]", "C:1"]
    print("--- tope de _from en una categoria (C:1) ---")
    for desde in (900, 950, 990, 1000, 1990, 2000, 2990, 3000, 3990, 4000, 4990, 5000, 6000):
        n, res = pedir(fqs_on, desde, min(desde + 49, desde + 49))
        print(f"  _from={desde:<5} -> {str(n):<22} res={res}")

    print("--- tope con las 23 categorias ---")
    with urllib.request.urlopen(urllib.request.Request(
            "https://www.jumbo.com.ar/api/catalog_system/pub/category/tree/3", headers=H), timeout=60) as r:
        tree = json.loads(r.read())
    for node in tree:
        cid = node["id"]
        n, res = pedir([f"P:[1 TO 99999999]", f"C:{cid}"], 0, 4)
        tot = res.split("/")[-1] if "/" in res else "?"
        print(f"  {node['name'][:30]:30} id={cid:<6} con_stock={tot}")
