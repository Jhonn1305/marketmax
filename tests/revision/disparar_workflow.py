# -*- coding: utf-8 -*-
r"""Dispara el workflow `workflow_dispatch` por la API de GitHub y sigue la corrida."""
import json
import subprocess
import sys
import time
import urllib.error
import urllib.request

GIT = r"D:\Git\cmd\git.exe"
REPO = "Jhonn1305/marketmax"
WORKFLOW = "actualizar.yml"
API = "https://api.github.com"


def token():
    """Lee las credenciales que ya usa git (no se escribe en ningun archivo)."""
    r = subprocess.run(
        [GIT, "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        capture_output=True, text=True, encoding="utf-8", timeout=30)
    for linea in r.stdout.splitlines():
        if linea.startswith("password="):
            return linea.split("=", 1)[1].strip()
    return None


def llamar(tok, metodo, ruta, cuerpo=None):
    url = API + ruta
    datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
    req = urllib.request.Request(url, data=datos, method=metodo, headers={
        "Authorization": f"Bearer {tok}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "MarketMax-Actions-Test",
    })
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            crudo = r.read()
            return r.status, (json.loads(crudo) if crudo else None)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:600]


def main():
    tok = token()
    if not tok:
        print("No hay credenciales de git para github.com.")
        return 1
    print(f"token: {len(tok)} chars")

    print()
    print("=== workflow registrado? ===")
    st, d = llamar(tok, "GET", f"/repos/{REPO}/actions/workflows")
    if st != 200:
        print(f"   error {st}: {d}")
        return 1
    nombres = [w.get("path") for w in d.get("workflows", [])]
    print(f"   workflows: {nombres}")
    if not any(WORKFLOW in (n or "") for n in nombres):
        print(f"   NO aparece {WORKFLOW}")
        return 1

    print()
    print("=== disparando workflow_dispatch ===")
    st, d = llamar(tok, "POST", f"/repos/{REPO}/actions/workflows/{WORKFLOW}/dispatches",
                   {"ref": "master"})
    print(f"   HTTP {st}")
    if st not in (200, 204):
        print(f"   {d}")
        return 1
    print("   disparado. Esperando que aparezca la corrida...")

    run_id = None
    for _ in range(30):
        time.sleep(6)
        st, d = llamar(tok, "GET",
                       f"/repos/{REPO}/actions/workflows/{WORKFLOW}/runs?per_page=3")
        if st == 200 and d.get("workflow_runs"):
            r = d["workflow_runs"][0]
            run_id = r["id"]
            print(f"   corrida {run_id} | estado={r['status']} | {r['html_url']}")
            break
    if not run_id:
        print("   no aparecio la corrida")
        return 1

    print()
    print(f"Ingresar a: https://github.com/{REPO}/actions/runs/{run_id}")
    with open("D:/Escritorio/MARKETMAX/tests/revision/_run_id.txt", "w") as f:
        f.write(str(run_id))
    return 0


if __name__ == "__main__":
    sys.exit(main())
