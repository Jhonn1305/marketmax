## 4. Productos sin nombre

**21.354 productos** entran a la base sin nombre (solo EAN, precio, stock y
link). No se muestran en la página.

Filtro aplicado en `app/server.js`:
- listado de productos: `p.name != 'Sin nombre'`
- watchlist (búsqueda por EAN): igual
- `/api/stats`: el total y los comparables tampoco los cuentan

Se guardan en la base porque su precio y stock son válidos, y vuelven a
aparecer solos si en otra corrida el scraper sí les consigue el nombre.

---
