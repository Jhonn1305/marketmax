# 39 — Pantalla completa, paginadores y refactor (1.4.0)

## Cambios de UI

### Barra de vista lista

- `Mostrando` ahora tiene el mismo tamano que el titulo que acompana (`22px`), conserva mayusculas y formato.
- Orden: primero `Mostrando ... [filtro]`, debajo el picker `Más barato que en otro lado ▾` + controles.
- El menu del picker se alinea a la izquierda del boton (`left:0`) y ya no sale de pantalla.

### Secciones de tarjetas

- Cada seccion tiene ahora un paginador **arriba** debajo de sus controles:
  `‹ Anterior · Página 1 de 871 · Siguiente ›`.
- El paginador de abajo se conserva.
- Boton **⛶ Pantalla completa** en cada filtro (`diff`, `caida`, `excl`).
- La cabecera mantiene icono, titulo/subtitulo y controles a la derecha; en pantallas chicas los controles bajan.

### Pantalla completa

- Dialogo casi fullscreen (`98vw`, `94vh`) con grilla de **4 columnas** de tarjetas.
- Tamano de pagina configurable: `100`, `200`, `4 × 100 (400)`, `800`; por defecto **400**.
- Paginacion con **Principio / Anterior / info / Siguiente / Final**, arriba y abajo.
- Info: `Página X de Y · Mostrando A–B de total`.
- Incluye los controles del filtro (diferencia minima, caida, dias, tienda, etc.).
- Al cambiar filtro o tamano de pagina vuelve a pagina 1; el filtro tambien actualiza las secciones de fondo.
- Ctrl de filtro actualiza los controles principales (`#mindif`, etc.) y `MMD.controls`.
- El tamano de pagina se recuerda en `localStorage` (`mm_focus_pageSize`).
- Funciona para los tres filtros; usa el mismo `tarjeta()` y `observarImagenes()`.

### Otros ajustes

- Sombra clara mas marcada (`--mm-shadow`: `0 13px 32px rgba(14,38,92,.17), 0 3px 10px rgba(14,38,92,.09)`).
  Modo oscuro no cambia.
- Campanita inactiva en tarjetas: `grayscale(1)` + opacidad `.58`; activa queda normal.
- No se toco el modal de producto ni el historial.

## Pruebas (navegador, catalogo real)

- Paginador superior: `Página 1 de 871`; click siguiente -> `Página 2 de 871`.
- Pantalla completa `diff`: 400 tarjetas, 4 columnas de 330,8 px, `Página 1 de 27`,
  `Mostrando 1–400 de 10.451`.
- Siguiente -> pagina 2; Final -> pagina 27 (`10401–10451`), siguiente deshabilitado;
  Principio -> pagina 1.
- Cambiar a 100 -> 100 tarjetas, `Página 1 de 105`, `1–100 de 10.451`.
- Cambiar diferencia minima a 30 -> `Página 1 de 28`, `1–100 de 2.719`; `#mindif` principal = 30.
- Barra lista: titulo y `Mostrando` miden 22 px; picker debajo (`y` 992 vs titulo `y` 957);
  menu x=75 con ancho 330, dentro de 1440.
- Campanita inactiva: `filter: grayscale(1) brightness(0.82)`, opacidad `.58`.
- Capturas revisadas de cabecera de seccion, pantalla completa y barra de vista lista.
- `node --check mm-mejoras.js`: OK; sin errores de pagina.

## Publicacion

| Edicion | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.4.0 | `dist/electron/MarketMax-1.4.0-portable.exe` | 119.199.082 | `78ed7b892b1ed91418ba1942cacc4d05e40898c81cea8b9d1c19820c4d93525a` |
| Developer 1.4.0 | `dist/electron/MarketMax-Developer-1.4.0-portable.exe` | 121.121.118 | `54da1cd2e28802cd662562bd7fca7dcfad2166852edb0ae8687103d3b3e0d3b9` |

Se podaron los EXE 1.3.9. No se toco el refactor ni se agrego Fravega.

## Preparacion para Fravega: conclusion

Si, ya es momento de **empezar Fase 1 del refactor**. No de sumar Fravega directo al comparador.

Pendiente antes de Fravega:

1. **SQLite/FTS local** como backend del portable; hoy el portable usa JSON.
2. **Catalogo por tienda** + manifiesto (tamano, hash, estado).
3. **Limite de tiendas activas**; no cargar/consultar 258 tiendas enteras.
4. **Estado de tienda** (`ok/paused/blocked`) y ultimo catalogo bueno.
5. **Contrato de scraper** y **job por tienda**; hoy son 5 scrapers y un job de 90 min.
6. **Distribucion** por snapshot/delta por tienda (R2/CDN solo cuando el tamano lo justifique).
7. **Identidad canonica + variantes + matcher** (notas 37): familia, variante, oferta, estado de match/revision.
8. **Gate de salida**: p95 de busqueda, arranque/RAM; agregar tienda no debe obligar a cargar las demas.

Orden recomendado:

- **Ahora:** aprobar/cerrar modelo y arrancar refactor de datos con las 5 tiendas actuales.
  Primero esquema + migracion + API/contrato estable + pruebas de paridad.
  Dejar lugar en el esquema para `product_family` y `variant` ahora, aunque el matcher se implemente despues.
- **Despues:** FTS5, tiendas activas, jobs y manifiestos.
- **Recien entonces:** scraper Fravega en modo sombra, medir EAN/fotos/precio/tiempo, QA y gate por tienda.
- **Despues:** matcher/revision y variantes visibles; ahi recien comparar Fravega con las tiendas actuales.

No mezclar refactor de almacenamiento con matching en un solo cambio grande. Primero paridad y rollback;
despues sumar tienda y matching detras de feature flag.
