## 77. La PC se sincroniza sola con el Release (16/12)

### El problema
Desde el 10/12 la actualizacion diaria la corre GitHub Actions en la nube y
**la base de la PC quedo congelada en la fecha de la ultima corrida local**
(el 14/12). El servidor, el monitor y el visor leen ESA base
(`db/marketmax.db`), asi que las herramientas de monitoreo mostraban dias
atrasados.

### La solucion: `utils/sincronizar_local.py`
- Mira el ultimo Release (`datos-AAAA-MM-DD`) y lo compara con
  `MAX(date)` de `price_history` en la base local.
- Si el Release es mas nuevo, baja `marketmax-paquete.zip` (el mismo que usa
  el .exe de mama) y aplica en la base local:
  - `products` (name, brand, cats, quarantine, quarantine_reason)
  - `store_prices` (price, unit_price, link, available, discount)
  - `price_history` (historial del paquete + la foto del dia; INSERT OR IGNORE,
    no borra fechas anteriores)
  - `stores` (los 5 supers)
  - `db/sello_antes.json`
  **NO toca** `users`, `watchlist`, `notificaciones`, carrito, etc.
- Guarda el zip en `logs/ultimo_paquete.zip` (cache; `--ultimo` lo usa si no
  hay internet). `--ver` solo informa. Si no hay internet sale 0 (no rompe).
- Probado: base 14/12 -> **16/12** (51.917 productos, 70.373 precios,
  983.091 puntos de historial, los 5 supers al 16/12); usuarios, watchlist y
  notificaciones intactos. Backup previo:
  `db/marketmax_backup_20261216.db`.

### Tarea programada: `MarketMax - Sincronizar`
`scripts/configurar_sincronizar.ps1` (corrido) instala una tarea de Windows
que corre **al iniciar sesion** (delay 1 min) `python -X utf8
utils/sincronizar_local.py`. Runa ahora y salio con codigo 0.

Estado de las tareas (16/12):
| Tarea | Estado |
|---|---|
| MarketMax - Actualizar | Disabled (lo hace Actions) |
| MarketMax - Guardian | Disabled |
| MarketMax - Ventana Atomo | Disabled (obsoleta, seccion 60) |
| **MarketMax - Sincronizar** | **Ready** |

### Atomo: el tunel de casa NO esta migrado
Juan pregunto si el tunel quedo "deprecated" porque ya migro Atomo a que corra
fuera de su PC. **No**: Atomo sigue necesitando la PC porque el sitio le
bloquea la IP a GitHub Actions. `utils/TUNEL_ATOMO.md` y la seccion 44 lo
explican: el quick tunnel (`trycloudflare.com`) lo levanta `tunel_atomo.py`
cuando la PC arranca y sube la URL a los secretos `ATOMO_PROXY_URL` /
`ATOMO_PROXY_TOKEN`; `ATOMO/Atomo.py` lo usa solo si `hay_tunel()`. Con la PC
apagada ese secreto apunta a una URL muerta -> Atomo falla (es degradacion
limpia). `atomo_cola.yml` (cada hora) reintenta; si la PC esta prendida,
funciona. Lo que SI quedo obsoleto es la **ventana de Atomo** (seccion 60,
tarea `MarketMax - Ventana Atomo` ya deshabilitada).
**Queda pendiente decidir** si se quiere dejar Atomo "solo Actions": hoy no se
puede (bloqueo de IP); habria que agregar otro proxy fuera de la PC.


---
