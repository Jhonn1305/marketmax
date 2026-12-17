"""Prueba aislada del restablecimiento local, sin cuentas reales."""
import json
import shutil
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from cliente.marketmax import nueva_clave, verificar_clave  # noqa: E402
from utils.restablecer_clave_local import restablecer  # noqa: E402


def main():
    base = RAIZ.parent / "marketmax-prueba-restablecer"
    if base.exists():
        shutil.rmtree(base)
    base.mkdir()
    estado = {"favoritos": {"ean_ficticio": "Favoritos"}, "compras": [{"id": "c1"}]}
    datos = {
        "version": 1,
        "accounts": {
            "cuenta_ana": {**nueva_clave("Clave-vieja-ana", "cuenta_ana"),
                           "estado": estado},
            "otra_cuenta": {**nueva_clave("Clave-otra", "otra_cuenta"),
                            "estado": {"favoritos": {"otro_ean": "Favoritos"}}},
        },
        "sessions": {
            "sesion_ana": {"usuario": "cuenta_ana", "expira": 9999999999},
            "sesion_otra": {"usuario": "otra_cuenta", "expira": 9999999999},
        },
    }
    ruta = base / "cuentas.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    otra_antes = dict(datos["accounts"]["otra_cuenta"])

    nuevo = "Clave-nueva-ana-2026"
    nombre = restablecer(base, "CUENTA_ANA", nuevo)
    assert nombre == "cuenta_ana"
    salida = json.loads(ruta.read_text(encoding="utf-8"))
    cuenta = salida["accounts"]["cuenta_ana"]
    assert verificar_clave(nombre, nuevo, cuenta)
    assert not verificar_clave(nombre, "Clave-vieja-ana", cuenta)
    assert cuenta["estado"] == estado
    assert "sesion_ana" not in salida["sessions"]
    assert "sesion_otra" in salida["sessions"]
    assert salida["accounts"]["otra_cuenta"] == otra_antes

    try:
        restablecer(base, "cuenta_ana", "corta")
    except ValueError:
        pass
    else:
        raise AssertionError("aceptó una contraseña corta")
    print("PRUEBA_RESTABLECER_CLAVE_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
