# Túnel de Átomo — cómo deja de fallar Átomo en GitHub Actions

## El problema, medido

Átomo le bloquea la IP a GitHub Actions: el sitio **corta el puerto 443 por 3 a
19 minutos** cuando el pedido viene de un datacenter. Desde la PC (IP de casa)
responde 200 sin problema.

Resultado de las corridas completas del 10/12:

| Corrida | Átomo |
|---|---|
| #3 | ❌ bloqueado |
| #4 | ✅ anduvo (77 s) |
| #5 | ❌ bloqueado (1192 s de esperas inútiles) |

Es intermitente, y un catálogo que falla 2 de 3 días no sirve.

## La solución

```
GitHub Actions ──HTTPS──> *.trycloudflare.com ──> proxy_atomo.py (esta PC)
                                                        │
                                                        └──> atomoconviene.com
                                                             (con la IP de casa)
```

El pedido sale de GitHub, pasa por el túnel, llega a esta PC, y la PC consulta
Átomo **con la IP de casa**. Átomo lo deja pasar.

Son las **reglas 6 y 7** de la cola: *"si la PC está encendida, primero el
proxy"* y *"si el proxy anduvo, se da por bueno"*.

## Las piezas

| Archivo | Qué hace |
|---|---|
| `utils\proxy_atomo.py` | Proxy HTTP en el puerto 8099. Solo reenvía a `atomoconviene.com`, y solo con el token en la ruta. |
| `utils\tunel_atomo.py` | Levanta el proxy y el túnel, lee la URL nueva y **la sube sola a los secretos de GitHub**. |
| `utils\http_proxy_tunel.py` | La clase de sesión que usa el túnel. `Atomo.py` la elige sola si está configurada. |
| `tunel_atomo.bat` | Atajo para correrlo a mano. |
| `scripts\encender.py` | El Guardián ya lo lanza al iniciar sesión. |

### Por qué `SesionTunel` y no tocar `http_rapido.Sesion`

`Sesion` hace `HTTPSConnection(host)` contra el súper. Con túnel el TLS termina
en Cloudflare: hay que conectar al host del túnel y dejar que el proxy ponga el
`Host` correcto. **Forzar `Host: atomoconviene.com` a mano da 403** (el edge del
túnel lo rechaza). Medido: sin la cabecera, 200.

### La URL cambia: eso está resuelto

El quick tunnel de Cloudflare da una URL **nueva en cada arranque**. Por eso
`tunel_atomo.py`:

1. Levanta el proxy (si no está).
2. Levanta cloudflared.
3. Lee la URL del endpoint de métricas.
4. La guarda en `logs\tunel_atomo_url.txt`.
5. **La sube a los secretos `ATOMO_PROXY_URL` y `ATOMO_PROXY_TOKEN` de GitHub.**

Así, cada vez que la PC arranca, GitHub apunta a donde está el túnel hoy. Antes
esto se hacía a mano y era exactamente lo que se olvidaba.

## El token del proxy

Se genera solo la primera vez y vive en `logs\proxy_atomo_token.txt`
(**gitignored**: el repo es público). El proxy:

- Rechaza cualquier ruta sin el token (`403`).
- Solo reenvía a `atomoconviene.com`. No es un proxy abierto.

## Herramientas descartadas (y por qué)

| Opción | Por qué no |
|---|---|
| **playit.gg** | **TCP es premium ($5/mes).** Solo UDP es gratis, inútil para HTTP. Además el MSI pide administrador y el `Claim` del agente falla sin el servicio. |
| **bore.pub** | Windows Defender **bloqueó el `.exe`** (falso positivo típico de Rust sin firmar). No se fuerza el antivirus. |
| **Túnel de Cloudflare con nombre** | Necesita un **dominio propio**, y no hay. (Ya estaba anotado en el README.) |

## El bug que casi lo dejó roto: las variables en el paso equivocado

En la primera corrida con el túnel andando (#6), `preparar_entorno.py` informó
correctamente:

```
[env] Átomo por el túnel de casa: https://...
```

…y **Átomo igual falló por bloqueo de IP**. En el log no aparecía
`[tunel] usando el proxy`, o sea que `Atomo.py` había ido directo.

**La causa:** en `actualizar.yml`, `ATOMO_PROXY_URL` y `ATOMO_PROXY_TOKEN`
estaban declaradas en el `env` del paso **"Preparar el entorno"**. Pero quien
las usa es `ATOMO/Atomo.py`, que corre en **otro paso** ("1. Scraping").

> En GitHub Actions, el `env` de un paso existe **solo** durante ese paso.
> No pasa al siguiente.

Era invisible: el paso que las *escribe* las veía y reportaba todo bien; el paso
que las *necesita* corría sin ellas. Y `Atomo.py` sin túnel va directo y se
bloquea — que es exactamente el síntoma que ya tenía, así que parecía que el
túnel no servía.

**Arreglo:** pasarlas al `env` **global del workflow** (arriba de `jobs:`), que
sí aplica a todos los pasos.

Es el mismo tipo de trampa que las otras de este proyecto: **la etapa que
informa no es la etapa que usa el dato.**

## Cómo verificarlo

```powershell
# estado del túnel y el proxy
python utils\tunel_atomo.py --estado

# levantarlo y republicar la URL
python utils\tunel_atomo.py

# cortarlo
python utils\tunel_atomo.py --bajar
```

Prueba de punta a punta (lo que hace el scraper):

```
Átomo por el túnel:  3435 productos · 0 errores HTTP · 116 s
                     3428 de 3435 con stock
```

En el log de Actions tiene que aparecer esta línea:

```
    [tunel] usando el proxy de casa para Átomo
```

Si no aparece, `Atomo.py` salió directo: revisar que las variables estén en el
`env` global y no en el de un paso.

## Cosas a tener en cuenta

- **La PC tiene que estar prendida** para que el túnel sirva. Si está apagada,
  `Atomo.py` no encuentra `ATOMO_PROXY_URL` y va directo (y puede quedar
  bloqueado).
- **Cloudflare limita los quick tunnels sin cuenta.** El 10/12 dio **429** una
  vez y funcionó al reintentar. Si falla, `tunel_atomo.py` avisa y no rompe nada.
- **playit.gg quedó a medias en la PC**: el servicio `playitd` está
  **detenido** pero no se pudo borrar (pide admin), y queda `D:\Playit`
  (29 MB). Para sacarlo del todo, PowerShell como administrador:
  ```powershell
  sc.exe delete playitd
  Remove-Item -Recurse -Force D:\Playit
  ```
