"""¿La cookie de Jumbo todavía sirve? Versión corregida.

Las cookies se guardan como LISTA de dicts (name/value/domain...), no como dict.
Y el `vtex_session` es un JWT: se puede leer el vencimiento SIN probar la red.
"""
import base64
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, r"D:\Escritorio\MARKETMAX")
from utils.http_rapido import Sesion  # noqa: E402

BASE = Path(r"D:\Escritorio\MARKETMAX")
SESION = BASE / "JUMBO" / "jumbo_session.json"
HOST = "www.jumbo.com.ar"


def lista_cookies():
    d = json.loads(SESION.read_text(encoding="utf-8"))
    if isinstance(d, dict) and "cookies" in d:
        d = d["cookies"]
    if isinstance(d, list):
        return d
    return []


def venciamiento(valor):
    """Los JWT son header.payload.firma: el payload trae `exp` en segundos."""
    try:
        partes = valor.split(".")
        if len(partes) < 2:
            return None
        p = partes[1] + "=" * (-len(partes[1]) % 4)
        d = json.loads(base64.urlsafe_b64decode(p))
        exp = d.get("exp")
        return datetime.fromtimestamp(exp, timezone.utc) if exp else None
    except (ValueError, KeyError, TypeError):
        return None


cookies = lista_cookies()
print(f"cookies guardadas: {[c.get('name') for c in cookies]}")
sesion = next((c for c in cookies if c.get("name") == "vtex_session"), None)
if not sesion:
    print("[ERROR] no hay vtex_session")
    sys.exit(1)

vence = venciamiento(sesion["value"])
ahora = datetime.now(timezone.utc)
print(f"\nvtex_session vence: {vence}")
print(f"ahora:              {ahora:%Y-%m-%d %H:%M} UTC")
if vence:
    dias = (vence - ahora).total_seconds() / 86400
    print(f"dias restantes:     {dias:.1f}")
    print("ESTADO:", "VIGENTE" if vence > ahora else "VENCIDA")


def probar(con_sesion):
    partes = []
    if con_sesion:
        for c in cookies:
            if c.get("name") in ("vtex_session", "vtex_segment"):
                partes.append(f"{c['name']}={c['value']}")
    headers = {
        "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                       "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"),
        "Accept": "application/json",
        "Cookie": "; ".join(partes),
    }
    ses = Sesion(HOST, headers=headers, timeout=45, reintentos=2,
                 esperas=(5, 15), verboso=False)
    try:
        txt = ses.texto("/api/catalog_system/pub/products/search?sc=32&from=0&to=9&ft=leche")
        if txt is None:
            return None
        d = json.loads(txt)
        # Cuantos vienen CON stock: es lo que aporta la cookie.
        con_stock = sum(
            1 for p in d
            for it in p.get("items", [])
            for s in it.get("sellers", [])
            if (s.get("commertialOffer") or {}).get("IsAvailable")
        )
        return len(d), con_stock
    finally:
        ses.cerrar()


print("\nprobando SIN sesion...")
r1 = probar(False)
print(f"  {r1[0]} productos, {r1[1]} con stock" if r1 else "  fallo")

print("\nprobando CON la cookie guardada...")
r2 = probar(True)
print(f"  {r2[0]} productos, {r2[1]} con stock" if r2 else "  fallo")

print("\n=== conclusion ===")
if r1 and r2:
    if r1[1] == r2[1]:
        print("  la cookie NO cambia el stock: sirve igual sin ella (o vencio)")
    else:
        print(f"  la cookie SI cambia el stock: {r1[1]} -> {r2[1]}")
elif r2 and not r1:
    print("  sin cookie fallo, con cookie anduvo: HACE FALTA")
