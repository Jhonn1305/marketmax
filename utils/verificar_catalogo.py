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
    "fravega": (BASE / "FRAVEGA" / "fravega_catalogo_v1.jsonl", 5000),
}

# Para las etapas de promociones: no tienen un minimo fijo (depende de la fecha),
# pero un archivo vacio SI es un error: significa que el catalogo no trajo promos.
PROMOS = {
    "vea_promos": BASE / "VEA" / "vea_catalogo_v4.jsonl",
    "jumbo_promos": BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl",
}

# Piso de "Frutas y Verduras" por cadena. Cuenta la CATEGORIA COMPLETA: no solo
# verduras y frutas frescas, tambien especias, huevos, legumbres y lo envasado
# que cuelga de ahi. Eso es lo que muestra la web de cada super.
#
# Los numeros salen de contar CON STOCK, que es lo que se ve y se puede comprar:
#   VEA       9/12:  221 con stock de 2.400 en el catalogo
#   Jumbo     9/12:  249 con stock de 3.066 descargables; la web mostraba 252
#   COTO      9/12:  145 con stock de 459
#   Carrefour 9/12:   52 con stock de 989, TODOS frutos secos
#
# Carrefour va bajo a proposito: medido el 9/12 contra la sucursal de Mendoza
# (region carrefourar0029, "Hiper Mendoza Azul"), sus frutas y verduras frescas
# dan IsAvailable=False — banana, papa, cebolla, manzana y tomate los cinco.
# El control (frutos secos) da True, asi que no es un fallo del chequeo: online
# Carrefour Mendoza no vende frescos. Si algun dia los habilita, el numero sube.
#
# El piso va ~70% del valor medido: deja aire para un dia flojo pero corta si
# el scraper empieza a descartar por su cuenta (que es lo que paso con VEA el
# 8/12: 71% de la categoria descartada en silencio).
MIN_VERDULERIA = {
    "vea": 150,
    "jumbo": 170,
    "coto": 30,
    "carrefour": 30,
}


def aplanar_cats(valor):
    """Devuelve SIEMPRE una lista plana de rutas de categoria.

    Cada scraper guarda `cats` a su manera y las tres formas rondan por ahi:

        VEA    -> ["/Almacén/", ...]                 lista de strings
        Jumbo  -> [["/Almacén/", ...]]               lista DENTRO de lista
        otros  -> "[[\\"/Almacén/\\", ...]]"           string con una lista adentro

    Comparar sin aplanar da conteos falsos: con Jumbo el `in` se aplicaba sobre
    la lista entera pasada a texto, y contaba 103 verduras donde hay 2.550.
    """
    if valor is None:
        return []
    if isinstance(valor, str):
        try:
            valor = json.loads(valor)
        except ValueError:
            return [valor]
    salida = []
    pendientes = [valor]
    while pendientes:
        v = pendientes.pop()
        if isinstance(v, str):
            salida.append(v)
        elif isinstance(v, (list, tuple)):
            pendientes.extend(v)
    return salida


def es_verduleria(ruta_categoria):
    """La ruta pertenece a Frutas y Verduras (incluye lo envasado).

    Sin distinguir mayusculas: VEA y Jumbo escriben "Frutas y Verduras",
    Carrefour "Frutas y verduras" con la v en minuscula. Comparar exacto daba
    0 en Carrefour teniendo 1.978 productos en esa categoria.
    """
    return "frutas y verduras" in str(ruta_categoria).lower()


def contar_verduleria(ruta):
    """Cuantos productos de Frutas y Verduras tiene el JSONL, y cuantos con stock.

    Devuelve (total, con_stock). El chequeo usa `con_stock` porque es lo que
    muestra la web de cada super: un producto sin stock no tiene ficha visible
    ni precio.
    """
    if not ruta.exists():
        return 0, 0
    total = con_stock = 0
    with ruta.open(encoding="utf-8", errors="replace") as f:
        for linea in f:
            if not linea.strip():
                continue
            try:
                d = json.loads(linea)
            except ValueError:
                continue
            if not any(es_verduleria(c) for c in aplanar_cats(d.get("cats"))):
                continue
            total += 1
            if d.get("available"):
                con_stock += 1
    return total, con_stock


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

    # Frutas y Verduras: el descarte silencioso del filtro de EAN no se ve en
    # los totales (23k filas seguian pareciendo sanas con 71% de la categoria
    # perdida). Se mira aparte, y se cuenta CON STOCK porque es lo que muestra
    # la web: un producto sin stock no tiene ficha ni precio.
    minimo_verd = MIN_VERDULERIA.get(nombre)
    verd = verd_stock = 0
    if minimo_verd:
        verd, verd_stock = contar_verduleria(ruta)
        if verd_stock < minimo_verd:
            return False, (f"{ruta.name}: {verd_stock} frutas/verduras con stock "
                           f"(minimo {minimo_verd}, de {verd} en el catalogo). "
                           f"Se estan descartando productos.")

    extra = (f", {verd_stock:,} frutas/verduras con stock de {verd:,}"
             if minimo_verd else "")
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
