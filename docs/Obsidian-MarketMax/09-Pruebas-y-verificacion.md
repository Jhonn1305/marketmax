# 09 — Pruebas y verificación

## Ejecutadas después de la limpieza (21/12)

- `tests/prueba_cuentas_local.py` → **PRUEBA_REAL_OK**. Verificó invitado sin datos privados, aislamiento de tres cuentas, cierre/movimiento/reapertura, actualización de catálogo sin tocar cuentas, cambio de contraseña y reapertura con la nueva contraseña.
- `tests/prueba_cuentas_reales.py` → **PRUEBA_REAL_CUENTAS_OK**. Lectura real: `raderlycampos` 13 favoritos propios; `juanserra` 0.

## UI y funcionalidad (20–21/12)

Playwright sobre el paquete vigente:

- 50 tarjetas en la grilla con datos reales.
- 50 links **Ver tienda** presentes; el primero era una URL válida de VEA.
- Leyenda `-76% más barato`; sin `vs. 2º`.
- **Ver más** abrió el modal como invitado y como usuario; `currentHistoryData` fue un arreglo de 22 fechas en la prueba.
- Login de `juanserra`, favorito marcar/desmarcar, carrito `0 → 1 → 0`, búsqueda, chip de categoría y toggle tabla/tarjetas.
- Pestañas Inventario e Historial siguen abriendo.
- Móvil 390 px: sin overflow horizontal; grilla de dos columnas.
- Luego de la limpieza, las pruebas de cuentas se ejecutaron de nuevo y pasaron.

## CI

- `Prueba de cuentas locales`: run `50698544919`, conclusión `success`, ejecutada el 21/12 sobre `9dab36e`. Esa corrida es anterior a las correcciones finales de “Ver más”, “Ver tienda” y el texto de ahorro.
- Las correcciones `46e67aa` y `3a9d239` (hoy `1e6add0` tras reescribir) se validaron localmente. **No se relanzó el CI después de esas correcciones ni después del barrido.**

## Límites

- No se rearmó el EXE/ZIP después de la limpieza; se probó el paquete vigente y la página actual.
- No se ejecutaron todas las pruebas de scrapers (algunas requieren red o sesiones).
- Los tests viejos que apuntaban a `dist/paquete/MarketMax.html` se movieron con ese snapshot a cuarentena; sus rutas están en el manifiesto.
- `tests/carrefour/interceptado.json` quedó redactado y sin la clave.
- La prueba de envío diario real de alertas a Telegram y el flujo entrante de Telegram siguen sin verificación de punta a punta.
