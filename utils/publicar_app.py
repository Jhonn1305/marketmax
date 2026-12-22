"""Sube el portable firmado al Release de la app y poda los EXE viejos.

Uso:
    python utils\\publicar_app.py
    python utils\\publicar_app.py --dirs "D:\\...\\dist-client" "D:\\...\\dist-developer"

Requiere dist/electron/app-update.json ya firmado por electron/publish-update.js.
El Release se ubica por su asset app-update.json, no por ser el 'latest': los
Releases diarios de datos quedan después y no llevan la app.
"""
import argparse
import hashlib
import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))
from catalogo_electron import _github  # noqa: E402
from limpiar_exes_viejos import _token, limpiar_dir, limpiar_release, permitidos  # noqa: E402

DIR = ROOT / "dist" / "electron"
MANIFIESTO = DIR / "app-update.json"


def release_app(token):
    st, releases = _github("GET", "/releases?per_page=100", token)
    if st != 200 or not isinstance(releases, list):
        raise SystemExit(f"no pude listar releases: HTTP {st}")
    for rel in releases:
        if any(a.get("name") == "app-update.json" for a in rel.get("assets") or []):
            return rel
    raise SystemExit("no encontré Release de app con app-update.json")


def subir(token, release, nombre, ruta):
    for a in release.get("assets") or []:
        if a.get("name") == nombre:
            st, _ = _github("DELETE", f"/releases/assets/{a['id']}", token)
            if st not in (200, 204):
                raise SystemExit(f"no pude borrar {nombre} viejo: HTTP {st}")
    for intento in range(1, 4):
        print("SUBIENDO", nombre, ruta.stat().st_size, flush=True)
        req = urllib.request.Request(
            f"https://uploads.github.com/repos/Jhonn1305/marketmax/releases/{release['id']}/assets?name={nombre}",
            data=ruta.read_bytes(), method="POST",
            headers={"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
                     "Content-Type": "application/octet-stream", "User-Agent": "MarketMax-release-publish"})
        try:
            with urllib.request.urlopen(req, timeout=900) as r:
                if r.status in (200, 201):
                    print("OK", nombre, flush=True)
                    return
        except Exception as e:
            print("ERROR", nombre, type(e).__name__, str(e)[:180], flush=True)
        time.sleep(5 * intento)
    raise SystemExit("fallo " + nombre)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dirs", nargs="*", default=[])
    a = ap.parse_args()
    token = _token()
    if not token:
        raise SystemExit("sin token de GitHub")
    version, nombres = permitidos()
    man = json.loads(MANIFIESTO.read_text(encoding="utf-8"))
    if str(man.get("version")) != str(version):
        raise SystemExit("app-update.json cambió mientras tanto")
    for kind in ("client", "developer"):
        asset = man["assets"][kind]
        f = DIR / asset["name"]
        if not f.exists():
            raise SystemExit(f"falta {f}")
        sha = hashlib.sha256(f.read_bytes()).hexdigest()
        if sha != asset["sha256"] or f.stat().st_size != asset["bytes"]:
            raise SystemExit(f"{f.name} no coincide con app-update.json")
    rel = release_app(token)
    print("Release de app", rel["tag_name"], "versión", version, flush=True)
    for kind in ("client", "developer"):
        nombre = man["assets"][kind]["name"]
        subir(token, rel, nombre, DIR / nombre)
    subir(token, rel, "app-update.json", MANIFIESTO)
    limpiar_release(version, nombres, False)
    for d in [DIR] + [Path(x) for x in a.dirs]:
        limpiar_dir(d, nombres, False)
    print("OK app", version, flush=True)


if __name__ == "__main__":
    main()
