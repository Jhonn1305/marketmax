## 27. VEA estuvo roto un día entero (y el bug de "OK con 0 filas")

### Lo que pasó

El 8/12, durante la limpieza de la carpeta, se borró `config.json`, que no está
versionado. VEA lo necesita para el `regionId` de Mendoza.

Sin él, VEA devolvió **`-1 SKUs` en todas las categorías** y bajó **0 productos**.
Pero el proceso salió con código **0**, y la cadena lo marcó:

```
vea_catalogo       OK          28.5s  (1 intento/s)
```

**El catálogo quedó vacío y nadie se enteró.** La base siguió mostrando los
6.462 precios de VEA del día anterior.

### La recuperación: no hizo falta ninguna cookie

El usuario sospechaba que la cookie había vencido. **No era eso.** VEA expone el
segmento de Mendoza sin autenticación:

```
GET https://www.vea.com.ar/api/segments?country=ARG&postalCode=5501
```

Pero **ese endpoint devuelve el `regionId` de Buenos Aires** (Chivilcoy,
Santiago del Estero...). El de Mendoza está en la base64 con otro valor:

```
SW#jumboargentinav171sarmientoyalen     <- el que funcionaba
```

Se armó el `vtex_segment` con **ese** `regionId` y el resto del JSON devuelto
por `/api/segments`. Resultado de la prueba:

```
FINAL: 23060 productos, 6839 disponibles
```

Contra los 6.462 que había en la base: **coincide**.

**Conclusión:** VEA no tiene "sesión que vence". Tiene una **configuración
estática** (`regionId` + `channel=34`) que se puede recalcular en cualquier
momento. Si algún día cambia, se regenera con la misma consulta.

### El arreglo de fondo: `--check` por etapa

`utils\verificar_catalogo.py` cuenta las filas reales de cada JSONL:

| Catálogo | Mínimo | Qué cuenta |
|---|---|---|
| vea | 5.000 | filas + con stock |
| coto | 8.000 | filas + con stock |
| jumbo | 2.000 | filas + con stock |
| carrefour | 3.000 | filas + con stock |
| atomo | 500 | filas + con stock |
| vea_promos / jumbo_promos | — | que haya promociones |

`utils\cadena.py` ahora corre ese check **después** de cada etapa:

```
[check] OK    vea_catalogo_v4.jsonl: 23,060 filas, 6,839 con stock, 0 con promo
```

Si el check falla, **la etapa pasa a FALLIDA aunque el proceso haya salido con 0**.

**Verificado:**

| Caso | Código | Mensaje |
|---|---|---|
| catálogo real (coto) | **0** | `38,802 filas, 38,802 con stock` |
| catálogo vacío (VEA renombrado) | **1** | `0 filas (minimo 5,000). El scraping probablemente fallo.` |

### Corrida completa del 9/12 con todo andando

```
vea_catalogo       OK    86.7s     [check] 23,060 filas, 6,839 con stock
vea_promos         OK    15.2s     [check] 1,806 con promocion
coto               OK    33.0s     [check] 39,181 filas, 26,140 con stock
jumbo_catalogo     OK    52.9s     [check] 10,891 filas
jumbo_promos       OK    10.3s     [check] 4,527 con promocion
carrefour          OK   742.5s     [check] 20,866 filas, 7,415 con stock
atomo              OK    81.0s     [check] 3,321 filas
carga              OK   124.2s
informe            OK     0.7s
TOTAL 19.1 min
```

Y las etapas nuevas al final: `[4/5] paquete publicado`, `[5b] Telegram`
(sin avisos, porque la campanita está vacía).

**Dato clave para la migración:** **Carrefour tarda 742 s de los 1.146 s
totales (65%).** Es el que define cuánto tarda todo.

### Horario cambiado

`MarketMax - Actualizar` pasó de **8:00 a 6:30**.

---
