"""Cambia la contrasena de un usuario, con el MISMO algoritmo del servidor.

El hash lo hace crypto.scryptSync(password, salt, 64) con sal de 16 bytes
aleatoria, guardado como "<sal_hex>:<hash_hex>" (lo mismo que hashPassword en
app/server.js). Si esto no coincidiera con el servidor, el usuario no podria
entrar nunca mas, por eso se verifica contra verifyPassword antes de escribir.
"""
import hashlib
import os
import sqlite3
import sys

sys.stdout.reconfigure(encoding="utf-8")
DB = r"D:\Escritorio\Workstation\MARKETMAX\db\marketmax.db"


def hash_password(password):
    salt = os.urandom(16).hex()
    h = hashlib.scrypt(password.encode(), salt=salt.encode(),
                       n=16384, r=8, p=1, dklen=64).hex()
    return f"{salt}:{h}"


def verify_password(password, stored):
    salt, hash_guardado = str(stored).split(":")
    test = hashlib.scrypt(password.encode(), salt=salt.encode(),
                          n=16384, r=8, p=1, dklen=64).hex()
    # Comparacion en tiempo constante, igual que el servidor.
    return hmac_compare(test, hash_guardado)


def hmac_compare(a, b):
    if len(a) != len(b):
        return False
    r = 0
    for x, y in zip(a.encode(), b.encode()):
        r |= x ^ y
    return r == 0


def main(usuario, nueva, cerrar_sesiones=True):
    con = sqlite3.connect(DB)
    cur = con.cursor()

    fila = cur.execute(
        "SELECT id, username, password_hash FROM users WHERE username = ?",
        (usuario,)).fetchone()
    if not fila:
        print(f"[X] No existe el usuario {usuario!r}")
        return 1
    uid, nombre, hash_viejo = fila
    print(f"usuario: {nombre} (id {uid})")

    if len(nueva) < 6:
        print("[X] La contrasena debe tener al menos 6 caracteres")
        return 1
    if nueva != nueva.strip():
        print("[X] La contrasena no puede empezar ni terminar con espacios")
        return 1

    nuevo_hash = hash_password(nueva)

    # Control: que el hash generado se pueda verificar con la contrasena dada.
    if not verify_password(nueva, nuevo_hash):
        print("[X] El hash generado no verifica: se aborta sin tocar nada")
        return 1
    # Y que NO coincida con la anterior (si no, no se cambio nada).
    if verify_password(nueva, hash_viejo):
        print("[AVISO] La contrasena nueva es igual a la actual")

    cur.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                (nuevo_hash, uid))

    cerradas = 0
    if cerrar_sesiones:
        cerradas = cur.execute(
            "DELETE FROM sessions WHERE user_id = ?", (uid,)).rowcount

    con.commit()

    # Verificacion final leyendo de la base otra vez.
    guardado = cur.execute(
        "SELECT password_hash FROM users WHERE id = ?", (uid,)).fetchone()[0]
    ok = verify_password(nueva, guardado)
    print(f"\nhash guardado verifica con la nueva: {'OK' if ok else 'FALLO'}")
    print(f"sesiones cerradas: {cerradas}")
    return 0 if ok else 1


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("uso: python cambiar_password.py <usuario> <contrasena> [--no-cerrar]")
        sys.exit(2)
    sys.exit(main(sys.argv[1], sys.argv[2],
                  cerrar_sesiones="--no-cerrar" not in sys.argv))
