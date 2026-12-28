# 56 — Banco de prueba Fravega / Cloudflare

Objetivo: medir cuándo y por qué falla Cloudflare, sin tocar producción.

## Montaje

- Worker probe aparte (`marketmax-fravega-probe`) con Smart Placement.
- Secreto `PROBE_TOKEN`; workflow GitHub-hosted temporal.
- Query real de Fravega, `size=100`, banda 0–10.000.
- Rampa secuencial con pausa de 0.6s; sin ráfagas ni scraping completo.
- GitHub directo como baseline; PC local como control.

## Resultados

| Prueba | Resultado |
|---|---|
| GitHub directo a Fravega | 403 en request 1; CloudFront `Request blocked` |
| GitHub → probe Worker | 403 en request 1; tres runs, colos de entrada IAD, SEA y MSP |
| PC local → mismo probe Worker | **400/400 requests 200**, 587.5s, primer fallo: ninguno |
| PC local → probe Worker con Durable Object `locationHint: sam` | 403 en request 1 |
| PC local directo a Fravega (corrida anterior) | scrape completo OK: 93.905 EAN válidos |
| Matriz productiva con Worker (6 workers) | 403 a los 377s |
| Test aislado con Worker (4 workers) | 403 inmediato |

## Interpretación

- No es token, auth ni aislamiento: la misma URL, payload y token dan 200 desde
  PC y 403 desde GitHub.
- En 400 requests secuenciales desde PC vía Cloudflare no apareció ningún
  límite de volumen. Si hay un umbral, es >400 en ese camino.
- Desde GitHub el fallo es inmediato, no por acumulación. El resultado depende
  de la ruta/colo de ejecución del Worker y del egreso hacia Fravega.
- Smart Placement no hizo confiable el camino GitHub→Worker.
- Forzar Durable Object en Sudamérica (`sam`) tampoco pasó.
- El cuerpo del 403 sale de CloudFront de Fravega; la regla exacta del WAF no
  es visible desde afuera.

## Búsqueda binaria / cooldown

No hubo umbral monotónico que buscar: GitHub falla en request 1 y PC no falla
en 400. La búsqueda binaria no aplica mientras el estado dependa del camino.

No se midió cooldown global porque la misma URL siguió respondiendo 200 desde
PC mientras GitHub recibía 403; no era un bloqueo temporal del Worker.

## Limpieza

- Probe Worker eliminado; secreto GitHub `FRAVEGA_PROBE_URL` eliminado.
- Workflow temporal eliminado.
- Worker de alertas y producción sin cambios: Fravega sombra, 5 tiendas.

## Conclusión

Cloudflare directo no es una salida confiable para Fravega desde GitHub. Para
probar sin PC: Oracle Always Free São Paulo o Vercel `gru1` (otra IP de
egreso); medir primero 1 request y luego rampa. No garantizado.
