# -*- coding: utf-8 -*-
r"""Sigue una corrida de Actions hasta que termina, e imprime el resumen."""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

GIT = r"D:\Git\cmd\git.exe"
REPO = "Jhonn1305/marketmax"
API = "https://api.github.com"


def token():
    r = subprocess.run([GIT, "credential", "fill"],
                       input="protocol=https\nhost=github.com\n\n",
                       capture_output=True, text=True, encoding="utf-8", timeout=30)
    for linea in r.stdout.splitlines():
        if linea.startswith("password="):
            return linea.split("=", 1)[1].strip()
    return None


def llamar(tok, ruta):
    req = urllib.request.Request(API + ruta, headers={
        "Authorization": f"Bearer {tok}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "MarketMax-Actions-Test",
    })
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:400]


def main():
    run_id = open("D:/Escritorio/MARKETMAX/tests/revision/_run_id.txt").read().strip()
    tok = token()
    print(f"corrida {run_id}")
    print()
    vistos = {}
    for intento in range(120):
        st, d = llamar(tok, f"/repos/{REPO}/actions/runs/{run_id}/jobs")
        if st != 200:
            print(f"error {st}: {d}")
            return 1
        jobs = d.get("jobs", [])
        for j in jobs:
            for s in j.get("steps", []):
                nombre = s.get("name")
                estado = s.get("status")
                concl = s.get("conclusion")
                clave = (nombre, estado, concl)
                if vistos.get(nombre) != clave:
                    vistos[nombre] = clave
                    icono = {"success": "OK  ", "failure": "FALLA",
                             "skipped": "salta", None: "..."}.get(concl, concl or "")
                    print(f"   [{estado:11}] {nombre:52} {icono}")
        st2, r = llamar(tok, f"/repos/{REPO}/actions/runs/{run_id}")
        if st2 == 200 and r.get("status") == "completed":
            print()
            print(f"TERMINADO: {r.get('conclusion')}")
            print(f"  duracion: {(r.get('updated_at') and r.get('run_started_at'))}")
            return 0
        time.sleep(15)
    print("sigue corriendo (se corto la espera)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
