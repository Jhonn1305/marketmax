## 18. Regla de mantenimiento

**Cada nota de esta carpeta se actualiza en el mismo turno en que se hace el
cambio**, no después. Si un cambio queda sin documentar, la nota miente y deja
de servir.

Cómo está organizado (16/12/2026): este estado vivía en un solo archivo
(`ESTADO_DEL_PROYECTO.md`, ~5.500 líneas). Se partió en esta carpeta: **una
nota por sección** (`NN-titulo.md`) y un índice en `README.md`. El archivo de
la raíz quedó como puntero.

Cuando se toca algo:

1. Si es un problema: diagnosticarlo y registrarlo en la nota que
   corresponda **antes** de corregir.
2. Corregirlo.
3. Actualizar esa nota ("diagnosticado, sin corregir" → "CORREGIDO") con los
   números de la verificación.
4. Si aparece un tema nuevo, **crear una nota nueva** (`NN-titulo.md`,
   siguiente número) y agregarla al índice de `README.md`.
5. Si aparece un riesgo nuevo sin resolver, anotarlo en la nota de pendientes
   (la que corresponda: 14-pendientes.md o la de la sección).
6. Actualizar la fecha de "Última actualización" del `README.md`.

**No hay que leer todo.** Se lee y se toca solo la nota del tema.
