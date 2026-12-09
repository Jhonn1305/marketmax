r"""¿Por que VEA/Jumbo tienen "Frutas y Verduras" pero no lo traen?

VTEX filtra por categoria de varias formas:
  fq=c:/ruta/           -> por url de categoria
  fq=C:123              -> por ID de categoria
  categoryId=123        -> parametro directo

Se prueban las tres sobre la categoria "Frutas y Verduras" de VEA y Jumbo
para ver cual devuelve resultados.
"""
import json
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0"
CFG = json.loads(open(r"D:\Escritorio\MARKETMAX\config.json", encoding="utf-8").read())
SEG = "vtex_segment=" + CFG["vea_segment_cookie"]


def pedir(host, params, cookie=None):
    url = f"https://{host}/api/catalog_system/pub/products/search?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    if cookie:
        req.add_header("Cookie", cookie)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.load(r)
            return d if isinstance(d, list) else []
    except Exception as e:
        print(f"     ERROR {e}")
        return []


def buscar_categoria(host, cookie, nombre):
    """Encuentra la categoria en el arbol y devuelve (id, url)."""
    url = f"https://{host}/api/catalog_system/pub/category/tree/3"
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    if cookie:
        req.add_header("Cookie", cookie)
    with urllib.request.urlopen(req, timeout=30) as r:
        arbol = json.load(r)

    encontrada = []

    def caminar(nodos):
        for n in nodos:
            if n.get("name", "").lower() == nombre.lower():
                encontrada.append((n.get("id"), n.get("url")))
            caminar(n.get("children") or [])

    caminar(arbol)
    return encontrada


def main():
    for host, cookie in (("www.vea.com.ar", SEG), ("www.jumbo.com.ar", None)):
        print(f"=== {host} ===")
        cats = buscar_categoria(host, cookie, "Frutas y Verduras")
        if not cats:
            print("  no encontre la categoria")
            print()
            continue
        cid, curl = cats[0]
        print(f"  categoria: id={cid} url={curl}")

        pruebas = [
            ("por url (fq=c:/...)", {"fq": f"c:/{curl}/"}),
            ("por id  (fq=C:<id>)", {"fq": f"C:{cid}"}),
            ("parametro categoryId", {"categoryId": cid}),
        ]
        for etiqueta, params in pruebas:
            params = dict(params)
            params.update({"_from": 0, "_to": 4})
            d = pedir(host, params, cookie)
            muestra = d[0].get("productName", "")[:45] if d else "-"
            print(f"  {etiqueta:<24} -> {len(d)} productos | {muestra}")
        print()


if __name__ == "__main__":
    main()
