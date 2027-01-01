# -*- coding: utf-8 -*-
r"""Avisa por Telegram si un scraper se rompio, cambio o dejo de traer lo habitual.

POR QUE EXISTE:
El 9/12 se descubrio que VEA perdia el 71% de la verduleria y nada avisaba: el
scraper salia con codigo 0, traia 23.060 filas (numero que parecia sano) y el
filtro de EAN descartaba 554 frutas y verduras en silencio. Un catalogo que
mengua de a poco es el peor caso: no hay error, solo menos productos.

`utils/verificar_catalogo.py` ya corta la etapa cuando el archivo queda vacio.
Esto va un paso mas alla: compara contra la corrida ANTERIOR y avisa cuando algo
que antes andaba deja de andar. Tambien avisa cuando la etapa FALLA (por ejemplo,
si VEA cambia la API y la paginacion deja de traer productos).

Se llama desde actualizar.bat DESPUES de la cadena, asi que ve el diagnostico
completo. Si no hay nada que avisar, no manda nada (un mensaje diario vacio hace
que silencien el bot).
"""
import json
import sys
from datetime import date
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
LOGS = BASE / "logs"
MEMORIA = LOGS / "ultima_corrida.json"

sys.path.insert(0, str(BASE / "utils"))
from enviar_telegram import (enviar, escapar, leer_config, ocultar,
                             ya_enviado, marcar_enviado)  # noqa: E402
from verificar_catalogo import (  # noqa: E402
    MINIMOS, MIN_VERDULERIA, contar, contar_verduleria)

# Cuanto puede caer un catalogo antes de considerarlo roto. Un dia flojo mueve
# el total un 1-2%; por debajo del 10% (o perdiendo el 20% de la verduleria) ya
# no es variacion, es una fuente que se rompio.
CAIDA_TOTAL_PCT = 10
CAIDA_VERD_PCT = 20


def estado_actual():
    """Foto de cada catalogo: filas, stock y verduleria."""
    foto = {}
    for nombre, (ruta, _minimo) in MINIMOS.items():
        filas, con_stock, con_promo = contar(ruta)
        item = {"filas": filas, "stock": con_stock, "promo": con_promo}
        if nombre in MIN_VERDULERIA:
            # (total, con_stock): lo que importa para el aviso es el stock,
            # porque es lo que la web muestra.
            _total, item["verduleria"] = contar_verduleria(ruta)
        foto[nombre] = item
    return foto


def cargar_memoria():
    if not MEMORIA.exists():
        return {}
    try:
        return json.loads(MEMORIA.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}


def comparar(antes, ahora):
    """Devuelve la lista de problemas (textos listos para el mensaje)."""
    problemas = []
    for nombre, hoy in ahora.items():
        ayer = antes.get(nombre)
        if not ayer:
            # Primera corrida con memoria: no hay con que comparar.
            continue
        f_antes, f_hoy = ayer.get("filas", 0), hoy["filas"]
        if f_antes and f_hoy < f_antes * (1 - CAIDA_TOTAL_PCT / 100):
            caida = 100.0 * (f_antes - f_hoy) / f_antes
            problemas.append(
                f"<b>{nombre.upper()}</b>: {f_hoy:,} productos "
                f"(antes {f_antes:,}, −{caida:.0f}%)")
        v_antes = ayer.get("verduleria", 0)
        v_hoy = hoy.get("verduleria", 0)
        if v_antes and v_hoy < v_antes * (1 - CAIDA_VERD_PCT / 100):
            caida = 100.0 * (v_antes - v_hoy) / v_antes
            problemas.append(
                f"<b>{nombre.upper()}</b>: frutas y verduras {v_hoy} "
                f"(antes {v_antes}, −{caida:.0f}%)")
        if hoy["stock"] == 0 and ayer.get("stock", 0) > 0:
            problemas.append(f"<b>{nombre.upper()}</b>: 0 productos con stock")
    return problemas


def etapas_fallidas():
    """Lee el diagnostico de HOY y devuelve las etapas que fallaron."""
    hoy = date.today()
    prefijos = (f"cadena_{hoy.isoformat()}", f"cadena_{hoy.strftime('%Y%m%d')}")
    candidatos = [p for p in LOGS.glob("cadena_*.json")
                  if p.name.startswith(prefijos)]
    if not candidatos:
        return []
    hoy = max(candidatos, key=lambda p: p.stat().st_mtime)
    try:
        info = json.loads(hoy.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []
    return [e for e in info.get("etapas", []) if not e.get("ok")]


def armar(fallidas, problemas):
    """Texto del aviso. Devuelve '' si no hay nada."""
    if not fallidas and not problemas:
        return ""
    lineas = ["⚠️ <b>MarketMax</b> · revisar la actualización", ""]
    if fallidas:
        lineas.append("<b>Etapas que fallaron</b>")
        for e in fallidas:
            motivo = (e.get("ultimo_error") or e.get("codigo") or "").strip()
            lineas.append(f"· <b>{escapar(e.get('nombre', '?'))}</b>:")
            detalle = [x.rstrip() for x in motivo.splitlines() if x.strip()]
            if detalle:
                lineas.extend("  " + escapar(x) for x in detalle)
            else:
                lineas.append("  sin detalle")
        lineas.append("")
    if problemas:
        lineas.append("<b>Menos productos que antes</b>")
        lineas.extend("· " + p for p in problemas)
        lineas.append("")
        lineas.append("Puede que un súper haya cambiado el sitio. "
                      "Revisar <code>logs/cadena_*.log</code>.")
    return "\n".join(lineas)


def main():
    cfg = leer_config()
    token = cfg.get("TELEGRAM_TOKEN")
    chat = cfg.get("TELEGRAM_CHAT_ID")

    ahora = estado_actual()
    antes = cargar_memoria()
    fallidas = etapas_fallidas()
    problemas = comparar(antes, ahora)

    # La memoria se guarda SIEMPRE, incluso si no se pudo avisar: si no, el
    # aviso de "menos que antes" se repite todos los dias.
    MEMORIA.write_text(
        json.dumps({"fecha": date.today().isoformat(), "catalogo": ahora},
                   ensure_ascii=False, indent=1), encoding="utf-8")

    texto = armar(fallidas, problemas)
    if not texto:
        print("[roturas] todo normal, no se avisa nada")
        return 0

    print(f"[roturas] {len(fallidas)} etapa(s) fallida(s), "
          f"{len(problemas)} problema(s) de cantidad")
    if not token or not chat:
        print("[roturas] falta TELEGRAM_TOKEN o TELEGRAM_CHAT_ID en config.txt")
        print(texto)
        return 0  # no es un fallo de la actualizacion

    if ya_enviado(date.today().isoformat(), chat):
        print("[roturas] ya se envió un mensaje hoy; se saltea")
        return 0

    ok, detalle = enviar(token, chat, texto)
    if ok:
        marcar_enviado(date.today().isoformat(), chat)
        print("[roturas] aviso mandado por Telegram")
        return 0
    print(ocultar(f"[roturas] no se pudo mandar: {detalle}", token))
    return 0  # el aviso fallido no debe romper la actualizacion


if __name__ == "__main__":
    sys.exit(main())
