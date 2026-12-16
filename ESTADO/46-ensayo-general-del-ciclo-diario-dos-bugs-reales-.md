## 46. Ensayo general del ciclo diario: dos bugs reales (10/12)

Se simuló el ciclo completo a las 21:10 en vez de esperar a las 07:50 del día
siguiente: abrir la ventana, disparar Actions a mano (como hace cron-job.org),
vigilar que no se corte, y comprobar que se libera sola.

**La simulación encontró dos fallas que la prueba de escritorio no veía.**

### Bug 1: la ventana se cerraba 2 segundos después de abrir

```
=== 1. Abriendo la ventana (igual que la tarea a las 07:50) ===
ventana ABIERTA
=== 2. Disparando ACTUALIZAR (como cron-job.org a las 08:17) ===
[   0s] #9 queued   ventana CERRADA
[FALLA] la ventana se cerró CON LA CORRIDA EN CURSO
```

En el log:

```
21:10:56  VENTANA ABIERTA 21:10 — la PC no se suspende
21:10:58  corrida #8 TERMINADA (success): se libera la PC
```

**La causa.** A las 07:50 todavía no existe la corrida de hoy, así que el
listado de GitHub trae **solo la de ayer, ya `completed`**. El código la tomaba
como "terminó" y liberaba la PC. Esto pasaba **27 minutos antes** de que
cron-job.org disparara: la PC se suspendía, el túnel se moría, y Átomo volvía
a fallar por bloqueo de IP — el problema exacto que la ventana existe para
evitar.

Es el caso **normal**, no raro: pasa todos los días, porque la ventana siempre
abre antes del disparo.

**La corrección (2 intentos).** El primer intento fue "solo cierra con una
corrida de **HOY**". No alcanzó: durante las pruebas del 10/12 se dispararon
corridas a las 19:08, 20:08 y 21:19. Todas son "de hoy", pero ninguna es la
diaria. Una prueba que corra entre las 07:50 y las 08:17 haría que la ventana
se cerrara creyendo que ya está todo hecho.

El criterio que sí sirve: **la corrida del día es la que se crea desde las
08:02** (15 min antes del disparo de cron-job.org) **en adelante.** Una corrida
que ya estaba en curso al abrir la ventana se atiende igual, sin mirar la hora.

| Situación | Antes | Ahora |
|---|---|---|
| Solo corridas de ayer | **cierra** | espera |
| Prueba de las 21:19 | **cierra** | espera |
| Corrida desde las 08:02, terminada | cierra | cierra |
| Corrida activa (5 estados) | espera | espera |
| No hay ninguna corrida | **cierra** | espera |

Los estados que cuentan como "en curso" ahora son una lista explícita
(`queued`, `pending`, `in_progress`, `waiting`, `requested`), no `!= completed`.

**Red de seguridad nueva:** si pasan **120 min** y nunca apareció la corrida
del día (`TOPE_SIN_CORRIDA_MIN`), se libera igual. Sin esto, si cron-job.org se
caía, la PC quedaba prendida para siempre. El tope de duración por defecto
pasó de 150 a **210 min** para que esta red actúe antes que él.

### Bug 2: dos corridas se pisan al commitear (encontrado por el bug 1)

Cuando la ventana se cerró antes de tiempo, el disparo quedó suelto y se
crearon **dos corridas simultáneas** (#9 y #11). Las dos bajaron los mismos
catálogos y las dos intentaron commitear. La #11 murió así:

```
git pull --rebase --autostash
CONFLICT (content): Merge conflict in CARREFOUR/carrefour_catalogo_v1.jsonl
CONFLICT (content): Merge conflict in JUMBO/jumbo_catalogo_v1.jsonl
CONFLICT (content): Merge conflict in db/history/price_history.jsonl.gz
error: could not apply 7dd8001... Datos 2026-12-11 (Actions)
```

Los catálogos `.jsonl` y el historial `.gz` **están marcados como binarios**
en `.gitattributes` (llevan precios crudos, no son texto legible), así que
`git` no puede fusionarlos: dos corridas del mismo día los escriben distinto y
el rebase no tiene salida.

**La corrección** en `actualizar.yml`, paso 8:

```bash
git push || {
  git pull --rebase --autostash -X ours && git push
} || {
  echo "::error::no se pudo publicar el commit"
  exit 1
}
```

`-X ours` hace que, cuando no se puede fusionar, **gane el lado de esta
corrida** (que bajó sus datos después). Nadie pierde días anteriores: esos
viajan en los commits que se están rebasando.

**Verificado reproduciendo el conflicto en un repo temporal:**

```
--- SIN -X ours ---
  CONFLICT (content): Merge conflict in cat.jsonl
  error: could not apply 5f79170... B
--- CON -X ours ---
  Successfully rebased and updated refs/heads/master.
  push tras -X ours: OK
```

### Qué quedó probado y qué no

**Probado en vivo, de punta a punta** (corrida #11, 31 min):

```
[   0s] #11 pending      ventana ABIERTA
[ 460s] #11 in_progress  ventana ABIERTA
...
[1570s] #11 completed    ventana ABIERTA
corrida #11 TERMINADA: failure
ventana CERRADA sola despues de la corrida
  motivo: corrida #11 failure
  minutos: 31.3
```

31 minutos despierta sin cortarse, y se liberó sola. (La corrida salió
`failure` por el bug 2, no por la ventana.)

**Probado con las horas y los datos reales** de la API, simulando la ventana de
mañana a las 07:50: `('sin_corrida_hoy', None)` — no se cierra. Con las
corridas reales de hoy (#11 21:19, #9 21:11, #8 20:08) descartadas como "del
día", porque ninguna es la del disparo.

**NO probado en vivo:** el hueco de verdad de 07:50 → 08:17. Hoy es 10/12 a las
22:00, así que la corrida diaria de hoy ya terminó y abrir la ventana ahora
**hace bien** en cerrarse — verificado: libera con la #11 al instante, que es
el comportamiento correcto para esa hora. Para reproducir el hueco de la
mañana haría falta mentirle al reloj del sistema.

Lo que cierra ese riesgo son las **22 verificaciones** de
`probar_ventana_antigua.py` (con los `created_at` reales de esas corridas) y
`probar_ventana_manana_real.py`, que le pide a GitHub las corridas de verdad y
pregunta qué haría mañana a las 07:50. **La prueba de fuego es mañana a las
07:50.**

### Pruebas agregadas

| Archivo | Qué fija |
|---|---|
| `tests\probar_ventana_antigua.py` | **22 verificaciones.** Que corridas de ayer (y las pruebas de las 21:19) no cierren la ventana; que la de las 08:17 sí; los 5 estados activos; bordes de medianoche. Usa los `created_at` **reales**. |
| `tests\probar_ventana_manana_real.py` | Consulta GitHub de verdad y pregunta qué haría mañana a las 07:50. |
| `tests\simular_ciclo.py` | El ensayo completo reproducible: abre, dispara, vigila y verifica los datos. |
| `tests\diagnostico_retraso_github.py` | Mide cuánto tarda GitHub en mostrar una corrida nueva. |

**Regresión:** `probar_ventana.py` 15 OK, `probar_ventana_vivo.py` 6 OK,
`probar_ventana_tope.py` 2 OK, `probar_ventana_antigua.py` 22 OK,
`probar_ventana_manana_real.py` OK, `probar_cola_atomo.py` 18 OK,
`probar_esquema_runner.py` 10 OK, `probar_avisos.py` 5 OK,
`probar_etapas_actions.py` 4 OK obligatorias.

### Ojo con la concurrencia

`actualizar.yml` tiene `concurrency: group: actualizar`. **Eso encola, no
descarta** (`cancel-in-progress: false`). Si se dispara dos veces, la segunda
espera y corre igual. Por eso dos corridas del mismo día son posibles y el
`-X ours` del bug 2 no es teórico.

---
