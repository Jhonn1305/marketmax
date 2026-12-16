## 44. Átomo por el túnel de casa (10/12)

### El problema

Átomo le bloquea la IP a GitHub Actions. Medido en las corridas completas:

| Corrida | Átomo |
|---|---|
| #3 | ❌ bloqueado |
| #4 | ✅ 77 s |
| #5 | ❌ bloqueado (1192 s de esperas) |
| #6 | ❌ bloqueado (1112 s) |

Dos de cuatro. Un catálogo que falta la mitad de los días no sirve.

### La solución

```
GitHub Actions ──HTTPS──> *.trycloudflare.com ──> proxy_atomo.py (esta PC)
                                                        └──> atomoconviene.com
                                                             (IP de casa)
```

| Archivo | Qué hace |
|---|---|
| `utils\proxy_atomo.py` | Proxy en 8099. Solo reenvía a `atomoconviene.com`, solo con token en la ruta. |
| `utils\tunel_atomo.py` | Levanta proxy + túnel, lee la URL nueva y **la sube sola a los secretos de GitHub**. |
| `utils\http_proxy_tunel.py` | Sesión que usa el túnel. `Atomo.py` la elige sola. |
| `scripts\encender.py` | El Guardián lo lanza al iniciar sesión. |

**La URL cambia en cada arranque del quick tunnel**, y ese era el punto que
antes se hacía a mano y se olvidaba. Ahora `tunel_atomo.py` actualiza los
secretos `ATOMO_PROXY_URL` y `ATOMO_PROXY_TOKEN` cada vez que arranca la PC.

### El bug que casi lo dejó roto: **el `env` de un paso no pasa al siguiente**

La primera corrida con túnel (#6) decía en el log:

```
[env] Átomo por el túnel de casa: https://...
```

…y **Átomo igual se bloqueó**. En el log de Átomo no aparecía
`[tunel] usando el proxy`: había ido directo.

**Causa:** `ATOMO_PROXY_URL`/`TOKEN` estaban en el `env` del paso
**"Preparar el entorno"**. Pero quien las usa es `ATOMO/Atomo.py`, que corre en
**otro paso**. En Actions el `env` de un paso vive solo durante ese paso.

Era invisible porque **el paso que las escribe las veía y reportaba todo bien**;
el que las necesita corría sin ellas. Y sin túnel `Atomo.py` va directo y se
bloquea — el mismo síntoma de antes, así que parecía que el túnel no servía.

**Arreglo:** pasarlas al `env` **global del workflow** (arriba de `jobs:`), que
aplica a todos los pasos.

### Verificado en Actions (corrida #7)

```
=== ATOMO ===
    [tunel] usando el proxy de casa para Átomo
[OK] 3434 productos -> atomo_catalogo_v1.jsonl
[check] OK  3,434 filas, 3,427 con stock
atomo  OK  118.5s  (1 intento/s)
```

**118 s y funcionando**, contra 1112 s de esperas para nada en la #6.

Y localmente, el scraper completo por el túnel: **3435 productos, 0 errores
HTTP, 116 s**.

### Herramientas descartadas

| Opción | Por qué no |
|---|---|
| **playit.gg** | **TCP es premium ($5/mes).** Solo UDP es gratis. Además el MSI pide admin. Quedó el servicio `playitd` **detenido** y `D:\Playit` (29 MB) sin borrar (requiere admin). |
| **bore.pub** | Windows Defender **bloqueó el `.exe`** (falso positivo de Rust sin firmar). No se fuerza el antivirus. |
| **Túnel de Cloudflare con nombre** | Necesita dominio propio (ya estaba anotado en el README). |

**Playit fue una recomendación mía sin verificar el plan.** Fue un desvío de
más de una hora. La regla que ya está escrita más arriba aplica igual acá:
verificar antes de afirmar.

### Lo que hay que saber

- **La PC tiene que estar prendida.** Si está apagada no hay túnel y `Atomo.py`
  va directo (y puede quedar bloqueado). Es degradación limpia, no error.
- **Cloudflare limita los quick tunnels sin cuenta.** Dio **429** una vez y
  funcionó al reintentar. Si falla, `tunel_atomo.py` avisa y no rompe nada.
- **El token del proxy es una credencial** y el repo es público. Está en
  `.gitignore`; se llegó a colar en el staging una vez y se sacó antes del
  commit (verificado buscando el token en todos los archivos staged).
