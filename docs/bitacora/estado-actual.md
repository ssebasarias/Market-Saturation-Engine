# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-25 05:50 (hora real; los commits llevan la hora exacta) — orquestador. Resumen completo en [informe-noche-2026-09-25.md](informe-noche-2026-09-25.md).

## Datos (`mse_dev`, docker `market-saturation-engine-db-1`, puerto 5434)
- 25,958 productos reales de Dropi, 3,574 proveedores; higiene h1; 62,120 hashes; embeddings de título MiniLM + bge-m3; 746,806 pares candidatos (rv2.1) con `pair_scores` ps1 para los 701,545 entre proveedores; 848 juicios LLM cacheados (397 pares distintos); clústeres `cv2.1`, `cv2.2` (vigente en la UI: 21,436 PRODUCT / 3,769 FAMILY); `winners_v2` para ambos (cv2.2: 16,961 candidatos α=0.10; entre ellos VERIFIED 5,777 — 1 por juez, 1,455 solo por scorer, 4,321 sin pares dudosos —, PENDING 8,483, UNVERIFIED 2,701); conceptos: corrida priorizada en curso (4,119 fichas LLM a las 05:15).

## Fusionado en `desarrollo` (789 tests en verde, migraciones 0001…0021)
Higiene · estudio de similitud · hashes · recuperación v2 · esquema v2 · API+UI v2 · juez (pj-v1/pj-v2) · concepto v2 · clustering v2 · ganadores v2 · scorer calibrado ps1 · integración scorer (cv2.2) · correcciones UI (H-150…154) · revisiones de código 1 y 2 · docs v2 (README, arquitectura, runbook). Sin worktrees pendientes; las ramas `feat/*`, `fix/*`, `docs/*` quedan como historial (todas fusionadas).

## En curso (automático)
- `extract_concepts` priorizado (GPU) → `retry-failed` → `canonicalize_concepts` → `propagate_concepts --evaluate` → build `cv2.3` (familias con la cobertura nueva) → `score_winners_v2 --build cv2.3` → reporte `docs/evidencia/2026-09-25-winners-v2-cv23.md`. Si al abrir la UI el build más reciente es `cv2.3`, esa cadena terminó; si no, revisar el log del job o ejecutar los tres últimos comandos a mano (≈2 min build+puntuación, ≈5.5 min con el reporte, sin GPU).

## Bloqueado (acción del dueño)
- Login/scraping/sonda de búsqueda en Dropi (H-019, D-008; informe §5).

## Siguiente sesión
1. Confirmar `cv2.3` y publicar sus cifras en el informe.
2. Etiquetar pares en "Revisión de pares" (cola `winners`); con ≥100 etiquetas: re-entrenar `ps2`, medir juez y B-cubed, congelar umbrales.
3. Scraper (informe §5) → runbook v2 → nuevo build.
4. Recomendaciones abiertas: D-125 (builds atómicos), D-149 (2–5), D-163 (q por tramo), D-164 (procedencia de `pair_scores`), H-195…H-198.
