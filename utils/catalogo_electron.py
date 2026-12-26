"""Catálogo incremental y liviano para las ediciones Electron.

El paquete histórico (`marketmax-paquete.zip`) sigue existiendo para la PC de
mamá y los clientes viejos. Este módulo produce, además, artefactos nuevos:

  marketmax-catalogo.zip           snapshot sin historial, para Electron
  historial-0..9.json.gz           fragmentos de historial bajo demanda
  catalogo-delta-AAAA-MM-DD.json.gz solo productos/precios que cambiaron
  catalogo-manifiesto.json         hashes, tamaños, versión y enlaces lógicos

Todo se publica en el mismo Release diario. Ningún archivo lleva perfiles,
accesos, sesiones ni contraseñas.
"""
from __future__ import annotations

import gzip
import hashlib
import io
import json
import re
import shutil
import tempfile
import urllib.error
import urllib.request
import zipfile
from datetime import date, datetime, timezone
from pathlib import Path
from build_catalogo_db import construir_db
from tiendas import cargar_tiendas

REPO = "Jhonn1305/marketmax"
VENTANAS = (1, 7, 15, 30, 60, 90)


def _compact(obj) -> bytes:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def _sha(buf: bytes) -> str:
    return hashlib.sha256(buf).hexdigest()


def _fecha_menos(fecha: str, dias: int) -> str:
    try:
        d = date.fromisoformat(str(fecha)[:10])
        return date.fromordinal(d.toordinal() - dias).isoformat()
    except Exception:
        return str(fecha)[:10]


def _caidas(producto: dict, historial_ean: dict | None, fecha: str,
            precios_ean: dict | None = None) -> tuple[dict, dict]:
    """Caída de hoy, por ventana y por super: mismo super contra su máximo.

    Devuelve (mayor_caida_por_ventana, caida_por_super_por_ventana). La vista
    histórica ya no compara el precio mínimo de una cadena contra el máximo de
    otra: cada super se compara consigo mismo.
    """
    if not historial_ean:
        return {}, {}
    actuales = {}
    for sid, v in (precios_ean or {}).items():
        try:
            if isinstance(v, dict):
                if v.get("available") in (0, False):
                    continue
                precio = v.get("price")
            else:
                precio = v
            precio = float(precio)
            if precio > 0:
                actuales[sid] = precio
        except (TypeError, ValueError):
            continue
    if not actuales:
        return {}, {}
    out = {}
    por_super = {}
    for dias in VENTANAS:
        # Mismo criterio que el servidor: 1 día es hoy contra ayer; el resto,
        # contra lo visto en los últimos N días (incluido hoy).
        if dias <= 1:
            desde = _fecha_menos(fecha, 1)
            hasta = desde
        else:
            desde = _fecha_menos(fecha, dias)
            hasta = fecha
        maximos = {}
        for f, por_sid in historial_ean.items():
            if str(f) < desde or str(f) > hasta:
                continue
            for sid, v in (por_sid or {}).items():
                try:
                    precio = float(v.get("price") if isinstance(v, dict) else v)
                except Exception:
                    continue
                if precio > maximos.get(sid, 0.0):
                    maximos[sid] = precio
        drops = {}
        for sid, actual in actuales.items():
            maximo = maximos.get(sid, 0.0)
            drops[sid] = round(1 - actual / maximo, 6) if maximo > actual else 0
        out[str(dias)] = max(drops.values()) if drops else 0
        por_super[str(dias)] = drops
    return out, por_super


def construir_snapshot(datos: dict, version_extra: dict | None = None) -> tuple[dict, dict, dict]:
    """Devuelve (datos_livianos, version_json, fragmentos_por_digito)."""
    fecha = datos.get("fecha_datos") or ""
    historial = datos.get("historial") or {}
    productos = []
    precios = datos.get("precios") or {}
    for p in datos.get("productos") or []:
        q = dict(p)
        caidas, caidas_por_super = _caidas(
            q, historial.get(str(q.get("ean"))), fecha,
            precios.get(str(q.get("ean"))) or {},
        )
        q["caidas"] = caidas
        q["caidas_por_super"] = caidas_por_super
        q["caida"] = q["caidas"].get("30", 0)
        q["image_url"] = q.get("image_url") or None
        productos.append(q)

    shards = {str(i): {} for i in range(10)}
    for ean, h in historial.items():
        d = str(ean)[0]
        if d not in shards:
            d = "0"
        shards[d][str(ean)] = h

    # Lista blanca de metadatos públicos: nunca perfiles, accesos ni sesiones.
    meta = {
        "version": 2,
        "schema": 2,
        "generado": datos.get("generado"),
        "fecha_datos": fecha,
        "desde_historial": datos.get("desde_historial"),
        "supers": datos.get("supers") or [],
        "actualizacion": datos.get("actualizacion") or {},
        "localidades": datos.get("localidades") or [],
        "sucursales": datos.get("sucursales") or {},
        "perfil_preferido": None,
    }
    material = {"productos": productos, "precios": precios, "meta": meta}
    version = fecha + "-" + _sha(_compact(material))[:10]
    livianos = dict(meta)
    livianos.update({
        "catalogo_version": version,
        "productos": productos,
        "precios": precios,
    })
    ver = dict(version_extra or {})
    ver.update({
        "fecha_datos": fecha,
        "generado": datos.get("generado"),
        "productos": len(productos),
        "desde_historial": datos.get("desde_historial"),
        "catalogo_version": version,
        "schema": 2,
    })
    return livianos, ver, {k: v for k, v in shards.items()}


def crear_delta(previo: dict, actual: dict, from_version: str, to_version: str,
                version_por_ean: dict | None = None) -> dict:
    """Delta E2: por cada EAN tocado manda el producto y su mapa de precios completo."""
    prod_prev = {str(p.get("ean")): p for p in previo.get("productos") or []}
    prod_cur = {str(p.get("ean")): p for p in actual.get("productos") or []}
    pre_prev = previo.get("precios") or {}
    pre_cur = actual.get("precios") or {}
    cambios = {}
    for ean, p in prod_cur.items():
        if prod_prev.get(ean) != p or pre_prev.get(ean) != pre_cur.get(ean):
            cambios[ean] = {"product": p, "precios": pre_cur.get(ean) or {}}
    remove = [ean for ean in prod_prev if ean not in prod_cur]
    meta = {k: v for k, v in actual.items() if k not in ("productos", "precios", "historial")}
    return {
        "schema": 2,
        "from_version": from_version,
        "to_version": to_version,
        "generado": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "set": cambios,
        "remove": remove,
        "meta": meta,
    }


def _zip_bytes(datos: dict, version: dict) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("datos.json", _compact(datos))
        z.writestr("version.json", json.dumps(version, ensure_ascii=False, indent=1).encode("utf-8"))
    return out.getvalue()


def _resumen_tiendas(datos: dict) -> list[dict]:
    """Estado y volumen por tienda para el manifiesto (Fase 2)."""
    config = {str(t.get("id")): t for t in cargar_tiendas()}
    actual = datos.get("actualizacion") or {}
    volumes: dict[str, dict] = {}
    for ofertas in (datos.get("precios") or {}).values():
        if not isinstance(ofertas, dict):
            continue
        for sid, v in ofertas.items():
            if not isinstance(v, dict):
                continue
            c = volumes.setdefault(str(sid), {"productos": 0, "ofertas": 0})
            c["ofertas"] += 1
            if v.get("available") and (v.get("price") or 0) > 0:
                c["productos"] += 1

    salida = []
    vistos = set()
    for i, s in enumerate(datos.get("supers") or []):
        sid = str(s if isinstance(s, str) else (s.get("id") or ""))
        if not sid or sid in vistos:
            continue
        vistos.add(sid)
        cfg = config.get(sid) or {}
        a = actual.get(sid) or {}
        activa = bool(cfg.get("activo", True))
        modo = str(cfg.get("modo") or "publicado")
        if modo == "sombra":
            estado = "sombra"
        elif not activa:
            estado = "pausada"
        elif a.get("al_dia"):
            estado = "ok"
        elif a:
            estado = "atrasada"
        else:
            estado = "sin_datos"
        vol = volumes.get(sid) or {}
        salida.append({
            "id": sid,
            "nombre": (s.get("nombre") if isinstance(s, dict) else None) or cfg.get("nombre") or sid,
            "color": (s.get("color") if isinstance(s, dict) else None) or cfg.get("color"),
            "orden": int((s.get("orden") if isinstance(s, dict) else None) or cfg.get("orden") or (i + 1) * 10),
            "activo": activa,
            "modo": modo,
            "estado": estado,
            "fecha": a.get("fecha") or datos.get("fecha_datos"),
            "puntos": int(a.get("puntos") or 0),
            "productos": int(vol.get("productos") or 0),
            "ofertas": int(vol.get("ofertas") or 0),
            "etapas": list(cfg.get("etapas") or []),
        })
    return salida


def _shards_tiendas(liviano: dict, out_dir: Path, to_version: str) -> dict[str, dict]:
    """Shard por tienda: ofertas y caídas propias, sin repetir el producto global."""
    precios = liviano.get("precios") or {}
    productos = liviano.get("productos") or []
    caidas_por_sid: dict[str, dict] = {}
    for p in productos:
        ean = str(p.get("ean") or "")
        if not ean:
            continue
        for dias, por_sid in (p.get("caidas_por_super") or {}).items():
            for sid, valor in (por_sid or {}).items():
                try:
                    v = float(valor or 0)
                except (TypeError, ValueError):
                    continue
                if v > 0:
                    caidas_por_sid.setdefault(str(sid), {}).setdefault(ean, {})[str(dias)] = v
    supers = liviano.get("supers") or []
    actual = liviano.get("actualizacion") or {}
    fecha = liviano.get("fecha_datos")
    assets = {}
    for s in supers:
        sid = str(s if isinstance(s, str) else (s.get("id") or ""))
        if not sid:
            continue
        precios_sid = {}
        for ean, ofertas in precios.items():
            if isinstance(ofertas, dict) and sid in ofertas:
                precios_sid[str(ean)] = {sid: ofertas[sid]}
        shard = {
            "schema": 1,
            "layout": "offers-by-store",
            "tienda": sid,
            "catalogo_version": to_version,
            "fecha_datos": fecha,
            "store": s if isinstance(s, dict) else {"id": sid, "nombre": sid.upper()},
            "actualizacion": {sid: actual[sid]} if sid in actual else {},
            "precios": precios_sid,
            "caidas": caidas_por_sid.get(sid, {}),
        }
        crudo = gzip.compress(_compact(shard), compresslevel=9, mtime=0)
        nombre = f"tienda-{sid}-precios.json.gz"
        (out_dir / nombre).write_bytes(crudo)
        assets[sid] = {"name": nombre, "sha256": _sha(crudo), "bytes": len(crudo)}
    return assets


def generar_artefactos(datos: dict, out_dir: Path, version_extra: dict | None = None,
                       previo: dict | None = None, previo_manifest: dict | None = None) -> dict:
    """Escribe snapshot, historial, delta (si hay previo) y manifiesto en out_dir."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    liviano, version, shards = construir_snapshot(datos, version_extra)
    to_version = version["catalogo_version"]
    snap_bytes = _zip_bytes(liviano, version)
    snap_name = "marketmax-catalogo.zip"
    (out_dir / snap_name).write_bytes(snap_bytes)
    snapshot = {"name": snap_name, "sha256": _sha(snap_bytes), "bytes": len(snap_bytes)}

    # DB local: catálogo + FTS5 + caídas precalculadas. El historial diario sigue
    # en los shards comprimidos; no duplicamos 1,5 M filas en esta DB.
    db_file = out_dir / "catalogo.db"
    db_meta = construir_db(liviano, None, db_file)
    db_bytes = db_file.read_bytes()
    db_name = "catalogo.db.gz"
    with (out_dir / db_name).open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw,
                           compresslevel=6, mtime=0) as gz:
            gz.write(db_bytes)
    db_file.unlink()
    database = {
        "name": db_name, "schema": 1,
        "sha256": _sha((out_dir / db_name).read_bytes()),
        "bytes": (out_dir / db_name).stat().st_size,
        "productos": db_meta.get("productos"),
    }

    # Base sin ofertas/caidas: la app le aplica los shards de las tiendas que
    # correspondan. Se mantiene la DB global completa como fallback/compatibilidad.
    base_file = out_dir / "catalogo-base.db"
    construir_db(liviano, None, base_file, incluir_precios=False)
    base_name = "catalogo-base.db.gz"
    with (out_dir / base_name).open("wb") as raw:
        with gzip.GzipFile(filename="", mode="wb", fileobj=raw,
                           compresslevel=6, mtime=0) as gz:
            gz.write(base_file.read_bytes())
    base_file.unlink()
    base_database = {
        "name": base_name, "schema": 1,
        "sha256": _sha((out_dir / base_name).read_bytes()),
        "bytes": (out_dir / base_name).stat().st_size,
        "productos": db_meta.get("productos"),
    }

    hist_assets = {}
    for digito, h in shards.items():
        nombre = f"historial-{digito}.json.gz"
        crudo = gzip.compress(_compact({"schema": 1, "shard": int(digito), "historial": h}), compresslevel=9, mtime=0)
        (out_dir / nombre).write_bytes(crudo)
        hist_assets[digito] = {"name": nombre, "sha256": _sha(crudo), "bytes": len(crudo)}

    delta = None
    if previo is not None:
        from_version = str((previo_manifest or {}).get("to_version") or previo.get("catalogo_version") or "")
        if from_version and from_version != to_version:
            d = crear_delta(previo, liviano, from_version, to_version)
            crudo_delta = gzip.compress(_compact(d), compresslevel=9, mtime=0)
            nombre = f"catalogo-delta-{str(liviano.get('fecha_datos') or 'hoy')}.json.gz"
            (out_dir / nombre).write_bytes(crudo_delta)
            delta = {
                "name": nombre, "sha256": _sha(crudo_delta), "bytes": len(crudo_delta),
                "from_version": from_version, "to_version": to_version,
                "operaciones": len(d["set"]) + len(d["remove"]),
            }

    stores = _resumen_tiendas(datos)
    store_assets = _shards_tiendas(liviano, out_dir, to_version)
    for st in stores:
        if st["id"] in store_assets:
            st["asset"] = store_assets[st["id"]]

    manifest = {
        "schema": 2,
        "to_version": to_version,
        "from_version": (delta or {}).get("from_version"),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "min_app_version": "1.1.0",
        "snapshot": snapshot,
        "delta": delta,
        "database": database,
        "base_database": base_database,
        "stores": stores,
        "stores_schema": 1,
        "historial": {"schema": 1, "shards": 10, "layout": "first-digit", "assets": hist_assets},
    }
    (out_dir / "catalogo-manifiesto.json").write_bytes(json.dumps(manifest, ensure_ascii=False, indent=1).encode("utf-8"))
    return manifest


def _token() -> str | None:
    import os
    for var in ("GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(var)
        if val:
            return val.strip()
    return None


def _github(metodo: str, ruta: str, token: str, datos=None, binario=None, tipo=None):
    url = f"https://api.github.com/repos/{REPO}{ruta}"
    cab = {"Accept": "application/vnd.github+json", "User-Agent": "MarketMax-build",
           "Authorization": f"Bearer {token}"}
    if binario is None:
        cuerpo = _compact(datos) if datos is not None else None
        if cuerpo is not None:
            cab["Content-Type"] = "application/json"
    else:
        cuerpo = binario
        cab["Content-Type"] = tipo or "application/octet-stream"
    req = urllib.request.Request(url, data=cuerpo, method=metodo, headers=cab)
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            txt = r.read().decode("utf-8", "replace")
            return r.status, (json.loads(txt) if txt.strip() else {})
    except urllib.error.HTTPError as e:
        return e.code, {"error": e.read().decode("utf-8", "replace")[:300]}


def _bajar(url: str, token: str | None) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "MarketMax-build"})
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=240) as r:
        return r.read()


def traer_anterior(tag_actual: str, token: str | None) -> tuple[dict | None, dict | None]:
    """Descarga el snapshot/manifiesto del Release publicado anterior."""
    if not token:
        return None, None
    st, releases = _github("GET", "/releases?per_page=8", token)
    if st != 200 or not isinstance(releases, list):
        return None, None
    for rel in releases:
        if rel.get("tag_name") == tag_actual or rel.get("draft") or rel.get("prerelease"):
            continue
        assets = {a.get("name"): a for a in rel.get("assets") or []}
        man_a = assets.get("catalogo-manifiesto.json")
        if not man_a:
            continue
        try:
            man = json.loads(_bajar(man_a["browser_download_url"], token).decode("utf-8"))
            snap = assets.get(man["snapshot"]["name"])
            if not snap:
                continue
            buf = _bajar(snap["browser_download_url"], token)
            with zipfile.ZipFile(io.BytesIO(buf)) as z:
                datos = json.loads(z.read("datos.json").decode("utf-8"))
            return datos, man
        except Exception:
            continue
    return None, None


def publicar_artefactos(out_dir: Path, manifest: dict, tag: str, token: str | None) -> bool:
    if not token:
        print("[catalogo] sin token: artefactos quedan solo en disco")
        return False
    st, rel = _github("GET", f"/releases/tags/{tag}", token)
    if st != 200:
        print(f"[catalogo] no encontre el Release {tag}: HTTP {st}")
        return False
    release_id = rel.get("id")
    nombres = []
    if manifest.get("delta"):
        nombres.append(manifest["delta"]["name"])
    nombres += [v["name"] for v in manifest.get("historial", {}).get("assets", {}).values()]
    nombres += [v["asset"]["name"] for v in manifest.get("stores") or [] if v.get("asset")]
    if manifest.get("database"):
        nombres.append(manifest["database"]["name"])
    if manifest.get("base_database"):
        nombres.append(manifest["base_database"]["name"])
    nombres.append(manifest["snapshot"]["name"])
    nombres.append("catalogo-manifiesto.json")
    # El manifiesto va último: si una carga falla, los clientes no ven una versión rota.
    existentes = {a.get("name") for a in rel.get("assets") or []}
    for nombre in nombres:
        if nombre in existentes:
            aid = next(a["id"] for a in rel["assets"] if a.get("name") == nombre)
            _github("DELETE", f"/releases/assets/{aid}", token)
        archivo = Path(out_dir) / nombre
        if not archivo.exists():
            print(f"[catalogo] falta {archivo}")
            return False
        req = urllib.request.Request(
            f"https://uploads.github.com/repos/{REPO}/releases/{release_id}/assets?name={nombre}",
            data=archivo.read_bytes(), method="POST",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
                     "Content-Type": "application/octet-stream", "User-Agent": "MarketMax-build"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                if r.status not in (200, 201):
                    print(f"[catalogo] {nombre}: HTTP {r.status}")
                    return False
        except Exception as e:
            print(f"[catalogo] error subiendo {nombre}: {type(e).__name__}: {e}")
            return False
        print(f"  [catalogo] {nombre} ({archivo.stat().st_size / 1024:.0f} KB)")
    return True


def publicar_en_release(datos: dict, version: dict, tag: str, out_dir: Path, token: str | None) -> dict:
    """Genera artefactos, intenta delta contra el Release anterior y publica."""
    previo = prev_man = None
    if token:
        previo, prev_man = traer_anterior(tag, token)
    manifest = generar_artefactos(datos, out_dir, version, previo, prev_man)
    print(f"[catalogo] versión {manifest['to_version']} · snapshot {manifest['snapshot']['bytes'] / 1024:.0f} KB"
          + (f" · delta {manifest['delta']['operaciones']} cambios" if manifest.get("delta") else " · sin delta inicial"))
    if token:
        if not publicar_artefactos(out_dir, manifest, tag, token):
            raise RuntimeError("no se pudieron publicar los artefactos Electron")
    return manifest
