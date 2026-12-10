"""Verifica el estado de la migracion: quien va a actualizar los precios.

Se corre a mano despues de deshabilitar la tarea de la PC, y cada vez que se
quiera saber "quien actualiza hoy".
"""
import json
import subprocess
import urllib.request
from datetime import datetime, timezone, timedelta

REPO = "Jhonn1305/marketmax"
MENDOZA = timezone(timedelta(hours=-3))


def token():
    r = subprocess.run([r"D:\Git\cmd\git.exe", "credential", "fill"],
                       input="protocol=https\nhost=github.com\n",
                       capture_output=True, text=True, timeout=30)
    return [l.split("=", 1)[1] for l in r.stdout.splitlines()
            if l.startswith("password=")][0]


def api(ruta, tok):
    req = urllib.request.Request(f"https://api.github.com{ruta}")
    req.add_header("Authorization", "Bearer " + tok)
    req.add_header("Accept", "application/vnd.github+json")
    with urllib.request.urlopen(req, timeout=40) as f:
        return json.load(f)


tok = token()
ahora = datetime.now(timezone.utc)
print("=" * 64)
print(f"  MARKETMAX — quien actualiza los precios")
print(f"  ahora: {ahora.astimezone(MENDOZA):%Y-%m-%d %H:%M} (Mendoza)")
print("=" * 64)

print("\n[1] Tarea de la PC")
r = subprocess.run(["powershell", "-NoProfile", "-Command",
                    "Get-ScheduledTask -TaskName 'MarketMax - Actualizar' "
                    "| Select-Object -ExpandProperty State"],
                   capture_output=True, text=True, timeout=60)
estado = (r.stdout or "").strip()
print(f"  MarketMax - Actualizar: {estado or '(no encontrada)'}")
print("  -> " + ("DESHABILITADA (bien: ya no actualiza)" if estado == "Disabled"
                 else "ACTIVA (todavia actualiza; es el respaldo)"))

print("\n[2] GitHub Actions")
d = api(f"/repos/{REPO}/actions/runs?per_page=6", tok)
print(f"  corridas totales: {d.get('total_count')}")
for x in d.get("workflow_runs", [])[:6]:
    cuando = x["created_at"].replace("T", " ")[:16]
    print(f"    #{x['run_number']:<3} {cuando} UTC  {x['name'][:26]:26} "
          f"{x.get('conclusion') or x['status']}")

print("\n[3] Datos mas recientes en el repo")
try:
    req = urllib.request.Request(
        f"https://raw.githubusercontent.com/{REPO}/master/ATOMO/"
        "atomo_catalogo_v1.jsonl", headers={"Range": "bytes=0-600"})
    with urllib.request.urlopen(req, timeout=40) as f:
        txt = f.read().decode("utf-8", "replace")
    import re
    m = re.search(r'"scraped_at":"([^"]+)"', txt)
    print(f"  atomo_catalogo (primer producto): {m.group(1) if m else '?'}")
except Exception as e:
    print(f"  no se pudo leer: {e}")

print("\n[4] horario esperado")
print("  cron-job.org -> 11:17 UTC = 08:17 Mendoza, todos los dias")
print("=" * 64)
