"""Arma un directorio 'release' listo para deployar en Koyeb.

Estructura:
  release/
    Dockerfile
    .dockerignore
    app/                 server.js, package.json, public/
    db/marketmax.db      base ya cargada
    VEA/config.json
"""
import json
import shutil
from pathlib import Path

SRC = Path(r"D:\Escritorio\MARKETMAX")
OUT = Path(r"D:\Documentos\deepseek-harness\default-workspace\release")

# Lo que NO tiene que viajar al contenedor
SKIP_SUFFIX = (".bak", ".log", ".tmp")


def copy_file(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir(parents=True)

    # --- app (server + frontend) ---
    app = SRC / "app"
    copy_file(app / "server.js", OUT / "app" / "server.js")
    copy_file(app / "package.json", OUT / "app" / "package.json")
    if (app / "package-lock.json").exists():
        copy_file(app / "package-lock.json", OUT / "app" / "package-lock.json")
    for f in (app / "public").rglob("*"):
        if f.is_file() and not f.name.endswith(SKIP_SUFFIX):
            copy_file(f, OUT / "app" / "public" / f.relative_to(app / "public"))

    # --- base de datos ya cargada ---
    copy_file(SRC / "db" / "marketmax.db", OUT / "db" / "marketmax.db")

    # --- config en VEA/ (los scrapers buscan config.json subiendo directorios) ---
    if (SRC / "config.json").exists():
        copy_file(SRC / "config.json", OUT / "VEA" / "config.json")

    # --- restart on-demand ---
    copy_file(Path(r"D:\Documentos\deepseek-harness\default-workspace\update.sh"), OUT / "update.sh")

    # --- Dockerfile + .dockerignore ---
    copy_file(Path(r"D:\Documentos\deepseek-harness\default-workspace\Dockerfile"), OUT / "Dockerfile")
    copy_file(Path(r"D:\Documentos\deepseek-harness\default-workspace\.dockerignore"), OUT / ".dockerignore")

    total = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file())
    print(f"[OK] release armado en {OUT}")
    for f in sorted(OUT.rglob("*")):
        if f.is_file():
            print(f"   {f.relative_to(OUT)}  {f.stat().st_size} bytes")
    print(f"   total: {total / 1024 / 1024:.1f} MB")


if __name__ == "__main__":
    main()
