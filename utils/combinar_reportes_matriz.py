"""Arma el diagnostico `cadena_*.json` desde los reportes de la matriz Actions.

Los jobs de scraping dejan `logs/tiendas/<sid>-*.json`. El job publicador los
baja y llama a este script antes de `resumen_final.py`. Tambien incorpora los
codigos de `logs/matriz-{carga,informe,visor}.rc` si existen.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from tiendas import cargar_tiendas

BASE = Path(__file__).resolve().parent.parent
LOGS = BASE / "logs"
REPORTES = LOGS / "tiendas"


def main() -> int:
    ultimos = {}
    if REPORTES.exists():
        for p in sorted(REPORTES.glob("*.json"), key=lambda x: x.stat().st_mtime):
            if p.name.startswith("matriz-"):
                continue
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            sid = str(d.get("tienda") or "")
            if sid:
                ultimos[sid] = d
    etapas = []
    for t in cargar_tiendas():
        sid = str(t.get("id"))
        if not t.get("activo", True) or (t.get("modo") or "publicado") != "publicado":
            continue
        r = ultimos.get(sid)
        if r is None:
            etapas.append({"nombre": sid, "ok": False, "duracion_s": 0, "codigo": None,
                           "ultimo_error": "sin reporte de la tienda"})
            continue
        segundos = sum(float(x.get("segundos") or 0) for x in (r.get("pasos") or []))
        rotos = [str(x.get("script")) for x in (r.get("pasos") or []) if x.get("rc") != 0]
        etapas.append({"nombre": sid, "ok": bool(r.get("ok")), "duracion_s": round(segundos, 1),
                       "codigo": 0 if r.get("ok") else 1,
                       "ultimo_error": ", ".join(rotos)[:300]})
    for nombre, archivo in (("carga", "matriz-carga.rc"),
                            ("informe", "matriz-informe.rc"),
                            ("visor", "matriz-visor.rc")):
        p = LOGS / archivo
        if not p.exists():
            continue
        try:
            rc = int(p.read_text(encoding="utf-8").strip() or "1")
        except Exception:
            rc = 1
        etapas.append({"nombre": nombre, "ok": rc == 0, "duracion_s": 0, "codigo": rc,
                       "ultimo_error": "" if rc == 0 else f"codigo {rc}"})
    diag = {"fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"), "etapas": etapas}
    LOGS.mkdir(parents=True, exist_ok=True)
    salida = LOGS / ("cadena_" + datetime.now().strftime("%Y%m%d_%H%M%S") + ".json")
    salida.write_text(json.dumps(diag, ensure_ascii=False, indent=1), encoding="utf-8")
    print("[matriz] diagnostico combinado:", salida.name, "etapas", len(etapas))
    for e in etapas:
        print(f"  {'OK   ' if e['ok'] else 'FALLO'} {e['nombre']:18} {e['duracion_s']:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
