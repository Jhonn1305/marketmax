# 65 — Pantalla completa: click en tarjeta abre detalle

## Bug

Las tarjetas del modal “Pantalla completa” (`#mm-focus-grid`) no abrían el
detalle. El listener de `.mm-card` vivía solo en `#mm-cards`; el modal es un
`<dialog>` aparte y sus clicks no burbujeaban a `#mm-cards`.

## Fix

En `mmFocusCrear()` se agregó:

- listener `click` en el `<dialog>`: si la tarjeta tiene `data-card-ean` y el
  click no es en `a,button,input,select,textarea,summary,label`, llama
  `window.mm2Detalle(cardEan)`;
- listener `keydown` para Enter/Espacio, igual que las tarjetas normales;
- los botones internos (Agregar, favorito, campana, link) siguen haciendo lo
  suyo; el detalle no se dispara en ellos.

`openDetails()` llama `details-modal.showModal()`; el detalle queda en la capa
superior del `<dialog>` de pantalla completa.

## Verificación

Playwright con Chromium:

1. Abrir MarketMax.
2. Abrir “Pantalla completa”.
3. Click en `.mm-card` dentro de `#mm-focus-grid`.
4. Resultado: `details-modal.open=true`, título “Rucula Por U”;
   `mm-focus-dialog.open=true` debajo.

## App 1.5.5

- Electron cliente + developer reconstruidos y firmados.
- Cliente: 120.667.841 B, SHA-256
  `dc4ad139d81b068dac856891583ea7cabb7787dd9fd26c4c6236c9b8e0b0c142`.
- Developer: 122.592.919 B, SHA-256
  `f1f98c7412c1718222b05aa2b4da2b62ebf23562eb19bdd8a76152e148c6d65b`.
- Publicado en Release de app `datos-2026-12-21`; `app-update.json` versión
  1.5.5; EXE 1.5.4 podados.
- Accesos directos de `D:\Escritorio\Workstation` actualizados a 1.5.5.
