# Ventana de Átomo — despertar la PC y liberarla cuando todo terminó

## El problema con la suspensión

La PC se suspende a los **30 minutos** de inactividad (S3; medido:
`STANDBYIDLE=1800`). El túnel de Átomo vive en la PC, y GitHub Actions lo usa a
las **08:17**. Si la PC está suspendida a esa hora:

```
08:17  cron-job.org dispara → Actions arranca → el túnel no responde
                                              → Átomo sale directo → BLOQUEADO
```

Y despertarla **cuando llega el pedido ya es tarde**: cuando vuelve la red,
`Atomo.py` ya terminó y falló.

## La regla que se pidió

> "que no se suspenda antes ni después, sino cuando las tareas estén
> confirmadas completas"

Un horario fijo **no puede** cumplir eso: la corrida tarda entre 20 y 35 minutos
y varía. Si se libera por reloj, se puede suspender en el medio.

**Por eso la ventana se cierra por hecho consumado, no por hora.**

## Cómo funciona

```
07:50  La tarea despierta la PC (WakeToRun) y corre ventana_atomo.bat
         │
         ├─ levanta el proxy + túnel
         ├─ publica la URL nueva en los secretos de GitHub
         └─ abre la VENTANA: la PC no se suspende
              │
              │  consulta GitHub cada 20 s
              │
08:17  cron-job.org dispara el workflow
         └─ ve la corrida EN CURSO → sigue manteniendo la PC despierta
              │
09:10  la corrida termina (success o failure)
         └─ VENTANA CERRADA → recién ahí la PC puede suspenderse
```

### Las tres garantías

| Garantía | Cómo se cumple |
|---|---|
| **No se suspende antes** | La ventana arranca a las 07:50, 27 min antes del disparo |
| **No se suspende durante** | Mientras haya una corrida `queued` o `in_progress`, la ventana sigue abierta |
| **Se libera cuando terminó** | Se cierra al ver la corrida de hoy `completed`, sea `success` o `failure` |

### Topes de seguridad

- **150 minutos** por defecto: si GitHub no responde, la PC no queda prendida
  toda la mañana.
- **Hora tope 09:30** (solo si la ventana arranca de madrugada). Si se abre a
  otra hora —una prueba a mano— el tope es relativo, no una hora del reloj.
- **Marcador `logs\ventana_atomo.lock`**: borrarlo libera la PC a mano
  (`ventana_atomo.py --cerrar`).

## Las piezas

| Archivo | Qué hace |
|---|---|
| `ventana_atomo.bat` | Levanta el túnel y después abre la ventana |
| `scripts\ventana_atomo.py` | Mantiene despierta y decide cuándo soltar |
| `scripts\crear_tarea_ventana.py` | Crea la tarea de las 07:50 con `WakeToRun` |

## El bug de `schtasks /create`

Para que una tarea **despierte** la PC hace falta `WakeToRun`, y **`schtasks
/create` no tiene bandera para eso**. La forma de ponerlo es exportar el XML,
editarlo e importarlo.

Pero ahí había otra trampa: **recrear la tarea con `/F` borra los valores puestos
por XML**. Se creó, se puso `WakeToRun`, y al recrear para ajustar la hora se
perdió sin aviso.

**Solución:** la tarea se crea **directo desde XML completo**, nunca con
`/create` y después un parche. Y `--ver` comprueba explícitamente
`<WakeToRun>true</WakeToRun>`, para que no vuelva a pasar en silencio.

Detalle que costó: el XML tiene que declarar `encoding="UTF-16"` **y** estar
guardado en UTF-16. Si declara UTF-8 pero el archivo es UTF-16, Windows
responde *"no se pudo cambiar la codificación"*.

## Cómo se probó

```
tests\probar_ventana.py        11 OK, 0 fallas   (la lógica de decisión)
tests\probar_ventana_vivo.py    6 OK, 0 fallas   (abre, se mantiene, cierra)
```

La lógica cubre los casos que importan:

| Caso | Resultado esperado | ✔ |
|---|---|---|
| Sin corridas | sigue despierta | ✅ |
| Corrida `in_progress` | sigue despierta | ✅ |
| Corrida `queued` | sigue despierta | ✅ |
| Solo la de ayer terminada | sigue despierta | ✅ |
| Una en curso + otra terminada | sigue despierta | ✅ |
| La de hoy terminada OK | **cierra** | ✅ |
| La de hoy terminada FALLIDA | **cierra** | ✅ |

## Uso

```powershell
# estado de la ventana
python scripts\ventana_atomo.py --estado

# liberar la PC ahora
python scripts\ventana_atomo.py --cerrar

# ver la tarea programada
python scripts\crear_tarea_ventana.py --ver

# borrarla
python scripts\crear_tarea_ventana.py --borrar
```

## Lo que reemplaza

La tarea `MarketMax - Actualizar` (06:30, que hacía todo el scraping en la PC)
**sigue deshabilitada**. Esta tarea nueva **no hace scraping**: solo mantiene el
túnel vivo para que Actions lo use.

## Nota sobre el arranque

`SetThreadExecutionState` está atado **al hilo que lo pide**. Si ese proceso
muere, la PC se suspende aunque la tarea no haya terminado. Por eso:

1. El script se re-ejecuta el pedido **cada 20 segundos**.
2. `MultipleInstancesPolicy=IgnoreNew`: no se abren dos ventanas.
3. `ExecutionTimeLimit=PT3H`: Windows cierra el proceso solo si se colgó.
4. El marcador tiene el PID, y se verifica con `tasklist` (nunca `os.kill`, que
   en Windows **mata** el proceso en vez de consultarlo).

## La regla que hace que no se cierre antes de tiempo

**La ventana NO se guía por el reloj, sino por corridas de GitHub.** Pero hay
una trampa que costó una simulación entera (ver sección 46 del estado):

> A las 07:50 **la corrida de hoy todavía no existe**. El listado de GitHub
> trae solo la de **ayer**, ya terminada.

La primera versión la tomaba como "terminó" y liberaba la PC **a los 2
segundos de abrir**, 27 minutos antes del disparo. La PC se suspendía, el túnel
moría, y Átomo volvía a fallar por bloqueo de IP.

Por eso la decisión es explícita (`estado_ventana()`):

| Situación | Qué hace |
|---|---|
| Hay una corrida `queued` / `pending` / `in_progress` / `waiting` / `requested` | Sigue despierta. **Ningún tope la corta.** |
| Hay una corrida de **HOY** `completed` (éxito o falla) | Libera la PC. |
| Solo hay corridas de ayer | Sigue esperando. |
| No hay ninguna corrida | Sigue esperando. |
| 120 min sin que aparezca ninguna de hoy | Libera la PC (red de seguridad). |

Para probarlo sin esperar a mañana:

```powershell
# el ensayo completo: abre, dispara, vigila y verifica
python tests\simular_ciclo.py

# solo la regla de fechas (26 verificaciones, instantáneo)
python tests\probar_ventana_antigua.py
```
