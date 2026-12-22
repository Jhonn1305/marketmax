"""Limpia portables viejos, locales y del Release de la app.

La fuente de verdad es dist/electron/app-update.json: solo se conservan los
nombres de cliente y Developer que publica el manifiesto vigente.

Uso:
    python utils\\limpiar_exes_viejos.py
    python utils\\limpiar_exes_viejos.py --dry-run
    python utils\\limpiar_exes_viejos.py --dirs "D:\\ruta\\dist-client" "D:\\ruta\\dist-developer"
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "utils"))
from catalogo_electron import _github, _bajar  # noqa: E402

MANIFIESTO = ROOT / "dist" / "electron" / "app-update.json"
PORTABLE = re.compile(r"^MarketMax(?:-Developer)?-\d+\.\d+\.\d+-portable\.exe$", re.I)


def _token():
    import os
    for var in ("GITHUB_TOKEN", "GH_TOKEN"):
        if os.environ.get(var):
            return os.environ[var].strip()
    p = subprocess.run(
        [r"D:\Git\cmd\git.exe", "-C", str(ROOT), "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        capture_output=True, text=True,
    )
    return next((l.split("=", 1)[1].strip() for l in p.stdout.splitlines()
                 if l.startswith("password=")), None)


def permitidos():
    m = json.loads(MANIFIESTO.read_text(encoding="utf-8"))
    nombres = {v["name"] for v in (m.get("assets") or {}).values() if v.get("name")}
    return m.get("version"), nombres


def limpiar_dir(d, nombres, dry):
    borrados = 0
    bytes_ = 0
    if not d.exists():
        print(f"[local] no existe {d}")
        return
    for f in sorted(d.glob("*.exe")):
        if not PORTABLE.match(f.name) or f.name in nombres:
            continue
        size = f.stat().st_size
        if dry:
            print(f"[local] borraría {f.name} ({size:,} bytes)")
        else:
            f.unlink()
            print(f"[local] borrado {f.name} ({size:,} bytes)")
        borrados += 1
        bytes_ += size
    print(f"[local] {d}: {borrados} EXE viejos, {bytes_ / 1048576:.1f} MB")


def limpiar_release(version, nombres, dry):
    token = _token()
    if not token:
        print("[release] sin token; no limpio GitHub")
        return
    st, releases = _github("GET", "/releases?per_page=100", token)
    if st != 200 or not isinstance(releases, list):
        print(f"[release] no pude listar releases: HTTP {st}")
        return
    elegido = None
    for rel in releases:
        assets = {a["name"]: a for a in rel.get("assets") or []}
        if "app-update.json" not in assets:
            continue
        try:
            m = json.loads(_bajar(assets["app-update.json"]["browser_download_url"], token))
        except Exception:
            continue
        if str(m.get("version")) == str(version):
            elegido = rel
            break
    if not elegido:
        print(f"[release] no encontré Release con app-update.json versión {version}")
        return
    borrados = 0
    bytes_ = 0
    for a in list(elegido.get("assets") or []):
        if not PORTABLE.match(a["name"]) or a["name"] in nombres:
            continue
        if dry:
            print(f"[release] borraría {a['name']} ({a['size']:,} bytes)")
        else:
            st, _ = _github("DELETE", f"/releases/assets/{a['id']}", token)
            if st not in (204, 200):
                print(f"[release] ERROR borrando {a['name']}: HTTP {st}")
                continue
            print(f"[release] borrado {a['name']} ({a['size']:,} bytes)")
        borrados += 1
        bytes_ += a["size"]
    print(f"[release] {elegido['tag_name']}: {borrados} assets viejos, {bytes_ / 1048576:.1f} MB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--no-remote", action="store_true")
    ap.add_argument("--dirs", nargs="*", default=[])
    a = ap.parse_args()
    version, nombres = permitidos()
    print("versión vigente", version, "->", sorted(nombres))
    dirs = [ROOT / "dist" / "electron"] + [Path(x) for x in a.dirs]
    for d in dirs:
        limpiar_dir(d, nombres, a.dry_run)
    if not a.no_remote:
        limpiar_release(version, nombres, a.dry_run)


if __name__ == "__main__":
    main()
