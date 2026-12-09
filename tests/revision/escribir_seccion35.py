# -*- coding: utf-8 -*-
r"""Agrega la seccion 35 (paso 4 de Actions) al ESTADO_DEL_PROYECTO.md."""
from pathlib import Path

P = Path("D:/Escritorio/MARKETMAX/ESTADO_DEL_PROYECTO.md")
s = P.read_text(encoding="utf-8")

TEXTO = r"""
---

## 35. Paso 4: primer workflow de Actions (9/12)

### Lo que se creó

| Archivo | Para qué |
|---|---|
| `.github/workflows/actualizar.yml` | El workflow, **solo `workflow_dispatch`** (a mano) |
| `requirements.txt` | `curl_cffi==0.17.1` y nada más |
| `utils/preparar_entorno.py` | Genera `config.json` en el runner, sin secretos |

### El problema que había que resolver: el runner arranca limpio

`config.json`, `config.txt` y `jumbo_session.json` están en `.gitignore` (llevan
datos de sesión) y en Actions no existen. Sin ellos:

- **VEA** devuelve precios de **otra región**. Medido el 9/12 con el Tomate
  Cherry Por Kg:

  ```
  sin config       -> $5.556,59  IsAvailable=False   ❌
  con config       -> $6.790,00  IsAvailable=True    ✅  (= la web)
  ```

- **Jumbo** avisa "el stock y los precios NO son de Mendoza" y sigue.

### Los valores de Mendoza no son secretos

La sección 28 proponía regenerar `config.json` con `/api/segments`. **Se
verificó que ese endpoint no sirve para esto:**

```
GET /api/segments?country=ARG&postalCode=5501
  -> regionId = SW#jumboargentinav008chivilcoy;jumboargentinav013santiagodelestero;...
```

Sin un punto de retiro elegido devuelve una **lista de otras sucursales**, no
Mendoza. El `regionId` correcto hay que fijarlo:

```
U1cjanVtYm9hcmdlbnRpbmF2MTcxc2FybWllbnRveWFsZW4=
  decodificado -> SW#jumboargentinav171sarmientoyalen
```

**Es una dirección, no una credencial**: va en el repo sin problema. Se
verificó que con ese valor a mano la API reproduce la web exactamente:

```
Price=6790.0  IsAvailable=True     (Tomate Cherry Por Kg)
```

Nota: decodificar el `regionId` y volver a codificarlo a mano **no da lo
mismo**; hay que usar el valor tal cual viene.

### Lo que SÍ va como secreto

| Secreto | Si falta |
|---|---|
| `JUMBO_SESSION` | Jumbo corre sin sesión y avisa que el stock puede no ser de Mendoza |
| `TELEGRAM_TOKEN` | No se mandan avisos (no es un error) |
| `TELEGRAM_CHAT_ID` | Ídem |
| `TELEGRAM_BOT` | Opcional |

`preparar_entorno.py` no falla si faltan: es mejor traer precios sin avisos que
no traer nada.

### Dependencias del runner

Solo `curl_cffi==0.17.1`, que se instala desde un wheel precompilado
(`abi3` + `manylinux2014`). **No hace falta compilador.**

**Playwright NO va.** Lo usan `CARREFOUR/verificar_web.py` y
`db/VEA_prices_playwright.py`, que son herramientas de verificación manual.
Se comprobó que la cadena diaria importa sin él:

```
OK: cadena.py importa sin playwright (9 etapas)
OK: Carrefour.py importa sin playwright
OK: verificar_catalogo.py importa sin playwright
```

`Carrefour.py` importa `verificar_web` **dentro de la función** que lo usa
(línea 913), así que sin Playwright la cadena corre igual.

### El workflow

```yaml
on:
  workflow_dispatch:          # SOLO manual: el cron es el paso 5
concurrency:
  group: actualizar           # un scraping a la vez
  cancel-in-progress: false
permissions:
  contents: write
timeout-minutes: 90
```

Nueve pasos: checkout, Python 3.12 con caché de pip, dependencias, preparar
entorno, scraping (con `continue-on-error` para que el resumen corra igual),
resumen de catálogos, carga a la base, avisos de Telegram, y subir los logs
como artefacto (14 días).

Tiene un input `solo_scraping` para saltear la carga y los avisos.

### Primera corrida

`workflow_dispatch` disparado por la API (run `48410878862`).

```
✅ Set up job
✅ Bajar el repo
✅ Python 3.12
✅ Dependencias              <- curl_cffi sin compilar
✅ Preparar el entorno       <- config.json generado
⏳ Scraping completo
```

### Pruebas

`tests\revision\`: `probar_sin_playwright.py`, `preparar_entorno.py`,
`verificar_config_generado.py`, `aislar_clave.py` (compara variantes de
segmento contra un precio conocido), `disparar_workflow.py` y
`seguir_corrida.py` (disparan y siguen una corrida por la API).

"""

MARCA = "\n---\n\n## 18. Regla de mantenimiento"
assert MARCA in s, "no encontre la seccion 18"
s = s.replace(MARCA, TEXTO + MARCA, 1)
P.write_text(s, encoding="utf-8")
print("seccion 35 agregada")
