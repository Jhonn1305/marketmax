"""Pruebas livianas de Fase 2: registry, manifiesto por tienda, job scoped."""
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "utils"))

from catalogo_electron import _resumen_tiendas
from tiendas import cargar_tiendas, etapas_de_tienda
from matriz_tiendas import tiendas_publicadas
import cadena


def main():
    ts = cargar_tiendas()
    assert [t["id"] for t in ts[:5]] == ["vea", "coto", "jumbo", "carrefour", "atomo"]
    assert [t["id"] for t in ts[5:]] == ["fravega"]
    assert ts[-1]["modo"] == "publicado"
    assert ts[-1].get("politica_ean") == "solo_validos"
    etapas_validas = {e[0] for e in cadena.ETAPAS}
    for t in ts:
        assert t.get("activo") is True
        for e in etapas_de_tienda(t["id"]):
            assert e in etapas_validas, e

    datos = {
        "fecha_datos": "2026-12-26",
        "supers": [{"id": "vea", "nombre": "VEA", "color": "#1", "orden": 10}],
        "actualizacion": {"vea": {"fecha": "2026-12-26", "puntos": 7, "al_dia": True}},
        "precios": {
            "1": {"vea": {"available": True, "price": 10}},
            "2": {"vea": {"available": False, "price": None}},
        },
    }
    out = _resumen_tiendas(datos)
    assert out[0]["id"] == "vea" and out[0]["estado"] == "ok"
    assert out[0]["productos"] == 1 and out[0]["ofertas"] == 2
    assert out[0]["etapas"] == ["vea_catalogo", "vea_promos"]

    r = subprocess.run([sys.executable, str(BASE / "utils" / "job_tienda.py"), "--listar"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "carrefour" in r.stdout and "atomo" in r.stdout
    r = subprocess.run([sys.executable, str(BASE / "utils" / "job_tienda.py"), "--tienda", "inexistente"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 2
    assert [t["id"] for t in tiendas_publicadas()] == [t["id"] for t in ts]
    r = subprocess.run([sys.executable, str(BASE / "utils" / "matriz_tiendas.py"), "--dry-run"],
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0 and "carrefour" in r.stdout and "paralelo 2" in r.stdout
    print("OK tiendas Fase 2: 6 tiendas publicadas, manifiesto por tienda, job scoped")


if __name__ == "__main__":
    main()
