"""Verifica que cada catalogo tenga filas REALES despues de un scraping.

POR QUE EXISTE:
el 8/12 VEA bajo 0 productos porque faltaba config.json. El scraper salio con
codigo 0, la cadena lo marco "vea_catalogo OK", y la base se quedo con los
precios del dia anterior sin que nadie se enterara. Un scraper vacio que dice
"OK" es peor que un scraper que falla: falla en silencio.

Este modulo lo usa `utils/cadena.py` como `--check` de cada etapa. Si un
catalogo tiene menos filas que el minimo, la etapa se marca FALLIDA aunque el
proceso haya salido con 0.

Uso directo:
  python utils/verificar_catalogo.py vea          (codigo 0 = ok, 1 = vacio)
  python utils/verificar_catalogo.py --todos
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

# Minimos por catalogo. No son "cuantos deberia haber": son el piso por debajo
# del cual el scraping seguro fallo. Se deja aire a proposito (un dia flojo no
# tiene que romper la cadena); lo que se detecta es el catalogo VACIO o casi.
#
# Medido el 8/12: vea 23.060 (antes 0), coto 38.802, jumbo 11.125,
# carrefour 21.095, atomo 3.349.
MINIMOS = {
    "vea": (BASE / "VEA" / "vea_catalogo_v4.jsonl", 5000),
    "coto": (BASE / "COTO" / "coto_catalogo_v1.jsonl", 8000),
    "jumbo": (BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl", 2000),
    "carrefour": (BASE / "CARREFOUR" / "carrefour_catalogo_v1.jsonl", 3000),
    "atomo": (BASE / "ATOMO" / "atomo_catalogo_v1.jsonl", 500),
}

# Para las etapas de promociones: no tienen un minimo fijo (depende de la fecha),
# pero un archivo vacio SI es un error: significa que el catalogo no trajo promos.
PROMOS = {
    "vea_promos": BASE / "VEA" / "vea_catalogo_v4.jsonl",
    "jumbo_promos": BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl",
}

# Piso de verduleria. El 8/12 se midio que de 780 productos de frutas y verduras
# en el catalogo de VEA solo 226 llegaban a la base: el otro 71% se descartaba
# porque el filtro de EAN rechazaba la banda 200-299 (la que VEA usa para el
# granel). Nada avisaba. Este piso es para que, si vuelve a pasar, la etapa
# falle en vez de seguir de largo.
#
# Solo se exige el piso, no el valor exacto: la verduleria es estacional.
MIN_VERDULERIA = {
    "vea": 500,
}


def contar_verduleria(ruta):
    """Cuantos productos de frutas y verduras tiene el JSONL."""
    if not ruta.exists():
        return 0
    n = 0
    with ruta.open(encoding="utf-8", errors="replace") as f:
        for linea in f:
            if not linea.strip():
                continue
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            if any("/Frutas y Verduras/Verduras/" in c or
                   "/Frutas y Verduras/Frutas/" in c
                   for c in (d.get("cats") or [])):
                n += 1
    return n


def contar(ruta):
    """Devuelve (filas, con_stock, con_promo) leyendo el JSONL."""
    if not ruta.exists():
        return 0, 0, 0
    filas = con_stock = con_promo = 0
    with ruta.open(encoding="utf-8", errors="replace") as f:
        for linea in f:
            if not linea.strip():
                continue
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            filas += 1
            if d.get("available"):
                con_stock += 1
            if d.get("discount") or d.get("promo"):
                con_promo += 1
    return filas, con_stock, con_promo


def verificar(nombre):
    """Devuelve (ok, mensaje)."""
    # Las etapas de promos comparten archivo con el catalogo: lo que importa es
    # que haya promociones, no que el archivo tenga filas.
    if nombre in PROMOS:
        ruta = PROMOS[nombre]
        filas, _, con_promo = contar(ruta)
        if filas == 0:
            return False, f"{ruta.name}: catalogo vacio (0 filas)"
        if con_promo == 0:
            return False, f"{ruta.name}: {filas:,} filas pero 0 con promocion"
        return True, f"{ruta.name}: {con_promo:,} con promocion de {filas:,}"

    if nombre not in MINIMOS:
        return True, f"{nombre}: sin minimo definido, no se verifica"

    ruta, minimo = MINIMOS[nombre]
    filas, con_stock, con_promo = contar(ruta)
    if filas < minimo:
        return False, (f"{ruta.name}: {filas:,} filas (minimo {minimo:,}). "
                       f"El scraping probablemente fallo.")
    if con_stock == 0:
        return False, f"{ruta.name}: {filas:,} filas pero 0 con stock"

    # Verduleria: el descarte silencioso del filtro de EAN no se ve en los
    # totales (23k filas seguian pareciendo sanas con 71% de la verduleria
    # perdida). Por eso se mira aparte.
    minimo_verd = MIN_VERDULERIA.get(nombre)
    verd = contar_verduleria(ruta) if minimo_verd else 0
    if minimo_verd and verd < minimo_verd:
        return False, (f"{ruta.name}: {verd} frutas/verduras (minimo "
                       f"{minimo_verd}). Se estan descartando productos.")

    extra = f", {verd:,} frutas/verduras" if minimo_verd else ""
    return True, (f"{ruta.name}: {filas:,} filas, {con_stock:,} con stock, "
                  f"{con_promo:,} con promo{extra}")


def main():
    nombres = sys.argv[1:]
    todos = "--todos" in nombres
    nombres = [n for n in nombres if not n.startswith("--")]
    if todos:
        nombres = list(MINIMOS) + list(PROMOS)

    fallas = 0
    for n in nombres:
        ok, msg = verificar(n)
        print(("  OK    " if ok else "  VACIO ") + msg)
        if not ok:
            fallas += 1
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
