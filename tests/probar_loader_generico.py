"""Pruebas livianas del loader generico por tienda."""
import sqlite3
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "db"))
sys.path.insert(0, str(BASE / "utils"))

import load as L
from esquema import crear


def main():
    td = {t.id: t for t in L.TIENDAS}
    vea = L.normalizar_oferta(td["vea"], {
        "price": 100, "price_final": 80, "available": True,
        "link": "https://example.test/vea", "unit_multiplier": 2, "discount": "x"})
    assert vea == {"price": 80, "unit_price": 40.0,
                   "link": "https://example.test/vea", "available": 1,
                   "discount": "x", "sku": None}
    coto = L.normalizar_oferta(td["coto"], {
        "price": 50, "available": False, "record_id": "123", "record_id_x": 1})
    assert coto["link"] == "https://www.coto.com.ar/productos/_/R-123"
    assert coto["available"] == 0
    fv = L.normalizar_oferta(td["fravega"], {
        "price": 5000, "available": True, "link": "https://fravega.test/p",
        "sku": "22015062"})
    assert fv["sku"] == "22015062" and fv["price"] == 5000
    assert L.normalizar_oferta(td["fravega"], None) is None

    cfg = L.config_tiendas()
    assert L.tienda_publica(td["fravega"], cfg) is True
    assert L.nombres_compatibles(
        "Cable puente Iael 400 AMP P/Diesel 3 mts",
        "Rollo Bobina De 250 Clavos 2.8 X 50 Mm Clavadora Neumatica 5.08 cm 5 cm") is False
    assert L.nombres_compatibles(
        "Clarificador Hth CLOROTEC Clásico Bidón 5 L",
        "Clarificador Clásico 5 Lt Hth Clorotec") is True
    assert L.nombres_compatibles(
        "Clarificador Hth CLOROTEC Clásico Bidón 5 L",
        "Clarificador 1 kg") is False
    assert L.nombres_compatibles(
        "Copa versalles Cristar p/ agua y vino 300 cc",
        "Copa Versalles Peldar 296 Ml Agua Caja X 24") is False
    assert L.nombres_compatibles(
        "Copa De Agua Vidrio 293ml Versalles",
        "Copa Versalles Peldar 296 Ml Agua Caja X 24") is False
    assert L.nombres_compatibles(
        "Copa Versalles Peldar 296 Ml Agua Caja X 24",
        "Copa Versalles 296 ml agua x24") is True
    assert L.nombres_compatibles(
        "Separadores Nº3 Rivadavia 8 Unidades",
        "Separadores de Materias N°3 Colores Surtidos 8 Hojas Rivadavia") is True
    assert L.nombres_compatibles(
        "Separadores Nº3 Rivadavia 8 Unidades",
        "Separador De Materia Escolar Colores 8 Hojas Rivadavia Colores Surtidos Rivadavia") is True
    assert "7796893002049" in L.CONFLICTOS_FRAVEGA_CONFIRMADOS
    con = sqlite3.connect(":memory:")
    crear(con)
    L.sincronizar_tiendas(con, cfg)
    rows = con.execute("SELECT id, activo FROM stores ORDER BY orden").fetchall()
    assert [r[0] for r in rows] == ["vea", "coto", "jumbo", "carrefour", "atomo", "fravega"]
    assert [r[0] for r in rows if r[1]] == ["vea", "coto", "jumbo", "carrefour", "atomo", "fravega"]
    con.close()
    print("OK loader generico: normalizacion, config, stores")


if __name__ == "__main__":
    main()
