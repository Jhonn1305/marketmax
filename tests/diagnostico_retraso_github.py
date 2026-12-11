"""Diagnostico: ¿cuanto tarda el listado de GitHub en mostrar una corrida nueva?

La ventana cerraba leyendo el listado y viendo la corrida de AYER ya terminada,
porque la de hoy todavia no figuraba. Esto mide esa ventana de ceguera.
"""
import json
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone

REPO = "Jhonn1305/marketmax"
WF = 447551753


def tok():
    r = subprocess.run([r"D:\Git\cmd\git.exe", "credential", "fill"],
                       input="protocol=https\nhost=github.com\n",
                       capture_output=True, text=True)
    return [l.split("=", 1)[1] for l in r.stdout.splitlines()
            if l.startswith("password=")][0]


def lista(t):
    q = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/actions/workflows/{WF}/runs?per_page=5",
        headers={"Authorization": "Bearer " + t})
    d = json.load(urllib.request.urlopen(q))
    return [(x["run_number"], x["created_at"], x["status"]) for x in d["workflow_runs"]]


t = tok()
print("antes del disparo:", lista(t)[0])
q = urllib.request.Request(
    f"https://api.github.com/repos/{REPO}/actions/workflows/{WF}/dispatches",
    data=json.dumps({"ref": "master"}).encode(), method="POST",
    headers={"Authorization": "Bearer " + t, "Accept": "application/vnd.github+json",
             "Content-Type": "application/json"})
urllib.request.urlopen(q)
t0 = time.time()
print(f"disparo enviado {datetime.now(timezone.utc):%H:%M:%S}")
anterior = lista(t)[0][0]
while time.time() - t0 < 120:
    n, creada, est = lista(t)[0]
    late = time.time() - t0
    if n != anterior:
        print(f"+{late:5.1f}s ya aparece #{n} ({est}) creada {creada}")
        break
    print(f"+{late:5.1f}s el listado AUN muestra #{n} ({est})")
    time.sleep(2)
else:
    print("[FALLA] no aparecio en 120 s")
