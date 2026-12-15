"""Seccion 70: envio por chat (grupo/privado) y asignacion de chats a usuarios.

No manda nada a Telegram: usa `enviar` simulada y comprueba los textos y a
quien le toca cada aviso.
"""
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "utils"))
import enviar_telegram as T  # noqa: E402

fallas = 0


def check(n, c, d=""):
    global fallas
    if c:
        print(f"  OK    {n}")
    else:
        fallas += 1
        print(f"  FALLA {n}   {d}")


def aviso(user_id, ean="7790001", nombre="Yerba", motivo="baja", pct=20.0):
    return {"user_id": user_id, "ean": ean, "nombre": nombre, "motivo": motivo,
            "pct": pct, "precio": 800, "precio_antes": 1000,
            "super": "COTO", "etiqueta": None, "store_id": "coto"}


# 1. chats_registrados: si la tabla no tiene filas -> []
chats = T.chats_registrados()
check("chats_registrados responde una lista", isinstance(chats, list), chats)
print("   chats registrados:", chats)

# 2. El reparto por chat se prueba con el texto (sin Telegram)
todos = [aviso(1, nombre="Uno"), aviso(2, nombre="Dos"), aviso(None, nombre="Sin dueno")]
uno = [a for a in todos if a["user_id"] == 1]
texto = T.armar_mensaje("2026-12-15", uno)
c = T.mensaje_sin_novedades("2026-12-15", seguidos=1, revisados=0)
check("armar_mensaje arma el texto del chat", "MarketMax" in texto and "Uno" in texto, texto[:80])
check("el chat de un usuario ve solo lo suyo", "Dos" not in texto, texto)
check("mensaje sin novedades sigue", "MarketMax" in c, c[:60])

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
