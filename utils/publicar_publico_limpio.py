"""Genera el ZIP público con el catálogo del último Release y la página actual.

No necesita la base local. Quita perfiles, accesos y URLs privadas. Con
`--publicar`, reemplaza `marketmax-paquete.zip` en el Release de esa fecha.
"""
import argparse
import hashlib
import io
import json
import sys
import urllib.request
import zipfile
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "utils"))
import build_paquete as publicador  # noqa: E402

PRIVADAS = ("perfiles", "accesos", "alertas_worker_url",
            "telegram_ping_url", "perfil_preferido")
REPO = "Jhonn1305/marketmax"


def ultimo_release():
    req = urllib.request.Request(
        f"https://api.github.com/repos/{REPO}/releases/latest",
        headers={"User-Agent": "MarketMax-build"})
    with urllib.request.urlopen(req, timeout=30) as r:
        rel = json.load(r)
    for asset in rel.get("assets", []):
        if asset.get("name") == "marketmax-paquete.zip":
            return rel["tag_name"], asset["browser_download_url"]
    raise ValueError("el último Release no tiene marketmax-paquete.zip")


def crear_limpio(zip_original):
    with zipfile.ZipFile(io.BytesIO(zip_original)) as z:
        datos = json.loads(z.read("datos.json"))
    if not isinstance(datos, dict):
        raise ValueError("datos.json inválido")
    for k in PRIVADAS:
        datos.pop(k, None)
    pagina = (BASE / "app" / "public" / "index.html").read_bytes()
    adaptador = (BASE / "app" / "public" / "modo-local.js").read_bytes()
    version = {
        "fecha_datos": datos.get("fecha_datos"),
        "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "productos": len(datos.get("productos") or []),
        "desde_historial": datos.get("desde_historial"),
        "app_version": hashlib.sha256(pagina + adaptador).hexdigest()[:16],
    }
    salida = io.BytesIO()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("datos.json", json.dumps(datos, ensure_ascii=False, separators=(",", ":")))
        z.writestr("version.json", json.dumps(version, ensure_ascii=False, indent=1))
        z.writestr("index.html", pagina)
        z.writestr("modo-local.js", adaptador)
    return salida.getvalue(), version


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--publicar", action="store_true")
    a = ap.parse_args()
    tag, url = ultimo_release()
    print(f"catálogo de {tag}")
    with urllib.request.urlopen(urllib.request.Request(
            url, headers={"User-Agent": "MarketMax-build"}), timeout=120) as r:
        original = r.read()
    limpio, version = crear_limpio(original)
    with zipfile.ZipFile(io.BytesIO(limpio)) as z:
        datos = json.loads(z.read("datos.json"))
        presentes = [k for k in PRIVADAS if k in datos]
        if presentes or set(z.namelist()) != {"datos.json", "version.json",
                                              "index.html", "modo-local.js"}:
            raise ValueError("el ZIP público no pasó la revisión")
    publicador.DIST.mkdir(exist_ok=True)
    publicador.ZIP.write_bytes(limpio)
    print(f"zip público: {publicador.ZIP} ({len(limpio)} bytes)")
    if a.publicar:
        if not publicador.publicar(version):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
