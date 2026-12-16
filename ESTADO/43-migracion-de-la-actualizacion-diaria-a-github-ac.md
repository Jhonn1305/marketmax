## 43. Migración de la actualización diaria a GitHub Actions (10/12)

### El hallazgo que cambió el plan: **el cron de GitHub no dispara**

Antes de migrar nada había que confirmar que el disparador funciona. **No
funciona.**

| Prueba | Resultado |
|---|---|
| `atomo_cola.yml`, cron cada hora, 6 horas | **0 corridas** por `schedule` |
| `prueba_cron.yml`, cron cada 10 min, minutos 7 y 37 | **0 corridas** |
| Todas las corridas del repo, sin filtro | **3, todas `workflow_dispatch`** |

Descartado uno por uno: el workflow está `active`, vive en `master` (la rama por
defecto), el repo es **público**, no está archivado, Actions está habilitado,
la cuenta no está suspendida y hubo commits el mismo día (así que no es la
suspensión por 60 días).

Se probó también cambiar la **expresión** del cron (no solo un comentario),
porque GitHub relee la expresión y a veces eso refresca el registro. Nada.

Es un problema conocido de GitHub
([1](https://github.com/orgs/community/discussions/213232),
[2](https://github.com/orgs/community/discussions/213757),
[3](https://github.com/orgs/community/discussions/213360)).

**Consecuencia: el disparador NO puede ser el `schedule` de GitHub.** Se queda
en el workflow (por si algún día empieza a andar) pero la actualización diaria
la dispara **cron-job.org**.

### Lo que se completó en `actualizar.yml`

El workflow tenía **5 pasos**; la PC hace **8 etapas**. Faltaban cuatro, y sin
ellas migrar habría sido una pérdida de funciones:

| Etapa | Qué hacía la PC y Actions no |
|---|---|
| **2. SEPA** | Certificar 1/7 del catálogo por día contra el portal de datos abiertos |
| **3. Historial** | `export_history.py`, los datos de los gráficos |
| **4. Paquete** | Armar y **publicar en Releases** el paquete de la PC de mama |
| **5/6/7. Avisos** | Campanita, Telegram y control de roturas |
| **8. Commit** | Guardar los catálogos y el historial en el repo |

Ahora son **14 pasos**, en el mismo orden que `actualizar.bat`.

### El bloqueante real: `avisos_diarios.py` necesitaba un servidor

Ese script hablaba con `http://127.0.0.1:3000` para pedir
`/api/alertas/pendientes`. **En un runner de Actions no hay servidor**: la etapa
se caía siempre.

Se reescribió para calcular lo mismo **directo de la base**, con la misma SQL y
las mismas reglas que `calcularAlertas()` de `server.js`. Para que las dos no se
separen, `tests\probar_avisos.py` crea una cuenta con campanita puesta en 40
productos reales y compara:

```
servidor: 21 avisos | python: 21 avisos
los MOTIVOS coinciden      OK
```

### Cómo se probó

```
tests\probar_etapas_actions.py   4 OK, 0 fallas   (las 4 etapas nuevas en local)
tests\probar_avisos.py           5 OK, 0 fallas   (python vs servidor)
```

Y la corrida completa en Actions, disparada con la **misma URL y el mismo
cuerpo** que va a usar cron-job.org:

```
POST /repos/Jhonn1305/marketmax/actions/workflows/447551753/dispatches
  HTTP 204  (disparado)
corrida #3 id=48613947911
```

### Configurar cron-job.org

Está todo en **`utils\CRONJOB.md`**: la URL, los 4 headers, el cuerpo y el paso
a paso. El token se lee con:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tests\ver_credencial.ps1
```

(Es el mismo token que usa `git push`, guardado por el Credential Manager.)

### Convivencia, no corte

**La tarea de la PC NO se apaga todavía.** Durante 2 semanas corren las dos:

| | PC | cron-job.org → Actions |
|---|---|---|
| Hora | 06:54 | 08:17 (11:17 UTC) |
| Qué hace | las 8 etapas | las mismas 8 |

No se pisan: la PC corre antes y Actions después. Si una falla, la otra deja los
datos del día. **El rollback es volver a habilitar la tarea de la PC** — por eso
no se borra, solo se deshabilita.

### Trampa al escribir esto

PowerShell **destroza el Python inline**: `python -c "..."` con comillas,
`\n` o `{}` termina en `SyntaxError` una y otra vez. Pasó cinco veces en este
turno. La regla es no pelear: **escribir un `.py` y correrlo.**

### La primera corrida completa: VERDE con cinco etapas rotas

La corrida #3 (#48613947911) salió **`success` en 20,7 min**. Pero el log
mostraba otra cosa:

| Etapa | Resultado real |
|---|---|
| 1. Scraping | OK — VEA 46.789 · COTO 39.213 · Jumbo 16.266 · Carrefour 21.026 |
| Átomo | **FALLÓ** (bloqueo de IP, esperado desde Actions) |
| 2. SEPA | OK — 334 MB, 7.507 productos verificados |
| 3. Historial | OK — 52.072 puntos |
| 4. Paquete | **FALLÓ** `no such table: users` |
| 5. Avisos | **FALLÓ** `no such table: users` |
| 6. Telegram | **FALLÓ** faltan los secretos |
| 7. Roturas | OK |
| 8. Commit | OK (con un rebase) |

**El job decía "success" con dos etapas muertas.** Cada etapa lleva
`continue-on-error` para que un súper caído no frene a los demás, y nada al
final miraba el resultado. Es **el mismo "OK con 0 filas" de la sección 27**,
otra vez, con otra ropa.

### Bug 1: la base en Actions se crea a medias

`db/load.py` creaba **5 tablas** (`products`, `stores`, `store_prices`,
`price_history`, `manual_products`). Las **13 de usuarios** (`users`,
`watchlist`, `notificaciones`, `alertas_*`, `grupos`…) las creaba
`app/server.js`, porque en la PC el servidor siempre está y la base ya existe.

**En un runner no existe nada:** `db/marketmax.db` está en `.gitignore` y la
máquina arranca limpia. Así que `load.py` funcionaba, y después todo lo que toca
usuarios se caía. Nunca pasó en la PC porque ahí la base ya tiene todo.

**Arreglo:** las 18 tablas en `db/esquema.py`, un solo lugar, y `load.py` las
crea todas antes de cargar. En la PC es inocuo (`CREATE TABLE IF NOT EXISTS`).

La prueba que faltaba, `tests\probar_esquema_runner.py`, corre contra una base
**que no existe**:

```
load.py sobre base nueva      -> 18 tablas, 103k productos
avisos_diarios                -> OK (antes: no such table: users)
build_paquete                 -> OK (antes: no such table: users)
esquema sobre la base real    -> idempotente, sin error
```

**10 OK, 0 fallas.**

### Bug 2: el verde escondía los fallos

`utils/resumen_final.py` corre al final y **sale con 1 si algo se rompió de
verdad**. Conoce un fallo esperado (Átomo desde Actions) y lo informa sin
romper. Además chequea que la base tenga productos y que existan el historial y
el paquete.

Es la respuesta estructural al "OK con 0 filas": **el verde pasa a decidirse
por lo que se produjo, no por el código de salida.**

### Bug 3: las etapas de Telegram "fallaban" sin secreto

`enviar_telegram.py` salía con **1** si faltaba `config.txt` con el token. En
Actions los secretos son opcionales: no tenerlos no es un error. Ahora imprime
`[SALTEADO]` y sale con 0, explicando qué secreto cargar.

(`avisar_roturas.py` ya salía con 0; solo el texto confundía.)

### Átomo desde Actions: no se arregla, se espera

El sitio **bloquea las IPs de datacenter**. Es el mismo bloqueo del 2/12, ahora
por la IP del runner. Reintentar no sirve. Mientras conviva con la PC, Átomo lo
trae la PC; y si algún día es solo Actions, lo cubre `atomo_cola.yml` cuando
corra desde otro lado.

Está anotado como **fallo esperado** en `resumen_final.py` para que no ensucie
el resultado.

### La migración quedó hecha (10/12, 17:20)

**La PC ya no actualiza.** La tarea `MarketMax - Actualizar` está
**deshabilitada**. Desde hoy la actualización diaria la dispara cron-job.org a
las **11:17 UTC (08:17 Mendoza)** y la corre GitHub Actions.

Verificado con una corrida **real de cron-job.org** (no mía):

```
corrida #5  id=48624819907  19:09 UTC  workflow_dispatch
16/16 pasos en verde · 29 min
  base: 90.097 productos · 121.648 precios · 18 tablas
  OK vea_catalogo 73.8s   OK jumbo_promos     6.9s
  OK vea_promos    7.2s   OK carrefour      341.8s
  OK coto         18.0s   FALLO atomo      1192.5s (bloqueo de IP, previsto)
  OK jumbo_catalogo 52.6s OK carga            6.0s
  OK informe 0.4s · historial 0.4 MB · paquete 3.1 MB
=== todo bien ===
```

Commit `Datos 2026-12-10 (Actions)` y release publicados. La PC tenía hoy
**su última corrida propia** a las 06:30 (código 0) antes de apagarse.

### Qué tarea de la PC se apagó y cuál NO

| Tarea | Estado | Por qué |
|---|---|---|
| `MarketMax - Actualizar` | **Deshabilitada** | Era la actualización diaria de las 06:30 |
| `MarketMax - Guardian` | **Sigue corriendo** | Mantiene el servidor y el túnel para la PC de mama. No tiene nada que ver con el scraping. |

**Ojo con `NextRunTime`:** después de deshabilitarla, Windows **sigue mostrando
"11/12/2026 06:30"** como próxima ejecución. Es la hora calculada, no que vaya a
correr: `State = Disabled` es lo que manda.

### Cómo volver atrás (30 segundos)

```powershell
Enable-ScheduledTask -TaskName "MarketMax - Actualizar"
```

Eso es todo: la PC vuelve a hacer las 8 etapas a las 06:30. La tarea **no se
borró**, solo se deshabilitó, justamente para esto.

### Qué conviene mirar las primeras 2 semanas

`python tests\estado_migracion.py` muestra de un vistazo: si la tarea de la PC
sigue apagada, las últimas corridas de Actions y el horario esperado.

Si un día **no aparece corrida nueva**, el problema está en cron-job.org (el
historial del job dice el código HTTP de cada intento), no en el workflow.

### Dos cosas que quedaron anotadas

- **El token de GitHub se pegó en el chat** y quedó escrito en el historial. Se
  ofreció cambiarlo y el usuario prefirió dejarlo. Si algún día se rota, hay que
  actualizar el header `Authorization` en cron-job.org. Se lee con
  `tests\ver_credencial.ps1`.
- **Átomo desde Actions es intermitente**: anduvo en las corridas #4 y #5 lo
  bloqueó. Es el firewall del sitio contra IPs de datacenter, no un bug. Mientras
  tanto el catálogo de Átomo se usa del último día que entró.
