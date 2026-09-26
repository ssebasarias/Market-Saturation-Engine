# E1 · Fusión de evidencia calibrada (`cv2.5`, 900 etiquetas CLAUDE)

- Generado: 2026-09-26 00:34 · rama `exp/fusion-psf2` · commit `56f8896` · 136 s · solo lectura
- Comando: `py scripts/exp/fusion_evidence.py --build cv2.5 --sample 20000 --out docs/evidencia/exp-fusion-psf2/e1-fusion.md --pairs-csv docs/evidencia/exp-fusion-psf2/e1-pares-oof.csv --curves-csv docs/evidencia/exp-fusion-psf2/e1-curvas-pr.csv --json-out docs/evidencia/exp-fusion-psf2/e1-fusion.json --train-batches b01,b02,b03 --holdout-batches b04 --extra-scorer psx1=docs/evidencia/exp-fusion-psf2/e2-oof.csv:p_psx1 --extra-scorer ps2r=docs/evidencia/exp-fusion-psf2/e2-oof.csv:p_ps2r`
- Etiquetas CLAUDE en la BD: 1262; validación cruzada sobre los lotes b01, b02, b03 (las 900 del encargo) y prueba externa con b04 (362 pares).
- Etiquetas de la CV: 900 pares (199 positivos SAME/VARIANT, 676 DIFFERENT, 25 UNSURE). Por cola: `candidate_pairs:gray` 400, `pair_decisions:winner_neighbor` 301, `candidate_pairs:random` 100, `clusters_v2:intra` 99. Por lote: b01 300, b02 300, b03 300.
- `ps2` usado: guardado 300, oof-600 600 (oof-600 = `p_ps2-w1` de `scorer-cv-oof.csv`, entrenado sin el par; guardado = `pair_scores` `ps2`, que no vio b03; sin = el par no está en `candidate_pairs`).
- Reglas `bands-v2vt` recalculadas con el catálogo al corte 2026-09-25T15:00:00-05:00: la banda coincide con `band_initial` de `cv2.5` en 661/661 pares con decisión y señales (los etiquetados que la recuperación no produjo entran en el build con señales nulas y no tienen banda de reglas); el motivo, en 229/229 de los que conservan motivo de regla.
- Juez: 0 veredictos de `pair_judgments` sobre los 900 pares etiquetados → la fuente «juez» **no puede medirse** y no entra en los combinadores; en la muestra sin etiqueta hay 136 pares juzgados.
- Folds: {'products': 1570, 'products_in_several_folds': 0, 'fold_sizes': {0: 180, 1: 180, 2: 180, 3: 180, 4: 180}}.
- Muestra sin etiqueta: 20,237 pares de `pair_decisions` de `cv2.5` entre proveedores (sin los decididos por etiqueta), 21 estratos (banda inicial / motivo final), n_h ∝ √N_h con mínimo 200; peso = N_h / n_h.

## 1. Precisión medida por regla (`bands-v2vt`, sobre las 900)

Es el parámetro que la fusión convierte en log-odds de la fuente «regla» (dentro de cada fold se re-estima con los otros cuatro). UNSURE fuera.

| motivo (regla) | pares | positivos | DIFFERENT | positivos / decisivos [Wilson 95 %] | pares en la población (muestra ponderada) |
|---|---:|---:|---:|---:|---:|
| `GRAY_GENERIC_TITLE` | 10 | 7 | 3 | 7/10 = 70.0 % [40–89] | 3,702 |
| `GRAY_MODEL_CODE` | 8 | 0 | 8 | 0/8 = 0.0 % [0–32] | 4,649 |
| `GRAY_NO_VISUAL` | 57 | 9 | 42 | 9/51 = 17.6 % [10–30] | 81,297 |
| `GRAY_TEXT_IMAGE_PENDING` | 3 | 0 | 2 | 0/2 = 0.0 % [0–66] | 4,461 |
| `GRAY_TITLE_LOW_VISUAL` | 1 | 1 | 0 | 1/1 = 100.0 % [21–100] | 3,857 |
| `GRAY_VISUAL` | 503 | 104 | 387 | 104/491 = 21.2 % [18–25] | 1,153,490 |
| `NO_CANDIDATE` | 171 | 2 | 166 | 2/168 = 1.2 % [0–4] | 0 |
| `PHASH` | 22 | 19 | 2 | 19/21 = 90.5 % [71–97] | 8,124 |
| `REJECT_RULES` | 59 | 0 | 58 | 0/58 = 0.0 % [0–6] | 3,165,040 |
| `TEXT_ONLY` | 1 | 1 | 0 | 1/1 = 100.0 % [21–100] | 547 |
| `TITLE_EXACT` | 34 | 33 | 0 | 33/33 = 100.0 % [90–100] | 11,431 |
| `VISUAL_HIGH` | 2 | 2 | 0 | 2/2 = 100.0 % [34–100] | 37,527 |
| `VISUAL_TITLE` | 29 | 21 | 8 | 21/29 = 72.4 % [54–85] | 101,068 |

### 1.1 ¿Separa el scorer dentro de cada regla? (AUC del `p_same` fuera de fold dentro del motivo)

Si el scorer no ordena bien dentro de una regla, ninguna combinación con él puede corregir esa regla (H-242).

| motivo | decisivos | positivos | AUC ps2 | AUC psx1 | AUC ps2r |
|---|---:|---:|---:|---:|---:|
| `GRAY_GENERIC_TITLE` | 10 | 7 | 0.619 | 0.048 | 0.619 |
| `GRAY_MODEL_CODE` | 8 | 0 | — | — | — |
| `GRAY_NO_VISUAL` | 51 | 9 | 0.702 | 0.788 | 0.762 |
| `GRAY_TEXT_IMAGE_PENDING` | 2 | 0 | — | — | — |
| `GRAY_TITLE_LOW_VISUAL` | 1 | 1 | — | — | — |
| `GRAY_VISUAL` | 491 | 104 | 0.755 | 0.743 | 0.748 |
| `NO_CANDIDATE` | 168 | 2 | 0.520 | — | — |
| `PHASH` | 21 | 19 | 0.684 | 0.566 | 0.566 |
| `REJECT_RULES` | 58 | 0 | — | — | — |
| `TEXT_ONLY` | 1 | 1 | — | — | — |
| `TITLE_EXACT` | 33 | 33 | — | — | — |
| `VISUAL_HIGH` | 2 | 2 | — | — | — |
| `VISUAL_TITLE` | 29 | 21 | 0.562 | 0.598 | 0.545 |

## 2. Líneas base: bandas + `ps2` (`psb-v2`: ACCEPT p ≥ 0.50, REJECT p < 0.005) con el mismo `ps2` fuera de fold

| combinación | subconjunto | ACCEPT | correctos | falsos | precisión [Wilson] | recobrado | positivos en REJECT | GRAY |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bands-v2vt + ps2 (vigente) | winners + intra | 72 | 66 | 4 | 66/70 = 94.3 % [86–98] | 0.508 | 0 | 300 |
| bands-v2vt + ps2 (vigente) | todas (900) | 92 | 80 | 10 | 80/90 = 88.9 % [81–94] | 0.402 | 5 | 591 |
| bands-v2vt + ps2 (vigente) | gray + random | 20 | 14 | 6 | 14/20 = 70.0 % [48–85] | 0.203 | 5 | 291 |
| bands-v2vt + ps2 (vigente) | b01 + b02 | 45 | 37 | 6 | 37/43 = 86.0 % [73–93] | 0.389 | 1 | 371 |
| bands-v2vt + ps2 (vigente) | b03 | 47 | 43 | 4 | 43/47 = 91.5 % [80–97] | 0.413 | 4 | 220 |
| bands-v2 + ps2 (propuesta D-210) | winners + intra | 60 | 55 | 3 | 55/58 = 94.8 % [86–98] | 0.423 | 0 | 312 |
| bands-v2 + ps2 (propuesta D-210) | todas (900) | 68 | 62 | 4 | 62/66 = 93.9 % [85–98] | 0.312 | 5 | 614 |
| bands-v2 + ps2 (propuesta D-210) | gray + random | 8 | 7 | 1 | 7/8 = 87.5 % [53–98] | 0.101 | 5 | 302 |
| bands-v2 + ps2 (propuesta D-210) | b01 + b02 | 29 | 26 | 1 | 26/27 = 96.3 % [82–99] | 0.274 | 1 | 386 |
| bands-v2 + ps2 (propuesta D-210) | b03 | 39 | 36 | 3 | 36/39 = 92.3 % [80–97] | 0.346 | 4 | 228 |
| solo reglas bands-v2vt | winners + intra | 72 | 66 | 4 | 66/70 = 94.3 % [86–98] | 0.508 | 0 | 309 |
| solo reglas bands-v2vt | todas (900) | 88 | 76 | 10 | 76/86 = 88.4 % [80–94] | 0.382 | 0 | 753 |
| solo reglas bands-v2vt | gray + random | 16 | 10 | 6 | 10/16 = 62.5 % [39–82] | 0.145 | 0 | 444 |
| solo reglas bands-v2vt | b01 + b02 | 41 | 33 | 6 | 33/39 = 84.6 % [70–93] | 0.347 | 0 | 505 |
| solo reglas bands-v2vt | b03 | 47 | 43 | 4 | 43/47 = 91.5 % [80–97] | 0.413 | 0 | 248 |

## 3. Combinadores fuera de fold: AUC y punto de operación con precisión ≥ 95 % (curva OOF)

«Oráculo» = el mejor umbral leído sobre la propia curva OOF del subconjunto (optimista: el umbral se elige con los mismos datos). La sección 4 da el resultado honesto con un umbral único elegido de forma anidada.

| combinador | subconjunto | AUC | umbral (oráculo) | TP / ACCEPT | recobrado |
|---|---:|---:|---:|---:|---:|
| ps2 solo (p_same) | winners + intra | 0.838 | 0.726 | 39/41 | 0.300 |
| ps2 solo (p_same) | todas (900) | 0.858 | 0.480 | 47/49 | 0.236 |
| ps2 solo (p_same) | gray + random | 0.861 | 0.480 | 8/8 | 0.116 |
| LR: regla + ps2 | winners + intra | 0.836 | 0.810 | 56/58 | 0.431 |
| LR: regla + ps2 | todas (900) | 0.868 | 0.810 | 61/64 | 0.307 |
| LR: regla + ps2 | gray + random | 0.875 | 0.877 | 4/4 | 0.058 |
| LR + interacción ps2 × banda | winners + intra | 0.834 | 0.812 | 56/58 | 0.431 |
| LR + interacción ps2 × banda | todas (900) | 0.867 | 0.807 | 61/64 | 0.307 |
| LR + interacción ps2 × banda | gray + random | 0.874 | 0.905 | 4/4 | 0.058 |
| LR + identidad (ablación) | winners + intra | 0.795 | 0.955 | 22/23 | 0.169 |
| LR + identidad (ablación) | todas (900) | 0.849 | 0.955 | 23/24 | 0.116 |
| LR + identidad (ablación) | gray + random | 0.873 | 0.889 | 3/3 | 0.043 |
| Dawid–Skene (1× sin etiqueta) | winners + intra | 0.810 | 0.711 | 62/65 | 0.477 |
| Dawid–Skene (1× sin etiqueta) | todas (900) | 0.851 | 0.880 | 58/61 | 0.291 |
| Dawid–Skene (1× sin etiqueta) | gray + random | 0.859 | 0.976 | 3/3 | 0.043 |
| híbrido: reglas precisas + ps2 (umbral anidado) | winners + intra | 0.751 | 0.908 | 55/57 | 0.423 |
| híbrido: reglas precisas + ps2 (umbral anidado) | todas (900) | 0.815 | 0.480 | 63/66 | 0.317 |
| híbrido: reglas precisas + ps2 (umbral anidado) | gray + random | 0.857 | 0.480 | 8/8 | 0.116 |
| híbrido: reglas precisas + LR | winners + intra | 0.734 | 0.828 | 59/62 | 0.454 |
| híbrido: reglas precisas + LR | todas (900) | 0.822 | 0.877 | 61/64 | 0.307 |
| híbrido: reglas precisas + LR | gray + random | 0.871 | 0.877 | 4/4 | 0.058 |
| híbrido: reglas precisas + LR interacción | winners + intra | 0.732 | 0.836 | 59/62 | 0.454 |
| híbrido: reglas precisas + LR interacción | todas (900) | 0.822 | 0.909 | 61/64 | 0.307 |
| híbrido: reglas precisas + LR interacción | gray + random | 0.870 | 0.909 | 4/4 | 0.058 |
| híbrido: reglas precisas + Dawid–Skene | winners + intra | 0.687 | 0.711 | 63/66 | 0.485 |
| híbrido: reglas precisas + Dawid–Skene | todas (900) | 0.798 | 0.920 | 60/63 | 0.302 |
| híbrido: reglas precisas + Dawid–Skene | gray + random | 0.854 | 0.976 | 3/3 | 0.043 |
| psx1 · solo | winners + intra | 0.831 | 0.948 | 33/34 | 0.254 |
| psx1 · solo | todas (900) | 0.832 | 0.948 | 35/36 | 0.176 |
| psx1 · solo | gray + random | 0.834 | 0.878 | 8/8 | 0.116 |
| psx1 · LR: regla + scorer | winners + intra | 0.827 | 0.823 | 51/53 | 0.392 |
| psx1 · LR: regla + scorer | todas (900) | 0.867 | 0.886 | 41/42 | 0.206 |
| psx1 · LR: regla + scorer | gray + random | 0.879 | 0.897 | 3/3 | 0.043 |
| psx1 · híbrido: reglas precisas + LR | winners + intra | 0.716 | 0.823 | 57/60 | 0.438 |
| psx1 · híbrido: reglas precisas + LR | todas (900) | 0.819 | 0.921 | 57/59 | 0.286 |
| psx1 · híbrido: reglas precisas + LR | gray + random | 0.876 | 0.921 | 3/3 | 0.043 |
| ps2r · solo | winners + intra | 0.845 | 0.990 | 36/37 | 0.277 |
| ps2r · solo | todas (900) | 0.832 | 0.978 | 39/40 | 0.196 |
| ps2r · solo | gray + random | 0.824 | 0.940 | 7/7 | 0.101 |
| ps2r · LR: regla + scorer | winners + intra | 0.842 | 0.907 | 42/44 | 0.323 |
| ps2r · LR: regla + scorer | todas (900) | 0.870 | 0.907 | 44/46 | 0.221 |
| ps2r · LR: regla + scorer | gray + random | 0.875 | 0.871 | 4/4 | 0.058 |
| ps2r · híbrido: reglas precisas + LR | winners + intra | 0.744 | 0.987 | 54/56 | 0.415 |
| ps2r · híbrido: reglas precisas + LR | todas (900) | 0.824 | 0.919 | 57/60 | 0.286 |
| ps2r · híbrido: reglas precisas + LR | gray + random | 0.871 | 0.871 | 4/4 | 0.058 |

Con la **precisión de la base** en `winners + intra` (0.943), recobrado del oráculo de cada combinador (base: 0.508):

| combinador | umbral | TP / ACCEPT | recobrado |
|---|---:|---:|---:|
| ps2 solo (p_same) | 0.726 | 39/41 | 0.300 |
| LR: regla + ps2 | 0.810 | 56/58 | 0.431 |
| LR + interacción ps2 × banda | 0.812 | 56/58 | 0.431 |
| LR + identidad (ablación) | 0.955 | 22/23 | 0.169 |
| Dawid–Skene (1× sin etiqueta) | 0.711 | 62/65 | 0.477 |
| híbrido: reglas precisas + ps2 (umbral anidado) | 0.726 | 55/58 | 0.423 |
| híbrido: reglas precisas + LR | 0.828 | 59/62 | 0.454 |
| híbrido: reglas precisas + LR interacción | 0.836 | 59/62 | 0.454 |
| híbrido: reglas precisas + Dawid–Skene | 0.711 | 63/66 | 0.485 |
| psx1 · solo | 0.948 | 33/34 | 0.254 |
| psx1 · LR: regla + scorer | 0.823 | 51/53 | 0.392 |
| psx1 · híbrido: reglas precisas + LR | 0.823 | 57/60 | 0.438 |
| ps2r · solo | 0.990 | 36/37 | 0.277 |
| ps2r · LR: regla + scorer | 0.907 | 42/44 | 0.323 |
| ps2r · híbrido: reglas precisas + LR | 0.919 | 55/58 | 0.423 |

## 4. Umbral único elegido de forma anidada (criterio de éxito)

En cada fold, el umbral de ACCEPT es el menor con precisión ≥ 95 % en el OOF interno de los otros cuatro folds (todas las colas) y el de REJECT el mayor con FNR ≤ 2 %; se aplican al fold de prueba. Los pares del mismo proveedor nunca se aceptan. Éxito (D-250): en `winners + intra`, recobrado ≥ 35 % con precisión ≥ 95 %, mejor que `bands-v2vt + ps2`.

| combinador | subconjunto | ACCEPT | correctos | falsos | precisión [Wilson] | recobrado | positivos en REJECT | GRAY |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ps2 solo (p_same) | winners + intra | 45 | 40 | 4 | 40/44 = 90.9 % [79–96] | 0.308 | 0 | 345 |
| ps2 solo (p_same) | todas (900) | 54 | 47 | 6 | 47/53 = 88.7 % [77–95] | 0.236 | 5 | 689 |
| ps2 solo (p_same) | gray + random | 9 | 7 | 2 | 7/9 = 77.8 % [45–94] | 0.101 | 5 | 344 |
| ps2 solo (p_same) | b03 | 34 | 30 | 4 | 30/34 = 88.2 % [73–95] | 0.288 | 4 | 240 |
| LR: regla + ps2 | winners + intra | 50 | 48 | 2 | 48/50 = 96.0 % [87–99] | 0.369 | 0 | 337 |
| LR: regla + ps2 | todas (900) | 55 | 52 | 3 | 52/55 = 94.5 % [85–98] | 0.261 | 6 | 618 |
| LR: regla + ps2 | gray + random | 5 | 4 | 1 | 4/5 = 80.0 % [38–96] | 0.058 | 6 | 281 |
| LR: regla + ps2 | b03 | 37 | 34 | 3 | 34/37 = 91.9 % [79–97] | 0.327 | 4 | 241 |
| LR + interacción ps2 × banda | winners + intra | 53 | 51 | 2 | 51/53 = 96.2 % [87–99] | 0.392 | 0 | 332 |
| LR + interacción ps2 × banda | todas (900) | 58 | 55 | 3 | 55/58 = 94.8 % [86–98] | 0.276 | 5 | 612 |
| LR + interacción ps2 × banda | gray + random | 5 | 4 | 1 | 4/5 = 80.0 % [38–96] | 0.058 | 5 | 280 |
| LR + interacción ps2 × banda | b03 | 39 | 36 | 3 | 36/39 = 92.3 % [80–97] | 0.346 | 3 | 239 |
| LR + identidad (ablación) | winners + intra | 20 | 16 | 4 | 16/20 = 80.0 % [58–92] | 0.123 | 0 | 371 |
| LR + identidad (ablación) | todas (900) | 22 | 18 | 4 | 18/22 = 81.8 % [61–93] | 0.090 | 5 | 680 |
| LR + identidad (ablación) | gray + random | 2 | 2 | 0 | 2/2 = 100.0 % [34–100] | 0.029 | 5 | 309 |
| LR + identidad (ablación) | b03 | 13 | 9 | 4 | 9/13 = 69.2 % [42–87] | 0.087 | 3 | 271 |
| Dawid–Skene (1× sin etiqueta) | winners + intra | 57 | 54 | 3 | 54/57 = 94.7 % [86–98] | 0.415 | 0 | 322 |
| Dawid–Skene (1× sin etiqueta) | todas (900) | 60 | 57 | 3 | 57/60 = 95.0 % [86–98] | 0.286 | 5 | 624 |
| Dawid–Skene (1× sin etiqueta) | gray + random | 3 | 3 | 0 | 3/3 = 100.0 % [44–100] | 0.043 | 5 | 302 |
| Dawid–Skene (1× sin etiqueta) | b03 | 39 | 37 | 2 | 37/39 = 94.9 % [83–99] | 0.356 | 3 | 239 |
| híbrido: reglas precisas + ps2 (umbral anidado) | winners + intra | 60 | 55 | 3 | 55/58 = 94.8 % [86–98] | 0.423 | 0 | 336 |
| híbrido: reglas precisas + ps2 (umbral anidado) | todas (900) | 66 | 61 | 3 | 61/64 = 95.3 % [87–98] | 0.307 | 5 | 687 |
| híbrido: reglas precisas + ps2 (umbral anidado) | gray + random | 6 | 6 | 0 | 6/6 = 100.0 % [61–100] | 0.087 | 5 | 351 |
| híbrido: reglas precisas + ps2 (umbral anidado) | b03 | 38 | 36 | 2 | 36/38 = 94.7 % [83–99] | 0.346 | 4 | 239 |
| híbrido: reglas precisas + LR | winners + intra | 61 | 56 | 3 | 56/59 = 94.9 % [86–98] | 0.431 | 0 | 331 |
| híbrido: reglas precisas + LR | todas (900) | 65 | 59 | 4 | 59/63 = 93.7 % [85–98] | 0.296 | 5 | 642 |
| híbrido: reglas precisas + LR | gray + random | 4 | 3 | 1 | 3/4 = 75.0 % [30–95] | 0.043 | 5 | 311 |
| híbrido: reglas precisas + LR | b03 | 39 | 36 | 3 | 36/39 = 92.3 % [80–97] | 0.346 | 3 | 248 |
| híbrido: reglas precisas + LR interacción | winners + intra | 61 | 56 | 3 | 56/59 = 94.9 % [86–98] | 0.431 | 0 | 332 |
| híbrido: reglas precisas + LR interacción | todas (900) | 65 | 59 | 4 | 59/63 = 93.7 % [85–98] | 0.296 | 5 | 646 |
| híbrido: reglas precisas + LR interacción | gray + random | 4 | 3 | 1 | 3/4 = 75.0 % [30–95] | 0.043 | 5 | 314 |
| híbrido: reglas precisas + LR interacción | b03 | 39 | 36 | 3 | 36/39 = 92.3 % [80–97] | 0.346 | 3 | 247 |
| híbrido: reglas precisas + Dawid–Skene | winners + intra | 62 | 57 | 3 | 57/60 = 95.0 % [86–98] | 0.438 | 0 | 318 |
| híbrido: reglas precisas + Dawid–Skene | todas (900) | 65 | 60 | 3 | 60/63 = 95.2 % [87–98] | 0.302 | 4 | 641 |
| híbrido: reglas precisas + Dawid–Skene | gray + random | 3 | 3 | 0 | 3/3 = 100.0 % [44–100] | 0.043 | 4 | 323 |
| híbrido: reglas precisas + Dawid–Skene | b03 | 39 | 37 | 2 | 37/39 = 94.9 % [83–99] | 0.356 | 2 | 243 |
| psx1 · solo | winners + intra | 40 | 37 | 3 | 37/40 = 92.5 % [80–97] | 0.285 | 3 | 299 |
| psx1 · solo | todas (900) | 47 | 44 | 3 | 44/47 = 93.6 % [83–98] | 0.221 | 7 | 556 |
| psx1 · solo | gray + random | 7 | 7 | 0 | 7/7 = 100.0 % [65–100] | 0.101 | 4 | 257 |
| psx1 · solo | b03 | 34 | 31 | 3 | 31/34 = 91.2 % [77–97] | 0.298 | 3 | 243 |
| psx1 · LR: regla + scorer | winners + intra | 46 | 42 | 4 | 42/46 = 91.3 % [80–97] | 0.323 | 3 | 324 |
| psx1 · LR: regla + scorer | todas (900) | 55 | 48 | 7 | 48/55 = 87.3 % [76–94] | 0.241 | 6 | 597 |
| psx1 · LR: regla + scorer | gray + random | 9 | 6 | 3 | 6/9 = 66.7 % [35–88] | 0.087 | 3 | 273 |
| psx1 · LR: regla + scorer | b03 | 39 | 33 | 6 | 33/39 = 84.6 % [70–93] | 0.317 | 2 | 249 |
| psx1 · híbrido: reglas precisas + LR | winners + intra | 63 | 56 | 5 | 56/61 = 91.8 % [82–96] | 0.431 | 1 | 310 |
| psx1 · híbrido: reglas precisas + LR | todas (900) | 71 | 61 | 8 | 61/69 = 88.4 % [79–94] | 0.307 | 4 | 592 |
| psx1 · híbrido: reglas precisas + LR | gray + random | 8 | 5 | 3 | 5/8 = 62.5 % [31–86] | 0.072 | 3 | 282 |
| psx1 · híbrido: reglas precisas + LR | b03 | 45 | 39 | 6 | 39/45 = 86.7 % [74–94] | 0.375 | 2 | 246 |
| ps2r · solo | winners + intra | 40 | 36 | 4 | 36/40 = 90.0 % [77–96] | 0.277 | 4 | 298 |
| ps2r · solo | todas (900) | 43 | 39 | 4 | 39/43 = 90.7 % [78–96] | 0.196 | 8 | 562 |
| ps2r · solo | gray + random | 3 | 3 | 0 | 3/3 = 100.0 % [44–100] | 0.043 | 4 | 264 |
| ps2r · solo | b03 | 32 | 28 | 4 | 28/32 = 87.5 % [72–95] | 0.269 | 3 | 232 |
| ps2r · LR: regla + scorer | winners + intra | 44 | 40 | 4 | 40/44 = 90.9 % [79–96] | 0.308 | 2 | 318 |
| ps2r · LR: regla + scorer | todas (900) | 49 | 43 | 6 | 43/49 = 87.8 % [76–94] | 0.216 | 4 | 593 |
| ps2r · LR: regla + scorer | gray + random | 5 | 3 | 2 | 3/5 = 60.0 % [23–88] | 0.043 | 2 | 275 |
| ps2r · LR: regla + scorer | b03 | 34 | 29 | 5 | 29/34 = 85.3 % [70–94] | 0.279 | 1 | 247 |
| ps2r · híbrido: reglas precisas + LR | winners + intra | 61 | 54 | 5 | 54/59 = 91.5 % [82–96] | 0.415 | 1 | 313 |
| ps2r · híbrido: reglas precisas + LR | todas (900) | 63 | 56 | 5 | 56/61 = 91.8 % [82–96] | 0.281 | 3 | 602 |
| ps2r · híbrido: reglas precisas + LR | gray + random | 2 | 2 | 0 | 2/2 = 100.0 % [34–100] | 0.029 | 2 | 289 |
| ps2r · híbrido: reglas precisas + LR | b03 | 39 | 35 | 4 | 35/39 = 89.7 % [76–96] | 0.337 | 0 | 253 |

| combinador | fold 0 (ACCEPT / REJECT) | fold 1 (ACCEPT / REJECT) | fold 2 (ACCEPT / REJECT) | fold 3 (ACCEPT / REJECT) | fold 4 (ACCEPT / REJECT) |
|---|---:|---:|---:|---:|---:|
| ps2 solo (p_same) | 0.369 / 0.0066 | 0.758 / 0.0023 | 0.556 / 0.0023 | 0.480 / 0.0023 | 0.480 / 0.0054 |
| LR: regla + ps2 | 0.803 / 0.0660 | 0.869 / 0.0533 | 0.848 / 0.0522 | 0.889 / 0.0474 | 0.862 / 0.0396 |
| LR + interacción ps2 × banda | 0.834 / 0.0632 | 0.894 / 0.0534 | 0.834 / 0.0571 | 0.878 / 0.0441 | 0.856 / 0.0373 |
| LR + identidad (ablación) | 0.924 / 0.0613 | 0.997 / 0.0467 | 0.882 / 0.0251 | 0.958 / 0.0429 | 0.993 / 0.0234 |
| Dawid–Skene (1× sin etiqueta) | 0.890 / 0.0112 | 0.941 / 0.0039 | 0.890 / 0.0030 | 0.948 / 0.0029 | 0.954 / 0.0097 |
| híbrido: reglas precisas + ps2 (umbral anidado) | 0.480 / 0.0054 | 0.480 / 0.0023 | 0.556 / 0.0023 | 0.758 / 0.0023 | 0.758 / 0.0039 |
| híbrido: reglas precisas + LR | 0.831 / 0.0635 | 0.903 / 0.0329 | 0.892 / 0.0345 | inf / 0.0382 | 0.979 / 0.0250 |
| híbrido: reglas precisas + LR interacción | 0.854 / 0.0607 | 0.894 / 0.0320 | 0.941 / 0.0330 | inf / 0.0379 | inf / 0.0232 |
| híbrido: reglas precisas + Dawid–Skene | 0.890 / 0.0109 | 0.941 / 0.0039 | 0.890 / 0.0030 | 0.952 / 0.0029 | 0.955 / 0.0016 |
| psx1 · solo | 0.878 / 0.1100 | 0.948 / 0.0860 | 0.878 / 0.0860 | 0.948 / 0.0860 | 0.948 / 0.1250 |
| psx1 · LR: regla + scorer | 0.689 / 0.0429 | 0.865 / 0.0414 | 0.865 / 0.0502 | 0.886 / 0.0401 | 0.873 / 0.0643 |
| psx1 · híbrido: reglas precisas + LR | 0.726 / 0.0429 | 0.886 / 0.0341 | 0.968 / 0.0396 | 0.889 / 0.0328 | 0.924 / 0.0508 |
| ps2r · solo | 0.940 / 0.1013 | 0.994 / 0.0961 | 0.978 / 0.0690 | 0.978 / 0.0690 | 0.978 / 0.1290 |
| ps2r · LR: regla + scorer | 0.792 / 0.0356 | 0.940 / 0.0404 | 0.921 / 0.0400 | 0.948 / 0.0386 | 0.939 / 0.0382 |
| ps2r · híbrido: reglas precisas + LR | 0.864 / 0.0276 | 0.939 / 0.0342 | 0.931 / 0.0339 | inf / 0.0324 | 0.987 / 0.0315 |

### 4.1 Los 20 falsos ACCEPT y los 56 positivos GRAY de `cv2.3`

| decisión | falsos ACCEPT de cv2.3 que ya no se aceptan | positivos GRAY de cv2.3 aceptados |
|---|---:|---:|
| [base] bands-v2vt + ps2 (vigente) | 14/20 | 4/56 |
| [base] bands-v2 + ps2 (propuesta D-210) | 19/20 | 3/56 |
| [base] solo reglas bands-v2vt | 14/20 | 1/56 |
| ps2 solo (p_same) | 20/20 | 2/56 |
| LR: regla + ps2 | 20/20 | 0/56 |
| LR + interacción ps2 × banda | 20/20 | 0/56 |
| LR + identidad (ablación) | 20/20 | 0/56 |
| Dawid–Skene (1× sin etiqueta) | 19/20 | 0/56 |
| híbrido: reglas precisas + ps2 (umbral anidado) | 19/20 | 2/56 |
| híbrido: reglas precisas + LR | 19/20 | 0/56 |
| híbrido: reglas precisas + LR interacción | 19/20 | 0/56 |
| híbrido: reglas precisas + Dawid–Skene | 19/20 | 0/56 |
| psx1 · solo | 20/20 | 0/56 |
| psx1 · LR: regla + scorer | 19/20 | 0/56 |
| psx1 · híbrido: reglas precisas + LR | 18/20 | 0/56 |
| ps2r · solo | 20/20 | 0/56 |
| ps2r · LR: regla + scorer | 19/20 | 0/56 |
| ps2r · híbrido: reglas precisas + LR | 19/20 | 0/56 |

### 4.2 Prueba externa: lote(s) b04 (362 pares, 13 positivos, 334 DIFFERENT; colas `verif:top` 325, `verif:text` 37)

Nada de estos pares entró en la CV ni en los umbrales: modelos y umbrales finales ajustados con las etiquetas de la CV (umbral de la fusión = el de §6); `ps2` guardado (no vio este lote).

| decisión | ACCEPT | correctos | falsos | precisión [Wilson] | recobrado | positivos en REJECT |
|---|---:|---:|---:|---:|---:|---:|
| bands-v2vt + ps2 (vigente) | 1 | 1 | 0 | 1/1 = 100.0 % [21–100] | 0.077 | 9 |
| bands-v2 + ps2 (propuesta D-210) | 0 | 0 | 0 | — | 0.000 | 9 |
| LR: regla + ps2 (P ≥ t*) | 0 | 0 | 0 | — | 0.000 | 6 |
| híbrido: reglas precisas + LR | 0 | 0 | 0 | — | 0.000 | 6 |

AUC en la prueba externa: `ps2` 0.850; LR 0.831.

## 5. Calibración en la muestra probabilística (`gray` + `random`)

| probabilidad | ECE (10 tramos) | p media | tasa de positivos observada |
|---|---:|---:|---:|
| ps2 (p_same, escala de la población) | 0.093 | 0.048 | 0.142 |
| LR: regla + ps2 | 0.042 | 0.165 | 0.142 |
| LR + interacción ps2 × banda | 0.042 | 0.165 | 0.142 |
| LR + identidad (ablación) | 0.039 | 0.164 | 0.142 |
| Dawid–Skene (1× sin etiqueta) | 0.067 | 0.087 | 0.142 |
| híbrido: reglas precisas + ps2 (umbral anidado) | 0.093 | ∞ | 0.142 |
| híbrido: reglas precisas + LR | 0.042 | ∞ | 0.142 |
| híbrido: reglas precisas + LR interacción | 0.041 | ∞ | 0.142 |
| híbrido: reglas precisas + Dawid–Skene | 0.068 | ∞ | 0.142 |
| psx1 · solo | 0.166 | 0.372 | 0.142 |
| psx1 · LR: regla + scorer | 0.050 | 0.163 | 0.142 |
| psx1 · híbrido: reglas precisas + LR | 0.051 | ∞ | 0.142 |
| ps2r · solo | 0.202 | 0.410 | 0.142 |
| ps2r · LR: regla + scorer | 0.043 | 0.164 | 0.142 |
| ps2r · híbrido: reglas precisas + LR | 0.043 | ∞ | 0.142 |

## 6. Modelo final (todas las etiquetas) y umbrales propuestos

| variable | coeficiente (log-odds) |
|---|---:|
| intercept | -1.433 |
| rule=GRAY_GENERIC_TITLE | 0.766 |
| rule=GRAY_MODEL_CODE | -1.668 |
| rule=GRAY_NO_VISUAL | 0.058 |
| rule=GRAY_TEXT_IMAGE_PENDING | -0.350 |
| rule=GRAY_TITLE_LOW_VISUAL | 0.611 |
| rule=GRAY_VISUAL | -0.169 |
| rule=NO_CANDIDATE | -1.585 |
| rule=PHASH | -0.154 |
| rule=REJECT_RULES | -1.453 |
| rule=TEXT_ONLY | 0.606 |
| rule=TITLE_EXACT | 2.088 |
| rule=VISUAL_HIGH | 0.103 |
| rule=VISUAL_TITLE | 1.059 |
| scorer_logit | 1.464 |
| scorer_missing | 0.000 |

- Umbral de ACCEPT con precisión ≥ 95 % sobre el OOF de las 900: **P ≥ 0.810** (61/64, recobrado 0.307); REJECT (FNR ≤ 2 %): **P < 0.0438**.
- Híbrido (reglas precisas de bands-v2 + LR): umbral con precisión ≥ 95 % sobre su OOF: **P ≥ 0.877**.
- Dawid–Skene final: prior poblacional P(mismo) = 0.0482 (26 iteraciones).

## 7. Efecto en volumen (muestra ponderada de pares sin etiqueta)

| banda final en el build | pares (estimados) | → ACCEPT fusión | → GRAY fusión | → REJECT fusión | Σ P LR (duplicados esperados) | Σ p_same ps2 | Σ P Dawid–Skene |
|---|---:|---:|---:|---:|---:|---:|---:|
| ACCEPT | 166,258 | 57,474 | 108,783 | 0 | 114801.374 | 52775.647 | 115327.583 |
| GRAY | 842,129 | 34 | 841,130 | 963 | 213775.689 | 51829.627 | 102997.011 |
| REJECT | 3,567,415 | 0 | 391,049 | 3,176,365 | 45636.927 | 7289.124 | 2102.675 |

Híbrido (reglas precisas + LR ≥ 0.877):

| banda final en el build | pares (estimados) | → ACCEPT híbrido | → GRAY híbrido | → REJECT híbrido |
|---|---:|---:|---:|---:|
| ACCEPT | 166,258 | 66,777 | 99,480 | 0 |
| GRAY | 842,129 | 0 | 841,165 | 963 |
| REJECT | 3,567,415 | 0 | 391,049 | 3,176,365 |

| motivo (regla) | muestra | pares (estimados) | P media (LR) | P media (Dawid–Skene) | ACCEPT fusión (estimado) | REJECT fusión (estimado) |
|---|---:|---:|---:|---:|---:|---:|
| `GRAY_GENERIC_TITLE` | 216 | 3,702 | 0.501 | 0.568 | 34 | 0 |
| `GRAY_MODEL_CODE` | 229 | 4,649 | 0.082 | 0.084 | 0 | 1,504 |
| `GRAY_NO_VISUAL` | 1,005 | 81,297 | 0.147 | 0.038 | 0 | 12,439 |
| `GRAY_TEXT_IMAGE_PENDING` | 235 | 4,461 | 0.198 | 0.156 | 0 | 0 |
| `GRAY_TITLE_LOW_VISUAL` | 220 | 3,857 | 0.431 | 0.508 | 0 | 0 |
| `GRAY_VISUAL` | 5,458 | 1,153,490 | 0.193 | 0.087 | 6,901 | 102,568 |
| `PHASH` | 317 | 8,124 | 0.820 | 0.969 | 5,817 | 0 |
| `REJECT_RULES` | 9,981 | 3,165,040 | 0.008 | 0.000 | 0 | 3,060,816 |
| `TEXT_ONLY` | 200 | 547 | 0.328 | 0.389 | 0 | 0 |
| `TITLE_EXACT` | 376 | 11,431 | 0.930 | 0.986 | 10,518 | 0 |
| `VISUAL_HIGH` | 681 | 37,527 | 0.826 | 0.972 | 21,711 | 0 |
| `VISUAL_JACCARD` | 200 | 604 | 0.501 | 0.567 | 60 | 0 |
| `VISUAL_TITLE` | 1,119 | 101,068 | 0.594 | 0.545 | 12,464 | 0 |

La LR se aplica a la población tal cual: las colas eligen los pares por sus señales, no por su etiqueta (desplazamiento de covariables), así que P(mismo | fuentes) se transporta si las señales de selección están en las fuentes; donde no hay etiquetas (p. ej. `VISUAL_HIGH`, `VISUAL_JACCARD`), extrapola: ver §1.
