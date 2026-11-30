"""vea_probe.py — sondas de VEA que siguen teniendo valor.

Fusiona tests/vea/vea_region_final.py, vea_region_multi.py, decode_segment.py
y probe2.py. Cada subcomando responde una pregunta concreta.

Uso:
    python tests/vea/vea_probe.py region                 # regionId de Mendoza
    python tests/vea/vea_probe.py region --cp 5500 5501  # varios codigos postales
    python tests/vea/vea_probe.py segmento                # lee config.json
    python tests/vea/vea_probe.py contar                  # catalog_system vs isearch

Los resultados de `region` van a config.json como vea_regionId.
"""
import argparse
import base64
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent
CFG = BASE_DIR / "config.json"
UA = "Mozilla/5.0"
H = {"User-Agent": UA, "Accept": "application/json"}

# Mendoza: latitud/longitud del microcentro.
LAT, LON = -32.8895, -68.8458


def _abrir(url, headers=None):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers or H), timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace"), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace"), dict(e.headers)
    except Exception as e:
        return None, str(e), {}


def _json(cuerpo):
    try:
        return json.loads(cuerpo)
    except Exception:
        return None


def region_id(sc="1"):
    """regionId de Mendoza.

    OJO con el orden: VTEX espera `lon;lat`, NO `lat;lon`. Varios de los
    scripts viejos lo tenian al reves y por eso daban resultados raros.

    Estado al 30/11/2026: `/api/checkout/pub/regions` devuelve HTTP 500
    ("Error HTTP recibido del servicio de catálogo"): el servicio geo se rompio.
    Por eso se cae al `regionId` que ya viene dentro de la cookie vtex_segment,
    que es de donde lo toma VEA.py. Ese es el camino confiable hoy.
    """
    url = ("https://www.vea.com.ar/api/checkout/pub/regions"
           f"?country=ARG&geoCoordinates={LON};{LAT}&sc={sc}")
    status, cuerpo, _ = _abrir(url)
    datos = _json(cuerpo)
    if datos and isinstance(datos, list) and datos:
        return (datos[0].get("id"), f"por geo (HTTP {status})")

    # Plan C: el regionId ya vive en el segmento guardado. Es lo que usa
    # VEA.py en produccion y nunca dejo de funcionar.
    try:
        crudo = json.loads(CFG.read_text(encoding="utf-8")).get("vea_segment_cookie", "")
        relleno = crudo.replace("-", "+").replace("_", "/")
        relleno += "=" * (-len(relleno) % 4)
        seg = json.loads(base64.b64decode(relleno).decode("utf-8"))
        if seg.get("regionId"):
            return (seg["regionId"], f"del segmento guardado (geo dio HTTP {status})")
    except Exception:
        pass

    return (None, f"geo HTTP {status}, sesion sin namespaces, segmento vacio")


def cmd_region(args):
    if args.cp:
        print("validando codigos postales de Mendoza:")
        for cp in args.cp:
            url = f"https://www.vea.com.ar/api/checkout/pub/postal-code/ARG/{cp}"
            status, cuerpo, _ = _abrir(url)
            d = _json(cuerpo)
            if d:
                print(f"  {cp}: {d.get('city')} / {d.get('state')}  (HTTP {status})")
            else:
                print(f"  {cp}: HTTP {status} sin datos")
        print()

    rid, como = region_id(args.sc)
    if not rid:
        print(f"[ERROR] no pude obtener regionId ({como})")
        return 1
    print(f"regionId: {rid}")
    print(f"  obtenido {como}")

    if args.guardar:
        datos = json.loads(CFG.read_text(encoding="utf-8"))
        datos["vea_regionId"] = rid
        CFG.write_text(json.dumps(datos, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"  guardado en {CFG.name}")
    return 0


def cmd_segmento(args):
    crudo = args.cookie
    if not crudo:
        crudo = json.loads(CFG.read_text(encoding="utf-8")).get("vea_segment_cookie", "")
    if not crudo:
        print("no hay cookie: pasá --cookie o poneé vea_segment_cookie en config.json")
        return 1

    # El segmento es base64 plano, NO un JWT: sin puntos y sin campo "exp".
    relleno = crudo.replace("-", "+").replace("_", "/")
    relleno += "=" * (-len(relleno) % 4)
    datos = json.loads(base64.b64decode(relleno).decode("utf-8"))

    for clave in ("channel", "regionId", "currencyCode", "countryCode"):
        if clave in datos:
            print(f"  {clave:<13}: {datos[clave]}")
            if clave == "regionId":
                interno = base64.b64decode(datos[clave] + "=" * (-len(datos[clave]) % 4)).decode()
                print(f"  {'-> seller':<13}: {interno}")
    print("  (sin campo 'exp': no vence por tiempo)")
    return 0


def cmd_contar(args):
    """Compara cuantos productos ve cada indice de VEA."""
    base = "https://www.vea.com.ar"
    consultas = {
        "catalog_system (fq)": f"{base}/api/catalog_system/pub/products/search"
                               f"?fq=C:/1/&sc={args.sc}&regionId={urllib.parse.quote(args.regionId, safe='')}",
        "intelligent-search": f"{base}/api/io/_v/api/intelligent-search/product_search/"
                              f"?q=&sc={args.sc}&fq=C:/1/",
    }
    for nombre, url in consultas.items():
        status, cuerpo, headers = _abrir(url)
        total = None
        # catalog_system informa el total en el header `resources`, no en el cuerpo.
        recursos = headers.get("resources") or headers.get("Resources")
        if recursos and "/" in recursos:
            total = recursos.split("/")[-1]
        d = _json(cuerpo)
        n = len(d) if isinstance(d, list) else (d.get("recordsFiltered") if isinstance(d, dict) else None)
        print(f"  {nombre:<22} HTTP {status}  page={n}  total={total or '?'}")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Sondas de VEA")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("region", help="obtener el regionId de Mendoza")
    r.add_argument("--sc", default="1")
    r.add_argument("--cp", nargs="*", help="codigos postales a validar")
    r.add_argument("--guardar", action="store_true", help="escribir vea_regionId en config.json")
    r.set_defaults(func=cmd_region)

    s = sub.add_parser("segmento", help="decodificar la cookie vtex_segment")
    s.add_argument("--cookie", default=None)
    s.set_defaults(func=cmd_segmento)

    c = sub.add_parser("contar", help="comparar los dos indices")
    c.add_argument("--sc", default="34")
    c.add_argument("--region-id", dest="regionId", default="")
    c.set_defaults(func=cmd_contar)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
