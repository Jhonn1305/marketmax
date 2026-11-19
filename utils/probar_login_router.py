"""probar_login_router.py - prueba el login del router Askey por API.

El panel web cifra usuario y clave con XOR 0x1f antes de enviarlos a
/cgi-bin/cbCheckLogin.xml. Esto hace lo mismo desde consola, sin navegador.
"""
import sys
import urllib.parse
import urllib.request

ROUTER = "http://192.168.1.1:8000"


def mess(texto):
    """El XOR 0x1f que aplica el panel antes de mandar credenciales."""
    return "".join(chr(ord(c) ^ 0x1F) for c in texto)


def intentar(usuario, clave):
    datos = urllib.parse.urlencode({
        "rqUsername": mess(usuario),
        "rqPasswd": mess(clave),
        "rqTimeout": 600,
    }).encode()

    req = urllib.request.Request(
        f"{ROUTER}/cgi-bin/cbCheckLogin.xml",
        data=datos,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Mozilla/5.0",
            "Referer": f"{ROUTER}/login.asp",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            cuerpo = r.read().decode("utf-8", "replace")
    except Exception as e:
        return f"ERROR DE RED: {e}", None

    # Result 0 = OK, 1 = clave mal, 4 = bloqueado
    if "<Result>0</Result>" in cuerpo:
        rol = cuerpo.split("<LoginRole>")[1].split("<")[0] if "<LoginRole>" in cuerpo else "?"
        return f"OK (rol: {rol})", cuerpo
    if "<Result>1</Result>" in cuerpo:
        return "clave incorrecta", cuerpo
    if "<Result>4</Result>" in cuerpo:
        return "BLOQUEADO (demasiados intentos, esperar)", cuerpo
    if "<Result>5</Result>" in cuerpo:
        return "BLOQUEADO por umbral de intentos", cuerpo
    return f"respuesta desconocida", cuerpo


if __name__ == "__main__":
    usuario = sys.argv[1]
    clave = sys.argv[2]
    estado, cuerpo = intentar(usuario, clave)
    print(f"{usuario:<10} -> {estado}")
    if cuerpo and estado.startswith("respuesta"):
        print(f"  {cuerpo[:300]}")
