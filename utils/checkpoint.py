"""checkpoint.py - permite que un scrape que falla se reanude donde quedo.

PROBLEMA QUE RESUELVE
Cuando un scraper se cae a la mitad (sitio caido, corte de red, PC que se
suspende), hoy se pierde TODO el trabajo: la proxima corrida empieza de cero.
Y peor: `load.py` no sabe si el JSONL esta completo, asi que puede marcar como
"sin stock" medio catalogo.

COMO FUNCIONA
El scraper guarda, junto al JSONL, un archivo `<jsonl>.estado.json`:

    {
      "fuente": "COTO",
      "iniciado": "2026-12-01T17:00:00",
      "actualizado": "2026-12-01T17:00:40",
      "pendientes": ["<id tarea>", ...],     # lo que FALTA hacer
      "completadas": ["<id tarea>", ...],    # lo que ya se hizo
      "errores": [{"cuando": ..., "detalle": ..., "tarea": ...}],
      "fallos_seguidos": 0,
      "terminado": false
    }

Al arrancar, si existe un estado NO terminado y de la MISMA fuente, el scraper
retoma solo `pendientes`. Si no existe o esta terminado, empieza de nuevo.

DIAGNOSTICO
Cada error queda anotado con su detalle (codigo HTTP, tipo de excepcion,
momento). Al final se imprime un resumen y se guarda en el log, para poder
responder "por que fallo" sin adivinar.
"""
import json
import os
import shutil
import time
from datetime import datetime
from pathlib import Path


class Checkpoint:
    """Estado de un scrape, con reanudacion y diagnostico."""

    def __init__(self, jsonl_path, fuente, verboso=True):
        self.jsonl = Path(jsonl_path)
        self.fuente = fuente
        self.verboso = verboso
        self.estado_path = self.jsonl.with_suffix(self.jsonl.suffix + ".estado.json")
        self.tmp_jsonl = self.jsonl.with_suffix(self.jsonl.suffix + ".parcial")
        self.estado = self._cargar()

    # ---------------- estado ----------------
    def _cargar(self):
        """Lee el estado previo. Solo reanuda si es de la misma fuente y no termino."""
        if not self.estado_path.exists():
            return self._nuevo()
        try:
            prev = json.loads(self.estado_path.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            return self._nuevo()

        if prev.get("fuente") != self.fuente:
            self._log(f"[checkpoint] el estado previo era de otra fuente "
                      f"({prev.get('fuente')!r}); se empieza de cero")
            return self._nuevo()
        if prev.get("terminado"):
            self._log("[checkpoint] el estado previo YA estaba terminado; se empieza de cero")
            return self._nuevo()
        if not prev.get("pendientes"):
            return self._nuevo()

        self._log(f"[checkpoint] REANUDANDO {self.fuente}: "
                  f"{len(prev.get('completadas', []))} tareas ya hechas, "
                  f"{len(prev.get('pendientes', []))} pendientes")
        return prev

    def _nuevo(self):
        return {
            "fuente": self.fuente,
            "iniciado": datetime.now().isoformat(timespec="seconds"),
            "actualizado": None,
            "pendientes": [],
            "completadas": [],
            "errores": [],
            "fallos_seguidos": 0,
            "terminado": False,
        }

    @property
    def reanudando(self):
        return bool(self.estado.get("completadas"))

    def _log(self, m):
        if self.verboso:
            print(f"[{datetime.now():%H:%M:%S}] {m}", flush=True)

    # ---------------- ciclo de vida ----------------
    def planificar(self, tareas):
        """Registra el plan completo. Si se reanuda, respeta lo ya completado.

        Devuelve la lista de tareas que FALTAN hacer.
        """
        tareas = list(tareas)
        if self.reanudando:
            hechas = set(self.estado.get("completadas", []))
            pendientes = [t for t in tareas if t not in hechas]
            self._log(f"[checkpoint] {len(tareas)} tareas en el plan nuevo, "
                      f"{len(tareas) - len(pendientes)} ya estaban hechas")
        else:
            pendientes = tareas
            self.estado["pendientes"] = list(tareas)
            self.estado["completadas"] = []
        self.estado["pendientes"] = list(pendientes)
        self.guardar()
        return pendientes

    def completar(self, tarea):
        self.estado["completadas"].append(tarea)
        try:
            self.estado["pendientes"].remove(tarea)
        except ValueError:
            pass
        self.estado["fallos_seguidos"] = 0
        self.actualizar()

    def error(self, tarea, detalle):
        self.estado["errores"].append({
            "cuando": datetime.now().isoformat(timespec="seconds"),
            "tarea": str(tarea)[:300],
            "detalle": str(detalle)[:500],
        })
        self.estado["fallos_seguidos"] = int(self.estado.get("fallos_seguidos", 0)) + 1
        self.actualizar()

    def guardar(self):
        try:
            self.estado_path.write_text(
                json.dumps(self.estado, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError as e:
            self._log(f"[checkpoint] no se pudo guardar el estado: {e}")

    def actualizar(self):
        """Guarda como mucho una vez por segundo: en un barrido son cientos de llamadas."""
        ahora = time.time()
        if ahora - getattr(self, "_ultimo_guardado", 0) >= 1.0:
            self.estado["actualizado"] = datetime.now().isoformat(timespec="seconds")
            self._ultimo_guardado = ahora
            self.guardar()

    def escribir_lineas(self, filas):
        """Agrega filas al JSONL parcial (se escribe de a bloques, no de a una)."""
        if not filas:
            return
        with self.tmp_jsonl.open("a", encoding="utf-8") as f:
            for o in filas:
                f.write(json.dumps(o, ensure_ascii=False) + "\n")

    # ---------------- cierre ----------------
    def terminar_ok(self):
        """Consolida el parcial sobre el JSONL final. Todo salio bien."""
        if self.tmp_jsonl.exists():
            self.tmp_jsonl.replace(self.jsonl)
        self.estado["terminado"] = True
        self.estado["actualizado"] = datetime.now().isoformat(timespec="seconds")
        self.estado["pendientes"] = []
        self.guardar()
        self.resumen()
        return 0

    def terminar_incompleto(self, motivo):
        """NO toca el JSONL final: lo que hay sigue siendo el catalogo bueno.

        El parcial queda para diagnosticar y el estado queda abierto, asi la
        proxima corrida reanuda solo lo pendiente.
        """
        self.estado["actualizado"] = datetime.now().isoformat(timespec="seconds")
        self.estado["motivo_final"] = str(motivo)[:500]
        self.estado["terminado"] = False
        self.guardar()
        self._log("")
        self._log(f"[FALLO] {motivo}")
        self.resumen()
        if self.tmp_jsonl.exists():
            self._log(f"         Los datos parciales quedan en {self.tmp_jsonl.name}")
        self._log(f"         El catalogo anterior NO se toco: {self.jsonl.name} sigue intacto.")
        self._log(f"         La proxima corrida reanuda desde aca "
                  f"({len(self.estado.get('pendientes', []))} tareas pendientes).")
        return 1

    def resumen(self):
        """Imprime el diagnostico: cuantas tareas, cuantos errores y de que tipo."""
        e = self.estado
        hechas = len(e.get("completadas", []))
        pend = len(e.get("pendientes", []))
        errs = e.get("errores", [])
        self._log(f"[checkpoint] {self.fuente}: {hechas} tareas hechas, {pend} pendientes, "
                  f"{len(errs)} errores")
        if errs:
            from collections import Counter
            tipos = Counter()
            for x in errs:
                d = x.get("detalle", "")
                clave = d.split(":")[0][:60] if ":" in d else d[:60]
                tipos[clave] += 1
            for k, n in tipos.most_common(5):
                self._log(f"             {n:>4}x  {k}")
            self._log(f"             primer error: {errs[0].get('cuando')} "
                      f"{errs[0].get('detalle', '')[:120]}")
            self._log(f"             ultimo error: {errs[-1].get('cuando')} "
                      f"{errs[-1].get('detalle', '')[:120]}")


def estado_de(jsonl_path):
    """Lee el checkpoint sin reanudarlo (para diagnostico o para load.py)."""
    p = Path(jsonl_path)
    st = p.with_suffix(p.suffix + ".estado.json")
    if not st.exists():
        return None
    try:
        return json.loads(st.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return None


def limpiar(jsonl_path):
    """Borra estado y parcial de un scrape (para forzar una corrida desde cero)."""
    p = Path(jsonl_path)
    for x in (p.with_suffix(p.suffix + ".estado.json"),
              p.with_suffix(p.suffix + ".parcial")):
        if x.exists():
            x.unlink()
