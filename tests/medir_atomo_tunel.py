"""Medir Átomo por el túnel: cuántos pedidos aguanta antes de cortar.

Se prueba a distintos ritmos para ver si bajar la velocidad alcanza. NO toca la
base ni el catálogo: sólo cuenta pedidos y cortes.

Uso:
    python tests/medir_atomo_tunel.py --pausa 1.2 --hilos 2
    python tests/medir_atomo_tunel.py --pausa 3.0 --hilos 1
"""
import argparse
import statistics
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(r"D:\Escritorio\Workstation\MARKETMAX")))
from utils.http_proxy_tunel import SesionTunel, hay_tunel  # noqa: E402

BASE = "/atomo-ecommerce"
# Categorías chicas primero: si corta ahí, bajar el ritmo no va a alcanzar.
CATS = [(3, "almacen"), (81, "bebidas"), (226, "lacteos-fiambres")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pausa", type=float, default=1.2)
    ap.add_argument("--max-pedidos", type=int, default=60)
    a = ap.parse_args()

    print("túnel configurado:", hay_tunel())
    if not hay_tunel():
        sys.exit("no hay túnel: definí ATOMO_PROXY_URL y ATOMO_PROXY_TOKEN "
                 "(ver utils/TUNEL_ATOMO.md)")

    ses = SesionTunel("atomoconviene.com", verboso=True)
    hechos = cortes = 0
    seguidos = 0
    latencias = []
    t0 = time.time()

    try:
        for cid, slug in CATS:
            pagina = 1
            while hechos < a.max_pedidos:
                url = f"{BASE}/{cid}-{slug}" + (f"?page={pagina}" if pagina > 1 else "")
                t = time.time()
                html = ses.texto(url)
                dt = time.time() - t
                hechos += 1
                if html:
                    latencias.append(dt)
                    cortes_seguidos = 0
                    print(f"  [{hechos:3d}] ok   {dt:5.2f}s  {slug} p{pagina} "
                          f"({len(html):,} bytes)")
                else:
                    cortes += 1
                    seguidos += 1
                    print(f"  [{hechos:3d}] CORTE {dt:5.2f}s  {slug} p{pagina}")
                    if seguidos >= 3:
                        print("\n[FIN] 3 cortes seguidos: el sitio cortó la IP.")
                        return informe(hechos, cortes, latencias, t0)
                pagina += 1
                time.sleep(a.pausa)
    except KeyboardInterrupt:
        print("\n(interrumpido)")
    return informe(hechos, cortes, latencias, t0)


def informe(hechos, cortes, latencias, t0):
    dur = time.time() - t0
    print("\n" + "=" * 55)
    print(f"  pedidos   : {hechos}")
    print(f"  cortes    : {cortes}")
    print(f"  duración  : {dur:.0f}s")
    if latencias:
        print(f"  latencia  : media {statistics.mean(latencias):.2f}s  "
              f"máx {max(latencias):.2f}s")
        print(f"  ritmo     : {len(latencias) / dur:.2f} pedidos/s")
    print(f"  VEREDICTO : {hechos - cortes}/{hechos} pedidos OK")
    return 0 if cortes == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
