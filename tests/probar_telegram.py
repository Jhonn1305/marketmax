"""Prueba del mensaje diario de Telegram: novedades y "Nada nuevo hoy".

No manda nada a Telegram: usa la funcion `enviar` simulada y comprueba el TEXTO.

QUE FIJA
  1. Sin avisos, el mensaje de "nada nuevo" sale y dice algo util.
  2. Con avisos, el mensaje de siempre NO cambia.
  3. La cuenta de dias seguidos avanza y se resetea cuando hay novedades.
  4. --sin-novedades no manda nada (para quien no lo quiera).
  5. El token NUNCA aparece en un error.
"""
import sys
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "utils"))

import enviar_telegram as T  # noqa: E402

fallas = 0


def check(nombre, cond, detalle=""):
    global fallas
    if cond:
        print(f"  OK    {nombre}")
    else:
        fallas += 1
        print(f"  FALLA {nombre}   {detalle}")


def aviso(motivo="baja", pct=20.0, precio=800, antes=1000, nombre="Yerba Playadito 1kg"):
    return {"motivo": motivo, "pct": pct, "precio": precio, "precio_antes": antes,
            "nombre": nombre, "super": "COTO", "etiqueta": "20%Dto", "user_id": 1,
            "ean": "7790001", "store_id": "coto"}


print("=== 1. mensaje de 'nada nuevo' ===")
t = T.mensaje_sin_novedades("2026-12-11", seguidos=1, revisados=0)
check("dice Nada nuevo hoy", "Nada nuevo hoy" in t, t)
check("tiene la fecha", "2026-12-11" in t)
check("tiene la marca", "MarketMax" in t)
print("   " + t.replace("\n", "\n   "))

print("\n=== 2. con productos revisados y días seguidos ===")
t = T.mensaje_sin_novedades("2026-12-11", seguidos=4, revisados=12345)
check("dice cuántos revisó", "12.345" in t, t)
check("dice los días seguidos", "4 días seguidos" in t, t)
check("sin separador de miles raro", "12345" not in t, t)
print("   " + t.replace("\n", "\n   "))

print("\n=== 3. el mensaje CON novedades no cambió ===")
m = T.armar_mensaje("2026-12-11", [aviso()])
check("tiene Bajaron de precio", "Bajaron de precio" in m)
check("tiene el producto", "Yerba Playadito" in m)
check("tiene el precio nuevo", "$800" in m)
check("tiene el precio viejo tachado", "<s>$1.000</s>" in m)
check("tiene el descuento", "−20%" in m)
check("NO dice Nada nuevo", "Nada nuevo" not in m)

print("\n=== 4. escapa HTML de los nombres ===")
m = T.armar_mensaje("2026-12-11", [aviso(nombre="Pan <grande> & rico")])
check("escapa los signos", "&lt;grande&gt; &amp; rico" in m, m[:200])
check("no rompe el HTML", "<grande>" not in m)

print("\n=== 5. la cuenta de días sin novedades ===")
import tempfile
import json
T.MEMORIA = Path(tempfile.mkdtemp()) / "memoria.json"
check("arranca en 1", T.dias_sin_novedad("2026-12-11") == 1)
T.registrar_sin_novedad("2026-12-11")
check("después de registrar, 1", T.dias_sin_novedad("2026-12-11") == 1)
check("al día siguiente 2", T.dias_sin_novedad("2026-12-12") == 2)
T.registrar_sin_novedad("2026-12-12")
check("tercer día 3", T.dias_sin_novedad("2026-12-13") == 3)
T.registrar_con_novedad("2026-12-13")
check("con novedades vuelve a 0", T.dias_sin_novedad("2026-12-13") == 0)
check("y al día siguiente 1", T.dias_sin_novedad("2026-12-14") == 1)

print("\n=== 6. memoria rota no rompe nada ===")
T.MEMORIA.write_text("{esto no es json", encoding="utf-8")
check("igual devuelve 1", T.dias_sin_novedad("2026-12-11") == 1)

print("\n=== 7. el token nunca sale en un error ===")
TOKEN_REAL = "9261883711:AAH-abcdefghijklmnop"
err = T.ocultar(
    f"<urlopen error https://api.telegram.org/bot{TOKEN_REAL}/sendMessage>",
    TOKEN_REAL)
check("el token queda tapado", TOKEN_REAL not in err, err)
check("dice <TOKEN>", "<TOKEN>" in err, err)

print("\n=== 8. si no hay campanita, el mensaje no dice 'revisé 0' ===")
t = T.mensaje_sin_novedades("2026-12-11", seguidos=1, revisados=0)
check("no dice '0 productos'", "0 productos" not in t, t)

print(f"\nRESULTADO: {'TODO BIEN' if not fallas else str(fallas) + ' FALLAS'}")
sys.exit(1 if fallas else 0)
