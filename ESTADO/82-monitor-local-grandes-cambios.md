## 82. Monitor local: grandes cambios de precio (17/12)

`monitor/monitor.html` abre con `file://` sin servidor ni red. Probado con
Playwright al 17/12: los datos embebidos son del 2–6/12 (último evento
6/12 15:02 UTC), 89 cambios registrados. El archivo estático **no consulta ni
actualiza** precios; `monitor/Ver monitor.bat` regenera el visor.

### Grandes cambios

Primera sección del visor: cada registro contra su precio anterior
(`despues - antes`), variación porcentual y orden por magnitud. El umbral
inicial es **50%**, editable; al 17/12 hay **12 subas** de al menos 50% y
ninguna baja de esa magnitud en lo registrado. Debajo del 50% hay bajas.
No es una comparación contra la base actual del comparador.

La tabla incluye fecha/hora argentina, producto, súper, precios y variación.
Al tocar una fila (o Enter/Espacio), el detalle filtra ese súper y ese día.
Se vuelve a todos los súpers desde el detalle. La etiqueta «tenía …» viene
del descuento guardado en la base local y puede cambiar con la sincronización;
el precio del monitor no es la misma medición diaria. Una suba grande puede
ser el fin de una promoción: el visor no la clasifica como aumento permanente.

`monitor/ver.py` genera la sección y conserva intervalo, mapa horario,
posibles EAN cruzados y SEPA. `tests/probar_monitor_grandes.py` prueba el
archivo con `file://`: 89 cambios, 12 resultados a 50%, umbral/subas/bajas,
filtros por teclado/ratón, retorno al detalle completo, rango, SEPA y ausencia
de red o errores JS. `tests/probar_monitor_cruzados.py`: todo verde.
