# Hallazgos

## H-001 · 2026-09-24 · El clasificador nunca pobló `taxonomy_concept`
- `select taxonomy_concept, count(*) from products group by 1` → 3000 filas con concepto vacío.
- Implicación: el clusterizador no tiene bloqueo por concepto real; cualquier bloqueo por taxonomía degenera a un solo bloque o a ninguno.

## H-002 · 2026-09-24 · Solo 296 clústeres, todos `competition_tier = LOW`
- Distribución de `total_competitors`: 161 con 1, 57 con 2, 25 con 3, … 1 con 52. Aun así todos quedaron en tier LOW → el cálculo del tier está roto o no se ejecutó.
- Un clúster de 52 "competidores" marcado LOW es un falso ganador garantizado.

## H-003 · 2026-09-24 · Cobertura de clústeres
- (pendiente de medir: cuántos de los 3000 productos tienen membresía en algún clúster; ver cronología).
