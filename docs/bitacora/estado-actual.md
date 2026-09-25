# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-25 06:35 (hora real; los commits llevan la hora exacta) — orquestador, cierre de la sesión nocturna. Resumen completo en [informe-noche-2026-09-25.md](informe-noche-2026-09-25.md).

## Datos (`mse_dev`, docker `market-saturation-engine-db-1`, puerto 5434)
- 25,958 productos reales de Dropi, 3,574 proveedores; higiene h1; 62,120 hashes; embeddings de título MiniLM + bge-m3; 746,806 pares candidatos (rv2.1) con `pair_scores` ps1 (701,545); 848 juicios LLM cacheados (397 pares); conceptos: 6,979 fichas (5,943 LLM, 1,034 por título, 2 kNN) y 3,476 conceptos canónicos.
- Builds registrados (`py manage.py publish_build --list`): **`cv2.3` publicado** (21,436 PRODUCT, 3,884 FAMILY, 16,961 candidatos α=0.10; VERIFIED 5,777 candidatos — 1 juez, 1,455 scorer, 4,321 sin pares dudosos —, PENDING 8,483, UNVERIFIED 2,701), `cv2.2`, `cv2.1`, `cv2.1-nj` en `ready`.

## Fusionado en `desarrollo` (827 tests en verde, migraciones 0001…0022)
Higiene · estudio de similitud · hashes · recuperación v2 · esquema v2 · API+UI v2 · juez (pj-v1/pj-v2) · concepto v2 · clustering v2 · ganadores v2 · scorer ps1 · integración scorer (cv2.2) · correcciones UI · revisiones de código 1 y 2 · docs v2 · auditoría del informe · endurecimiento (registro/publicación de builds, caché del juez por hash, procedencia de scores). Sin worktrees pendientes; 19 ramas de agentes fusionadas (quedan como historial).

## En curso (opcional, seguro de interrumpir)
- `extract_concepts --only-missing --model qwen3:8b --order groups --max-minutes 120` sobre el resto del catálogo (arrancó ~06:33, termina sola ~08:35; reanuda con `--only-missing`). Después conviene `canonicalize_concepts` y un build nuevo (`build_clusters_v2 --build cv2.4 --judge-cache-only` → `score_winners_v2 --build cv2.4` → `publish_build --build cv2.4`).

## Bloqueado (acción del dueño)
- Login/scraping/sonda de búsqueda en Dropi (H-019, D-008; informe §5).

## Siguiente sesión
1. Leer el informe; abrir la UI (`docs/runbook-v2.md` §"ver resultados"); etiquetar 50–100 pares en "Revisión de pares" (cola `winners`).
2. Con etiquetas: reentrenar `ps2`, medir juez y B-cubed, congelar umbrales (D-144, D-146, D-149).
3. Scraper (informe §5) → runbook v2 → nuevo build → publicar.
4. Cobertura de concepto completa (≈8–10 h de GPU restantes) y recalibrar canonicalización (~0.87).
5. Recomendaciones abiertas: D-163 (q por tramo), H-135 (segunda mitad: rebuild de pares bloquea lecturas 13 s), H-176 (mismo proveedor dos veces en el top), H-191, H-197, H-198.
