## 82. Monitor local: grandes cambios de precio (17/12)

`monitor/monitor.html` abre con `file://` sin servidor ni red. Después de la
primera ronda del 17/12 (02:14 ART) tiene **124 cambios**: 89 anteriores
(2–6/12) y **35 nuevos**. El archivo estático **no consulta ni actualiza**
precios; `monitor/Ver monitor.bat` regenera el visor.

### Medición reiniciada (17/12)

Playwright y la consulta previa confirmaron que VEA, COTO, Jumbo y Carrefour
respondían, y que había turno y proceso viejos del monitor sin actualizar
datos. La consulta previa de Átomo dio 39 lecturas. Se arrancó
`python -X utf8 monitor.py --duracion=2h` a las 02:14 ART (PID 10116), con
salida en `monitor/ronda17.log` y `monitor/ronda17.err`. Usa la muestra
original y no tocó la base. Primera ronda en 50.0 s, 0 errores; leyó 39 VEA,
40 COTO, 40 Jumbo, 40 Carrefour y 39 Átomo. Cambios: VEA 1, COTO 11, Jumbo 5,
Carrefour 8 y Átomo 10 (suma exacta 35). Esa corrida terminó a las 04:14 ART;
el seguimiento quedó desde entonces en la tarea **MarketMax - Monitor**.

### Seguimiento automático

`scripts/configurar_monitor.ps1` instala la tarea de usuario Windows
**MarketMax - Monitor**. Corre en segundo plano al iniciar sesión (2 min
después) y cada hora a los :01. `monitor/Ejecutar seguimiento.ps1` ejecuta
`monitor.py --una-pasada` y regenera `monitor.html`; el log diario queda en
`monitor/seguimiento-AAAA-MM-DD.log`. Cada ejecución respeta la espera de cada
súper (1–24 h). No consulta tiendas si no vence ninguno. Con Windows cerrado
no corre: reintenta la próxima hora al volver. El proceso orquestado toma un
lock para impedir que dos pasadas se pisen; no se comprobó contra la corrida
manual anterior ni durante la renovación del lock de Windows.

La tarea real corrió el 17/12 a las 02:39 ART y salió 0: respetó los intervalos
y regeneró el visor sin cambiar los 124 eventos. Una ejecución previa falló
(exit 1, parser de `--duracion`); corregido y probado. `--duracion=2h` sigue
disponible para una corrida manual acotada.

### Grandes cambios

Primera sección del visor: cada registro contra su precio anterior
(`despues - antes`), variación porcentual y orden por magnitud. El umbral
inicial es **50%**, editable; al 17/12 hay **16 cambios** de esa magnitud:
15 subas y 1 baja. Actualizado tras la primera ronda del 17/12; en esa ronda
hubo 3 subas y 1 baja de magnitud ≥50% (no todos los registros nuevos entran
en ese umbral). El umbral rechaza valores ≤0; vacío muestra la tabla vacía.
No es una comparación contra la base actual del comparador.

La tabla incluye fecha/hora argentina, producto, súper, precios y variación.
Al tocar una fila (o Enter/Espacio), el detalle filtra ese súper y ese día.
Se vuelve a todos los súpers desde el detalle. La etiqueta «tenía …» viene
del descuento guardado en la base local y puede cambiar con la sincronización;
el precio del monitor no es la misma medición diaria. Una suba grande puede
ser el fin de una promoción: el visor no la clasifica como aumento permanente.

`monitor/ver.py` genera la sección y conserva intervalo, mapa horario,
posibles EAN cruzados y SEPA. `tests/probar_monitor_grandes.py` prueba el
archivo con `file://`: 124 cambios, 16 resultados a 50%, umbral/subas/bajas,
filtros por teclado/ratón, retorno al detalle completo, rango, SEPA y ausencia
de red o errores JS. Compara los eventos con el JSONL de origen, sin
comparar los campos agregados desde la base. `tests/probar_monitor_cruzados.py`:
todo verde.
