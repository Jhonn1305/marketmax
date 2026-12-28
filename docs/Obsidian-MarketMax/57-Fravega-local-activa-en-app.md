# 57 — Fravega local activa en la app

## Decisión

Por ahora Fravega se scrapea en la PC local con runner self-hosted; no depende
de GitHub Actions para el scrape ni de Cloudflare. El resto de tiendas sigue en
GitHub-hosted.

## Implementación

- Runner Windows `mm-fravega-local` en
  `D:\Juan\ChatsDeepseek\actions-runner-marketmax`, labels
  `self-hosted, Windows, X64, mm-fravega-local`.
- Autoarranque al iniciar sesión: acceso directo VBS en la carpeta Startup del
  usuario (`MarketMax Fravega Runner.vbs`), sin privilegios de administrador.
- `.github/workflows/actualizar_matriz.yml`:
  - `scrape` sigue con las 5 tiendas en `ubuntu-latest`.
  - job `fravega_local` en el runner Windows: `Fravega.py --workers 4`, gate,
    reporte local y artifact `catalogo-tienda-fravega`.
  - `publicar` depende de `scrape` y `fravega_local`; no publica si Fravega
    local falla.
- `config/tiendas.json`: Fravega `modo: publicado`, `politica_ean: solo_validos`.
- `utils/reporte_tienda_local.py`: escribe el reporte que necesita
  `combinar_reportes_matriz.py` (antes el resumen leía un fallo viejo de
  Fravega y marcaba rojo aunque los datos hubieran cargado).
- Se borró el reporte viejo `logs/tiendas/fravega-20261228-063605.json`.
- `utils/verificar_catalogo.py`: Fravega mínimo 5.000 filas.

## Verificación

- Corrida productiva `52259337885`: **success**.
- Release `datos-2026-12-28`, manifest `catalogo-manifiesto.json`:
  - 6 tiendas;
  - Fravega: `estado=ok`, `fecha=2026-12-28`, **93.903 productos**,
    **93.903 ofertas**, asset `tienda-fravega-precios.json.gz` (3.384.348 B).
- Base cargada: 227.301 productos y 266.857 precios en la corrida anterior
  (la final volvió a cargar con datos frescos).
- Runner local `online`.

La app instalada toma el Release latest; al refrescar/actualizar debe ver la
sexta tienda. El manifest ya la incluye.

## Costo / limitación

La PC debe estar encendida y con el usuario iniciado a la hora de la corrida
diaria (11:17 UTC / 08:17 Argentina) para que el runner exista. Si está apagada,
el job queda esperando runner y no se publica la corrida.

## Pendiente

- Seguir intentando Vercel `gru1` u Oracle São Paulo cuando haya token/cuenta
  para sacar Fravega de la PC.
- Mercado Libre y Cúspide siguen después.
