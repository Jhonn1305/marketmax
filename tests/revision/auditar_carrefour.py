"""Auditar precios de Carrefour contra la API EN VIVO.

Por que existe: el usuario encontro un producto donde guardamos $1.887,3 y la
web mostraba $3.465 con "-75%". La API hoy devuelve Price=3465 ListPrice=7700,
que da -55%. O sea: el precio viejo del JSONL no es el que hay ahora.

Este script toma una muestra al azar del JSONL y vuelve a preguntar por EAN, con
el regionId de Mendoza. Compara:
  - precio guardado vs precio de la API
  - descuento guardado vs descuento que sale de la API
  - disponibilidad guardada vs IsAvailable

Con `--todos` audita los N de la muestra que tienen descuento (que es donde mas
duele: un descuento falso hace ver una oferta que no existe).
"""
import argparse
import json
import random
import sys
import urllib.parse
from pathlib import Path

sys.path.insert(0, str(Path(r"D:\Escritorio\MARKETMAX")))

from utils.http_rapido import Sesion, pedir_varios, totales  # noqa: E402

CARREFOUR = Path(r"D:\Escritorio\MARKETMAX\CARREFOUR\carrefour_catalogo_v1.jsonl")
HOST = "www.carrefour.com.ar"


def region(ua):
    s = Sesion(HOST, headers={"User-Agent": ua, "Accept": "application/json"})
    d = s.json("/api/checkout/pub/regions?country=ARG&postalCode=5501")
    s.cerrar()
    try:
        return d[0]["id"]
    except (TypeError, IndexError, KeyError):
        return None


def precio_api(body, rid):
    """(price, list_price, available, promos) de la respuesta de VTEX."""
    try:
        d = json.loads(body)
    except (TypeError, ValueError):
        return None
    if not d:
        return None
    for p in d:
        for item in p.get("items") or []:
            for s in item.get("sellers") or []:
                if str(s.get("sellerId")) != "1":
                    continue
                co = s.get("commertialOffer") or {}
                precio = co.get("Price")
                if not precio or precio <= 0:
                    continue
                lista = co.get("ListPrice")
                promos = []
                for t in (co.get("PromotionTeasers") or co.get("Teasers") or []):
                    if isinstance(t, dict):
                        n = t.get("Name") or t.get("<Name>k__BackingField")
                        if n:
                            promos.append(" ".join(str(n).split()))
                return (float(precio),
                        float(lista) if lista and lista > precio else None,
                        bool(co.get("IsAvailable")), promos)
    return None


def dto_de(precio, lista):
    if not lista or not precio or lista <= precio:
        return None
    pct = round((1 - precio / lista) * 100)
    return f"-{pct}%" if 0 < pct < 100 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=120, help="cuantos productos auditar")
    ap.add_argument("--semilla", type=int, default=0)
    ap.add_argument("--hilos", type=int, default=6)
    ap.add_argument("--solo-con-dto", action="store_true",
                    help="auditar solo los que dicen tener descuento")
    ap.add_argument("--jsonl", default=str(CARREFOUR))
    a = ap.parse_args()

    UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0 Safari/537.36"
    rid = region(UA)
    if not rid:
        print("[ABORTO] no se pudo obtener el regionId de Mendoza")
        return 2
    print(f"regionId: {rid[:50]}...")

    filas = []
    with open(a.jsonl, encoding="utf-8") as f:
        for ln in f:
            try:
                d = json.loads(ln)
            except ValueError:
                continue
            if d.get("ean") and d.get("available") and d.get("price"):
                if a.solo_con_dto and not d.get("discount"):
                    continue
                filas.append(d)
    print(f"candidatos en el JSONL: {len(filas)}")

    random.seed(a.semilla)
    muestra = random.sample(filas, min(a.n, len(filas)))
    print(f"auditando {len(muestra)} al azar\n")

    # Contar el total real del catalogo para saber cuanto del universo es la muestra
    rutas = []
    for d in muestra:
        q = urllib.parse.quote(f"alternateIds_Ean:{d['ean']}")
        rutas.append(f"/api/catalog_system/pub/products/search?fq={q}&sc=1&regionId="
                     + urllib.parse.quote(rid, safe=""))

    cuerpos = pedir_varios(HOST, {"User-Agent": UA, "Accept": "application/json"},
                           rutas, hilos=a.hilos, timeout=60)

    iguales = distintos = sin_dato = 0
    dto_mal = dto_ok = 0
    detalle = []
    for d, body in zip(muestra, cuerpos):
        api = precio_api(body, rid)
        if not api:
            sin_dato += 1
            continue
        precio_api_, lista_api, avail_api, promos = api
        p_ok = abs(precio_api_ - d["price"]) < 0.02
        dto_api = dto_de(precio_api_, lista_api)
        d_ok = dto_api == d.get("discount")
        if p_ok and d_ok:
            iguales += 1
        else:
            distintos += 1
            if len(detalle) < 15:
                detalle.append({
                    "ean": d["ean"], "name": (d.get("name") or "")[:44],
                    "jsonl_price": d["price"], "api_price": precio_api_,
                    "jsonl_dto": d.get("discount"), "api_dto": dto_api,
                    "promos": promos[:2],
                })
        if d.get("discount") or dto_api:
            if d_ok:
                dto_ok += 1
            else:
                dto_mal += 1

    print("=== RESULTADO ===")
    print(f"  coinciden (precio y descuento): {iguales}")
    print(f"  DIFIEREN:                       {distintos}")
    print(f"  sin dato en la API:             {sin_dato}")
    print(f"\n  de los que tienen descuento: {dto_ok} bien, {dto_mal} MAL")

    if detalle:
        print("\n=== CASOS (16 max) ===")
        for x in detalle:
            print(f"  {x['ean']} {x['name']}")
            print(f"      precio jsonl={x['jsonl_price']:>9}  api={x['api_price']:>9}"
                  f"  dto jsonl={x['jsonl_dto'] or '-':>6}  api={x['api_dto'] or '-':>6}")
            if x["promos"]:
                print(f"      promos API: {x['promos']}")

    if muestra:
        pct = 100.0 * distintos / max(1, (iguales + distintos))
        print(f"\n>>> {pct:.1f}% de la muestra no coincide con la API de hoy")
    return 0


if __name__ == "__main__":
    sys.exit(main())
