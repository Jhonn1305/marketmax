# 16 — Revisión de `ratoneando-go`

Repositorio revisado: [matiasbontempo/ratoneando-go](https://github.com/matiasbontempo/ratoneando-go). Clon superficial al 21/12; último commit `8a1b5a9f125aa27362ec4f2996f195d7b632bff7` (2026-10-08).

## Qué es

- API de comparación de precios de supermercados argentinos usada por ratoneando.ar.
- **Go 1.26.6 + Gin**, Redis para caché y SQLite (`modernc.org/sqlite`) para historial. Configuración por `.env`; no tiene cliente de escritorio, Electron, PWA ni cuentas de usuario.
- Scrapers incluidos: Carrefour, COTO, Día Online, Disco, Farmacity, Jumbo, MasOnline, MercadoLibre y VEA.
- Rutas: `GET /`, `GET /raw`, `GET /history?source=&id=&days=` y `/health`.
- Licencia **MIT**, Copyright © 2024 Matías Bontempo. Se puede reutilizar con aviso de copyright; no asumir que las condiciones de scraping de terceros también son libres.

## Historial de precios: lo más relevante para MarketMax

El spec `docs/specs/price-history-and-index.md` (estado 2026-10-07) dice que la grabación estaba en producción en Railway con SQLite y que `/history` estaba construido para GraphQL del frontend; en el main revisado ya existen `history/store.go`, `controllers/price_history.go` y la ruta `/history`. El índice de inflación estaba sin construir.

Ideas aprovechables:

- **Identidad SKU `(source, id)`** y observaciones por día; en MarketMax sería por EAN/super, que ya está normalizado.
- **Grabar solo cambios** de precio/list_price y un latido cada 24 h; el gráfico diario arrastra el último precio conocido.
- **Cotas de cordura:** descartar precios >3x o <1/3 del último; si se repite tres veces, aceptarlo. Sirve para no ensuciar la trayectoria.
- **Historial bajo demanda:** `GET /history` devuelve la serie diaria y el frontend la pide solo al abrir la ficha. Encaja con el requisito de no acumular historial completo en el portable ([[15-Datos-portables-y-sincronizacion]]).
- **Mostrar solo cuando los datos alcanzan:** menos de ~5 observaciones o menos de ~14 días no se muestra “histórico”.
- **Fail-open:** si el historial falla, la búsqueda principal sigue funcionando.
- **Copia consistente con `VACUUM INTO`** cada 24 h; cuidado: el backup en el mismo volumen no protege de perder el volumen.
- **Spec honesto:** documenta bias de datos, límites de precios online y que el índice no es oficial.
- **Runbook VTEX:** el hash de persisted GraphQL se rota cada pocos meses; tienen `decode_vtex` y `verify_vtex`. Puede ayudar a endurecer los scrapers VTEX de MarketMax (VEA/Carrefour): detectar `PersistedQueryNotFound`, decodificar el hash nuevo y verificarlo antes de desplegar.

## Lo que no sirve para nuestro caso

- No hay cuentas, favoritos, listas, alertas, carrito, compras, sincronización offline ni app de escritorio/móvil.
- Es un backend **online de consulta en tiempo real**, con historial creado a partir de búsquedas; MarketMax ya tiene catálogo programado, EAN, SEPA, cuentas y paquete offline. No reemplaza la arquitectura actual.
- Su historial “search-driven” tiene sesgo hacia lo que la gente busca; MarketMax tiene mejor base para historial completo por catálogo.
- El código se declara de calidad no óptima por ser un proyecto de aprendizaje; conviene tomar el diseño, no copiar a ciegas.
- No contempla la legalidad de scrapear/republishar precios (el propio spec lo marca como riesgo). Antes de sumar tiendas nuevas hay que revisar términos y carga.

## Posibles usos concretos

1. Tomar el patrón de **historial bajo demanda y observaciones diarias** para el diseño portable.
2. Revisar `history/store.go` y el spec si queremos implementar sanity bounds y latido diario en MarketMax.
3. Reutilizar la idea de `decode_vtex`/`verify_vtex` para el chequeo de salud de VEA/Carrefour.
4. Tenerlas como referencia de comparación de precios; no importar sus scrapers sin revisar fuente, licencia, cambios y términos.
