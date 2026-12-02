"""Carrefour, paso 20: la promo POR PRODUCTO. Donde esta el vinculo promo-sku.

El GraphQL da 2492 promos pero SIN skus. El catalogo da productos pero sin
promos (o eso parece). Hay que encontrar donde se juntan.

En VTEX la promo por producto suele venir en:
  commertialOffer.discountHighlights  (lista de teasers)
  commertialOffer.Teasers
  commertialOffer.PromotionTeasers
Este catalogo puede pedir esos campos con `?sc=1&...` pero VTEX los devuelve
solo si la tienda los expone.

Se prueba:
  1. GET directo del producto por id, mirando commertialOffer completo
  2. si hay un endpoint de "productos con descuento"
  3. la opcion mas simple: calcular el descuento desde ListPrice vs Price
     (que es EXACTAMENTE lo que muestra la web: $3.059,70 tachado $3.290,00)
"""
import base64
import json
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "utils"))
from http_rapido import Sesion  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0"
SESION = Path(__file__).resolve().parent / "carrefour_sesion.json"
REGION_MZ = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
             "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
             "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")


def segmento(region_id):
    return base64.b64encode(json.dumps({
        "channel": "1", "regionId": region_id, "currencyCode": "ARS",
        "currencySymbol": "$", "countryCode": "ARG", "cultureInfo": "es-AR",
        "channelPrivacy": "public"}).encode()).decode()


def main():
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_session={cookies['vtex_session']}; "
                   f"vtex_segment={segmento(REGION_MZ)}"}
    ses = Sesion(HOST, headers=H, timeout=45)
    try:
        print("=== 1. commertialOffer COMPLETO de un producto en oferta ===")
        d = ses.json("/api/catalog_system/pub/products/search?sc=1&_from=0&_to=9&fq="
                     + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
        elegido = None
        for p in d or []:
            for item in p.get("items") or []:
                for s in item.get("sellers") or []:
                    co = s.get("commertialOffer") or {}
                    pr, lp = co.get("Price"), co.get("ListPrice")
                    if pr and lp and lp > pr:
                        elegido = (p, item, s, co)
                        break
                if elegido:
                    break
            if elegido:
                break

        if elegido:
            p, item, s, co = elegido
            print(f"  {p.get('productName')}")
            print(f"  Price={co.get('Price')}  ListPrice={co.get('ListPrice')}")
            print(f"  TODAS las claves de commertialOffer:")
            for k in sorted(co.keys()):
                v = co[k]
                txt = json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else str(v)
                print(f"    {k:30} {txt[:110]}")

        print("\n=== 2. saleschannel y seller del producto ===")
        if elegido:
            print(f"  sellerId={s.get('sellerId')} sellerName={s.get('sellerName')}")
            print(f"  productId={p.get('productId')} itemId={item.get('itemId')}")

        print("\n=== 3. cuantos productos tienen ListPrice > Price (o sea, oferta) ===")
        total_oferta = 0
        muestra = 0
        for desde in range(0, 500, 50):
            dd = ses.json("/api/catalog_system/pub/products/search?sc=1"
                          f"&_from={desde}&_to={desde + 49}&fq="
                          + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
            if not dd:
                break
            for p in dd:
                muestra += 1
                for item in p.get("items") or []:
                    for s in item.get("sellers") or []:
                        co = s.get("commertialOffer") or {}
                        pr, lp = co.get("Price"), co.get("ListPrice")
                        if pr and lp and lp > pr:
                            total_oferta += 1
                            break
                    else:
                        continue
                    break
        pct = round(100 * total_oferta / muestra, 1) if muestra else 0
        print(f"  {total_oferta} de {muestra} productos con oferta ({pct}%)")
    finally:
        ses.cerrar()


if __name__ == "__main__":
    main()
