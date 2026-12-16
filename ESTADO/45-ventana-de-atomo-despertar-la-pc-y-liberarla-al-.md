## 45. Ventana de Átomo: despertar la PC y liberarla al terminar (10/12)

### El problema

La PC se suspende a los **30 minutos** de inactividad (S3, `STANDBYIDLE=1800`).
El túnel de Átomo vive en la PC, y Actions lo usa a las **08:17**. Si está
suspendida:

```
08:17 cron-job.org → Actions → el túnel no responde
                            → Átomo directo → BLOQUEADO
```

Despertarla cuando llega el pedido **ya es tarde**: para cuando vuelve la red,
`Atomo.py` ya falló.

### La regla que se pidió

> "que no se suspenda antes ni después, sino cuando las tareas estén
> confirmadas completas"

**Un horario fijo no puede cumplir eso**: la corrida tarda entre 20 y 35 min y
varía. Si se libera por reloj, se puede suspender en el medio.

**Por eso la ventana se cierra por hecho consumado, no por hora.**

```
07:50  tarea con WakeToRun despierta la PC
         └─ levanta túnel, publica URL, ABRE LA VENTANA
08:17  cron-job.org dispara
         └─ ve la corrida EN CURSO → sigue despierta
09:10  la corrida termina
         └─ VENTANA CERRADA → recién ahí puede suspenderse
```

### El bug que la prueba real encontró

Con `--max-min 2` (tope de duración corto), la ventana **se cerró a los 2
minutos con la corrida todavía en curso**. Es exactamente lo que se quería
evitar, y lo atajó la prueba, no la lectura del código.

**Causa:** los topes se evaluaban **antes** de consultar GitHub, así que no
sabían si había trabajo en curso.

**Arreglo — el orden importa:**

1. Primero se consulta GitHub.
2. Los topes **solo cortan si NO hay corrida en curso**. Si la hay, se avisa una
   vez y se sigue esperando.

Los topes existen para no dejar la PC prendida para siempre, **no para cortar el
trabajo**.

### El bug de `schtasks /create`

Para **despertar** la PC hace falta `WakeToRun`, y `schtasks /create` **no tiene
bandera para eso**. Hay que exportar el XML, editarlo e importarlo.

Pero **recrear con `/F` borra lo que se puso por XML**. Se creó, se puso
`WakeToRun`, y al recrear para ajustar la hora **se perdió sin aviso**.

**Arreglo:** la tarea se crea **directo desde XML completo**, nunca con
`/create` y después un parche. Y `--ver` comprueba explícitamente
`<WakeToRun>true</WakeToRun>`.

Detalle que costó: el XML tiene que declarar `encoding="UTF-16"` **y** estar
guardado en UTF-16. Si declara UTF-8 pero es UTF-16, Windows responde *"no se
pudo cambiar la codificación"*.

### Cómo se probó

```
tests\probar_ventana.py        15 OK, 0 fallas   (lógica de decisión)
tests\probar_ventana_vivo.py    6 OK, 0 fallas   (abre, se mantiene, cierra)
tests\probar_ventana_tope.py    2 OK, 0 fallas   (el tope NO corta en curso)
```

La prueba que importa es la tercera, con un tope de **1 minuto** a propósito:

```
[ 60s] corrida in_progress  ventana ABIERTA   <- se venció el tope
[100s] corrida in_progress  ventana ABIERTA   <- y sigue
20:21:30  [AVISO] se paso el tope pero hay una corrida en curso: se sigue esperando
20:24:58  corrida #8 TERMINADA (success): se libera la PC
20:24:58  VENTANA CERRADA (corrida #8 success)
```

### La tarea creada

```
MarketMax - Ventana Atomo     07:50 todos los días
  WakeToRun            true   <- despierta la PC
  StartWhenAvailable   true   <- si se la perdió, corre al volver
  ExecutionTimeLimit   PT3H   <- por si se cuelga
  ventana_atomo.bat           <- levanta túnel y abre la ventana
```

**No hace scraping**: eso sigue en Actions. La tarea `MarketMax - Actualizar`
(06:30, que hacía todo en la PC) **sigue deshabilitada**.

---
