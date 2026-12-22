# 21 — Arreglos 1.2.1

> Publicado en el Release `datos-2026-12-21`; `app-update.json` remoto apunta a 1.2.1.

## Cambios

- Botón de sesión: con usuario muestra **«👤 juanserra -»** y debajo **«Cerrar sesión»**. Sigue cerrando sesión con el mismo `logout`.
- Autocompletado: el desplegable de sugerencias vuelve a quedar por encima de la cinta de categorías. La causa era el `z-index:2` del contenedor `mm-hero-copy`, que creaba un contexto de apilamiento por debajo de la fila de categorías. Se dejó sin `z-index` y el buscador quedó en `z-index:60`.
- Nombres en blanco: las sugerencias no tenían color propio y heredaban letra clara del modo oscuro sobre fondo blanco. Ahora `.sug-nombre`, precios, marcas, títulos y ayuda usan los colores del tema; `.sug-nombre b` usa el azul del tema.

## Pruebas

- Sugerencia con 8 resultados de «coto»; el punto de solape con la fila de categorías devuelve `.sug-item` (está por encima).
- Nombre en claro: `rgb(23,42,66)` sobre `rgb(255,255,255)`.
- Nombre en oscuro: `rgb(232,239,252)` sobre `rgb(17,30,51)`.
- Etiqueta de sesión simulada: `👤 juanserra -\nCerrar sesión`.
- Cero errores JS.

## Entregables

| Edición | Archivo | Bytes | SHA-256 |
|---|---|---:|---|
| Cliente 1.2.1 | `dist/electron/MarketMax-1.2.1-portable.exe` | 119.179.885 | `d023957ed0e74e892da75e22576a00f4d4a495d79975da277c8ae0e85b64493c` |
| Developer 1.2.1 | `dist/electron/MarketMax-Developer-1.2.1-portable.exe` | 121.105.215 | `1a06522a18e15c2b15b1ef6418929f79d3f49427a176faaeba59284c35088df4` |
