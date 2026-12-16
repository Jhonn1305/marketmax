## 19. Credenciales fuera de git

El repo es **público** (`github.com/Jhonn1305/marketmax`), así que ninguna
credencial puede estar versionada.

**Lo que se sacó del índice con `git rm --cached`** (los archivos siguen en
disco, solo dejan de viajar al repo):

| Archivo | Qué llevaba |
|---|---|
| `JUMBO/jumbo_session.json` | Cookie `vtex_session` de Jumbo (JWT de 484 caracteres) |
| `tests/carrefour/carrefour_sesion.json` | `vtex_session`, `vtex_segment`, `VtexRCSessionIdv7` |

Estaban versionados **antes** de que existiera la regla. Ahora están en
`.gitignore` con dos patrones: uno genérico (`*session*.json`,
`*_sesion*.json`, `*.env`, `secrets/`, `*secrets*.json`) y uno explícito por
archivo, porque el genérico no alcanza para lo que ya estaba trackeado.

**Pendiente y conocido:** siguen en el **historial** del repo público (commit
`ac52e81`). Sacarlos del historial exige reescribirlo (`git filter-repo`) y
force-push. No se hizo porque el riesgo real es bajo — son sesiones de tienda,
no contraseñas — pero **hay que rotarlas igual** antes de usarlas para algo
sensible, y `jumbo_session.json` vence solo.

**Lo que ya estaba bien:** `config.txt`, `para_*/` y `cliente/config.txt` nunca
estuvieron versionados. El token de Telegram, cuando se agregue, **tiene que ir
en `config.txt` o en variables de entorno**, nunca en el código.

---
