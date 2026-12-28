r"""Prueba UPCitemdb con productos de las 5 tiendas como ground truth.

- Muestra aleatoria de EANs válidos del catalogo publico.
- lookup(EAN): ¿UPCitemdb conoce ese codigo?
- search(marca + nombre): ¿lo devuelve y en que posicion?
- No manda nunca el EAN en la busqueda.
- Usa trial (sin key) o DEV si existe UPCITEMDB_KEY.

Uso:
    python tests\probar_upcitemdb_muestra.py --n 30 --sleep 11 --db <public.db>
"""
from __future__ import annotations

import argparse
import json
import os
import random
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DEFAULT_DB = BASE / "db" / "marketmax.db"
API = "https://api.upcitemdb.com/prod/"
EAN_RE = re.compile(r"^\d{8,14}$")

sys.path.insert(0, str(BASE / "utils"))
try:
    from credential_store import read_secret
except Exception:
    def read_secret(_servicio):
        return None


def resolver_key() -> tuple[str, str]:
    """Orden: entorno, archivo por variable, Windows Credential Manager."""
    v = os.environ.get("UPCITEMDB_KEY", "").strip()
    if v:
        return v, "env"
    ruta = os.environ.get("UPCITEMDB_KEY_FILE", "").strip()
    if ruta:
        try:
            v = Path(ruta).expanduser().read_text(encoding="utf-8").strip()
            if v:
                return v, "file"
        except Exception:
            pass
    try:
        v = (read_secret("upcitemdb") or "").strip()
        if v:
            return v, "credential-manager"
    except Exception:
        pass
    return "", "none"


def _ean_norm(s) -> str:
    s = re.sub(r"\D", "", str(s or ""))
    return s.zfill(14)


class Cliente:
    def __init__(self, key: str | None, pausa: float):
        self.key = (key or "").strip()
        self.base = API + ("v1" if self.key else "trial") + "/"
        self.pausa = max(0.0, pausa)
        self.ultimo = 0.0

    def _headers(self):
        h = {"User-Agent": "MarketMax-EAN-test/1.0", "Accept": "application/json"}
        if self.key:
            h.update({"user_key": self.key, "key_type": "3scale"})
        return h

    def get(self, kind: str, params: dict) -> tuple[int, dict | None, dict]:
        url = self.base + kind + "?" + urllib.parse.urlencode(params)
        intentos = 0
        while True:
            wait = self.pausa - (time.time() - self.ultimo)
            if wait > 0:
                time.sleep(wait)
            self.ultimo = time.time()
            try:
                req = urllib.request.Request(url, headers=self._headers())
                with urllib.request.urlopen(req, timeout=40) as r:
                    body = json.loads(r.read().decode("utf-8", "replace"))
                    return r.status, body, dict(r.headers)
            except urllib.error.HTTPError as e:
                body = None
                try:
                    body = json.loads(e.read().decode("utf-8", "replace"))
                except Exception:
                    pass
                if e.code == 429 and intentos < 3:
                    intentos += 1
                    espera = float(e.headers.get("Retry-After") or 0)
                    time.sleep(max(30.0, min(espera, 120.0)))
                    continue
                if e.code == 404:
                    return 404, body or {}, dict(e.headers)
                return e.code, body, dict(e.headers)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=30)
    ap.add_argument("--sleep", type=float)
    ap.add_argument("--db", default=str(DEFAULT_DB))
    ap.add_argument("--seed", type=int, default=20261228)
    ap.add_argument("--salida")
    a = ap.parse_args()
    con = sqlite3.connect(str(a.db))
    filas = con.execute(
        "SELECT p.ean,p.name,p.brand FROM products p "
        "WHERE p.ean GLOB '[0-9]*' AND length(p.ean) BETWEEN 8 AND 14 "
        "AND p.name IS NOT NULL AND p.name != '' "
        "AND EXISTS(SELECT 1 FROM store_prices sp WHERE sp.ean=p.ean "
        "AND sp.available=1 AND sp.price>0) ORDER BY p.ean"
    ).fetchall()
    con.close()
    random.Random(a.seed).shuffle(filas)
    muestra = filas[:a.n]
    key, key_source = resolver_key()
    pausa = a.sleep if a.sleep is not None else (6.5 if key else 11.0)
    cli = Cliente(key, pausa)
    print(f"[upcitemdb] {'DEV' if key else 'trial'} ({key_source}) n={len(muestra)} pausa={pausa}s", flush=True)
    salida = []
    t0 = time.time()
    for i, (ean, nombre, marca) in enumerate(muestra, 1):
        res = {"ean": ean, "name": nombre, "brand": marca or "",
               "lookup": False, "lookup_exact": False, "lookup_total": 0,
               "search_sent": False, "search_total": 0, "search_exact_rank": None,
               "search_exact": False, "search_top_title": None}
        st, body, _ = cli.get("lookup", {"upc": ean})
        body = body or {}
        res["lookup_status"] = st
        res["lookup_total"] = int(body.get("total") or 0)
        res["lookup"] = res["lookup_total"] > 0
        for it in body.get("items") or []:
            if _ean_norm(it.get("ean")) == _ean_norm(ean) or _ean_norm(it.get("upc")) == _ean_norm(ean):
                res["lookup_exact"] = True
                break
        if res["lookup"]:
            query = (str(marca or "") + " " + str(nombre or "")).strip()
            res["search_query"] = query
            res["search_sent"] = True
            st2, b2, _ = cli.get("search", {"s": query})
            b2 = b2 or {}
            res["search_status"] = st2
            items = b2.get("items") or []
            res["search_total"] = int(b2.get("total") or 0)
            res["search_top_title"] = (items[0].get("title") if items else None)
            for rank, it in enumerate(items[:10], 1):
                vals = [_ean_norm(it.get(k)) for k in ("ean", "upc", "gtin")]
                if _ean_norm(ean) in vals:
                    res["search_exact"] = True
                    res["search_exact_rank"] = rank
                    break
        salida.append(res)
        print(f"[{i}/{len(muestra)}] {ean} lookup={res['lookup']} exact={res['lookup_exact']} "
              f"search={res['search_exact']} rank={res['search_exact_rank']} "
              f"total={res['search_total']}", flush=True)
    reporte = {
        "fecha": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "modo": "DEV" if key else "trial", "key_source": key_source,
        "n": len(muestra), "seed": a.seed,
        "segundos": round(time.time() - t0, 1),
        "lookup_encontrado": sum(r["lookup"] for r in salida),
        "lookup_exacto": sum(r["lookup_exact"] for r in salida),
        "search_enviado": sum(r["search_sent"] for r in salida),
        "search_exacto": sum(r["search_exact"] for r in salida),
        "search_rank1": sum(r["search_exact_rank"] == 1 for r in salida),
        "resultados": salida,
    }
    out = Path(a.salida) if a.salida else (BASE / "logs" / "ean" / f"upcitemdb-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(reporte, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in reporte.items() if k != "resultados"}, ensure_ascii=False))
    print("reporte:", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
