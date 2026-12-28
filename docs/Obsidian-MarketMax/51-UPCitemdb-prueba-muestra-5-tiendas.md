# 51 — UPCitemdb: prueba ground truth con productos de las 5 tiendas

## Metodología

`tests/probar_upcitemdb_muestra.py`:

- muestra aleatoria determinista (seed 20261228) de productos con EAN válido y
  stock de las 5 tiendas (DB pública `datos-2026-12-27`, 51.268 EAN);
- `lookup(EAN)` para ver si UPCitemdb conoce el código;
- si existe, `search(s = marca + nombre)` sin mandar el EAN, y se comprueba si
  el EAN ground truth aparece en el top 10.
- soporta trial (sin key, pausa 11 s) y DEV con `UPCITEMDB_KEY` (pausa 6,5 s).

## Resultado trial (sin API key)

- 30 productos de las 5 tiendas.
- `lookup`: **1/30** encontrado y exacto (`193052090683`, X-Shot).
- `search` por nombre/brand largo: **0 resultados**.
- Pruebas extra con el mismo hit:
  - `X-Shot Light Sound`: 4 resultados relacionados, ninguno con el EAN correcto.
  - `Pistola de Dardos X-Shot`: 404 sin resultados.
- 330,7 s por pausa de rate limit; sin errores de red.

Conclusión preliminar: cobertura muy baja para estos productos y la búsqueda
por nombre no es fiable. Muestra 30 es chica; para decisión final falta correr
la muestra de 300 con **UPCitemdb DEV** (2.000 búsquedas/día).

## Cómo seguir

Con la API key DEV disponible en `UPCITEMDB_KEY`:

```powershell
python -u tests\probar_upcitemdb_muestra.py --n 300 --sleep 6.5 --db <public.db>
```

El script usa `/prod/v1` con header `user_key` y `key_type: 3scale`. Sin key
usa `/prod/trial`.

No se tocó DB pública, ni Fravega, ni el gate.

## Nota práctica

La búsqueda por nombre de UPCitemdb devuelve productos con títulos distintos y
el top 10 puede no incluir el correcto; un pipeline automático no debería
aceptar un EAN solo porque aparece en resultados. Hay que exigir match de marca
+ modelo y validar checksum.
