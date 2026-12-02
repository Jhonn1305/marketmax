"""Capa 4 de verificación: los 5989 descartados sin EAN, ¿son basura o un bug?

Si son Gift Cards y servicios, está bien. Si son productos reales (con EAN en
otro campo, o con el EAN en un formato raro), se está perdiendo catálogo.

Se inspeccionan los descartados mirando: nombre, categoría, si tienen algún
campo que parezca un código de barras.
"""
import base64
import json
import sys
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "utils"))

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
CS = "/api/catalog_system/pub/products/search"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")
seg = base64.b64encode(json.dumps({
    "channel": "1", "regionId": REGION_MZ, "currencyCode": "ARS",
    "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
    "channelPrivacy": "public"}).encode()).decode()
H = {"User-Agent": UA, "Accept": "application/json", "Cookie": f"vtex_segment={seg}"}


def traer(desde, hasta=49, fq="P:[1 TO 99999999]"):
    ruta = (f"{CS}?sc=1&_from={desde}&_to={hasta}&fq="
            + urllib.parse.quote(fq, safe=":[]"))
    with urllib.request.urlopen(
            urllib.request.Request(f"https://{HOST}{ruta}", headers=H), timeout=45) as r:
        return json.loads(r.read())


if __name__ == "__main__":
    sin_ean = []
    total = 0
    for desde in range(0, 3000, 50):
        try:
            d = traer(desde)
        except Exception:
            break
        if not d:
            break
        for p in d:
            total += 1
            tiene = False
            for item in p.get("items") or []:
                e = (item.get("ean") or "").strip()
                if e and e.isdigit() and 8 <= len(e) <= 14:
                    tiene = True
            if not tiene:
                sin_ean.append(p)

    print(f"de {total} productos, {len(sin_ean)} sin EAN válido\n")

    cats = Counter()
    for p in sin_ean:
        c = (p.get("categories") or ["?"])[0]
        cats[c.split("/")[1] if c.count("/") > 1 else c] += 1
    print("categorías de los sin EAN:")
    for c, n in cats.most_common(10):
        print(f"  {n:>4}  {c}")

    print("\nprimeros 12 sin EAN:")
    for p in sin_ean[:12]:
        items = p.get("items") or []
        eans = [repr(i.get("ean")) for i in items[:2]]
        print(f"  {str(p.get('productName'))[:52]:52} items={len(items)} ean={eans}")

    print("\n¿tienen algún código en otro campo? (buscando en el primero)")
    if sin_ean:
        p = sin_ean[0]
        print(f"  claves: {sorted(p.keys())}")
        item = (p.get("items") or [{}])[0]
        print(f"  claves del item: {sorted(item.keys())}")
        for k in ("ean", "referenceId", "alternateIds", "productRefId", "internalName"):
            if k in item or k in p:
                print(f"    {k} = {json.dumps(p.get(k) or item.get(k), ensure_ascii=False)[:200]}")
