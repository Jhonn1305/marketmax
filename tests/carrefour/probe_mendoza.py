"""Carrefour, paso 6: verificar que la region de Mendoza cambia stock y precio.

Es la misma prueba que se hizo con Jumbo (el aceite Cocinero):
  - sin region de Mendoza: IsAvailable=True y AvailableQuantity=99999 para todo
  - con region: stock real y, si aplica, precio de esa sucursal

Se compara el MISMO producto con y sin el vtex_segment de Mendoza.

Ademas se listan TODAS las sucursales de Mendoza para elegir la correcta
(Godoy Cruz es donde compra la familia).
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
CS = "/api/catalog_system/pub/products/search"
SESION = Path(__file__).resolve().parent / "carrefour_sesion.json"

REGION_MENDOZA = ("U1cjY2FycmVmb3VyYXIwMDI5O2NhcnJlZm91cmFyMDA0MjtjYXJyZWZvdXJhcjAxMzc7"
                  "Y2FycmVmb3VyYXIwMTY3O2NhcnJlZm91cmFyMDE5MTtjYXJyZWZvdXJhcjAyMTY7"
                  "Y2FycmVmb3VyYXIwMjE4O2NhcnJlZm91cmFyMDI1ODtjYXJyZWZvdXJhcjA4OTk=")


def segmento(region_id, channel="1"):
    return base64.b64encode(json.dumps({
        "channel": channel, "regionId": region_id,
        "currencyCode": "ARS", "currencySymbol": "$", "countryCode": "ARG",
        "cultureInfo": "es-AR", "channelPrivacy": "public",
    }).encode()).decode()


def url(fqs=(), desde=0, hasta=49, sc=1, region=None):
    p = [f"_from={desde}", f"_to={hasta}", f"sc={sc}"]
    if region:
        p.append("regionId=" + urllib.parse.quote(region, safe=""))
    p += ["fq=" + urllib.parse.quote(f, safe=":[]") for f in fqs]
    return CS + "?" + "&".join(p)


def analizar(d, etiqueta):
    if not d:
        print(f"  {etiqueta}: sin datos")
        return {}
    disp = sin = 0
    qtys = {}
    precios = {}
    for p in d:
        for item in p.get("items") or []:
            for s in item.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                if co.get("IsAvailable"):
                    disp += 1
                else:
                    sin += 1
                q = co.get("AvailableQuantity")
                qtys[q] = qtys.get(q, 0) + 1
                ean = item.get("ean")
                if ean:
                    precios[ean] = co.get("Price")
    print(f"  {etiqueta:28} disp={disp:<3} sin_stock={sin:<3} "
          f"qty_top={sorted(qtys.items(), key=lambda x: -x[1])[:3]}")
    return precios


if __name__ == "__main__":
    ses_data = json.loads(SESION.read_text(encoding="utf-8"))
    vtex_session = next(c["value"] for c in ses_data["cookies"] if c["name"] == "vtex_session")

    print("=== SIN region de Mendoza (sesion original, Buenos Aires) ===")
    seg_ba = segmento("U1cjY2FycmVmb3VyYXIwMDAyO2NhcnJlZm91cmFyMDg5OQ==")
    Hba = {"User-Agent": UA, "Accept": "application/json",
           "Cookie": f"vtex_session={vtex_session}; vtex_segment={seg_ba}"}
    sba = Sesion(HOST, headers=Hba, timeout=45)
    try:
        pba = analizar(sba.json(url(("P:[1 TO 99999999]",), 0, 49)), "Buenos Aires")
    finally:
        sba.cerrar()

    print("\n=== CON region de Mendoza ===")
    seg_mz = segmento(REGION_MENDOZA)
    Hmz = {"User-Agent": UA, "Accept": "application/json",
           "Cookie": f"vtex_session={vtex_session}; vtex_segment={seg_mz}"}
    smz = Sesion(HOST, headers=Hmz, timeout=45)
    try:
        dmz = smz.json(url(("P:[1 TO 99999999]",), 0, 49))
        pmz = analizar(dmz, "Mendoza")
        print(f"\n  totales: sin region={sba.total(url(('P:[1 TO 99999999]',),0,4)) if False else 'ver'}")
    finally:
        pass

    print("\n=== precios distintos entre regiones ===")
    comunes = set(pba) & set(pmz)
    difs = [(e, pba[e], pmz[e]) for e in comunes if pba[e] != pmz[e]]
    print(f"  {len(comunes)} productos comunes, {len(difs)} con precio distinto")
    for e, a, b in difs[:8]:
        print(f"    {e:15} BA ${a:<9} MZ ${b}")

    print("\n=== ejemplo concreto con detalle de sellers ===")
    d = smz.json(url(("P:[1 TO 99999999]",), 0, 2))
    for p in (d or []):
        print(f"  {str(p.get('productName'))[:50]}")
        for item in p.get("items") or []:
            for s in item.get("sellers") or []:
                co = s.get("commertialOffer") or {}
                print(f"    seller={s.get('sellerId'):20} {str(s.get('sellerName'))[:22]:22} "
                      f"price={co.get('Price')} list={co.get('ListPrice')} "
                      f"disp={co.get('IsAvailable')} qty={co.get('AvailableQuantity')}")
    smz.cerrar()

    print("\n=== todas las sucursales de Mendoza ===")
    for cp in ("5500", "5501", "5505", "5519", "5582"):
        d = ses_ = None
        s = Sesion(HOST, headers={"User-Agent": UA, "Accept": "application/json"}, timeout=45)
        try:
            d = s.json(f"/api/checkout/pub/regions?country=ARG&postalCode={cp}")
        finally:
            s.cerrar()
        if isinstance(d, list) and d:
            sellers = d[0].get("sellers") or []
            print(f"  cp={cp}: {[x.get('name') for x in sellers]}")
