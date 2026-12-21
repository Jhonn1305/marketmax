# 04 — Paquetes y Release

## Entregables vigentes

| Archivo | Tamaño | Contenido |
|---|---:|---|
| `dist/Carpeta-MarketMax-2026-12-20.zip` | 13.788.899 bytes | Paquete local completo: `MarketMax.exe`, `MarketMax.html`, `version.json`, `LEEME.txt`, `cuentas.json` (semilla; **privado**) |
| `dist/Actualizacion-MarketMax-2026-12-20.zip` | 13.788.171 bytes | EXE, HTML, versión y LEEME; **sin `cuentas.json`** |
| `dist/paquete-juanserra/` | 63,7 MB | Carpeta de trabajo con el paquete vigente; conserva sus cuentas locales |
| Release `datos-2026-12-20` → `marketmax-paquete.zip` | 5.289.808 bytes | Público limpio: `datos.json`, `version.json`, `index.html`, `modo-local.js`; sin EXE ni cuentas |

### Hashes SHA-256

- Paquete local completo:
  `98378da5df2113f990e945d2dc16d19163b96d87b9c426fad0a67d537f5f4766`
- Actualización:
  `7bcd39e480f8da660ec72cabdb22d4c8555e6518c602fde1098524aa1c4c7bc6`

## Versión y fuente

- `app_version`: `3a036ff9ddd5ed94`.
- `fecha_datos`: `2026-12-20`.
- `generado`: `2026-12-21T00:53:30Z` en el paquete local.
- `publicado`: `2026-12-21T00:53:42Z` (asset público).
- `productos`: 51.986.
- `index.html` y `index-copia.html`: idénticos al 21/12 (323.420 bytes).

## GitHub

- Repositorio: `https://github.com/Jhonn1305/marketmax` (público, rama `master`).
- Último commit de código: `1e6add0` (reescrito; antes `3a9d239`).
- Último commit de datos observado: `2e7c86a` (`Atomo: catalogo 2026-12-21`, 07:10 UTC del 21/12).
- Último Release consultado: `datos-2026-12-20`.
- CI `Prueba de cuentas locales` ejecutada el 21/12: run `50698544919`, resultado `success`, sobre `9dab36e`. Esa corrida es anterior a las correcciones finales de tarjetas; las correcciones posteriores se probaron localmente. No se volvió a ejecutar el CI después de la limpieza.
- Secret scanning activo. Historial reescrito; ver [[08-Seguridad-y-privacidad]].

## Archivos que se conservan a propósito

- `dist/marketmax-paquete.zip`: snapshot público viejo usado por pruebas y por el sincronizador; **no es el público vigente**.
- `dist/MarketMax.exe`: copia del EXE actual, restaurada en esa ruta porque `tests/prueba_cuentas_local.py` la usa como entrada.
- `dist/version.json` y `dist/paquete-juanserra/`: metadata y carpeta de trabajo.
- `PARA_MAMA_MARKETMAX/` y `para_raderlycampos/`: entregas específicas; no se tocaron.

## Comandos de construcción

El armado local se hace con `armar_paquete.py`; la publicación limpia con `utils/publicar_publico_limpio.py --publicar`. No se rearmó el ZIP después del barrido: se verificó el paquete ya construido con las pruebas de [[09-Pruebas-y-verificacion]].
