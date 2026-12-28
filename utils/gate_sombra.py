"""Gate de calidad para una tienda en sombra (Fase 2).

Lee un candidato aislado (datos con supers/precios solo de esa tienda), valida
cobertura, EAN, nombres, precios, links y fecha, y escribe un reporte.
No toca la base pública ni publica nada: es el control previo a promover.

    python -u utils/gate_sombra.py --tienda fravega
    python -u utils/gate_sombra.py --tienda fravega --datos sombra/fravega/datos.json
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import math
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

from tiendas import cargar_config, tienda_por_id

BASE = Path(__file__).resolve().parent.parent
LOGS = BASE / "logs" / "sombra"
EAN_RE = re.compile(r"^\d{8,14}$")


def ean_valido(ean) -> bool:
    """Misma regla que db/load.py: 8/12/13/14 digitos, sin ISBN 978/979."""
    s = str(ean or "").strip()
    if not s.isdigit() or len(s) not in (8, 12, 13, 14):
        return False
    return not (978 <= int(s[:3]) <= 979)


def _leer_json(ruta: Path) -> dict:
    if ruta.suffix == ".gz":
        with gzip.open(ruta, "rt", encoding="utf-8") as fh:
            return json.load(fh)
    return json.loads(ruta.read_text(encoding="utf-8"))


def _ratio(a: float, b: float) -> float:
    return round(a / b, 4) if b else 0.0


def validar(datos: dict, sid: str, cfg: dict) -> dict:
    u = dict(cfg.get("sombra") or {})
    if isinstance(cfg.get("tiendas"), list):
        tcfg = next((t for t in cfg["tiendas"] if str(t.get("id")) == sid), {})
    else:
        tcfg = cfg
    politica_ean = str(tcfg.get("politica_ean") or "todos")
    problemas: list[str] = []
    supers = datos.get("supers") or []
    ids = []
    for s in supers:
        ids.append(str(s if isinstance(s, str) else (s.get("id") or "")))
    if sid not in ids:
        problemas.append("la tienda no esta en supers")

    precios = datos.get("precios") or {}
    productos = {}
    for p in datos.get("productos") or []:
        if isinstance(p, dict) and p.get("ean"):
            productos[str(p.get("ean"))] = p
    ofertas = {}
    otras_supers = [x for x in ids if x and x != sid]
    otras_ofertas = 0
    for ean, ofs in precios.items():
        if not isinstance(ofs, dict):
            continue
        for key, value in ofs.items():
            if str(key) == sid:
                if isinstance(value, dict):
                    ofertas[str(ean)] = value
            elif value is not None and str(key) != sid:
                otras_ofertas += 1
    if otras_supers or otras_ofertas:
        problemas.append(
            "candidato no aislado: incluye otras tiendas"
            f" (supers={otras_supers[:5]}, ofertas_otras={otras_ofertas})"
        )

    ofertas_raw = dict(ofertas)
    if politica_ean == "solo_validos":
        ofertas = {ean: v for ean, v in ofertas.items() if ean_valido(ean)}

    max_precio = float(u.get("max_precio") or 2_000_000)
    con_stock = 0
    ean_ok = 0
    nombres_ok = 0
    nombres_eval = 0
    precios_eval = 0
    precios_ok = 0
    links_eval = 0
    links_ok = 0
    muestras_mal_precio = []
    for ean, v in ofertas.items():
        if ean_valido(ean):
            ean_ok += 1
        if not v.get("available"):
            continue
        con_stock += 1
        precio = v.get("price")
        precios_eval += 1
        valido = (isinstance(precio, (int, float)) and not isinstance(precio, bool)
                  and math.isfinite(precio) and 0 < precio <= max_precio)
        if valido:
            precios_ok += 1
        elif len(muestras_mal_precio) < 5:
            muestras_mal_precio.append({"ean": ean, "price": precio})
        links_eval += 1
        if str(v.get("link") or "").strip():
            links_ok += 1
        nombres_eval += 1
        p = productos.get(ean) or {}
        nombre = str(p.get("name") or "").strip()
        if nombre and nombre != "Sin nombre":
            nombres_ok += 1

    fecha_txt = ((datos.get("actualizacion") or {}).get(sid) or {}).get("fecha") or datos.get("fecha_datos")
    antiguedad = None
    try:
        f = date.fromisoformat(str(fecha_txt)[:10])
        antiguedad = (date.today() - f).days
        if antiguedad > int(u.get("max_antiguedad_dias", 3)):
            problemas.append(f"fecha vieja: {antiguedad} dias (max {u.get('max_antiguedad_dias', 3)})")
        if antiguedad < -1:
            problemas.append(f"fecha futura: {antiguedad} dias")
    except Exception:
        problemas.append(f"fecha invalida: {fecha_txt!r}")

    m = {
        "productos": con_stock,
        "ofertas": len(ofertas),
        "politica_ean": politica_ean,
        "ofertas_raw": len(ofertas_raw),
        "ean_validos_raw": _ratio(sum(1 for e in ofertas_raw if ean_valido(e)), len(ofertas_raw)),
        "filtradas_fuera": len(ofertas_raw) - len(ofertas),
        "ean_validos": _ratio(ean_ok, len(ofertas)),
        "nombres": _ratio(nombres_ok, nombres_eval),
        "links": _ratio(links_ok, links_eval),
        "precios_validos": _ratio(precios_ok, precios_eval),
        "fecha": fecha_txt,
        "antiguedad_dias": antiguedad,
        "otras_tiendas": len(otras_supers) + otras_ofertas,
        "muestras_mal_precio": muestras_mal_precio,
    }
    if con_stock < int(u.get("min_productos", 500)):
        problemas.append(f"productos {con_stock} < {u.get('min_productos', 500)}")
    if len(ofertas) < int(u.get("min_ofertas", 500)):
        problemas.append(f"ofertas {len(ofertas)} < {u.get('min_ofertas', 500)}")
    for clave, etiqueta in (("ean_validos", "EAN validos"), ("nombres", "nombres"),
                            ("links", "links"), ("precios_validos", "precios validos")):
        if m[clave] < float(u.get(f"min_{clave}", 0)):
            problemas.append(f"{etiqueta} {m[clave]} < {u.get(f'min_{clave}')}")
    return {"ok": not problemas, "tienda": sid, "metricas": m,
            "umbrales": u, "problemas": problemas}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tienda", required=True)
    ap.add_argument("--datos")
    ap.add_argument("--salida", help="reporte JSON (por defecto logs/sombra/<tienda>-...json)")
    a = ap.parse_args()
    try:
        cfg = cargar_config()
        tienda_por_id(a.tienda)
    except KeyError as e:
        print(e, file=sys.stderr)
        return 2
    if a.datos:
        ruta = Path(a.datos)
    else:
        carpeta = BASE / "sombra" / a.tienda
        ruta = (carpeta / "datos.json.gz") if (carpeta / "datos.json.gz").exists() else (carpeta / "datos.json")
    if not ruta.exists():
        print(f"no existe el candidato: {ruta}", file=sys.stderr)
        return 2
    crudo = ruta.read_bytes()
    try:
        datos = _leer_json(ruta)
    except Exception as e:
        print(f"candidato JSON invalido: {e}", file=sys.stderr)
        return 2
    res = validar(datos, a.tienda, cfg)
    res["modo_actual"] = str(tienda_por_id(a.tienda).get("modo") or "publicado")
    res["fecha_control"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    res["datos"] = {"archivo": str(ruta), "bytes": len(crudo), "sha256": hashlib.sha256(crudo).hexdigest()}
    if a.salida:
        salida = Path(a.salida)
    else:
        LOGS.mkdir(parents=True, exist_ok=True)
        salida = LOGS / f"{a.tienda}-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json"
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": res["ok"], "tienda": a.tienda, "metricas": res["metricas"],
                      "problemas": res["problemas"], "reporte": str(salida)}, ensure_ascii=False))
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
