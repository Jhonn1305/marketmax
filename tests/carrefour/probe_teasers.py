"""Carrefour, paso 21: los PromotionTeasers en detalle.

Aparecio el vinculo promo<->producto: `commertialOffer.PromotionTeasers`.
Ej: "Tarjeta Carrefour 15%".

Hay que entenderlo bien antes de parsearlo:
  1. estructura completa de un teaser
  2. que tipos de promo hay y como se distinguen (medio de pago vs descuento real)
  3. en cuantos productos aparece
  4. si `Price` YA incluye el descuento del teaser o no
     (critico: si Price ya viene con "Tarjeta Carrefour 15%" aplicado, sumarlo
      otra vez seria contar doble)
"""
import base64
import collections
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

    nombres = collections.Counter()
    ejemplos = {}
    con_teaser = con_descuento = total = 0
    primera = None

    try:
        for desde in range(0, 1000, 50):
            dd = ses.json("/api/catalog_system/pub/products/search?sc=1"
                          f"&_from={desde}&_to={desde + 49}&fq="
                          + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
            if not dd:
                break
            for p in dd:
                total += 1
                for item in p.get("items") or []:
                    for s in item.get("sellers") or []:
                        co = s.get("commertialOffer") or {}
                        teasers = co.get("PromotionTeasers") or co.get("Teasers") or []
                        if teasers:
                            con_teaser += 1
                            for t in teasers:
                                n = t.get("Name") or t.get("<Name>k__BackingField") or "?"
                                nombres[n] += 1
                                if n not in ejemplos:
                                    ejemplos[n] = t
                            if primera is None:
                                primera = (p, co, teasers)
                        pr, prd = co.get("Price"), co.get("PriceWithoutDiscount")
                        lp = co.get("ListPrice")
                        if (pr and lp and lp > pr) or (pr and prd and prd > pr):
                            con_descuento += 1
                        break
                    break

        print(f"=== de {total} productos ===")
        print(f"  con teaser: {con_teaser}")
        print(f"  con ListPrice>Price o PriceWithoutDiscount>Price: {con_descuento}")
        print(f"\n=== nombres de teaser mas comunes ({len(nombres)} distintos) ===")
        for n, k in nombres.most_common(20):
            print(f"  {k:>5}  {n}")

        print("\n=== estructura completa de un teaser ===")
        if primera:
            p, co, teasers = primera
            print(f"  producto: {p.get('productName')}")
            print(f"  Price={co.get('Price')} ListPrice={co.get('ListPrice')} "
                  f"PriceWithoutDiscount={co.get('PriceWithoutDiscount')} "
                  f"FullSellingPrice={co.get('FullSellingPrice')}")
            print(f"  {len(teasers)} teasers:")
            print(json.dumps(teasers, ensure_ascii=False, indent=1)[:2500])
    finally:
        ses.cerrar()


if __name__ == "__main__":
    main()
