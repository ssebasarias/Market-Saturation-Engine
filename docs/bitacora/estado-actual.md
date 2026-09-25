# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-25 03:35 (hora real) — orquestador. Resumen completo en [informe-noche-2026-09-25.md](informe-noche-2026-09-25.md).

## Datos (`mse_dev`, docker `market-saturation-engine-db-1`, puerto 5434)
- 25,958 productos reales de Dropi (mayo–junio 2026), 3,574 proveedores; normalizados (h1); 62,120 hashes de imagen; embeddings de título MiniLM + bge-m3; 746,806 pares candidatos (rv2.1); 962 juicios LLM cacheados; clústeres build `cv2.1` (21,464 PRODUCT / 2,750 FAMILY); `winners_v2` puntuado para `cv2.1` y `cv2.1-nj`; conceptos: corrida priorizada en curso.

## Fusionado en `desarrollo` (703 tests en verde)
Higiene · estudio de similitud · hashes · recuperación v2 · esquema v2 · API+UI v2 · juez (pj-v1/pj-v2) · concepto v2 · clustering v2 · ganadores v2 · revisión de código 1. Migraciones 0001…0017 (con migraciones de merge).

## En curso
- `extract_concepts` priorizado (GPU) → al terminar: `canonicalize_concepts` + `propagate_concepts --evaluate` (encadenado en background).
- `docs/v2` (README, arquitectura v2, runbook) y `docs/ui-evidence` (capturas con datos reales) por fusionar.

## Bloqueado (acción del dueño)
- Login/scraping/sonda de búsqueda en Dropi (H-019, D-008; informe §5).

## Siguiente sesión
1. Fusionar `docs/v2` y `docs/ui-evidence` si quedaron pendientes; revisar `git worktree list`.
2. Correr el scraper (informe §5) → loader → runbook v2 → nuevo build de clústeres/ganadores.
3. Etiquetar pares en la UI; calibrar; medir juez y B-cubed.
4. Completar cobertura de concepto en ventanas diurnas.
