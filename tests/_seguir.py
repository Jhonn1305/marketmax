"""Sigue la corrida guardada en tests/_run_id.txt y muestra los pasos."""
import io
import json
import subprocess
import sys
import time
import urllib.request
import zipfile

REPO = "Jhonn1305/marketmax"
RID = sys.argv[1] if len(sys.argv) > 1 else \
    io.open(r"D:\Escritorio\MARKETMAX\tests\_run_id.txt").read().strip()
ESPERAR = "--esperar" in sys.argv
LOGS = "--logs" in sys.argv


def token():
    r = subprocess.run([r"D:\Git\cmd\git.exe", "credential", "fill"],
                       input="protocol=https\nhost=github.com\n",
                       capture_output=True, text=True, timeout=30)
    return [l.split("=", 1)[1] for l in r.stdout.splitlines()
            if l.startswith("password=")][0]


def api(ruta, tok, crudo=False):
    req = urllib.request.Request(f"https://api.github.com{ruta}")
    req.add_header("Authorization", "Bearer " + tok)
    req.add_header("Accept", "application/vnd.github+json")
    with urllib.request.urlopen(req, timeout=60) as f:
        d = f.read()
        return d if crudo else json.loads(d)


tok = token()
print(f"corrida {RID}")

t0 = time.time()
while True:
    run = api(f"/repos/{REPO}/actions/runs/{RID}", tok)
    print(f"  [{time.time()-t0:5.0f}s] {run['status']} {run.get('conclusion') or ''}",
          flush=True)
    if run["status"] == "completed" or not ESPERAR:
        break
    if time.time() - t0 > 5400:
        print("  (corto por tiempo)")
        break
    time.sleep(25)

jobs = api(f"/repos/{REPO}/actions/runs/{RID}/jobs", tok)
for j in jobs.get("jobs", []):
    print(f"\n=== job {j['name']}: {j.get('conclusion')} ===")
    for s in j.get("steps", []):
        print(f"  {s['number']:>2}. {s['name']:52} {s.get('conclusion') or s['status']}")

if LOGS:
    print("\n" + "=" * 62)
    print("LOG (ultimas lineas de cada paso con problema)")
    print("=" * 62)
    z = zipfile.ZipFile(io.BytesIO(api(f"/repos/{REPO}/actions/runs/{RID}/logs",
                                       tok, crudo=True)))
    for nombre in sorted(z.namelist()):
        txt = z.read(nombre).decode("utf-8", "replace")
        lineas = [l.split("Z ", 1)[1] if "Z " in l[:40] else l
                  for l in txt.splitlines() if l.strip()]
        # Solo los pasos que importan: las etapas 1-8.
        if any(f"{n}_" in nombre for n in range(1, 9)):
            print(f"\n--- {nombre} ---")
            for ln in lineas[-18:]:
                print("  " + ln[:200])
