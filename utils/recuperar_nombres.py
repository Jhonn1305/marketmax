"""Recupera el nombre de los productos 'Sin nombre' desde el link de cada super.

El bug de origen ya esta arreglado en db/load.py (la cadena de fallback no
incluia Atomo ni Carrefour), pero la base actual quedo con 21.695 filas sin
nombre. Esto las completa SIN volver a scrapear, leyendo el link de la ficha.
"""
import json
import re
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"


def nombre_de_atomo(link):
    """.../60272-agua-saborizada-levite-c-pomelo-2250-cc---7798062540284.html
    -> 'Agua Saborizada Levite C Pomelo 2250 Cc'"""
    if not link:
        return None
    cola = re.sub(r"\.html?$", "", link.rsplit("/", 1)[-1], flags=re.I)
    m = re.match(r"^(\d+)-(.+)$", cola)
    resto = m.group(2) if m else cola
    resto = re.sub(r"[-]+(\d{12,14})$", "", resto)
    txt = " ".join(resto.split("-")).strip()
    txt = re.sub(r"\s+", " ", txt)
    if len(txt) < 3:
        return None
    # Viene todo en minusculas y abreviado: se pone en Title Case.
    return txt.title()


def nombre_de_carrefour(link):
    """.../queso-crema-light-la-paulina-290-g/p -> 'Queso Crema Light La Paulina 290 G'
    Los links de Carrefour terminan con el ID interno del producto pegado al
    slug ('...-golden-473-ml-655377/p'). Ese numero NO es parte del nombre y se
    saca: con el quedaba 'Cerveza Rubia Imperial Golden 473 Ml 655377'."""
    if not link:
        return None
    partes = [p for p in link.split("/") if p]
    if partes and re.fullmatch(r"p", partes[-1], re.I):
        partes.pop()
    if not partes:
        return None
    slug = partes[-1]
    # ID interno de 5-9 digitos al final del slug. Se exige que sea el ULTIMO
    # tramo y que tenga al menos 5 digitos: un "750-ml" o un "17-g" no se toca.
    slug = re.sub(r"-\d{5,9}$", "", slug)
    txt = " ".join(slug.split("-")).strip()
    txt = re.sub(r"\s+", " ", txt)
    if len(txt) < 3 or not re.search(r"[a-z]{3,}", txt):
        return None
    return txt.title()


def nombre_del_link(store, link):
    if not link:
        return None
    if store == "atomo":
        return nombre_de_atomo(link)
    if store == "carrefour":
        return nombre_de_carrefour(link)
    return None


def main():
    con = sqlite3.connect(DB)
    con.execute("PRAGMA journal_mode=WAL")
    cur = con.cursor()

    antes = cur.execute(
        "SELECT COUNT(*) FROM products WHERE name='Sin nombre'").fetchone()[0]
    print(f"'Sin nombre' antes: {antes}")

    # Cada fila sin nombre: se busca el link de cualquier super que lo tenga.
    filas = cur.execute("""
        SELECT p.ean, sp.store_id, sp.link
        FROM products p
        JOIN store_prices sp ON sp.ean = p.ean
        WHERE p.name = 'Sin nombre' AND sp.link IS NOT NULL
    """).fetchall()
    print(f"filas sin nombre con link: {len(filas)}")

    # El orden de preferencia: VEA/COTO/Jumbo/Carrefour tienen mejor nombre que
    # Atomo (que va en minusculas y abreviado).
    PREFERENCIA = {"vea": 0, "coto": 1, "jumbo": 2, "carrefour": 3, "atomo": 4}
    mejores = {}
    for ean, store, link in filas:
        n = nombre_del_link(store, link)
        if not n:
            continue
        rango = PREFERENCIA.get(store, 9)
        if ean not in mejores or rango < mejores[ean][0]:
            mejores[ean] = (rango, n, store)

    print(f"EANs con nombre recuperable: {len(mejores)}")

    actualizados = 0
    for ean, (rango, nombre, store) in mejores.items():
        cur.execute(
            "UPDATE products SET name=? WHERE ean=? AND name='Sin nombre'",
            (nombre, ean))
        actualizados += cur.rowcount

    con.commit()
    despues = cur.execute(
        "SELECT COUNT(*) FROM products WHERE name='Sin nombre'").fetchone()[0]
    print(f"\nactualizados: {actualizados}")
    print(f"'Sin nombre' despues: {despues}  "
          f"(recuperados {antes - despues}, "
          f"{(antes - despues) * 100 / antes if antes else 0:.1f}%)")

    print("\nmuestra:")
    for ean, store, link in filas[:0]:
        pass
    for (ean, nombre, brand) in cur.execute(
            "SELECT ean, name, brand FROM products "
            "WHERE name != 'Sin nombre' ORDER BY updated_at DESC LIMIT 6"):
        print(f"   {nombre[:60]:<62} | {brand[:18]}")


if __name__ == "__main__":
    main()
