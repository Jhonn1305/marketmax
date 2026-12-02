"""diagnostico.py - explica por que fallo el ultimo scraping, en castellano.

Uso:
    python utils\\diagnostico.py

Lee el informe mas reciente de logs\\cadena_*.json (que deja utils\\cadena.py) y
cuenta, en simple, que paso. Si no hay informes, mira los estados de
checkpoint de cada scraper (.estado.json), que es donde queda registrado si un
scrape quedo a la mitad y por que.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

BASE = Path(__file__).resolve().parent.parent
LOG_DIR = BASE / "logs"

NOMBRES = {
    "vea_catalogo": "Catálogo VEA",
    "vea_promos": "Descuentos VEA",
    "coto": "Catálogo COTO",
    "jumbo_catalogo": "Catálogo Jumbo",
    "jumbo_promos": "Descuentos Jumbo",
    "carga": "Carga a la base",
}

AYUDA = {
    "TimeoutError": "el sitio no respondió a tiempo",
    "ConnectionError": "no se pudo conectar (¿internet caído?)",
    "HTTPError": "el sitio devolvió un error HTTP",
    "JSONDecodeError": "la respuesta no era JSON válido (¿el sitio cambió?)",
    "KeyError": "cambió el formato de la respuesta del sitio",
    "FileNotFoundError": "falta un archivo necesario (¿sesión vencida?)",
    "ModuleNotFoundError": "falta una librería de Python",
}


def leer_informes():
    if not LOG_DIR.exists():
        return []
    return sorted(LOG_DIR.glob("cadena_*.json"),
                  key=lambda p: p.stat().st_mtime, reverse=True)


def explicar(texto):
    for clave, ayuda in AYUDA.items():
        if clave in texto:
            return ayuda
    return ""


def main():
    informes = leer_informes()
    if not informes:
        print("No hay informes de la cadena todavía.")
        print("Corré primero:  python utils\\cadena.py")
    else:
        inf = json.loads(informes[0].read_text(encoding="utf-8"))
        print("=" * 64)
        print(f"ÚLTIMA ACTUALIZACIÓN: {inf.get('fecha')}")
        print(f"Duración total: {inf.get('duracion_s')}s")
        print("=" * 64)

        for et in inf.get("etapas", []):
            nombre = NOMBRES.get(et["nombre"], et["nombre"])
            if et.get("codigo") == "salteada":
                print(f"\n  {nombre}: NO SE EJECUTÓ")
                print(f"    Depende de otra etapa que falló.")
                continue
            if et["ok"]:
                continue
            print(f"\n  {nombre}: FALLÓ")
            print(f"    Intentos: {et['intentos']}  |  Duración: {et['duracion_s']}s")
            err = (et.get("ultimo_error") or "").strip()
            if err:
                ayuda = explicar(err)
                if ayuda:
                    print(f"    Qué significa: {ayuda}")
                print("    Últimas líneas del error:")
                for l in err.splitlines()[-8:]:
                    print(f"      {l}")

        if inf.get("todo_ok"):
            print("\nTodo salió bien.")

    # Estado de cada scraper: sirve aunque la cadena no haya llegado a correr.
    print()
    print("=" * 64)
    print("ESTADO DE CADA SCRAPER")
    print("=" * 64)
    archivos = {
        "VEA": BASE / "VEA" / "vea_catalogo_v4.jsonl",
        "COTO": BASE / "COTO" / "coto_catalogo_v1.jsonl",
        "Jumbo": BASE / "JUMBO" / "jumbo_catalogo_v1.jsonl",
    }
    for nombre, jl in archivos.items():
        st_path = Path(str(jl) + ".estado.json")
        if not st_path.exists():
            print(f"  {nombre:6} sin estado (nunca corrió o corrió limpio antes)")
            continue
        try:
            st = json.loads(st_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            print(f"  {nombre:6} estado ilegible")
            continue
        pend = len(st.get("pendientes", []))
        comp = len(st.get("completadas", []))
        errs = st.get("errores", [])
        if st.get("terminado"):
            print(f"  {nombre:6} OK  (última corrida: {st.get('actualizado')})")
        else:
            print(f"  {nombre:6} INCOMPLETO: {comp} hechas, {pend} pendientes, {len(errs)} errores")
            if st.get("motivo_final"):
                print(f"         motivo: {st['motivo_final']}")
            for e in errs[-3:]:
                print(f"         {e.get('cuando')}: {e.get('detalle')}")
            print(f"         La próxima corrida reanuda solo lo pendiente.")

    print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
