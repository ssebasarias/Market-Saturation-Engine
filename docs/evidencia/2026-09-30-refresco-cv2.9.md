# Evidencia · Refresco `cv2.9` (receta D-575) — 2026-09-30, **interrumpido en `score_winners_v2`**

- **Actor:** agente-refresco-cv29 (Claude Opus 5.5; rango H-620…H-629, D-600…D-609, sin usar aún: los hallazgos y
  decisiones de abajo se numeran cuando se reanude). Checkout principal (`desarrollo`, `f4a4059` → `49838af` durante la
  sesión); BD `mse_dev`; consultas con `sql_ro.py`. Horas de `date` (Bogotá).
- **Estado al parar (18:04, orden del orquestador: el dueño necesita el PC):** `cv2.9` tiene clústeres (`build_registry`
  = `ready`) y **0 filas en `winners_v2`**. `score_winners_v2` lo terminó el orquestador a las ≈ 18:03 durante la carga
  (llevaba 28 min). **No publicado.** `cv2.8` sigue publicado.
- Tiempos: [`refresco-cv2.9/tiempos.txt`](refresco-cv2.9/tiempos.txt) (copia de `raw_data/logs/refresco-cv29-tiempos.log`).

## 0. Pasos

| # | paso | inicio | fin | duración | pico privado | memoria comprometida libre mín. | cifra clave |
|---|---|---|---|---:|---:|---:|---|
| 0 | foto de partida | 14:35 | 14:36 | 41 s | — | — | 239,938 productos, 8,176 cuentas, 230,913 embeddings, disco 38 GB libres ([foto](refresco-cv2.9/foto-20260930-1435.txt)) |
| 3.1 | `normalize_products --only-missing` (antes y después de T) | 14:39 / 15:24 | | 39 + 4 s | — | — | 23,829 + 736 filas h3 |
| 3.2 | `compute_image_hashes --only-missing --limit 80000` (dos) | 14:39 / 15:24 | 14:57 / 15:25 | 1,068 + 34 s | 0.39 GB | 5.5 GB | 23,363 + 674 imágenes (58 + 1 errores de descarga) |
| 3.3 | `embed_titles --only-missing` (tres) | 14:39 | 15:25 | 324 + 371 + 41 s | 1.60 GB | 5.5 GB | la 1.ª sin bge-m3: **Ollama no corría** y el comando salió con rc 0; Ollama arrancado 14:45; 23,879 + 603 filas bge-m3 |
| T | corte | | 15:25 | | | | pasada 3 completa 15:21:01 (página vacía en `start=282180`), último archivo archivado 15:24:09 → **T = 2026-09-30T15:25:00-05:00**; 2,839 con foto sin embedding (el vectorizador ya decía «No hay pendientes») |
| π | `capture_recapture.py`, `universo_vs_deep.py` | 15:24 | 15:26 | 28 + 22 s | — | — | N̂ Schnabel (5 ocasiones) **244,854**; universo 240,317, 232,449 vistos en alguna pasada deep, 7,868 nunca ([captura](refresco-cv2.9/captura-recaptura.md), [universo](refresco-cv2.9/universo-vs-deep.txt)) |
| 3.4 | `build_supplier_groups --version sg-v3 --replace-version --compare-version sg-v2` | 15:26:57 | 15:27:21 | 24 s | — | — | 8,181 cuentas → **7,941 identidades** (`sg-v2` en memoria 7,966); filas: 234 nuevas, 7,947 cambiadas ([informe](refresco-cv2.9/supplier-groups-sg-v3.md)) |
| 3.5 | `build_candidate_pairs --rebuild --chunk 1024 --build-version rv2.4` | 15:27:38 | 16:23:48 | 3,370 s | 7.59 GB | 9.2 GB | **16,436,076 pares**; lentes kNN 2.5–3.8 × `rv2.3` con `OPENBLAS_NUM_THREADS=1` ([stats](refresco-cv2.9/pairs-stats-rv2.4.json)) |
| 3.6 | `score_candidate_pairs --version ps2 --pairs-build rv2.4` (código de `desarrollo`) | 16:24:18 | 16:34:35 | 616 s, **falla** | 16.53 GB | **0.37 GB** | `ArrayMemoryError` en `load_pair_frame`; la guardia termina el paso |
| 3.6' | igual con `--chunk 1000000`, desde la rama `fix/refresco-scorer-memoria` (§2) | 16:38:51 | 16:56:01 | 1,030 s | **4.36 GB** | 9.9 GB | **15,178,294 filas `ps2`** (reemplazan 13,317,401) ([resumen](refresco-cv2.9/ps2-rv2.4.json)) |
| — | comprobación de 200,000 pares al azar frente a una sola llamada | 16:56:21 | 17:02:15 | 354 s | 1.95 GB | 12.3 GB | \|Δp\| máx 5.0e-9, 0 `features_hash` distintos ([salida](refresco-cv2.9/verifica-ps2-trozos.txt)) |
| 3.7 | `build_clusters_v2 --build cv2.9 --bands bands-v5 --cluster cluster-v2 … --judge-cache-only` | 17:02:35 | 17:32:48 | 1,813 s | 15.04 GB | **0.80 GB** | **144,843 PRODUCT**, 30,465 familias; `ready`; 0 discrepancias ([resumen](refresco-cv2.9/summary-cv2.9.json)) |
| q | `q_recalibration.py --build cv2.9` | 17:33:22 | 17:34:54 | 92 s | — | — | cambio de prior **a = 1.8713** (297 pares, tasa ponderada 9.59 %) ([informe](refresco-cv2.9/recalibracion-q-cv2.9.md)) |
| 3.8 | `score_winners_v2 --build cv2.9 … --pi 0.9545 --q-logit-shift 1.87` | 17:35:31 | ≈ 18:03 | **interrumpido** | 10.80 GB | 2.9 GB | cargó 5,201,245 pares de decisiones, 6,114,706 grises pendientes (todos con `p_same`); no escribió nada |

Sin hacer: `mark_photo_content`, `score_type_competition` (`tipo-v1` y luego `--type-version tipo-v2`),
`score_concept_competition`, `score_brand_competition`, `mark_vigencia`, informes, comparación de cabezas de la API,
cambios de k, `pytest tests/test_api_v2.py`.

## 1. Build `cv2.9` (clústeres, lo que sí está en la BD)

- Universo 240,317 listados vendibles cargados hasta T (231,761 con visual); `sg-v3`: 8,143 cuentas → 7,903 identidades
  en el universo. Pares `rv2.4` 16,437,099 decisiones.
- Bandas iniciales entre proveedores ACCEPT 770,458 / GRAY 4,426,997 / REJECT 9,981,862; `ps2`: grises 4,426,594 →
  ACCEPT 26,940, REJECT 1,253,474, siguen GRAY 3,146,180; bandas finales ACCEPT 797,576 / GRAY 3,146,180 / REJECT 11,235,561.
- Juez: solo caché (690 veredictos de confianza; 598 obsoletos). `bands-v5`: 10,628 clústeres pequeños unidos
  (`n_attached_accepted`). `cluster-v2`: 1,023 pares de unión obligatoria → 436 fusiones, 544 ya juntos, 43 bloqueados por veto.
- **144,843 clústeres PRODUCT** (109,356 de un listado, 75.5 %; 22,948 con ≥ 2 proveedores), 30,465 familias; componente
  ACCEPT máxima 49,739 (155 sobre la alarma). `cv2.8`: 142,465 con 215,511 listados (0.661 clústeres por listado; `cv2.9` 0.603).
- Verificación SQL del propio comando: 144,843 clústeres, 0 discrepancias de `n_suppliers` y `n_accounts` con `sg-v3`;
  10,437 clústeres con menos identidades que cuentas.

## 2. Incidentes

1. **Ollama no corría** tras el reinicio del PC; `embed_titles` dejó 23,765 títulos sin bge-m3 y salió con rc 0. Lo arranqué
   (`ollama app.exe`) y repetí el paso.
2. **`score_candidate_pairs` sin memoria con 16.4 M de pares:** `load_pair_frame` usa un cursor cliente (libpq guarda el
   resultado entero) y tres copias de las columnas. Arreglo en la rama **`fix/refresco-scorer-memoria`** (worktree
   `../mse-wt-refresco-cv29`, commit `76dc037`, **sin fusionar**): cursor de servidor como `retrieval.fetch_vectors`,
   columnas liberadas una a una, `DataFrame(copy=False)`, y `--chunk` para puntuar por trozos (las features de pares entre
   proveedores son por fila). 65 tests de scorer y retrieval pasan; comprobado en 200,000 pares reales. El mismo patrón
   (`psycopg.Cursor` + `fetchmany`) sigue en `clustering_v2/data.py` (`load_pair_table`, `load_pair_scores`).
3. **El vigilante del vectorizador no lo para cuando empieza un paso pesado.** Solo lo para si la memoria comprometida pasa
   de 58.5 GB (mira cada 120 s) y solo evita arrancarlo; su patrón `score_pairs` no reconoce `score_candidate_pairs`. El
   vectorizador, inactivo desde las 15:24 («No hay pendientes»), retuvo 4.9–6.7 GB y ≈ 3 GB de VRAM. Lo paró a las 17:11
   (60.5 GB) cuando el build ya estaba en 0.80 GB libres; lo relanzó a las 17:33 (hueco de 2 min entre build y ganadores) y a
   las 17:50 **con `score_winners_v2` en marcha** («sin pasos pesados»: la consulta de procesos falló bajo presión de memoria).
4. **Sin juez en vivo:** la GPU la ocupaba el vectorizador (qwen3:8b no cabe junto a SigLIP en 8 GB) y el margen de memoria
   no alcanzaba (H-432 lo preveía en ≈ 1 GB). Se usó `--judge-cache-only` y no se corrió el dry-run previo.
5. **π:** con la fórmula de D-411 (universo / N̂) daría 240,317 / 244,854 = 0.9815, pero 7,868 listados del universo no salen
   en ninguna pasada deep (se esperarían ≈ 1,274 con la cobertura de la unión, 95.1 %). Se usó **π = 0.9545** = (232,449 vistos
   + 1,274 esperados sin ver) / 244,854; sensibilidad 0.9493 (solo vistos) – 0.9815 (fórmula).
6. `sg-v3` ya reemplazó a `sg-v2` en `supplier_groups` (D-597): las vistas de `cv2.8` que filtran por versión cuentan cuentas
   hasta que se publique `cv2.9`.

## 3. Cómo reanudar (desde el checkout principal, uno a la vez, con la memoria comprometida < 48 GB y el vectorizador parado)

Cada comando con `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` y como proceso independiente (skill `mse-refresco`). Los datos de
entrada ya están: `rv2.4`, `ps2` de `rv2.4`, `sg-v3`, clústeres `cv2.9`. Si entre tanto el loader carga cuentas nuevas, **no**
hace falta rehacer `sg-v3` ni el build: el corte T las deja fuera.

```bash
py manage.py score_winners_v2 --build cv2.9 --pair-scores-version ps2 --ranking ranking-v4f --explorer --explorer-gate ranking-v4f \
    --pi 0.9545 --q-logit-shift 1.87 --json-out docs/evidencia/refresco-cv2.9/winners-cv2.9.json
py manage.py mark_photo_content --json-out docs/evidencia/refresco-cv2.9/photo-content-cv2.9.json
py manage.py score_type_competition --build cv2.9 --json-out docs/evidencia/refresco-cv2.9/tipo-cv2.9.json
py manage.py score_type_competition --build cv2.9 --type-version tipo-v2          # D-576, ≈ 100 s
py manage.py score_concept_competition --build cv2.9 --scope explorer --json-out docs/evidencia/refresco-cv2.9/concepto-cv2.9.json
py manage.py score_brand_competition --build cv2.9 --json-out docs/evidencia/refresco-cv2.9/marca-cv2.9.json
py manage.py mark_vigencia --build cv2.9 --json-out docs/evidencia/refresco-cv2.9/vigencia-cv2.9.json
py scripts/explorer_report.py --build cv2.9 --min-margin 20000 --sample 10 --out docs/evidencia/explorador-saturacion/informe-cv2.9.md
py scripts/ranking_report.py --build cv2.9 --top 50 --out docs/evidencia/ranking-v2/informe-cv2.9.md
py scripts/analysis/concept_head_report.py --build cv2.9 --out docs/evidencia/refresco-cv2.9/concepto-cabeza-cv2.9.md
py manage.py build_supplier_groups --dry-run --version sg-v3 --compare-version sg-v2 --impact-build cv2.9 \
    --report-out docs/evidencia/refresco-cv2.9/supplier-groups-impacto-cv2.9.md --json-out docs/evidencia/refresco-cv2.9/supplier-groups-impacto-cv2.9.json
py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/refresco-cv2.9/procedencia-cv2.9.sql -v "T=2026-09-30 15:25:00-05"
py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/refresco-cv2.9/cifras-cv2.8-cv2.9.sql
py .claude/skills/mse-contexto/scripts/sql_ro.py -f docs/evidencia/refresco-cv2.9/k-cambios-cv2.8-cv2.9.sql
py docs/evidencia/refresco-cv2.9/cabeza_api.py --old cv2.8 --new cv2.9 --base http://localhost:8013 \
    --out docs/evidencia/refresco-cv2.9/cabeza-api-cv2.8-vs-cv2.9.md --json-out docs/evidencia/refresco-cv2.9/cabeza-api.json
py -m pytest -q tests/test_api_v2.py
```

- `score_winners_v2` tardó 7,437 s en `cv2.8`; aquí llevaba 28 min en la carga con ≈ 0.3–2 GB de RAM física libre.
- El orden de `score_type_competition` (primero `tipo-v1`, luego `--type-version tipo-v2`) lo pidió el orquestador (15:05).
- **Publicación (no hecha; la decide el orquestador tras cruzar con Dropi, D-522):**
  `py manage.py publish_build --build cv2.9 --notes "agente-refresco-cv29: corte T=2026-09-30T15:25:00-05:00 (--created-before), rv2.4, ps2 psb-v2 (puntuado por trozos, fix/refresco-scorer-memoria), bands-v5, cluster-v2, sg-v3, juez solo caché (690 veredictos), wv2.4, pi 0.9545, q-logit-shift 1.87, ranking-v4f + explorador sat-v1 con su compuerta, tipo-v2, concepto-v1.1, marca-v1, vig-v1"`.

## 4. Archivos

`refresco-cv2.9/`: foto, pendientes del corte, captura–recaptura, universo frente a deep (y su script), informe y JSON de
`sg-v3`, estadísticas de `rv2.4`, resumen `ps2`, comprobación de los trozos (y su script), resumen del build, recalibración de
`q`, guardias (`guardia-juez.ps1`, `vigilante-juez.ps1` sin usar; `espera-y-guardia.ps1`), SQL de procedencia, cifras y
cambios de k, `cabeza_api.py`, tiempos.
