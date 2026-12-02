"""Carrefour, paso 2: que es `sc` y como se comporta el stock.

Hallazgo del paso 1: sc vacio, sc=1 y sc=3 dan totales parecidos (107794 vs
107773) y sc=2/sc=4 dan 400. Hay que decidir cual usar. Y sobre todo: Carrefour
es VTEX, asi que el stock y el precio probablemente dependen de la SUCURSAL
(regionId en el vtex_segment), como pasaba en Jumbo.

Se prueba:
  1. Diferencia real entre sin sc, sc=1 y sc=3 (mismos productos? mismos precios?)
  2. Que pasa con IsAvailable: siempre True como Jumbo sin region?
  3. `fq=P:[1 TO ...]` (precio > 0) para filtrar con stock
  4. Si acepta regionId
"""
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "utils"))
from http_rapido import Sesion  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HOST = "www.carrefour.com.ar"
CS = "/api/catalog_system/pub/products/search"
H = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0",
     "Accept": "application/json"}


def url(fqs=(), desde=0, hasta=4, sc=None, region=None):
    p = [f"_from={desde}", f"_to={hasta}"]
    if sc:
        p.append(f"sc={sc}")
    if region:
        p.append("regionId=" + urllib.parse.quote(region, safe=""))
    p += ["fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs]
    return CS + "?" + "&".join(p)


def resumen(ses, etiqueta, fqs=(), sc=None, region=None):
    ruta = url(fqs, 0, 4, sc, region)
    tot = ses.total(ruta)
    d = ses.json(ruta)
    print(f"  {etiqueta:32} total={tot:<8} en_pagina={len(d) if d else 0}")
    return tot, d


if __name__ == "__main__":
    ses = Sesion(HOST, headers=H, timeout=45)
    try:
        print("=== 1. totales por canal ===")
        resumen(ses, "sin sc", ())
        resumen(ses, "sc=1", (), sc=1)
        resumen(ses, "sc=3", (), sc=3)

        print("\n=== 2. con precio > 0 (o sea con oferta activa) ===")
        resumen(ses, "sin sc  P:[1 TO max]", ("P:[1 TO 99999999]",))
        resumen(ses, "sc=1    P:[1 TO max]", ("P:[1 TO 99999999]",), sc=1)
        resumen(ses, "sc=3    P:[1 TO max]", ("P:[1 TO 99999999]",), sc=3)

        print("\n=== 3. el stock: IsAvailable es real o siempre True? ===")
        d = ses.json(url(("P:[1 TO 99999999]",), 0, 49, sc=1))
        if d:
            disp = 0
            sin = 0
            cantidades = {}
            for p in d:
                for item in p.get("items") or []:
                    for s in item.get("sellers") or []:
                        co = s.get("commertialOffer") or {}
                        if co.get("IsAvailable"):
                            disp += 1
                        else:
                            sin += 1
                        q = co.get("AvailableQuantity")
                        cantidades[q] = cantidades.get(q, 0) + 1
            print(f"  50 productos: sellers disponibles={disp} sin stock={sin}")
            print(f"  AvailableQuantity mas comunes: "
                  f"{sorted(cantidades.items(), key=lambda x: -x[1])[:5]}")
            # sellers presentes
            sellers = {}
            for p in d:
                for item in p.get("items") or []:
                    for s in item.get("sellers") or []:
                        sellers[str(s.get("sellerId"))] = sellers.get(str(s.get("sellerId")), 0) + 1
            print(f"  sellerId en la muestra: {sellers}")

        print("\n=== 4. un producto concreto: precio y stock ===")
        d = ses.json(url(("P:[1 TO 99999999]",), 0, 0, sc=1))
        if d:
            p = d[0]
            print(f"  {p.get('productName')[:56]}")
            print(f"  link: {str(p.get('link'))[:70]}")
            for item in p.get("items") or []:
                print(f"    item {item.get('itemId')} ean={item.get('ean')}")
                for s in item.get("sellers") or []:
                    co = s.get("commertialOffer") or {}
                    print(f"      seller={s.get('sellerId')} sellerName={s.get('sellerName')} "
                          f"price={co.get('Price')} list={co.get('ListPrice')} "
                          f"disp={co.get('IsAvailable')} qty={co.get('AvailableQuantity')}")

        print("\n=== 5. acepta regionId? ===")
        region = "U1cjanVtYm9hcmdlbnRpbmFqNTIyMm1lbmRvemE="   # formato jumbo, para ver si lo ignora o rompe
        try:
            resumen(ses, "con regionId", (), sc=1, region=region)
        except Exception as e:
            print(f"  regionId -> {type(e).__name__}: {e}")
    finally:
        ses.cerrar()
