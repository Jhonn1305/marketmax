"""generar_acceso.py - crea el codigo de auto-login de un usuario.

El .bat de cada persona abre la pagina con ?acceso=<usuario>-<secreto>.
La pagina canjea ese codigo por un token y lo guarda.

La contraseña sigue siendo obligatoria para entrar desde otro lado. El codigo
es un atajo para la PC de esa persona: sin el, tendria que escribir la clave
cada vez que cambia la URL del tunel.

Uso:
    python generar_acceso.py <usuario>
    python generar_acceso.py <usuario> --codigo   (muestra el codigo)
    python generar_acceso.py --listar
"""
import hashlib
import secrets
import sqlite3
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DB = BASE / "db" / "marketmax.db"
# El codigo en claro, para el paquete (seccion 71): `build_paquete.py` lo
# necesita para que la PC de esa persona pueda subir sus alertas al Worker.
# La base solo tiene el sha256; de ahi no se puede volver al codigo. Se
# guarda aca (gitignoreado) y NO se imprime.
ACCESO_TXT = BASE / "acceso.txt"


def guardar_acceso(codigo):
    """Anota el codigo `usuario-secreto` en acceso.txt (una linea por usuario).

    OJO: el codigo YA empieza con el usuario (`raderlycampos-xxx`). Al
    principio aca se escribia `usuario=codigo` y quedaba
    `raderlycampos=raderlycampos-xxx`, que `build_paquete` parte por el primer
    `=` y entonces recibia un codigo sin usuario (`raderlycampos-xxx` no,
    quedaba la clave `raderlycampos` con el valor entero y al partir por el
    ULTIMO `-` el "secreto" era de 1 letra). Ahora se guarda el codigo PELADO.
    """
    usuario = codigo.split("-", 1)[0].lower()
    lineas = []
    if ACCESO_TXT.exists():
        lineas = ACCESO_TXT.read_text(encoding="utf-8").splitlines()
    salida = []
    puesto = False
    for l in lineas:
        l = l.strip()
        if not l:
            continue
        u = l.split("-", 1)[0].split("=", 1)[0].lower()
        if u == usuario:
            salida.append(codigo)
            puesto = True
        else:
            salida.append(l)
    if not puesto:
        salida.append(codigo)
    ACCESO_TXT.write_text("\n".join(salida) + "\n", encoding="utf-8")


def conectar():
    if not DB.exists():
        raise SystemExit(f"No existe la base: {DB}")
    return sqlite3.connect(DB)


def listar():
    con = conectar()
    filas = con.execute(
        "SELECT username, "
        "CASE WHEN access_hash IS NULL THEN 'no' ELSE 'si' END "
        "FROM users ORDER BY username"
    ).fetchall()
    con.close()
    print(f"{'usuario':<24} {'codigo de acceso'}")
    print("-" * 45)
    for u, tiene in filas:
        print(f"{u:<24} {tiene}")
    print()
    print(f"Total: {len(filas)} usuarios")
    return 0


def generar(usuario, verboso=True):
    con = conectar()
    fila = con.execute(
        "SELECT id FROM users WHERE username = ?", (usuario.lower(),)
    ).fetchone()
    if not fila:
        con.close()
        print(f"[ERROR] No existe el usuario '{usuario}'.")
        print("        Se crea desde la web con 'Registrarse'.")
        return 1

    secreto = secrets.token_urlsafe(24)
    con.execute(
        "UPDATE users SET access_hash = ? WHERE id = ?",
        (hashlib.sha256(secreto.encode()).hexdigest(), fila[0]),
    )
    con.commit()
    con.close()

    codigo = f"{usuario.lower()}-{secreto}"
    guardar_acceso(codigo)
    if verboso:
        print(f"[OK] Codigo de acceso para {usuario}:")
        print(f"     {codigo}")
    return codigo


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(0)
    if args[0] == "--listar":
        sys.exit(listar())

    # --solo-codigo: imprime UNICAMENTE el codigo, sin adornos.
    # Lo usa preparar_acceso.bat para armar el config.txt sin parsear texto.
    if args[0] == "--solo-codigo":
        if len(args) < 2:
            print("falta el usuario", file=sys.stderr)
            sys.exit(1)
        codigo = generar(args[1], verboso=False)
        if not isinstance(codigo, str):
            sys.exit(1)
        print(codigo)
        sys.exit(0)

    codigo = generar(args[0])
    sys.exit(0 if isinstance(codigo, str) else 1)
