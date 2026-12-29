# 63 — Matcher de medidas y pack: Copa Versalles

## Caso

EAN `7702147236955`:

- Carrefour: “Copa versalles Cristar p/ agua y vino 300 cc” — $1.450, -50%
- Fravega: “Copa Versalles Peldar 296 Ml Agua Caja X 24” — $58.059,
  discount 12

Son productos distintos: una copa individual de 300 cc vs caja de 24 copas de
296 ml. Compartían “copa”, “versalles” y “agua”, así que el matcher anterior
las daba compatibles.

## Fix

`db/load.py`: `firma_medidas()` y `medidas_compatibles()` comparan:

- volumen normalizado a ml (cc, ml, cm3, L, lt, litros);
- peso normalizado a g (mg, g, kg);
- largo normalizado a mm (mm, cm, m, mts);
- pack (`caja x24`, `x10 unidades`, `x24`).

Si ambos nombres traen una medida explícita y no coinciden, no son compatibles.
Si uno trae pack y el otro no, se compara contra 1. El precio no decide.

Pruebas agregadas en `tests/probar_loader_generico.py`.

## Verificación

- Corrida `52437405561`: **success**; Release `datos-2026-12-29` actualizado
  03:21 UTC. Corrida vieja pendiente `52436444080`: cancelada.
- `7702147236955`: **solo Carrefour $1.450**, `-50%`.
- `FRV-7702147236955-22015129`: “Copa Versalles Peldar 296 Ml Agua Caja X 24”
  — Fravega $58.059, 12%Dto.
- Cable Iael / clavos y HTH / Folios siguen separados.
