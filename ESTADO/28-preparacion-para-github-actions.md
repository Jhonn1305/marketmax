## 28. Preparación para GitHub Actions

### `curl_cffi` en Linux: NO hay que compilar

La duda concreta era si la dependencia nativa compilaba en `ubuntu-latest`.
**No hace falta:**

```
curl_cffi-0.17.1-cp310-abi3-manylinux2014_x86_64.whl
```

Es `abi3` (compatible con Python 3.10+) y `manylinux2014_x86_64`, que es
exactamente la plataforma de los runners. Se instala con pip, sin compilador.

**Y no hay otras dependencias nativas:** el resto es librería estándar
(`sqlite3`, `urllib`, `json`, `threading`).

### Auditoría de credenciales en los logs

El repo es público y los logs de Actions también. Se buscó en todos los
scrapers:

| Buscado | Resultado |
|---|---|
| `print` con cookie/token/session/segment | **0 casos** |
| `print` que diga "falta X" | 5 casos, sin el valor |
| `str(e)` con la URL de Telegram | **1 fuga real, tapada** |

**La fuga:** en `utils\enviar_telegram.py`, `str(e)` de urllib **incluye la
URL**, y la URL de Telegram lleva el token:

```
https://api.telegram.org/bot<TOKEN>/sendMessage
```

Se agregó `ocultar(texto, token)` que reemplaza el token por `<TOKEN>` antes de
imprimir. Lo mismo en `bot_chat_id.py` (tenía la misma fuga).

**Verificado:**

```
mensaje original contiene el token: True
mensaje oculto contiene el token: False
lo que se vería en el log:
  <urlopen error failed to connect to api.telegram.org/bot<TOKEN>/sendMessage>
```

### `config.json` ahora es crítico y no está versionado

VEA depende de él. Las opciones para Actions:

1. **Regenerarlo en el runner** con la consulta a `/api/segments` + el
   `regionId` fijo. Es lo más limpio: no viaja ningún secreto.
2. Guardarlo como Secret y escribirlo antes del scraping.

**Lo correcto es la 1:** el `regionId` no es un secreto, es una dirección.

---
