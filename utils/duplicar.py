"""duplicar.py - muestra lo que lee la entrada Y lo guarda en un archivo.

`cadena.py` captura la salida de sus etapas con `capture_output=True`, asi que
el changelog de `informe.py` y los logs de cada scraper no llegaban a la
ventana: quedaban escondidos dentro del proceso.

Se usa asi en actualizar.bat:

    python -u utils\\cadena.py | python -u utils\\duplicar.py logs\\actualizacion.log

O sea: cada linea que sale de la cadena se imprime en la consola y ademas se
agrega al log. Sin esto la ventana de la actualizacion queda en blanco.

Uso:  <programa> | python -u utils\\duplicar.py <archivo-de-log>
"""
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stdin.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def main():
    if len(sys.argv) < 2:
        # sin archivo: solo reenviar
        for linea in sys.stdin:
            sys.stdout.write(linea)
            sys.stdout.flush()
        return 0

    destino = sys.argv[1]
    with open(destino, "a", encoding="utf-8", newline="\n") as f:
        for linea in sys.stdin:
            sys.stdout.write(linea)
            sys.stdout.flush()
            f.write(linea)
            f.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
