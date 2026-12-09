# -*- coding: utf-8 -*-
r"""Consultar la API de Carrefour con el regionId de Mendoza, para verduras."""
import json
import sys

sys.path.insert(0, "D:/Escritorio/MARKETMAX/CARREFOUR")
import Carrefour as CF  # noqa: E402
from http_rapido import Sesion  # noqa: E402

EANS = {
    "2508844000005": "Banana seleccion x kg",
    "2308124000004": "Papa cepillada x kg",
    "2320056000006": "Cebolla x kg",
    "2300397000002": "Manzana roja x kg",
    "2300377000008": "Tomate x kg",
}

ses = Sesion(CF.HOST, headers=CF.cabeceras(), timeout=45, verboso=False)
try:
    for ean, nombre in EANS.items():
        url = CF._url(["alternateIds_Ean:" + ean], 0, 0)
        try:
            datos = ses.json(url)
        except Exception as e:
            print(f"{nombre}: ERR {e}")
            continue
        if not datos:
            print(f"{nombre}: la API no lo devuelve")
            continue
        p = datos[0]
        for it in p.get("items", [])[:1]:
            for s in it.get("sellers", [])[:3]:
                o = s.get("commertialOffer") or {}
                print(f"{nombre:26} seller={s.get('sellerId')} "
                      f"IsAvailable={o.get('IsAvailable')} "
                      f"qty={o.get('AvailableQuantity')} Price={o.get('Price')}")
finally:
    ses.cerrar()
