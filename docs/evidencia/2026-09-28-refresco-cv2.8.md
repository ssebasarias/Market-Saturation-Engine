# Evidencia · Refresco `cv2.8`, fase A (hasta la cola `verif` `b09`) — 2026-09-28

- **Actor:** agente-refresco-cv28 (Claude Opus 5.5; IDs H-430…H-439, D-410…D-419; usados H-430…H-438 y D-410…D-415).
  Checkout principal, rama `desarrollo`, **sin cambios de código**. HEAD al empezar: `b20a64e` («docs(bitacora): corte T
  de cv2.8 y arranque del refresco»). BD `mse_dev` (docker, puerto 5434); consultas por `sql_ro.py` (solo lectura).
- **Encargo (orquestador-noche-27, 05:50):** fase A de `cv2.8` con corte **T = 2026-09-28T05:40:00-05:00**: pasos
  3.1–3.8 de la skill `mse-refresco` con los flags de esta noche, informes y lote `b09` (cola `verif` del top-100 con
  `verif:nbr` K = 5). **Sin anotar y sin publicar**: `cv2.8` queda `ready`; `cv2.7` sigue publicado.
- **Resultado:** `cv2.8` = 215,511 listados vendibles, `rv2.3` (14,388,805 pares) + `ps2 · psb-v2` + **`bands-v4pg`** +
  **`sg-v2`** + juez en vivo 60 min (466 pares) → **142,465 clústeres PRODUCT**; ganadores `wv2.4` con **π = 0.8830** y
  **`--q-logit-shift 1.74`** (recalibrada, D-410), **`ranking-v3`** + explorador `sat-v1`: **65,430 candidatos,
  26,890 entregables**. Lote `b09`: **1,112 pares** de los 100 primeros entregables (`verif:nbr` 851, `verif:top` 237,
  `verif:text` 24), sin anotar (§8).
- Horas locales de `date` (Bogotá, UTC−5). Tiempos: [`refresco-cv2.8/tiempos.txt`](refresco-cv2.8/tiempos.txt) (copia de
  `raw_data/logs/refresco-cv28-tiempos.log`); memoria: [`refresco-cv2.8/memoria-pasos.txt`](refresco-cv2.8/memoria-pasos.txt)
  (`memwatch.ps1`: máximo de memoria privada del proceso y mínimo de memoria comprometida libre; guardia del juez);
  salidas completas en `raw_data/logs/refresco-cv28-<paso>-HHMM.log` (fuera de git).

## 0. Resumen por paso

| # | paso | inicio | fin | duración | pico privado | cifra clave |
|---|---|---|---|---:|---:|---|
| 0 | foto de partida, `capture_recapture.py` | 05:51 | 05:53 | 46 + 15 s | — | 216,109 productos (215,838 antes de T), 7,944 cuentas; N̂ Schnabel 244,064 (§3) |
| 3.1 | `normalize_products --only-missing` | 05:52:48 | 05:53:05 | 17 s | — | 7,227 filas h3 (PRODUCT 7,219, SHIPPING_FEE 5, TEST 2, SERVICE 1); 0 anteriores a T sin h3 |
| 3.2 | `compute_image_hashes --only-missing --limit 80000` (+ una segunda pasada) | 05:53:27 | 06:05:47 | 690 + 22 s | 1.54 GB | 14,862 imágenes a 21.6 img/s (ok 14,840; descarga 20: `too_large` 15, `http_403` 5; decodificación 2) + 424 rezagadas; **0 imágenes anteriores a T sin hash** |
| 3.3 | `embed_titles --only-missing` (en paralelo con 3.2) | 05:53:27 | 05:58:13 | 286 s | 2.55 GB | 17,531 filas: MiniLM 61 s (CPU), bge-m3 215 s (78 textos/s); bge-m3 descargado 05:58:13 |
| 3.4 | `build_supplier_groups --version sg-v2 --replace-version --compare-version sg-v1 …` | 06:06:07 | 06:06:30 | 23 s | — | 7,947 cuentas → **7,737 identidades** (168 grupos, 378 cuentas; `sg-v1` daría 7,814); 400 filas nuevas, 7,547 cambiadas |
| 3.5 | `build_candidate_pairs --rebuild --chunk 1024 --build-version rv2.3 …` | 06:07:11 | 06:29:44 | 1,352 s | 7.49 GB | **14,388,805 pares** (universo 216,363 con lo posterior a T; enriquecimiento dentro 53 s) |
| 3.6 | `score_candidate_pairs --version ps2 --pairs-build rv2.3 …` | 06:30:07 | 06:45:47 | 939 s | **15.84 GB** | 13,317,401 filas `ps2` (reemplazan 10,441,913) |
| 3.7a | `build_clusters_v2 --build cv2.8 --bands bands-v4pg --dry-run … --judge-cache-only` | 06:46:19 | 06:58:45 | 746 s | 14.49 GB | 142,474 clústeres, 30,104 familias; nada escrito |
| — | prueba de memoria del juez (qwen3:8b, `num_ctx` 6144) | 06:59 | 06:59:40 | 30 s | 6.63 GB (`llama-server`) | ver §4.3 y H-432 |
| 3.7 | `build_clusters_v2 --build cv2.8 … --judge-budget-minutes 60` + vigilante + guardia | 07:01:21 | 08:23:09 | 4,908 s | 14.69 GB | juez 3,624 s (466 pares); **142,465 PRODUCT, 30,091 FAMILY**; `ready`; 0 discrepancias SQL |
| q | `scripts/exp/q_recalibration.py --build cv2.8 …` | 08:23 | 08:25 | 123 s | — | cambio de prior a = **1.7443** (D-410) |
| 3.8 | `score_winners_v2 --build cv2.8 … --ranking ranking-v3 --explorer --pi 0.8830 --q-logit-shift 1.74` | 08:26:48 | 10:30:45 | **7,437 s** | 11.78 GB | **65,430 candidatos, 26,890 entregables**; explorador en 139,919 clústeres (§5) |
| 9a | `explorer_report.py --build cv2.8 --min-margin 20000 --sample 10` | 10:31:24 | 10:31:35 | 11 s | — | [informe](explorador-saturacion/informe-cv2.8.md) |
| 9b | `ranking_report.py --build cv2.8 --top 50` | 10:31:43 | 10:32:31 | 48 s | — | [informe](ranking-v2/informe-cv2.8.md): `ranking-v3`, 26,890 = persistidos |
| 9c | `supplier_identity_report.py --build cv2.8 --sample 5000 --top 100` | 10:32:50 | 10:42:49 | 599 s, **falla** | 0.81 GB | `IdentityUnavailable: sg-v1` (H-433) |
| 9c' | … con `--version sg-v2` | 10:43:07 | 10:54:19 | 672 s | 0.88 GB | [informe](refresco-cv2.8/identidad-cv2.8.md) (§6.2) |
| 9d | `label_agreement_report.py --build cv2.8 --scorer-version ps2` | 10:43:25 | 10:44:43 | 77 s | — | [informe](etiquetas-claude/acuerdo-cv2.8.md) (3,039 etiquetas, H-434) |
| 9e | `build_supplier_groups --dry-run --version sg-v2 --compare-version sg-v1 --impact-build cv2.8` | 10:44:55 | 10:47:27 | 152 s | — | [informe](refresco-cv2.8/supplier-groups-impacto-cv2.8.md) (§6.2) |
| 9f | `resumen-build.sql` frente a `cv2.7`, SQL de procedencia y comparación | 10:43–10:52 | | ≤ 102 s c/u | — | [resumen](refresco-cv2.8/resumen-sql-cv2.8.txt) y §6 |
| 10 | `export_review_pairs.py --batch-id b09 --queues verif --build cv2.8 --top 100 …` | 10:50:11 | 11:29:14 | 2,343 s | 0.20 GB | **1,112 pares** de los 100 candidatos (`verif:nbr` 851, `verif:top` 237, `verif:text` 24); 1,320 fotos (9 fallidas) (§8) |

Cadena de 05:52 a 10:31 (hasta `score_winners_v2`): **4 h 39 min**, de ellos 60 min de juez y 2 h 4 min de ganadores
(1,383 s en `cv2.7`: aquí la carga de `pair_decisions` y `pair_scores` tardó 2,748 s y la escritura 2,353 s con la RAM
física agotada: el proceso trabajaba con 0.2 GB residentes de 5.8 GB privados mientras otros agentes corrían `sim_v4.py`,
`score_type_competition` y consultas propias; §9).

## 1. Comandos exactos

Desde `C:/Users/guerr/Documents/market-saturation-engine`, cada uno con
`RUN_STEP_TIMES=raw_data/logs/refresco-cv28-tiempos.log bash .claude/skills/mse-refresco/scripts/run_step.sh <paso> raw_data/logs/refresco-cv28-<paso>-HHMM.log …`
y, en los pesados, `memwatch.ps1` en segundo plano (desde 3.8 los informes con `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`,
aviso del orquestador, H-524):

```bash
py .claude/skills/mse-contexto/scripts/sql_ro.py -f .claude/skills/mse-refresco/scripts/foto-bd.sql -v desde=2026-09-28
py scripts/exp/capture_recapture.py --raw-dir raw_data --out docs/evidencia/refresco-cv2.8/captura-recaptura.md --json-out docs/evidencia/refresco-cv2.8/captura-recaptura.json
py manage.py normalize_products --only-missing
py manage.py compute_image_hashes --only-missing --limit 80000          # dos veces (la segunda, 424 rezagadas)
py manage.py embed_titles --only-missing                                # luego keep_alive 0 a bge-m3
py manage.py build_supplier_groups --version sg-v2 --replace-version --compare-version sg-v1 --report-out docs/evidencia/refresco-cv2.8/supplier-groups-sg-v2.md --json-out docs/evidencia/refresco-cv2.8/supplier-groups-sg-v2.json
py manage.py build_candidate_pairs --rebuild --chunk 1024 --build-version rv2.3 --stats-json docs/evidencia/refresco-cv2.8/pairs-stats-rv2.3.json
py manage.py score_candidate_pairs --version ps2 --pairs-build rv2.3 --summary-json docs/evidencia/refresco-cv2.8/ps2-rv2.3.json
py manage.py build_clusters_v2 --build cv2.8 --bands bands-v4pg --dry-run --scorer-version ps2 --supplier-identity sg-v2 \
    --created-before 2026-09-28T05:40:00-05:00 --pairs-build rv2.3 --judge-cache-only --summary-json docs/evidencia/refresco-cv2.8/summary-cv2.8-dryrun.json
py manage.py build_clusters_v2 --build cv2.8 --bands bands-v4pg --scorer-version ps2 --supplier-identity sg-v2 \
    --created-before 2026-09-28T05:40:00-05:00 --pairs-build rv2.3 --judge-budget-minutes 60 --summary-json docs/evidencia/refresco-cv2.8/summary-cv2.8.json
py scripts/exp/q_recalibration.py --build cv2.8 --pairs-csv docs/evidencia/exp-fusion-psf2/e1-pares-oof.csv \
    --out docs/evidencia/refresco-cv2.8/recalibracion-q-cv2.8.md --json-out docs/evidencia/refresco-cv2.8/recalibracion-q-cv2.8.json
py manage.py score_winners_v2 --build cv2.8 --pair-scores-version ps2 --ranking ranking-v3 --explorer --pi 0.8830 --q-logit-shift 1.74 --json-out docs/evidencia/refresco-cv2.8/winners-cv2.8.json
py scripts/explorer_report.py --build cv2.8 --min-margin 20000 --sample 10 --out docs/evidencia/explorador-saturacion/informe-cv2.8.md
py scripts/ranking_report.py --build cv2.8 --top 50 --out docs/evidencia/ranking-v2/informe-cv2.8.md
py scripts/supplier_identity_report.py --build cv2.8 --version sg-v2 --sample 5000 --top 100 --out docs/evidencia/refresco-cv2.8/identidad-cv2.8.md
py scripts/label_agreement_report.py --build cv2.8 --scorer-version ps2 --out docs/evidencia/etiquetas-claude/acuerdo-cv2.8.md
py manage.py build_supplier_groups --dry-run --version sg-v2 --compare-version sg-v1 --impact-build cv2.8 \
    --report-out docs/evidencia/refresco-cv2.8/supplier-groups-impacto-cv2.8.md --json-out docs/evidencia/refresco-cv2.8/supplier-groups-impacto-cv2.8.json
py .claude/skills/mse-contexto/scripts/sql_ro.py -f .claude/skills/mse-refresco/scripts/resumen-build.sql -v b=cv2.8 -v old=cv2.7
py scripts/export_review_pairs.py --batch-id b09 --queues verif --build cv2.8 --top 100 --verif-max-per-identity 2 \
    --verif-min-title 0.65 --verif-min-visual 0.28 --verif-nbr-visual 5 --verif-nbr-title 5 --verif-per-candidate 22 \
    --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache
```

Vigilante del juez (skill §3, D-341) y guardia de commit ([`refresco-cv2.8/guardia-juez.ps1`](refresco-cv2.8/guardia-juez.ps1),
D-412): la guardia descarga qwen3:8b si la memoria comprometida libre baja de 1 GB; no hizo falta (mínimo 2.40 GB).

## 2. Corte T, foto de partida y universo

- Foto 05:51 ([`foto-20260928-0551.txt`](refresco-cv2.8/foto-20260928-0551.txt)): 216,109 productos (todos `is_active`),
  215,789 `PRODUCT`, 7,944 cuentas; 207,763 embeddings SigLIP fp16; 2,510 con foto sin embedding; 239,810 hashes de 254,512
  imágenes (1,749 no OK); 198,836 títulos con MiniLM y bge-m3; `rv2.2` con 11,239,009 pares y `ps2` con 10,441,913. Disco C:
  49 GB libres; memoria comprometida 44.0 / 61.1 GB; Ollama vacío. La columna `sin_higiene` de `foto-bd.sql` compara con h1 y
  no sirve con h3 (H-433): antes de T había 6,956 filas sin h3 y 0 después del paso 3.1.
- Pendientes de embedding antes de T ([`pendientes-corte.txt`](refresco-cv2.8/pendientes-corte.txt), 07:12): **2,547** de
  215,838 (el orquestador contó 2,502 a las 05:49; son fotos que el vectorizador ya no reintenta, H-303). Esos listados
  entran en el universo por el camino de texto.
- Universo del build (`build_clusters_v2`): **215,511 listados activos vendibles** cargados hasta T, 207,211 con visual
  (8,300 sin: camino de texto); 14,335,518 de los 14,388,805 pares de `rv2.3` caen dentro del universo.
- Procedencia: `pair_scores` `ps2` = 13,317,401 filas, todas de `rv2.3` (0 de otro build de pares: `scorer.n_rows_other_pairs_build`
  = 0 en el build y en ganadores); `supplier_groups` = 7,947 filas `sg-v2` (construida 11:06:25 UTC), 0 `sg-v1` (H-430).

## 3. π, N̂ y `q`

- **N̂** ([captura–recaptura](refresco-cv2.8/captura-recaptura.md), 05:53, 448 archivos `deep_s*`): Chapman o1×o2 243,202
  [241,659–244,745]; con la segunda pasada (o3, 141,512 únicos hasta el offset 244,500) o1×o3 245,363 y o2×o3 244,099;
  **Schnabel (4 ocasiones) 244,064**; Chao M_h 248,063 (no fiable con ocasiones desiguales). Unión 206,383 (84.9 %).
- **π = 215,511 / 244,064 = 0.8830** (D-411). Sensibilidad: 0.878–0.886 según el Chapman. **Aviso (H-431):** 9,387
  listados del universo (4.4 %) no salen en ninguna pasada `deep`; todos son anteriores al 25-09 y ≈ 6,000 de ellos
  probablemente ya no están en Dropi: sin ellos π ≈ 0.858.
- **`q`** ([recalibración](refresco-cv2.8/recalibracion-q-cv2.8.md), D-410): mismo método que D-360 (σ(a + logit p) sobre
  las etiquetas de las colas `gray` + `random`, `p_same` de `ps2` fuera de muestra, pesos por estrato) con los estratos
  de `rv2.3`: 329 pares (64 positivos), tasa ponderada 7.76 %, **a = 1.7443** (Platt 1.7310 / 0.9958); ECE ponderado fuera
  de fold 0.052 → 0.014. Se usó **1.74**. No hay etiquetas nuevas de muestreo probabilístico desde `b03`: el cambio frente
  a 1.73 es solo de pesos y está dentro del ruido.

## 4. Clústeres `cv2.8` ([resumen](refresco-cv2.8/summary-cv2.8.json), log `raw_data/logs/refresco-cv28-clusters-0701.log`)

### 4.1 `--dry-run` con `bands-v4pg` y caché del juez ([resumen](refresco-cv2.8/summary-cv2.8-dryrun.json))

Bandas iniciales entre proveedores ACCEPT 630,201 / GRAY 3,844,661 / REJECT 8,793,347; fotos marcador 1,712 listados
(pares con foto marcador 213,128); bloque `bands_v4`: **3,821 pares `PRICE_GAP` con la misma foto pasan a
`GRAY_SAME_PHOTO_PRICE`** (en `bands-v3` eran REJECT), 0 `GRAY_VISUAL_TITLE` (la regla `VISUAL_TITLE` sigue aceptando,
D-398); 1,937 `GRAY_PACK_PRICE`. Caché del juez: 312 veredictos de confianza aplicados (619 obsoletos de 1,067).
142,474 clústeres PRODUCT, 30,104 familias.

### 4.2 Build real

- Juez en vivo (qwen3:8b, pj-v2, clase a): **466 pares** en 3,605 s (7.7 s/par de reloj; 8.96 s por llamada; 64 respuestas
  de su propia caché), 0 fallos; relaciones DIFFERENT_MODEL 203, SAME 100, DIFFERENT 88, UNSURE 63, VARIANT 11; cambios
  reject 124, accept 112, weak_different 167, unsure 63. Clústeres con pares juzgados: 328 (243 en `cv2.7`).
- Scorer `ps2 · psb-v2`: grises 3,844,251 → ACCEPT 23,173, REJECT 1,114,670, siguen GRAY **2,706,408** (0 sin puntuación;
  1,642 ACCEPT bloqueados por foto marcador o misma foto con precio distinto).
- Bandas finales entre proveedores: ACCEPT 653,555 / GRAY 2,706,408 / REJECT 9,908,246; fuente RULES 9,420,997, SCORER
  1,137,843, CLAUDE 2,551, JUDGE 410.
- **142,465 clústeres PRODUCT** (105,893 de un listado, 74.3 %; 25,079 con varios proveedores; máximo 90 listados y 43
  identidades), **30,091 familias** (87,718 clústeres en alguna); 363,313 membresías; 14,335,819 `pair_decisions`.
  Componente mayor del grafo ACCEPT 42,811 nodos (28,794 en `cv2.7`), 137 componentes sobre la alarma (102): el
  average-linkage las corta, pero la sobre-fusión por cadenas sigue abierta (D-472 (d) pide medir la sobre-partición).
- Verificación SQL del build: 142,465 clústeres, 0 discrepancias de `n_suppliers` y `n_accounts`; 8,823 clústeres con menos
  identidades que cuentas. `build_registry`: `cv2.8` → **`ready`**.

### 4.3 Memoria del juez (H-432)

qwen3:8b con `num_ctx` 6144 cabe entero en VRAM (5.88 GB) y aun así deja **6.63 GB privados** en `llama-server` (medido a
las 06:59 con una carga de prueba de 30 s). Con el límite de commit fijo en 61.08 GB (pagefile en su máximo automático), la
fase del juez dejó un mínimo de **2.40 GB** comprometidos libres (build 9.84 GB + `llama-server` 6.64 GB); el vigilante lo
descargó a las 08:06:10, al terminar su fase, y la fase del scorer y familias subió el build a 14.69 GB con 4–6 GB libres.

## 5. Ganadores `cv2.8` ([resumen](refresco-cv2.8/winners-cv2.8.json))

- 142,465 clústeres; 133,508 con ≤ 2 identidades; 132,979 elegibles; **65,430 candidatos** (α 0.10, FDR del conjunto
  **0.0349**, corte P(S ≤ 2) ≥ 0.80). Prior 1 + NegBin (r 0.1347, μ 0.378) con π 0.883, ρ 0.88, λ 0.0345.
- `q`: 946 pares juzgados (grises SAME 192, DIFFERENT 591); **5,407,742 pares grises pendientes**, todos con `p_same` `ps2`
  de `rv2.3`, desplazados +1.74 en logit. Capa de etiquetas `wv2.4`: 2,551 etiquetas CLAUDE sobre pares de miembros, 0
  decisiones cambiadas (el build ya las usó). Las 381 etiquetas `sobreparticion:*` de las 10:09 no entraron (H-434).
- Estados de los candidatos: **VERIFIED 37,517 · PENDING 25,932 · UNVERIFIED 1,981**. Por base: VERIFIED `none` 31,559 /
  `scorer` 5,601 / `claude` 254 / `mixed` 103; PENDING `none` 12,975 / `scorer` 12,638 / `mixed` 190 / `claude` 123 / `judge`
  6; UNVERIFIED `none` 1,682 / `scorer` 299. Candidatos con más cuentas que identidades: 1,577.
- **`ranking-v3`: 26,890 entregables** (VERIFIED 15,587 · PENDING 10,833 · UNVERIFIED 470; [estado](refresco-cv2.8/estado-entregables-cv2.8.txt)).
  Excluidos (una regla puede excluir junto con otras): margen absoluto < 20,000 COP 26,743 (solo por ella 13,482), margen
  relativo < 0.20 14,405, margen desconocido 6,317, título genérico 5,024, sin foto 2,230 (727 candidatos con todas sus fotos
  marcador), sin stock 7. Top-100: 99 VERIFIED + 1 PENDING, P(S ≤ 2) ≥ 0.9908, ninguno de 2 identidades, 10 con demanda.
- Explorador `sat-v1` escrito en 139,919 clústeres (P de posterior en todos: ninguna cota superior). Cifras por vista en §6.1.
- Tiempo 7,437 s: carga 2,748 s, puntuación 2,090 s, ranking 73 s, explorador 33 s, escritura 2,353 s (§0, §9).

## 6. Comparación con `cv2.7` ([SQL](refresco-cv2.8/resumen-sql-cv2.8.txt))

| medida | `cv2.7` (publicado) | `cv2.8` |
|---|---:|---:|
| corte T | 2026-09-25 23:45 | 2026-09-28 05:40 |
| listados en el universo | 167,740 | **215,511** (+28.5 %) |
| pares del build | 11,239,009 (`rv2.2`) | 14,388,805 (`rv2.3`) |
| bandas · identidad | `bands-v3` · `sg-v1` | `bands-v4pg` · `sg-v2` |
| juez | 60 de caché + 346 en vivo | 312 de caché + 466 en vivo |
| GRAY al final · pendientes en ganadores | 1,840,047 · 3,675,862 | 2,706,408 · 5,407,742 |
| clústeres PRODUCT / de 1 listado | 116,310 / 88,939 (76.5 %) | **142,465** / 105,893 (74.3 %) |
| familias | 24,856 | 30,091 |
| clústeres con 1 / 2 / 3 / 4 / 5+ identidades | 95,281 / 13,632 / 3,838 / 1,551 / 2,008 | 117,386 / 16,122 / 4,604 / 1,807 / 2,546 |
| π · `q` | 0.6897 · +1.73 | **0.8830** · **+1.74** |
| prior (r, μ) | 0.143, 0.460 | 0.1347, 0.378 |
| **candidatos** (FDR del conjunto) | **49,802** (0.0546) | **65,430** (0.0349) |
| … VERIFIED / PENDING / UNVERIFIED | 27,505 / 19,223 / 3,074 | 37,517 / 25,932 / 1,981 |
| … de 2 identidades | 0 | **761** |
| **entregables** | **22,710** (`ranking-v2m`); 20,457 simulado con `ranking-v3` (H-429) | **26,890** (`ranking-v3`) |
| P(S ≤ 2) de la cabeza (k = 1, sin pendientes) | 0.9782 | 0.9959 |

Con 28.5 % más universo hay 31.4 % más candidatos y, con la misma compuerta (`ranking-v3`), 31.4 % más entregables
(20,457 → 26,890). Lo explican sobre todo π (0.69 → 0.88: la cabeza sube de 0.978 a 0.996 y vuelven los candidatos de 2
identidades, como predijo H-343 para π > 0.75) y `sg-v2` (§6.2). `UNVERIFIED` baja (3,074 → 1,981) aunque el universo
crece. **No medido** cuánto aporta cada causa por separado (haría falta repuntuar con π y `sg-v1`).

### 6.1 Explorador por vista ([informe `cv2.8`](explorador-saturacion/informe-cv2.8.md); [informe `cv2.7`](explorador-saturacion/informe-cv2.7.md))

| m | en la vista `cv2.7` | entregables con ganancia ≥ 20,000 `cv2.7` (`ranking-v2m` + piso) | en la vista `cv2.8` | **entregables `cv2.8`** (`ranking-v3`, ganancia ≥ 20,000 por construcción) | … k = 1 / 2 / 3 | P(S ≤ m) media `cv2.8` |
|---:|---:|---:|---:|---:|---|---:|
| 1 | 34,144 | 12,614 | 54,198 | **22,050** | 22,050 / 0 / 0 | 0.936 |
| 2 | 49,802 | 18,194 | 65,430 | **26,890** | 26,483 / 407 / 0 | 0.965 |
| 3 | 56,567 | 20,896 | 72,851 | **30,138** | 29,392 / 746 / 0 | 0.974 |
| 4 | 61,303 | 22,745 | 78,700 | **32,716** | 31,688 / 1,001 / 27 | 0.979 |

Las vistas salen anidadas sin forzar (`added_by_nesting` 0). A diferencia de `cv2.7` (H-440), con π = 0.883 los clústeres de
2 identidades entran ya en «hasta 2» (407 entregables) y los de 3 en «hasta 4» (27; 45 en la vista). La compuerta de
`cv2.7` era `ranking-v2m` (piso de precio) y la de `cv2.8` `ranking-v3` (margen ≥ 20,000): las columnas de entregables no
son la misma medida; en «hasta 2» la comparable es 20,457 → 26,890.

### 6.2 Efecto medido de `sg-v2` ([impacto](refresco-cv2.8/supplier-groups-impacto-cv2.8.md) §9, [informe del paso 3.4](refresco-cv2.8/supplier-groups-sg-v2.md) §6b)

- Mismas cuentas (8,040 al medir): `sg-v1` 7,906 identidades, `sg-v2` 7,829 (−77; 151 cuentas cambian de grupo, 107
  parejas pasan a ser el mismo proveedor, 0 dejan de serlo).
- Sobre la partición de `cv2.8` (k con `sg-v1` → k con `sg-v2`, listados vendibles de hoy): **6,225 clústeres bajan de k**;
  **3,009 llegan a k = 1** (2,705 desde k = 2, 206 desde 3, 98 desde 4) y 1,547 pasan de k > 2 a ≤ 2. De los que bajan,
  **982 son hoy candidatos** (917 venían de k = 2): con `sg-v1` casi todos ellos tendrían k = 2 y la mayoría no sería
  candidata. Los 2,047 que llegan a k = 1 y no son candidatos fallan la FDR por sus grises pendientes.
- Frente a contar cuentas ([identidad](refresco-cv2.8/identidad-cv2.8.md), muestra de 5,001): ≈ +2,530 candidatos
  (+4 %), 0 salen; clústeres con ≤ 2 proveedores +2,402 (exacto). En el censo del top-100, 2 cambian de k (2 → 1) y siguen
  siendo candidatos (`688292` puesto 17, `646213` puesto 61).

### 6.3 Efecto medido de `bands-v4pg` ([SQL](refresco-cv2.8/efecto-bands-v4pg.sql) → [resultado](refresco-cv2.8/efecto-bands-v4pg.txt))

- 3,821 pares `PRICE_GAP` de misma foto pasaron a GRAY; al final siguen **3,689 GRAY** (el scorer puede rechazarlos pero no
  aceptarlos; el resto los rechazaron el scorer, el juez o las etiquetas). Ninguno fusiona: su efecto es de ganadores
  (unidades pendientes con q = `p_same` recalibrada).
- Tocan **2,196 clústeres** (22 pares quedan dentro de un mismo clúster por otras aristas): **20 son candidatos, 3
  entregables, 0 en el top-100**. La partición es la de `bands-v3` salvo lo que el juez o las etiquetas aceptaron en esos
  pares; no se corrió un `--dry-run` con `bands-v3` para contar los candidatos que la corrección quita (H-409 lo estimó en
  18 sobre `cv2.7`).

### 6.4 Top-10 entregables de `cv2.8` ([lista](refresco-cv2.8/top10-cv2.8.txt))

| # | título | costo / ganancia (COP) | margen | k / cuentas | P(S ≤ 2) | demanda (usuarios · unidades) | puesto en `cv2.7` |
|---:|---|---|---:|---|---:|---|---:|
| 1 | dropi cup tenis mcqueen stars + caja | 55,000 / 80,000 | 0.593 | 1 / 1 | 0.9959 | 1 · 1,388 | — (posterior a su T) |
| 2 | t5 deportivo cronógrafo set 4 p | 97,000 / 113,000 | 0.538 | 1 / 1 | 0.9959 | 1 · 184 | — |
| 3 | reloj kairos dama pulso en acero | 97,580 / 127,420 | 0.566 | 1 / 1 | 0.9959 | 0 | 1 |
| 4 | reloj reward metal cronografo | 90,000 / 90,000 | 0.500 | 1 / 1 | 0.9959 | 0 | 2 |
| 5 | dispensador papel dropi cup | 40,000 / 160,000 | 0.800 | 1 / 1 | 0.9959 | 0 | 3 |
| 6 | k5 reloj matrix + linterna y multiherram | 58,000 / 81,900 | 0.585 | 1 / 1 | 0.9959 | 0 | 4 |
| 7 | smarth g force | 190,000 / 90,000 | 0.321 | 1 / 1 | 0.9959 | 0 | 5 |
| 8 | chaqueta italiana importada | 100,500 / 89,500 | 0.471 | 1 / 1 | 0.9959 | 0 | 18,842 |
| 9 | 2 combo reloj + perfume | 105,000 / 125,000 | 0.544 | 1 / 1 | 0.9959 | 0 | 8 |
| 10 | camilla masaje profesional plegable | 359,900 / 240,100 | 0.400 | 1 / 1 | 0.9959 | 0 | 9 |

«Ganancia» = sugerido − costo del proveedor: D-472 (a) pide dejar de usar el sugerido (lo hará `ranking-v4` con
`--ranking-only`). Los dos primeros entran por el desempate de demanda de D-468.

### 6.5 Los 100 primeros entregables de `cv2.7` en `cv2.8` ([SQL](refresco-cv2.8/top100-cv2.7-en-cv2.8.sql) → [resultado](refresco-cv2.8/top100-cv2.7-en-cv2.8.txt), por el clúster que más miembros comparte)

| destino en `cv2.8` | n |
|---|---:|
| siguen en el top-100 entregable | **70** |
| entregables fuera del top-100 (puestos 101–23,162) | 26 |
| candidato no entregable | 1 |
| dejan de ser candidatos: ahora k = 2 | 3 |

## 7. Informes

- [`explorador-saturacion/informe-cv2.8.md`](explorador-saturacion/informe-cv2.8.md): §6.1.
- [`ranking-v2/informe-cv2.8.md`](ranking-v2/informe-cv2.8.md): `ranking-v3` leído de `winners_v2.ranking_version`; 26,890
  entregables recalculados = persistidos (`is_deliverable` difiere en 0 candidatos).
- [`refresco-cv2.8/identidad-cv2.8.md`](refresco-cv2.8/identidad-cv2.8.md): muestra de 5,001 + censo del top-100; `is_candidate`
  coincide en 5,001 de 5,001 (§6.2). Sin `--version sg-v2` el script falla (H-433).
- [`etiquetas-claude/acuerdo-cv2.8.md`](etiquetas-claude/acuerdo-cv2.8.md): 3,039 etiquetas CLAUDE (1,954 Fable, 1,085 Opus),
  incluidas las 381 posteriores al build (H-434).
- [`refresco-cv2.8/supplier-groups-impacto-cv2.8.md`](refresco-cv2.8/supplier-groups-impacto-cv2.8.md): §6.2.

## 8. Cola `verif` `b09` ([manifiesto](etiquetas-claude/batches/b09/manifest.md), `pairs.json`)

- **1,112 pares** de los **100** primeros entregables (`rank_v2`); los 100 tienen al menos un par; 14 recortados por el
  tope de 22 por candidato; tope total (1,600) no alcanzado. Excluidos por etiqueta (3,039 CLAUDE) u otro lote (2,600 pares
  de `b01`–`b08`): 21. Identidad de proveedor `sg-v2` (la del build).
- Por origen: **`verif:nbr` 851** · **`verif:top` 237** · **`verif:text` 24**.
  - `verif:top` (D-455 estrecha): todos REJECT del build (`LOW_SIGNAL` 178, `PRICE_GAP` 49, `SCORER_REJECT` 10);
    descartados 244 por el tope de 2 por identidad rival y 4 por los pisos de título 0.65 / visual 0.28.
  - `verif:text`: 24, todos ya pares del build en REJECT; 0 con el otro listado posterior al corte.
  - `verif:nbr` (K = 5 por foto y 5 por título bge, sin piso, D-469/D-471): 2–10 por candidato (46 candidatos con 10); 421
    pares que ninguna lente de `rv2.3` propuso (360 por foto, 61 por título) y 430 que ya eran pares candidatos (lentes
    `title_knn_bge` 269, bge + MiniLM 87, `visual_knn` 46, MiniLM 24). Coseno visual mediano 0.64 (p90 0.77), bge mediano
    0.70.
- Fotos: 1,320 disponibles (260 de la caché, 1,060 descargadas a `raw_data/label_cache`), 9 fallidas; 4 pares con algún lado
  sin foto. Duración 2,343 s: la parte `verif:nbr` (≈ 220 consultas kNN exactas sin índice) y la descarga de fotos con la BD
  compartida con otros agentes. **Sin anotar** (lo hace el orquestador con subagentes Opus, D-466).

## 9. Recursos

- Disco C: 49 GB libres a las 05:51 → **40 GB** a las 11:05. BD `mse_dev` **28 GB** ([tamaños](refresco-cv2.8/tamanos-bd.txt):
  `pair_decisions` 9.0 GB con todos los builds, `pair_scores` 6.2 GB, `candidate_pairs` 4.7 GB, `winners_v2` 2.6 GB).
- Memoria: límite de commit 61.08 GB (15.3 GB de RAM + pagefile de 45.8 GB, ya en su máximo automático); comprometida 42–46
  GB antes de cada paso (regla del encargo: < 50). Picos por paso en §0; mínimos de commit libre: 3.6 = 6.57 GB, dry-run
  4.09, build 2.40 (juez), ganadores 3.64 (con procesos de otros agentes).
- La RAM física, no el commit, fue el cuello de botella en 3.8: `vmmemWSL` 12 GB de 15.3 GB y otros agentes con Django
  (`sim_v4.py`, `score_type_competition --build cv2.7`, `p2_vecinos.py`) en paralelo; el proceso de ganadores trabajó con
  0.2 GB residentes y tardó 5.4 × lo de `cv2.7`.
- GPU: un solo modelo a la vez (bge-m3 en 3.3; qwen3:8b en la prueba de 06:59 y en 3.7); Ollama vacío al terminar.

## 10. Lo que no se hizo, avisos y lo que no cuadra

- **No publicado** (encargo): `cv2.8` en `ready`, `cv2.7` sigue publicado. **`b09` no anotado** (lo hace el orquestador).
  Tampoco lista del tester, `pytest tests/test_api_v2.py` ni `publish_build` (fase B).
- **`cv2.7` y `sg-v1`** (H-430): desde el paso 3.4 no hay filas `sg-v1`; las vistas que filtran por versión cuentan cuentas en
  `cv2.7` hasta publicar `cv2.8`.
- **Etiquetas posteriores** (H-434): 381 `sobreparticion:*` a las 10:09 no están en `cv2.8`.
- **π** (H-431): ≈ 6,000 listados probablemente retirados siguen en el universo y en k.
- **Tiempo de 3.8** 5.4 × el de `cv2.7` por RAM física (§9); el juez en vivo con 2.4 GB de margen (H-432, D-412).
- **`sg-v2` y `bands-v4pg` por separado:** medidos sobre la partición de `cv2.8` (§6.2, §6.3); sin repuntuar con `sg-v1` ni
  construir con `bands-v3`, no hay cifra exacta de candidatos que cada uno añade o quita.
- **D-472 / D-474:** `ranking-v4`, categorías, competencia del tipo y agrupación de catálogo se aplicarán después con
  `--ranking-only` / `--explorer-only --explorer-gate ranking-v4` (orquestador); `cv2.8` sale con `ranking-v3` como se
  encargó.
- Procesos ajenos observados y **no tocados**: scraper y loader (segunda pasada), `runserver :8011` del agente-ui-filtros,
  `confirmacion_descarte` de DropTools, y desde ≈ 09:00 los procesos de los agentes de D-472.

## 11. Fase B (11:45–14:26): `ranking-v4f`, explorador, tipo, concepto, lista del tester — **sin publicar**

Encargo del orquestador (11:45, con cambios a las 12:36 —`ranking-v4f`— y 13:35 —`score_concept_competition` y «no
publiques sin avisarme»). Todos los comandos con `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`, uno a la vez, con
`memwatch.ps1` y una guardia que termina solo el propio paso si la memoria comprometida libre baja del umbral
([`espera-y-guardia.ps1`](refresco-cv2.8/espera-y-guardia.ps1); log `raw_data/logs/refresco-cv28-faseB-guardia.log`).

| paso | comando | inicio | fin | duración | pico privado | cifra clave |
|---|---|---|---|---:|---:|---|
| 1 | repuntuación completa con las etiquetas de `b09` (`score_winners_v2 … --ranking ranking-v4f --explorer --explorer-gate ranking-v4f --pi 0.8830 --q-logit-shift 1.74`) | — | — | **no corrida** | (≈ 12 GB) | memoria comprometida 49–56 GB de 61.08 desde las 11:45: no cabe (H-432, D-414) |
| B0 | `mark_photo_content` | 12:36:27 | 12:36:33 | 6 s | 0.11 GB | 277 imágenes nuevas; `foto-siglip-lr-v1`: 245,626 imágenes, 3,648 sin el producto; 3,177 productos sin foto real |
| B2a | `score_winners_v2 --build cv2.8 --ranking ranking-v4f --ranking-only` | 12:47:08 | 13:07:55 | 1,247 s | 1.41 GB | **38,047 entregables** de 65,430 candidatos ([resumen](refresco-cv2.8/ranking-v4f-cv2.8.json)) |
| B2b | `score_winners_v2 --build cv2.8 --explorer-only --explorer-gate ranking-v4f --pi 0.8830 --q-logit-shift 1.74 --pair-scores-version ps2` | 13:08:14 | 13:57:05 | 2,931 s | 3.88 GB | 139,919 clústeres (88,153 desde `breakdown`, 51,766 cota; 6,585 recargados con la capa de etiquetas de ahora: 25 decisiones cambiadas, 56 pares añadidos) |
| B3 | `score_type_competition --build cv2.8` | 13:58:27 | 14:09:02 | 635 s | 1.17 GB | `tipo-v1` en 78,701 clústeres: baja 33,278 · media 21,747 · alta 17,230 · sin determinar 6,446 |
| B4 | `score_concept_competition --build cv2.8` | 14:09:27 | 14:20:17 | 649 s | 1.15 GB | `concepto-v1` en 78,701: ≤ 3 13,141 · 4–6 9,123 · 7–12 9,850 · > 12 24,335 · sin determinar 22,252 |
| B5 | `explorer_report.py` · `ranking_report.py --top 50` · `concept_head_report.py` | 14:09:35 | 14:21:27 | 9 + 539 + 51 s | — | [explorador](explorador-saturacion/informe-cv2.8-v4f.md), [ranking](ranking-v2/informe-cv2.8-v4f.md), [concepto](refresco-cv2.8/concepto-cabeza-cv2.8.md) |
| B6 | `export_winners_for_tester.py --build cv2.8 --top 100 --deliverable-only` (rama `fix/tester-export-v4`) | 14:24 | 14:25 | 81 s | — | [lista](tester/cv2.8/ganadores.md); 100/100 fotos 200 a un `HEAD` ([resultado](refresco-cv2.8/fotos-head-tester-cv2.8.txt)) |
| B7 | `pytest -q tests/test_api_v2.py` (desarrollo `f1a48b7`) | 14:25:55 | 14:26:18 | 23 s | — | **83 passed** (82 a las 11:55 con `a5a1ca5`) |

### 11.1 Cifras de `cv2.8` tras la fase B ([SQL](refresco-cv2.8/faseB-cifras.sql) → [resultado](refresco-cv2.8/faseB-cifras.txt))

- **65,430 candidatos** (sin cambio: la puntuación es la de la fase A) · **38,047 entregables `ranking-v4f`** (v3: 26,890).
  Excluidos por v4f: baratija 19,181, caro para su tipo 11,084, título genérico 5,024, costo alto 4,518, sin foto 2,998, sin
  stock 7. Los 4 sin foto real del orquestador (1898059, 639522, 2203793, 594600) salen por `sin_foto`.
- Explorador con la compuerta v4f (entregables por vista; «héroe» / «catálogo» en 926–976 grupos):

| m | entregables | … con ganancia ≥ 20,000 (sugerido) | k = 2 / 3 | héroe | catálogo |
|---:|---:|---:|---|---:|---:|
| 1 | 30,988 | 15,522 | 0 / 0 | 19,784 | 11,204 |
| 2 | 38,047 | 19,127 | 489 / 0 | 23,928 | 14,119 |
| 3 | 42,850 | 21,530 | 917 / 0 | 26,532 | 16,318 |
| 4 | 46,686 | 23,483 | 1,282 / 26 | 28,564 | 18,122 |

- Niveles de la lista completa (D-530): muy baja 30,988 · baja 7,059 · media 8,639 · alta 45,731 · descartable 50,048.
- Vista por defecto de la API (héroe «hasta 2» con valor, `score_concept`): 23,928; concepto > 6 identidades 8,425 (35.2 %),
  > 12 5,540; top-100 con ≥ 10 identidades en el concepto: 22 con `score_m` → **0** con `score_concept` (D-535).

### 11.2 Top-100 frente a la fase A ([SQL](refresco-cv2.8/top100-faseA-vs-B.sql), [resultado](refresco-cv2.8/top100-faseA-vs-B-rankonly.txt), [foto de la fase A](refresco-cv2.8/top100-faseA.txt))

**0 de los 100 primeros de la fase A (`ranking-v3`) siguen en el top-100 de `ranking-v4f`**; 48 dejan de ser entregables
(caro para su tipo 43, baratija 23, costo alto 14, sin foto 4) y 52 bajan a los puestos 1,666–19,842. Los 7 ganadores con
segundo proveedor de `b09` (H-538; [SQL](refresco-cv2.8/h538-siete.sql)) siguen con k = 1 y P(S ≤ 2) 0.98–1.00 porque
sus etiquetas solo entran con la repuntuación completa, pero ya no están en la cabeza (puestos 2,171–21,288 o fuera).
**La cabeza de v4f no está verificada con `verif:nbr`** (H-437, D-414).

### 11.3 Lista del tester (D-464/D-467, D-474)

`export_winners_for_tester.py` decía «venta / sugerido / margen», «prov. (cuentas)» y «VERIFIED». Corregido en la rama
**`fix/tester-export-v4`** (worktree `../mse-wt-tester`; commit `4a3b137`, rebasado sobre `f1a48b7`): columna «costo ·
posición de precio» (del `ranking_breakdown` de v4/v4f: «el 18 % de 97 parecidos cuesta menos · mediana 70,000»),
«sugerido del proveedor, no verificado / «ganancia»», «prov. observados (cuentas)» y «revisión de parecidos»
(revisado / pendiente / sin revisar); CSV con `costo`, `posicion_precio`, `parecidos`, `costo_mediana_parecidos`,
`sugerido_no_verificado`, `proveedores_observados`, `revision_parecidos`, `ranking`. Tests: 2 nuevos
(`test_winners_v2_ranking_v4.py`) y 1 ajustado (`test_winners_v2_claude_basis.py`); suite completa **1,557 passed**
(14:23). **Sin fusionar.** La lista: 100 filas, 96 con 1 proveedor observado, 3 con 2, 1 con 3; 100 con posición de
precio; 43 sin sugerido; 25 con inventario privado. **No es la cabeza de la API por defecto** (H-438, D-415).

### 11.4 Lo que falta para publicar (no publicado: el orquestador pidió avisar antes)

1. Repuntuación completa con las etiquetas (paso 1), con ≤ 48 GB comprometidos, y repetir B3, B4, B5 y B6 (≈ 3 h en total).
2. Verificación `verif:nbr` de la cabeza de v4f (D-414) y decidir qué cabeza es la lista del tester (D-415).
3. Fusionar `fix/tester-export-v4`; `publish_build --build cv2.8 --notes "agente-refresco-cv28: corte T=2026-09-28T05:40-05:00 (--created-before), rv2.3, ps2 psb-v2, bands-v4pg, sg-v2, juez en vivo qwen3:8b pj-v2 60 min (466 pares), wv2.4, pi 0.8830, q-logit-shift 1.74, ranking-v4f + explorador sat-v1 con su compuerta, tipo-v1, concepto-v1"`.
