# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-25 02:35 — orquestador

## Datos
- BD de desarrollo `mse_dev` (docker `market-saturation-engine-db-1`, puerto host 5434): 25,958 productos reales de Dropi, 3,574 proveedores; normalizados (higiene h1); 62,120 hashes de imagen; embeddings de título MiniLM + bge-m3 sobre `title_clean`; 746,806 pares candidatos (`candidate_pairs`, build rv2.1).
- `mse_db` conserva el seed de 3k del repo.

## Fusionado en `desarrollo` (con evidencia)
- Fase 0 higiene (`docs/evidencia/2026-09-24-higiene.md`, `…-dataset-report.md`), 0b estudio de similitud (`…-similarity-study.md`), 0c hashes (`…-image-hashes.md`), fase 2 recuperación (`…-retrieval-v2.md`), fase 5 API+UI v2 (`…-ui-v2.md`), esquema v2 (D-013) y migraciones 0003, 0004, 0008, 0009, 0010, 0011, 0012.
- Suite: 341 tests (14 fallos de fixtures entre ramas en reparación por agente).

## En curso (agentes, ramas)
- `feat/pair-judge` (juez LLM/VLM; benchmark casi listo).
- `feat/concept-v2` (extracción de concepto; corrida masiva pendiente de GPU).
- `fix/tests-after-merge` (reconciliación de fixtures).
- `feat/cluster-v2` (fase 3: bandas → juez priorizado → aglomerativo con vetos → clústeres PRODUCT/FAMILY, build cv2.1).
- `feat/winners-v2` (fase 4: proveedores distintos, P(S≤2) empírico-Bayes, FDR, verificación).

## Bloqueado
- Login/scraping de Dropi (H-019, D-008): requiere acción del dueño.

## Siguiente
- Fusionar juez y concepto; corrida masiva de concepto con presupuesto de GPU; correr clustering cv2.1 + juez; puntuar ganadores; auditoría de código final; informe para el dueño.
