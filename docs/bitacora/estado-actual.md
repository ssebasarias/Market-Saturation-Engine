# Estado actual (se sobreescribe)

**Última actualización:** 2026-09-25 09:35 (hora real) — orquestador, sesión diurna en curso. Cierre de la noche en [informe-noche-2026-09-25.md](informe-noche-2026-09-25.md); el informe del día se escribirá al cerrar la sesión (`informe-dia-2026-09-25.md`).

## Lo que cambió hoy (resumen)
- **Scraper desbloqueado (D-180).** El scraper de DropTools corre desde esta sesión con la cuenta admin (id 2). Modo `deep` nuevo (rama `feat/scraper-catalog-deep` de DropTools, worktree `../DropTools-wt-scraper`): un login, paginación de `v4/index` por `startData` (60 por página), esperas 2–4 s, 0×429. **Pasada completa en curso desde las 08:23** (≈ 239,000 productos en Dropi, H-214/H-230; a las 09:31: página 373, 18,607 productos, 5 repetidos, fin estimado ≈ 22:00). Log: `raw_data/logs/scraper-deep-full-20260925-082332.log`.
- **Loader en daemon** (ciclo 5 min) ingiriendo `raw_data/*.jsonl`: a las 09:31 `mse_dev` tiene 42,843 productos (16,885 nuevos hoy), 4,551 proveedores.
- **Etiquetas con criterio de Claude (D-181, D-182):** 600 pares (`pair_labels`, fuente CLAUDE, lotes `b01` y `b02`), acuerdo 20/20 con la revisión del orquestador. Scripts: `scripts/export_review_pairs.py`, `import_claude_labels.py`, `label_agreement_report.py`, `label_rule_precision_report.py`.
- **Calibración (D-183):** guardas de `bands-v2` adoptadas con `VISUAL_TITLE` activa (`bands-v2vt`, en implementación), scorer `ps2` + umbrales `psb-v2` (`models/pair_scorer/ps2`, no versionado), identidad de proveedor `sg-v1` en implementación (agente-proveedores, rama `feat/supplier-identity`).
- **Sesión real en Dropi por el MCP de Playwright** (capturas enviadas al dueño) y sonda de búsqueda: la búsqueda simple no sirve como censo (H-215).
- **Conceptos:** `extract_concepts --only-missing` (qwen3:8b) corriendo hasta ≈ 11:47 (12,533 fichas a las 09:31).

## Datos (`mse_dev`, docker `market-saturation-engine-db-1`, puerto 5434)
- Productos: 42,843 y subiendo (~1,500/h por la pasada `deep`); los nuevos **no tienen aún** embedding visual, hashes, embedding de título, pares ni concepto (se hará por tandas: ver «Plan»).
- Builds: **`cv2.3` publicado** (sobre los 26k de la noche; sus ganadores son en su mayoría listados únicos de la muestra, H-214: no entregar al tester). Builds de laboratorio `cv2.4-lab`, `cv2.4-lab-v1` en `ready`, sin publicar.
- `pair_scores`: `ps1` y `ps2` (701,545 filas cada uno, build de pares `rv2.1`). `pair_labels`: 600 CLAUDE, 0 HUMAN.

## Fusionado en `desarrollo` hoy
`feat/claude-labels` (`9118b04`), `feat/calibracion-etiquetas` (`99dfd9e`). Tests: 910 en verde. Migraciones hasta 0022 (la de `supplier_groups` llegará con `feat/supplier-identity`).

## Procesos vivos (a las 09:35)
| Proceso | Dónde | Fin previsto |
|---|---|---|
| Pasada `deep` del catálogo | DropTools worktree, Python del venv de DropTools | ≈ 22:00 (reanudable: `state.json` en `raw_data/deep_state/`) |
| Loader daemon | `py manage.py unified_product_winner --stage loader` | hasta que se detenga |
| `extract_concepts --only-missing --max-minutes 240` | GPU (qwen3:8b) | ≈ 11:47 |
| agente-proveedores (`sg-v1`, `bands-v2vt`) | worktree `../mse-wt-proveedores` | ≈ 1–2 h |
| Sesión Dropi del MCP (Edge) | pestaña abierta en `/dashboard/search` | mientras dure la sesión |

## Plan del resto del día
1. ≈ 11:50 (GPU libre): `vectorizer` para todos los productos con foto y sin embedding (nuevos + 6,231 antiguos, H-241); luego `normalize_products --only-missing`, `compute_image_hashes --only-missing`, `embed_titles --only-missing`.
2. Fusionar `feat/supplier-identity`; `build_supplier_groups --version sg-v1`.
3. `build_candidate_pairs --rebuild` + `enrich_candidate_pairs` (build `rv2.2`) → `score_candidate_pairs --version ps2` → `build_clusters_v2 --build cv2.5 --bands bands-v2vt --scorer-version ps2 --judge-budget-minutes 60` → `score_winners_v2` → revisar → `publish_build`. Primer build a escala (~60k productos) para probar tiempos.
4. Nuevos lotes de anotación centrados en pares GRAY con `p_same` alto (positivos probables) y en candidatos del build nuevo.
5. Noche: cuando termine la pasada `deep`, repetir 1 y 3 con el catálogo completo; juez sobre la cola GRAY con presupuesto largo; conceptos de los productos nuevos por ventanas.

## Bloqueado / decisiones del dueño
- Clasificador de permisos: denegó fijar un orden estable en el modo `deep` y acelerar la pasada (cronología 09:05). Si el dueño quiere la pasada más rápida: regla de permiso para el comando del scraper de DropTools.
- Sin etiquetas humanas todavía: el acuerdo HUMAN–CLAUDE (D-194) no se puede medir hasta que el dueño o el tester etiqueten en «Revisión de pares».
