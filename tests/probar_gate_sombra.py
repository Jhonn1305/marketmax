"""Pruebas del gate de tienda en sombra y de los shards por tienda."""
import json
import gzip
import sys
import tempfile
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "utils"))

from gate_sombra import validar
from tiendas import cargar_config
from catalogo_electron import _shards_tiendas


def datos_sinteticos(n=600, sid="vea", hoy=None):
    hoy = hoy or date.today().isoformat()
    precios = {str(7000000000000 + i): {sid: {"available": True, "price": 100 + i,
                                             "link": "https://example.test/p/" + str(i)}}
               for i in range(n)}
    productos = [{"ean": k, "name": "Producto " + k, "brand": "Marca"} for k in precios]
    return {"fecha_datos": hoy, "supers": [{"id": sid}],
            "actualizacion": {sid: {"fecha": hoy, "al_dia": True}},
            "precios": precios, "productos": productos}


def main():
    cfg = cargar_config()
    assert [t["id"] for t in cfg["tiendas"] if t.get("modo") == "publicado"] == [
        "vea", "coto", "jumbo", "carrefour", "atomo", "fravega"]
    fravega = next(t for t in cfg["tiendas"] if t["id"] == "fravega")
    assert fravega["modo"] == "publicado" and fravega["politica_ean"] == "solo_validos"
    ok = validar(datos_sinteticos(), "vea", cfg)
    assert ok["ok"] is True, ok["problemas"]
    mixed = datos_sinteticos()
    first = next(iter(mixed["precios"]))
    mixed["precios"][first]["coto"] = {"available": True, "price": 1, "link": "x"}
    mal = validar(mixed, "vea", cfg)
    assert mal["ok"] is False and any("no aislado" in p for p in mal["problemas"])
    # Fravega solo publica los EAN validos: 1 oferta con EAN invalido se filtra
    # antes de medir, pero queda reportada en las metricas crudas.
    fv = datos_sinteticos(sid="fravega")
    fv["precios"]["1234567890"] = {"fravega": {"available": True, "price": 10,
                                              "link": "https://example.test/x"}}
    fv["productos"].append({"ean": "1234567890", "name": "Invalido", "brand": "X"})
    res_fv = validar(fv, "fravega", cfg)
    assert res_fv["ok"] is True, res_fv["problemas"]
    assert res_fv["metricas"]["ofertas"] == 600
    assert res_fv["metricas"]["ofertas_raw"] == 601
    assert res_fv["metricas"]["filtradas_fuera"] == 1
    assert res_fv["metricas"]["ean_validos"] == 1.0

    with tempfile.TemporaryDirectory() as td:
        out = Path(td)
        liviano = {
            "fecha_datos": "2026-12-26", "catalogo_version": "v-test",
            "supers": [{"id": "vea", "nombre": "VEA"}],
            "actualizacion": {"vea": {"fecha": "2026-12-26", "al_dia": True}},
            "precios": {"1": {"vea": {"available": True, "price": 10}},
                        "2": {"coto": {"available": True, "price": 20}}},
            "productos": [{"ean": "1", "caidas_por_super": {"30": {"vea": 0.2}}},
                          {"ean": "2", "caidas_por_super": {"30": {"coto": 0.3}}}],
        }
        assets = _shards_tiendas(liviano, out, "v-test")
        assert set(assets) == {"vea"}
        with gzip.open(out / assets["vea"]["name"], "rt", encoding="utf-8") as fh:
            z = json.load(fh)
        assert set(z["precios"]) == {"1"} and z["caidas"] == {"1": {"30": 0.2}}
    print("OK gate sombra + shards por tienda")


if __name__ == "__main__":
    main()
