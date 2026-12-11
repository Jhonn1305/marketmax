"""La secuencia exacta de la mañana: ventana primero, corrida DESPUÉS.

Es el orden que el bug 1 rompía: a las 07:50 se abre la ventana y todavía no
hay corrida de hoy, así que GitHub solo muestra la de ayer.

Este script NO dispara la corrida: espera a que la ventana lleve un rato
abierta y recién ahí dispara, para copiar el hueco real de 27 minutos.
"""
import json
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent))
from simular_ciclo import api, token, ventana_abierta, BASE, REPO, WF_ID  # noqa: E402


def main():
    tok = token()
    if not tok:
        return 1
    # Cerrar cualquier ventana previa.
    subprocess.run([r"D:\Python\python.exe", "-X", "utf8",
                    str(BASE / "scripts" / "ventana_atomo.py"), "--cerrar"],
                   capture_output=True)

    # Asegurar que NO haya corrida activa: si la hay, no sirve de prueba.
    d = api(tok, f"/repos/{REPO}/actions/workflows/{WF_ID}/runs?per_page=3")
    activas = [r for r in d["workflow_runs"] if r["status"] != "completed"]
    if activas:
        print(f"[ABORTO] hay una corrida activa (#{activas[0]['run_number']});"
              " esperá a que termine")
        return 1
    ultimo = d["workflow_runs"][0]["run_number"] if d["workflow_runs"] else 0
    print(f"última corrida: #{ultimo} (ya terminada)")

    # 1. Abrir la ventana, como la tarea a las 07:50.
    print("\n[1] Abriendo la ventana SIN corrida de hoy, como a las 07:50")
    subprocess.Popen([r"D:\Python\python.exe", "-X", "utf8", "-u",
                      str(BASE / "scripts" / "ventana_atomo.py")],
                     cwd=str(BASE), creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(25):
        time.sleep(1)
        if ventana_abierta():
            break
    else:
        print("[FALLA] la ventana no abrió")
        return 1

    # ESTE es el momento que antes la cerraba: tiene que seguir abierta.
    print("[2] La ventana está abierta. Esperando 40 s SIN disparar nada")
    print("    (acá era donde se cerraba a los 2 segundos)")
    for i in range(20):
        time.sleep(2)
        if not ventana_abierta():
            print(f"[FALLA] se cerró sola a los {(i+1)*2} s SIN corrida de hoy")
            return 1
    print("    sigue ABIERTA despues de 40 s sin corrida -> bien")

    # 3. Recién ahora disparar, como cron-job.org a las 08:17.
    print("\n[3] Disparando la corrida (como cron-job.org)")
    api(tok, f"/repos/{REPO}/actions/workflows/{WF_ID}/dispatches", "POST",
        {"ref": "master"})
    numero = None
    for _ in range(30):
        time.sleep(3)
        d = api(tok, f"/repos/{REPO}/actions/workflows/{WF_ID}/runs?per_page=1")
        if d["workflow_runs"] and d["workflow_runs"][0]["run_number"] > ultimo:
            numero = d["workflow_runs"][0]["run_number"]
            break
    if numero is None:
        print("[FALLA] la corrida no apareció; la ventana sigue abierta")
        return 1
    print(f"    corrida #{numero} creada")

    # 4. La ventana tiene que seguir abierta pese a la corrida nueva.
    print("\n[4] Con la corrida corriendo, la ventana NO se puede cortar")
    t0 = time.time()
    while time.time() - t0 < 40 * 60:
        d = api(tok, f"/repos/{REPO}/actions/workflows/{WF_ID}/runs?per_page=1")
        r = d["workflow_runs"][0]
        print(f"[{int(time.time()-t0):4d}s] #{r['run_number']} {r['status']:12s}"
              f" ventana {'ABIERTA' if ventana_abierta() else 'CERRADA'}",
              flush=True)
        if not ventana_abierta() and r["status"] != "completed":
            print("[FALLA] se cerró con la corrida en curso")
            return 1
        if r["status"] == "completed":
            break
        time.sleep(15)

    # 5. Liberarse sola.
    print("\n[5] ¿Se liberó sola al terminar?")
    for _ in range(20):
        time.sleep(2)
        if not ventana_abierta():
            print("    SÍ")
            break
    else:
        print("[FALLA] terminó y sigue abierta")
        return 1

    est = json.loads((BASE / "logs" / "ventana_atomo.json").read_text(encoding="utf-8"))
    print(f"    motivo : {est.get('motivo')}")
    print(f"    minutos: {est.get('minutos')}")
    print(f"    {r['html_url']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
