"""limpiar_nombres.py — saca saltos de linea y tabs de los nombres ya cargados.

COTO trae ~1400 productos con "\\r\\n" en el nombre. En la pagina el nombre se
pasa dentro de un atributo onclick, y un salto de linea corta el atributo: la
fila se ve bien pero sus botones no hacen nada.

load.py ya los limpia al cargar; esto arregla los que ya estan en la base.

Uso:  python db/limpiar_nombres.py [--aplicar]
"""
import re
import sqlite3
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DB = BASE_DIR / "db" / "marketmax.db"

# Cualquier cosa que Windows/HTML interpreten como salto o separador raro.
SUCIO = re.compile(r"[\r\n\t\x0b\x0c\xa0]+")


def main():
    aplicar = "--aplicar" in sys.argv
    con = sqlite3.connect(DB)
    try:
        filas = con.execute(
            "SELECT ean, name, brand FROM products "
            "WHERE name  LIKE '%' || char(13) || '%' OR name  LIKE '%' || char(10) || '%' "
            "   OR name  LIKE '%' || char(9)  || '%' "
            "   OR brand LIKE '%' || char(13) || '%' OR brand LIKE '%' || char(10) || '%' "
            "   OR brand LIKE '%' || char(9)  || '%'"
        ).fetchall()

        print(f"productos con caracteres raros en el nombre: {len(filas)}")
        if not filas:
            return 0
        if not aplicar:
            for ean, name, _b in filas[:5]:
                print(f"  antes: {name!r}")
                print(f"  despues: {' '.join(name.split())!r}")
            print("\n(modo consulta: agrega --aplicar para guardar)")
            return 0

        cambios = []
        for ean, name, brand in filas:
            nuevo_nombre = " ".join(SUCIO.sub(" ", name or "").split())
            nueva_marca = " ".join(SUCIO.sub(" ", brand or "").split())
            cambios.append((nuevo_nombre, nueva_marca, ean))

        con.executemany("UPDATE products SET name = ?, brand = ? WHERE ean = ?", cambios)
        con.commit()

        quedan = con.execute(
            "SELECT COUNT(*) FROM products "
            "WHERE name LIKE '%' || char(13) || '%' OR name LIKE '%' || char(10) || '%'"
        ).fetchone()[0]
        print(f"limpiados: {len(cambios)}")
        print(f"quedan sucios: {quedan}")
        return 0
    finally:
        con.close()


if __name__ == "__main__":
    raise SystemExit(main())
