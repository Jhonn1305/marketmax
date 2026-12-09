# -*- coding: utf-8 -*-
r"""Baja el log de una corrida de Actions y muestra las lineas relevantes."""
import json
import subprocess
import sys
import urllib.error
import urllib.request

GIT = r"D:\Git\cmd\git.exe"
REPO = "Jhonn1305/marketmax"


def token():
    r = subprocess.run([GIT, "credential", "fill"],
                       input="protocol=https\nhost=github.com\n\n",
                       capture_output=True, text=True, encoding="utf-8", timeout=30)
    for linea in r.stdout.splitlines():
        if linea.startswith("password="):
            return linea.split("=", 1)[1].strip()
    return None


def main():
    run_id = open("D:/Escritorio/MARKETMAX/tests/revision/_run_id.txt").read().strip()
    tok = token()
    url = f"https://api.github.com/repos/{REPO}/actions/runs/{run_id}/logs"
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {tok}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "mm",
    })
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            contenido = r.read()
    except urllib.error.HTTPError as e:
        print(f"error {e.code}: {e.read().decode()[:300]}")
        return 1
    except Exception as e:
        print(f"error: {e}")
        return 1

    destino = "D:/Escritorio/MARKETMAX/tests/revision/_logs.zip"
    with open(destino, "wb") as f:
        f.write(contenido)
    print(f"logs guardados: {destino} ({len(contenido):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
