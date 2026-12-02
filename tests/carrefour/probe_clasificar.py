"""Carrefour, paso 22: SEPARAR los dos tipos de promo. Es la decision central.

De 1000 productos:
  - 859 tienen teasers, casi todos "Tarjeta Carrefour 15%" / "20% Off Martes"
  - 206 tienen descuento REAL en el precio (ListPrice > Price)

Esos 859 son descuentos CONDICIONADOS A MEDIO DE PAGO: el teaser trae
`RestrictionsBins` (los BIN de la tarjeta). NO se aplican a cualquiera, y el
precio de la gondola (Price) NO los incluye.

La web muestra:
  $ 3.059,70   <-- Price (lo que paga cualquiera)
  $ 3.290,00   <-- ListPrice tachado (el "antes")
  y aparte el cartel de Tarjeta Carrefour

Entonces:
  - descuento REAL = ListPrice vs Price  (aplica a todos) -> va en `discount`
  - descuento CONDICIONAL = teaser con RestrictionsBins  -> va en texto, NO
    cambia el precio (igual que los 3x2 de COTO)

Este script comprueba cada afirmacion, en vez de asumirla.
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


def clasificar(teaser):
    """Devuelve (tipo, porcentaje, detalle)."""
    nombre = teaser.get("Name") or ""
    cond = teaser.get("Conditions") or {}
    params = {p.get("Name"): p.get("Value") for p in (cond.get("Parameters") or [])}
    efe = teaser.get("Effects") or {}
    eparams = {p.get("Name"): p.get("Value") for p in (efe.get("Parameters") or [])}

    pct = None
    for k in ("PercentualDiscount", "PercentualDiscountValue"):
        if k in eparams:
            try:
                pct = float(eparams[k])
            except (TypeError, ValueError):
                pass

    condicionado = "RestrictionsBins" in params or "RestrictionsPayments" in params
    tipo = "medio_pago" if condicionado else (
        "cantidad" if cond.get("MinimumQuantity") else "general")
    return tipo, pct, {"bin": params.get("RestrictionsBins", "")[:40],
                       "min_qty": cond.get("MinimumQuantity"),
                       "efectos": eparams}


def main():
    cookies = {c["name"]: c["value"]
               for c in json.loads(SESION.read_text(encoding="utf-8"))["cookies"]}
    H = {"User-Agent": UA, "Accept": "application/json",
         "Cookie": f"vtex_session={cookies['vtex_session']}; "
                   f"vtex_segment={segmento(REGION_MZ)}"}
    ses = Sesion(HOST, headers=H, timeout=45)

    tipos = collections.Counter()
    casos = []
    try:
        for desde in range(0, 600, 50):
            dd = ses.json("/api/catalog_system/pub/products/search?sc=1"
                          f"&_from={desde}&_to={desde + 49}&fq="
                          + urllib.parse.quote("P:[1 TO 99999999]", safe=":[]"))
            if not dd:
                break
            for p in dd:
                for item in p.get("items") or []:
                    for s in item.get("sellers") or []:
                        co = s.get("commertialOffer") or {}
                        teasers = co.get("PromotionTeasers") or []
                        pr = co.get("Price")
                        lp = co.get("ListPrice")
                        for t in teasers:
                            tipo, pct, det = clasificar(t)
                            tipos[tipo] += 1
                        if teasers or (pr and lp and lp > pr):
                            if len(casos) < 6:
                                casos.append((p.get("productName"), item.get("itemId"),
                                              pr, lp, teasers, co))
                        break
                    break

        print(f"=== tipos de teaser en la muestra ===")
        for k, v in tipos.most_common():
            print(f"  {k:14} {v}")

        print("\n=== casos: hay relacion entre ListPrice y los teasers? ===")
        print(f"{'producto':38} {'Price':>9} {'List':>9} {'-lista%':>8}  teasers")
        print("-" * 100)
        for nom, item_id, pr, lp, teasers, co in casos:
            pct_lista = round((1 - pr / lp) * 100) if (pr and lp and lp > pr) else 0
            nombres = [t.get("Name", "")[:34] for t in teasers]
            print(f"{str(nom)[:38]:38} {str(pr):>9} {str(lp):>9} {pct_lista:>7}%  {nombres}")

        print("\n=== PriceWithoutDiscount vs ListPrice ===")
        print("  si PriceWithoutDiscount == Price, el descuento NO esta en Price")
        for nom, item_id, pr, lp, teasers, co in casos[:6]:
            print(f"  {str(nom)[:34]:34} Price={pr} PriceWithoutDiscount="
                  f"{co.get('PriceWithoutDiscount')} ListPrice={lp} FullSelling={co.get('FullSellingPrice')}")
    finally:
        ses.cerrar()


if __name__ == "__main__":
    main()
