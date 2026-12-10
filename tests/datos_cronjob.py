"""Imprime los datos EXACTOS para cron-job.org, con el token ya resuelto."""
import json
import subprocess
import urllib.request

REPO = "Jhonn1305/marketmax"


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
wfs = api(f"/repos/{REPO}/actions/workflows", tok)["workflows"]
wf = next(w for w in wfs if w["path"].endswith("actualizar.yml"))

print("=" * 72)
print("  COPIAR Y PEGAR EN cron-job.org")
print("=" * 72)
print()
print(f"PESTAÑA 'Create cronjob'")
print(f"  Título:   MarketMax actualizacion diaria")
print(f"  URL:      https://api.github.com/repos/{REPO}/actions/workflows/{wf['id']}/dispatches")
print(f"  Horario:  Every day at  11:17   (zona horaria UTC)")
print()
print(f"PESTAÑA 'Advanced'")
print(f"  Request method:  POST")
print()
print(f"  Headers (4):")
print(f"    Accept                  application/vnd.github+json")
print(f"    Authorization           Bearer {tok}")
print(f"    Content-Type            application/json")
print(f"    X-GitHub-Api-Version    2022-11-28")
print()
print(f"  Request body:")
print(f'    {{"ref":"master"}}')
print()
print("=" * 72)
print(f"  ID del workflow: {wf['id']}")
print(f"  Token: {len(tok)} caracteres")
print("=" * 72)
