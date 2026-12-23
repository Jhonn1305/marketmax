# 26 — Bitácora 1.3.0

> Release de app `datos-2026-12-21`, `app-update.json` = **1.3.0**. Catálogo usado por la app: **`2026-12-22-d9ee9e7063`** en `datos-2026-12-22-fotos2-caidas`.

## Cambios implementados

1. **Título de ventana:** `MarketMax (1.3.0) · <dato curioso>`. El dato cambia en cada apertura. Ya no dice «Copia visual».
2. **Capas:** la cabecera con el logo queda por encima del buscador y de su dropdown. La cabecera tiene `z-index:100`; el buscador `60`; la fila de categorías `40`.
3. **Cinta de controles:** «Todas las categorías» y «Gestionar» comparten una cinta/cápsula con fondo y sombra propia.
4. **Datos viejos / Ramazzotti:** el catálogo no llegaba a la vista porque la actualización podía terminar antes de que la página escuchara el evento, o quedar frenada por un diálogo abierto. Se corrigió el aviso diferido y ahora, en los primeros 30 s, la app recarga sola al aplicar datos. Además reintenta cada 2 min si falla y refresca cada 15 min. Si el catálogo igual está viejo, la app no debería quedar hasta reiniciar.
5. **Búsqueda tolerante:** si no hay coincidencia exacta, acepta un error de tipeo (1 letra; hasta 2 en palabras largas). `Ramazzotti` y `ramazzoti` encuentran el producto.
6. **Ver más más rápido:** el historial, links y precios manuales se piden en paralelo (antes eran dos vueltas). Al iniciar, el proceso principal precarga los 10 shards de historial; además invalida la caché de historial cuando cambia el catálogo.
7. **Cuentas en portable:** `MarketMax.exe` local tiene `/api/local/register`; el adaptador ya no rechaza «Crear cuenta». La cuenta nueva recibe estado vacío (favoritos, listas, carrito, etc.). Validaciones: usuario de 3–32 caracteres, letras/números/punto/guion/guion bajo; clave de 6+.
8. **Crear/renombrar/mover listas:** se reemplazó `prompt()` —que Electron no soporta— por un diálogo propio (`#mm-prompt-modal`). «+ Nueva» y renombrar ya funcionan en portable.
9. **Filtros en vista lista:** se agregó un dropdown con **Más barato que en otro lado / Cayó el precio / Solo en este supermercado** y un título grande con el filtro activo. Al elegir una categoría sin resultados, prueba automáticamente los otros dos filtros y se queda con el primero que tenga productos. El filtro manual del usuario no se pisa.
10. **Caídas por tienda:** se recalcularon `caidas` y `caidas_por_super` para las ventanas 1/7/15/30/60/90 días. Cada tienda se compara contra su propio máximo; el resultado de «Entre todos» es la mayor caída entre tiendas. Se agregó el dropdown «Mayor caída de: Entre todos los supermercados / VEA / COTO / Jumbo / Carrefour / Átomo». El servidor y el modo local aceptan `caida_super`.
11. **Backend recompilado:** `dist/MarketMax.exe` y `dist/paquete-juanserra/MarketMax.exe` incluyen el registro local. El paquete Electron fue reconstruido con ese backend.

## Publicación

| Edición | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente | `dist/electron/MarketMax-1.3.0-portable.exe` | 119.185.368 | `11b4d5552730fc08ad6e63f79333cf881e52dad8bb405d3db3307a5a6e8b793b` |
| Developer | `dist/electron/MarketMax-Developer-1.3.0-portable.exe` | 121.107.681 | `7a87f081fab40c0bcfae5df3198bf403f6628fcc686777f8e2ad4e5662346226` |

El público de app usa `utils/publicar_app.py`: encontró el Release de app por `app-update.json`, verificó hashes, subió los dos EXE y el manifiesto, y **borró 1.2.1** del Release y de disco (229,2 MB). Quedan solo 1.3.0.

## Actualización de la PC de mamá

- Cada PC consulta GitHub por sí misma. No se puede empujar la actualización desde esta PC a la de ella.
- Al abrir su portable 1.2.1, a los ~5 s aparece **«Nueva versión 1.3.0 disponible»**. Hay que pulsar **Actualizar ahora**. Se descarga, se verifica la firma Ed25519 y se reemplaza el portable dejando un `.bak`; las cuentas y datos no se tocan.
- Si no aparece, abrir el `.exe` que usa su acceso directo una vez con internet. También se revisa cada 6 h.
- Después de actualizar, su app tendrá el arreglo de datos y búsqueda. La primera vez que abra 1.3.0 puede descargar el snapshot nuevo (~3,8 MB).

## Pruebas

- Portable/unpacked 1.3.0 con datos reales: título dinámico, catálogo `d9ee9e7063` con 51.853 productos, búsqueda `Ramazzotti` = 1 resultado, 0 errores JS.
- Registro de cuenta vía `/api/local/register`: 200; login: 200; `/api/local/me`: OK; estado vacío con las 10 claves; usuario duplicado: 409.
- Filtro de tabla: barra visible, 3 opciones, título grande, cambio a caída y `caida_super=vea` sin errores.
- Fallback: categoría «Frutas y Verduras» sin resultados en diferencias salta a «Cayó el precio» y muestra 50 filas.
- Búsqueda tolerante: `shampo` encuentra Shampoo; `Ramazzotti` encuentra el aperitivo.
- Prompt nuevo: acepta texto y devuelve el valor; se cierra.
- `tests/probar_sintaxis_pagina.py`: OK.

## Pendientes / límites conocidos

- Las cuentas nuevas son **locales**. No tienen código de acceso del Worker (`config.accesos`), así que alertas Telegram/sync remoto de esa cuenta no están habilitados; favoritos, listas, carrito, compras y precios manuales sí funcionan en esa PC. Para habilitar sync habría que emitir un código y registrar su hash en `usuarios_alertas.json`.
- El auto-update de la app sigue pidiendo confirmación («Actualizar ahora» / «Más tarde»). No es silencioso.
- Android sigue documentado en [[24-Escalabilidad-talones-de-Aquiles-y-Android]]; no implementado.
- El carrito y el envío a tiendas están diseñados en [[25-Carrito-orden-y-envio-a-tiendas]]; Fase 1 (copiar/exportar/abrir tiendas/orden armada) todavía no está programada.
- El EXE sigue sin firma Authenticode (solo firmado el manifiesto de actualización).
