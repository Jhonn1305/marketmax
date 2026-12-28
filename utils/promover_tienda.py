"""Promueve una tienda sombra -> publicada solo si el gate lo aprobo.

Sin `--aplicar` es dry-run. La promocion real exige:
- config actual `modo: sombra` y activa;
- ultimo reporte de `gate_sombra.py` con ok=true, misma tienda y `modo_actual`;
- hash SHA-256 del candidato igual al reportado;
- reporte fresco (<= 2 dias).

La promocion solo cambia `config/tiendas.json`; no agrega la tienda a la
cadena publica de carga (eso es una decision de integracion posterior).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from tiendas import CONFIG

BASE = Path(__file__).resolve().parent.parent
REPORTES = BASE / "logs" / "sombra"
REGISTRO = BASE / "logs" / "sombra" / "promociones.jsonl"


def _ultimo_reporte(sid: str) -> Path | None:
    if not REPORTES.exists():
        return None
    for p in reversed(sorted(REPORTES.glob(f"{sid}-*.json"), key=lambda x: x.stat().st_mtime)):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and "metricas" in d:
            return p
    return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tienda", required=True)
    ap.add_argument("--reporte")
    ap.add_argument("--aplicar", action="store_true")
    a = ap.parse_args()
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    t = next((x for x in cfg.get("tiendas") or [] if str(x.get("id")) == a.tienda), None)
    if not t:
        print(f"tienda inexistente: {a.tienda}", file=sys.stderr)
        return 2
    if (t.get("modo") or "publicado") != "sombra":
        print(f"{a.tienda} no esta en modo sombra (modo={t.get('modo')})", file=sys.stderr)
        return 3
    ruta = Path(a.reporte) if a.reporte else _ultimo_reporte(a.tienda)
    if not ruta or not ruta.exists():
        print(f"no hay reporte de gate para {a.tienda}", file=sys.stderr)
        return 2
    try:
        r = json.loads(ruta.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"reporte invalido: {e}", file=sys.stderr)
        return 2
    if not r.get("ok"):
        print("gate no aprobado: " + "; ".join(r.get("problemas") or []), file=sys.stderr)
        return 1
    if str(r.get("tienda")) != a.tienda or r.get("modo_actual") != "sombra":
        print("reporte de otra tienda/modo", file=sys.stderr)
        return 1
    datos = r.get("datos") or {}
    candidato = Path(str(datos.get("archivo") or ""))
    if not candidato.exists():
        print(f"no existe el candidato: {candidato}", file=sys.stderr)
        return 2
    if hashlib.sha256(candidato.read_bytes()).hexdigest() != datos.get("sha256"):
        print("el candidato cambio despues del gate (hash distinto)", file=sys.stderr)
        return 1
    try:
        control = datetime.fromisoformat(str(r.get("fecha_control")))
        if control.tzinfo is None:
            control = control.replace(tzinfo=timezone.utc)
        edad = (datetime.now(timezone.utc) - control).total_seconds() / 86400
        if edad > 2:
            print(f"reporte viejo: {edad:.1f} dias", file=sys.stderr)
            return 1
    except Exception:
        print("fecha_control invalida", file=sys.stderr)
        return 1
    print(json.dumps({"tienda": a.tienda, "gate": "ok", "reporte": str(ruta),
                      "candidato": str(candidato), "aplicar": a.aplicar}, ensure_ascii=False))
    if not a.aplicar:
        print("dry-run: no se modifico config/tiendas.json")
        return 0
    REPORTES.mkdir(parents=True, exist_ok=True)
    (REPORTES / f"{a.tienda}-config-anterior.json").write_text(
        json.dumps(t, ensure_ascii=False, indent=1), encoding="utf-8")
    t["modo"] = "publicado"
    tmp = CONFIG.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(CONFIG)
    with REGISTRO.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps({"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                             "tienda": a.tienda, "reporte": str(ruta),
                             "sha256": datos.get("sha256")}, ensure_ascii=False) + "\n")
    print(f"{a.tienda}: modo -> publicado (integracion de carga publica sigue siendo manual)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
