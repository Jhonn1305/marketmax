"""Registro de tiendas activas (Fase 2).

Una sola lista para el manifiesto, el job scoped y el futuro alta de tiendas.
No reemplaza `stores` de la DB: solo agrega scraper/etapas y estado operativo.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CONFIG = Path(os.environ.get("MM_TIENDAS_CONFIG") or (BASE / "config" / "tiendas.json"))


def cargar_tiendas() -> list[dict]:
    d = cargar_config()
    tiendas = list(d.get("tiendas") or [])
    ids = [str(t.get("id") or "") for t in tiendas]
    if len(ids) != len(set(ids)) or any(not x for x in ids):
        raise ValueError("config/tiendas.json: ids vacios o repetidos")
    return tiendas


def cargar_config() -> dict:
    return json.loads(CONFIG.read_text(encoding="utf-8"))


def tienda_por_id(sid: str) -> dict:
    for t in cargar_tiendas():
        if str(t.get("id")) == str(sid):
            return t
    raise KeyError(f"tienda desconocida: {sid}")


def etapas_de_tienda(sid: str) -> list[str]:
    return list(tienda_por_id(sid).get("etapas") or [])
