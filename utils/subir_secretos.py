"""subir_secretos.py — carga los secretos de Telegram en GitHub Actions.

POR QUE EXISTE
Las etapas 6 y 7 del workflow (avisos por Telegram y control de roturas)
necesitan TELEGRAM_TOKEN y TELEGRAM_CHAT_ID. Sin ellos dicen `[SALTEADO]` y no
mandan nada: la actualización funciona, pero nadie se entera de las bajas.

COMO FUNCIONA
La API de GitHub cifra los secretos con **libsodium sealed box**: se pide la
clave publica del repo, se cifra el valor con ella y se manda el resultado en
base64. Asi el valor viaja cifrado y nunca vuelve a salir de GitHub.

Los valores se leen de `config.txt`, que ya los tiene y NO va al repo.

Uso:
    python utils\\subir_secretos.py             # sube los 3
    python utils\\subir_secretos.py --listar    # solo muestra cuales hay

Necesita: `pip install pynacl`
"""
import argparse
import base64
import json
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
CONFIG = BASE / "config.txt"
REPO = "Jhonn1305/marketmax"

# nombre del secreto en GitHub -> clave en config.txt
SECRETOS = {
    "TELEGRAM_TOKEN": "TELEGRAM_TOKEN",
    "TELEGRAM_CHAT_ID": "TELEGRAM_CHAT_ID",
    "TELEGRAM_BOT": "TELEGRAM_BOT",
}


def token():
    r = subprocess.run([r"D:\Git\cmd\git.exe", "credential", "fill"],
                       input="protocol=https\nhost=github.com\n",
                       capture_output=True, text=True, timeout=30)
    for ln in (r.stdout or "").splitlines():
        if ln.startswith("password="):
            return ln.split("=", 1)[1]
    return None


def leer_config():
    if not CONFIG.exists():
        return {}
    datos = {}
    for linea in CONFIG.read_text(encoding="utf-8", errors="replace").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        k, v = linea.split("=", 1)
        datos[k.strip()] = v.strip()
    return datos


def api(ruta, tok, metodo="GET", cuerpo=None):
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(f"https://api.github.com{ruta}", data=datos,
                                 method=metodo)
    req.add_header("Authorization", "Bearer " + tok)
    req.add_header("Accept", "application/vnd.github+json")
    if datos:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=40) as r:
            t = r.read()
            return r.status, (json.loads(t) if t else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:300]


def cifrar(valor, clave_publica_b64):
    """Cifra con sealed box (libsodium), que es lo que espera GitHub."""
    from nacl import public
    import nacl.encoding

    pk = public.PublicKey(clave_publica_b64.encode(), nacl.encoding.Base64Encoder)
    caja = public.SealedBox(pk)
    return base64.b64encode(caja.encrypt(valor.encode("utf-8"))).decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--listar", action="store_true", help="solo listar los secretos")
    a = ap.parse_args()

    tok = token()
    if not tok:
        print("[ERROR] no hay credencial guardada de git para github.com")
        return 1

    if a.listar:
        st, d = api(f"/repos/{REPO}/actions/secrets", tok)
        if st != 200:
            print(f"[ERROR] {st}: {d}")
            return 1
        print(f"secretos en {REPO}: {d.get('total_count')}")
        for s in d.get("secrets", []):
            print(f"  {s['name']:24} actualizado {s['updated_at']}")
        return 0

    cfg = leer_config()
    if not cfg:
        print(f"[ERROR] no existe {CONFIG} o esta vacio")
        return 1

    # 1. Clave publica del repo.
    st, pk = api(f"/repos/{REPO}/actions/secrets/public-key", tok)
    if st != 200:
        print(f"[ERROR] no se pudo leer la clave publica: {st} {pk}")
        return 1
    clave, key_id = pk["key"], pk["key_id"]
    print(f"clave publica del repo: {key_id[:16]}...")

    # 2. Subir cada uno.
    subidos = 0
    for nombre, clave_cfg in SECRETOS.items():
        valor = cfg.get(clave_cfg, "")
        if not valor:
            print(f"  [SALTEADO] {nombre}: no esta en config.txt")
            continue
        cifrado = cifrar(valor, clave)
        st, d = api(f"/repos/{REPO}/actions/secrets/{nombre}", tok, "PUT",
                    {"encrypted_value": cifrado, "key_id": key_id})
        if st in (201, 204):
            # NUNCA se imprime el valor: solo cuanto mide.
            print(f"  [OK] {nombre} ({len(valor)} caracteres)")
            subidos += 1
        else:
            print(f"  [ERROR] {nombre}: HTTP {st} {d}")
            if st == 403:
                print("          al token le falta el permiso 'secrets: write'"
                      " (o 'repo' en un token clasico)")

    print(f"\n{subidos} secreto(s) subidos.")
    if subidos:
        print("\nPara comprobarlo:")
        print("  python utils\\subir_secretos.py --listar")
        print("\nLos avisos van a andar en la proxima corrida del workflow.")
    return 0 if subidos else 1


if __name__ == "__main__":
    sys.exit(main())
