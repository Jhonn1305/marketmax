"""tunel_atomo.py — levanta el túnel público hacia el proxy de Átomo, solo.

POR QUE ESTE SCRIPT
El *quick tunnel* de Cloudflare da una URL NUEVA cada vez que arranca
(`algo-algo-algo.trycloudflare.com`). Si la URL vive escrita a mano en un
secreto de GitHub, hay que actualizarla cada vez que la PC se reinicia: eso es
justo lo que se olvida y hace que el proxy "deje de andar" sin motivo.

Este script hace el ciclo completo:
  1. Se asegura de que el proxy de Átomo esté escuchando (lo levanta si no).
  2. Levanta cloudflared apuntando al proxy.
  3. Lee la URL nueva del endpoint de métricas de cloudflared.
  4. La guarda en `logs/tunel_atomo_url.txt` (para leerla a mano).
  5. La sube a GitHub como secretos `ATOMO_PROXY_URL` y `ATOMO_PROXY_TOKEN`.

Así, cada vez que la PC arranca, la URL de GitHub queda al día sola.

Uso:
    python utils\\tunel_atomo.py              # levanta y publica la URL
    python utils\\tunel_atomo.py --estado      # muestra que hay ahora
    python utils\\tunel_atomo.py --solo-local  # levanta sin tocar GitHub
    python utils\\tunel_atomo.py --bajar       # corta el túnel

OJO: cloudflared limita los quick tunnels sin cuenta (dio 429 el 10/12). Si
falla, el script lo dice y NO rompe nada: el workflow sigue con Átomo directo.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
LOGS = BASE / "logs"
URL_FILE = LOGS / "tunel_atomo_url.txt"
PROXY_PUERTO = 8099
METRICAS = "127.0.0.1:20243"
REPO = "Jhonn1305/marketmax"

CF = r"C:\Program Files (x86)\cloudflared\cloudflared.exe"
PY = sys.executable
LOG_CF = LOGS / "cf-atomo"


def leer_url():
    if not URL_FILE.exists():
        return None
    u = URL_FILE.read_text(encoding="utf-8").strip()
    return u or None


def metricas(ruta="/quicktunnel", host=METRICAS):
    """Le pregunta a cloudflared la URL publicada."""
    try:
        with urllib.request.urlopen(f"http://{host}{ruta}", timeout=8) as r:
            return json.load(r)
    except Exception:  # noqa: BLE001
        return None


def cloudflared_vivo():
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq cloudflared.exe", "/NH"],
                       capture_output=True, text=True, timeout=30)
    return "cloudflared.exe" in (r.stdout or "")


def proxy_vivo():
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(3)
    try:
        return s.connect_ex(("127.0.0.1", PROXY_PUERTO)) == 0
    finally:
        s.close()


def levantar_proxy():
    if proxy_vivo():
        print(f"  proxy: ya escucha en {PROXY_PUERTO}")
        return True
    print(f"  proxy: no escuchaba, lo levanto en {PROXY_PUERTO}")
    LOGS.mkdir(exist_ok=True)
    subprocess.Popen([PY, "-X", "utf8", str(BASE / "utils" / "proxy_atomo.py")],
                     cwd=str(BASE),
                     stdout=open(LOGS / "proxy_atomo_stdout.log", "a",
                                 encoding="utf-8"),
                     stderr=subprocess.STDOUT,
                     creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    for _ in range(20):
        time.sleep(0.5)
        if proxy_vivo():
            return True
    print("  [ERROR] el proxy no arranco")
    return False


def levantar_tunel():
    """Levanta cloudflared y espera la URL. Devuelve la URL o None."""
    if cloudflared_vivo():
        d = metricas()
        if d and d.get("hostname"):
            u = f"https://{d['hostname']}"
            print(f"  túnel: ya estaba arriba ({u})")
            return u
        # Proceso viejo y sordo: hay que matarlo.
        subprocess.run(["taskkill", "/F", "/IM", "cloudflared.exe"],
                       capture_output=True, timeout=30)
        time.sleep(2)

    print("  túnel: levantando cloudflared...")
    LOGS.mkdir(exist_ok=True)
    out = open(str(LOG_CF) + ".out", "a", encoding="utf-8")
    err = open(str(LOG_CF) + ".err", "a", encoding="utf-8")
    subprocess.Popen(
        [CF, "tunnel", "--url", f"http://127.0.0.1:{PROXY_PUERTO}",
         "--no-autoupdate", "--metrics", METRICAS],
        stdout=out, stderr=err,
        creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)

    t0 = time.time()
    ultimo = None
    while time.time() - t0 < 90:
        d = metricas()
        if d and d.get("hostname"):
            return f"https://{d['hostname']}"
        time.sleep(2)
        # Leer el motivo del error para no esperar 90 s en vano.
        try:
            txt = Path(str(LOG_CF) + ".err").read_text(encoding="utf-8",
                                                       errors="replace")
            if "429" in txt:
                print("  [ERROR] Cloudflare respondio 429: los quick tunnels"
                      " sin cuenta estan limitados hoy.")
                return None
        except OSError:
            pass
    print("  [ERROR] cloudflared no publico la URL en 90 s")
    return None


def token():
    r = subprocess.run([r"D:\Git\cmd\git.exe", "credential", "fill"],
                       input="protocol=https\nhost=github.com\n",
                       capture_output=True, text=True, timeout=30)
    for ln in (r.stdout or "").splitlines():
        if ln.startswith("password="):
            return ln.split("=", 1)[1]
    return None


def token_proxy():
    p = LOGS / "proxy_atomo_token.txt"
    return p.read_text(encoding="utf-8").strip() if p.exists() else ""


def subir_secreto(tok, nombre, valor):
    """Cifra con sealed box y lo sube como secreto del repo."""
    from nacl import public
    import nacl.encoding
    import base64

    def api(ruta, metodo="GET", cuerpo=None):
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        req = urllib.request.Request(f"https://api.github.com{ruta}", data=datos,
                                     method=metodo)
        req.add_header("Authorization", "Bearer " + tok)
        req.add_header("Accept", "application/vnd.github+json")
        if datos:
            req.add_header("Content-Type", "application/json")
        with urllib.request.urlopen(req, timeout=40) as r:
            t = r.read()
            return json.loads(t) if t else None

    pk = api(f"/repos/{REPO}/actions/secrets/public-key")
    caja = public.SealedBox(public.PublicKey(pk["key"].encode(),
                                             nacl.encoding.Base64Encoder))
    cifrado = base64.b64encode(caja.encrypt(valor.encode())).decode()
    api(f"/repos/{REPO}/actions/secrets/{nombre}", "PUT",
        {"encrypted_value": cifrado, "key_id": pk["key_id"]})
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--estado", action="store_true")
    ap.add_argument("--solo-local", action="store_true")
    ap.add_argument("--bajar", action="store_true")
    a = ap.parse_args()

    if a.bajar:
        subprocess.run(["taskkill", "/F", "/IM", "cloudflared.exe"],
                       capture_output=True, timeout=30)
        print("túnel cortado")
        return 0

    if a.estado:
        u = leer_url()
        print(f"proxy   : {'escuchando' if proxy_vivo() else 'APAGADO'}"
              f" (puerto {PROXY_PUERTO})")
        print(f"cloudflar: {'corriendo' if cloudflared_vivo() else 'apagado'}")
        print(f"URL     : {u or '(ninguna)'}")
        d = metricas()
        if d and d.get("hostname"):
            print(f"viva    : https://{d['hostname']}")
        return 0

    print("levantando el túnel de Átomo...")
    if not levantar_proxy():
        return 1
    url = levantar_tunel()
    if not url:
        return 1

    LOGS.mkdir(exist_ok=True)
    URL_FILE.write_text(url, encoding="utf-8")
    print(f"  URL pública: {url}")

    if a.solo_local:
        print("  (--solo-local: no se toco GitHub)")
        return 0

    tok = token()
    if not tok:
        print("  [AVISO] sin credencial de git: la URL quedo solo local")
        return 0
    try:
        subir_secreto(tok, "ATOMO_PROXY_URL", url)
        print("  [OK] secreto ATOMO_PROXY_URL actualizado en GitHub")
        tk = token_proxy()
        if tk:
            subir_secreto(tok, "ATOMO_PROXY_TOKEN", tk)
            print("  [OK] secreto ATOMO_PROXY_TOKEN actualizado en GitHub")
    except Exception as e:  # noqa: BLE001
        print(f"  [AVISO] no se pudieron subir los secretos: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
