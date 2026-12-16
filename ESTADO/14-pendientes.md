## 14. Pendientes

| Tema | Estado |
|---|---|
| El monitor lee la API, no el carrito (Carrefour) | Sin corregir |
| Doble descuento aislado en Carrefour (Sidra Dadá, 1 de 20.962) | Anotado |
| Prueba de 20 fichas: 1 falla (crema dental, el carrito no ve la oferta) | Anotado |
| COTO no aporta nombre a la detección de conflictos | Limitación conocida |
| El endpoint de promos de Jumbo devuelve solo 6% del catálogo | A vigilar |
| `jumbo_session.json` renovar antes del 6/12 | Pendiente |
| Commit de git | No hecho |
| Verdulería de VEA: 2 bugs (EAN de granel + paginación por precio) | **CORREGIDO 9/12** (sección 33) |
| Aviso automático si un catálogo se rompe | **HECHO 9/12** (sección 33) |
| Jumbo: filtro de disponibilidad anulaba el de precio | **CORREGIDO 9/12** (sección 34) |
| Botón `+ Producto Manual` → 3 pestañas (Agregar/Editar/Configuración) | **HECHO 10/12** (sección 39) |
| Átomo se quedaba viejo: reintentos horarios + cola | **HECHO 10/12** (sección 40) |
| Respaldo de favoritos (export/import JSON) | **HECHO 10/12** (sección 41) |
| Respaldo completo antes de migrar a Actions | **HECHO 10/12** (sección 42) — verificado 66/66; **falta copiarlo fuera de la PC** |

**A vigilar — Jumbo:** antes había 4.664 descuentos (40%), ahora 701 (6%). La
muestra de 300 proyectaba ~370, así que el endpoint devuelve más de lo esperado,
pero no se puede descartar que se estén perdiendo promos reales.

**Corregido el 4/12 — promos desincronizadas:** los dos casos reportados (Pack
KREA de Jumbo y Gorro URB de VEA) tuvieron la misma raíz. Ver secciones 5, 6 y
7: el paso de promociones SÍ corría a diario, pero el rastro de lo que pasó el
18/11 se perdió. Para que no vuelva a pasar en silencio, el informe diario
(sección 8) ahora reporta **descuentos vencidos y nuevos** de cada corrida.

---
