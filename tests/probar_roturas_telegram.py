"""Prueba que el aviso de fallas no se corte y se reparta en partes válidas."""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "utils"))
import avisar_roturas  # noqa: E402
import enviar_telegram  # noqa: E402


def main():
    motivo_largo = "\n".join(
        f"[11:36:{i:02d}] pagina {i} no vino; se reintenta la proxima corrida"
        for i in range(1, 61)
    )
    motivo_largo += "\nFIN_COTO_NO_RECORTAR"
    informe_largo = (
        "VEA 6.632 COTO 0 Jumbo 15.487 Carrefour 7.446 Atomo 3.398 "
        + "=" * 140
        + " FIN_INFORME_NO_RECORTAR"
    )
    problemas = [f"<b>TIENDA {i}</b>: dato de prueba {i}" for i in range(1, 13)]
    problemas.append("<b>FINAL</b>: problemas completos")
    fallidas = [
        {"nombre": "coto", "ultimo_error": motivo_largo},
        {"nombre": "informe", "ultimo_error": informe_largo},
    ]
    texto = avisar_roturas.armar(fallidas, problemas)
    assert "FIN_COTO_NO_RECORTAR" in texto
    assert "FIN_INFORME_NO_RECORTAR" in texto
    assert "problemas completos" in texto
    for i in range(1, 13):
        assert f"TIENDA {i}" in texto

    partes = enviar_telegram.partir_mensaje(texto)
    assert len(partes) > 1
    assert all(len(p) <= enviar_telegram.TELEGRAM_MAX for p in partes)
    unido = "\n".join(partes)
    for marca in ("FIN_COTO_NO_RECORTAR", "FIN_INFORME_NO_RECORTAR",
                  "problemas completos"):
        assert marca in unido

    enviados = []
    original = enviar_telegram._enviar_parte
    try:
        enviar_telegram._enviar_parte = lambda token, chat, parte: (
            enviados.append(parte) or (True, {"ok": True}))
        ok, detalle = enviar_telegram.enviar("TOKEN_FICTICIO", "CHAT", texto)
    finally:
        enviar_telegram._enviar_parte = original
    assert ok and len(enviados) > 1
    assert all(len(p) < 4096 for p in enviados)
    assert "Parte 1/" in enviados[0]
    assert any("FIN_COTO_NO_RECORTAR" in p for p in enviados)
    assert any("FIN_INFORME_NO_RECORTAR" in p for p in enviados)
    print("PRUEBA_ROTURAS_TELEGRAM_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
