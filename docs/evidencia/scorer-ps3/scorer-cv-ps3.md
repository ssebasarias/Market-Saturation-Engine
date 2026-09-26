# Scorer `ps3`: validación cruzada sobre las 900 etiquetas CLAUDE, umbrales `psb-v3` y comparación con `ps2`

- Generado: 2026-09-25 23:55 (CV: 2026-09-25 23:25, 30 min) · BD `mse_dev` · pares `rv2.1` (8,133,187; 7,587,298 entre proveedores) · features `psf-v1`
- Comandos (orden completo en `docs/evidencia/2026-09-26-scorer-ps3.md` §1): `py docs/evidencia/scorer-ps3/ps3_cv.py --stage cv`, `py docs/evidencia/scorer-ps3/ps3_cv.py --stage cv --configs ps3-w10,ps3-w20 --tag=-extra` y `py docs/evidencia/scorer-ps3/ps3_cv.py --stage report --chosen ps3-w1 --population`
- Etiquetas CLAUDE: 900 (b01 300, b02 300, b03 300); en `candidate_pairs` 729 (b01 191, b02 238, b03 300). Los pares que ya no están en los pares de hoy no tienen features: no entran ni en la CV ni en el entrenamiento.
- Folds: GroupKFold (5) sobre componentes conexas de los pares CLAUDE; productos en dos folds: 0; tamaños {'0': 146, '1': 146, '2': 146, '3': 146, '4': 145}. En cada fold el scorer completo se entrena sin ninguna fila de los pares de prueba (tampoco sus etiquetas libres) y los puntúa con `Scorer.p_same` (escala de la población).
- Modelos: `ps2` = `p_same` guardado en `pair_scores` (modelo de la mañana `fccb9d05…`, entrenado con b01+b02 sobre los pares de la noche; **dentro de muestra para b01/b02**, fuera de muestra para b03); `libre` = sin CLAUDE; `ps2proto-w1` = CLAUDE solo de b01+b02 (protocolo de `ps2` sobre los pares de hoy); `ps3-wN` = las 900 CLAUDE (las 729 con features) con peso N: 1 y 3 (encargo), 10 y 20 (sensibilidad). Todos menos `ps2` son fuera de fold.
- UNSURE: fuera de AUC, precisión, FPR y FNR; dentro de la fracción GRAY.

## 1. Métricas fuera de fold (umbrales `psb-v2`: ACCEPT p ≥ 0.50 y p ≥ 0.90, REJECT p < 0.005)

| modelo | pares con p | AUC | ACCEPT ≥ 0.50 · precisión | recobrado ≥ 0.50 | ACCEPT ≥ 0.90 · precisión | recobrado ≥ 0.90 | REJECT < 0.005 · FN | GRAY [0.005, 0.50) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `ps2` | 729 | 0.868 | 47 · 45/47 = 95.7 % [86–99] | 45/197 = 22.8 % | 43 · 42/43 = 97.7 % | 42/197 = 21.3 % | 130 · 4/197 | 552/729 = 75.7 % |
| `libre` | 729 | 0.835 | 61 · 55/60 = 91.7 % [82–96] | 55/197 = 27.9 % | 37 · 35/36 = 97.2 % | 35/197 = 17.8 % | 41 · 0/197 | 627/729 = 86.0 % |
| `ps2proto-w1` | 729 | 0.826 | 61 · 52/60 = 86.7 % [76–93] | 52/197 = 26.4 % | 37 · 35/36 = 97.2 % | 35/197 = 17.8 % | 40 · 0/197 | 628/729 = 86.1 % |
| `ps3-w1` | 729 | 0.823 | 61 · 55/60 = 91.7 % [82–96] | 55/197 = 27.9 % | 38 · 36/37 = 97.3 % | 36/197 = 18.3 % | 40 · 0/197 | 628/729 = 86.1 % |
| `ps3-w3` | 729 | 0.818 | 66 · 58/65 = 89.2 % [79–95] | 58/197 = 29.4 % | 40 · 38/39 = 97.4 % | 38/197 = 19.3 % | 38 · 0/197 | 625/729 = 85.7 % |
| `ps3-w10` | 729 | 0.799 | 109 · 82/108 = 75.9 % [67–83] | 82/197 = 41.6 % | 53 · 48/52 = 92.3 % | 48/197 = 24.4 % | 36 · 0/197 | 584/729 = 80.1 % |
| `ps3-w20` | 729 | 0.785 | 144 · 97/143 = 67.8 % [60–75] | 97/197 = 49.2 % | 61 · 55/60 = 91.7 % | 55/197 = 27.9 % | 35 · 0/197 | 550/729 = 75.4 % |

### 1.1 AUC por lote y por cola

| subconjunto | `ps2` | `libre` | `ps2proto-w1` | `ps3-w1` | `ps3-w3` | `ps3-w10` | `ps3-w20` |
|---|---:|---:|---:|---:|---:|---:|---:|
| lote `b01` (191; 35 pos, 150 neg) | 0.918 | 0.870 | 0.860 | 0.848 | 0.843 | 0.838 | 0.830 |
| lote `b02` (238; 58 pos, 170 neg) | 0.909 | 0.822 | 0.810 | 0.816 | 0.805 | 0.759 | 0.728 |
| lote `b03` (300; 104 pos, 190 neg) | 0.821 | 0.829 | 0.821 | 0.815 | 0.806 | 0.791 | 0.788 |
| cola `candidate_pairs:gray` (290; 65 pos, 217 neg) | 0.838 | 0.821 | 0.816 | 0.815 | 0.812 | 0.797 | 0.794 |
| cola `candidate_pairs:random` (41; 2 pos, 37 neg) | 0.926 | 0.980 | 0.939 | 0.946 | 0.946 | 0.932 | 0.905 |
| cola `clusters_v2:intra` (99; 71 pos, 25 neg) | 0.905 | 0.830 | 0.739 | 0.796 | 0.791 | 0.792 | 0.796 |
| cola `pair_decisions:winner_neighbor` (299; 59 pos, 231 neg) | 0.809 | 0.771 | 0.755 | 0.752 | 0.737 | 0.729 | 0.715 |

### 1.2 Diferencia de AUC con IC 95 % (bootstrap por componentes conexas, 2,000 réplicas)

| comparación | pares | ΔAUC | IC 95 % |
|---|---:|---:|---:|
| `ps3-w1` − `ps2` | todos | -0.045 | [-0.068, -0.024] |
| `ps3-w1` − `libre` | todos | -0.012 | [-0.024, +0.002] |
| `ps3-w1` − `ps2proto-w1` | todos | -0.002 | [-0.015, +0.010] |
| `ps3-w1` − `ps3-w3` | todos | +0.005 | [-0.006, +0.017] |
| `ps3-w1` − `ps3-w10` | todos | +0.025 | [-0.001, +0.052] |
| `ps3-w1` − `ps3-w20` | todos | +0.038 | [+0.006, +0.073] |
| `ps3-w1` − `ps2` | b03 | -0.006 | [-0.043, +0.025] |
| `ps3-w1` − `ps2proto-w1` | b03 | -0.006 | [-0.023, +0.010] |

### 1.3 Recobrado a FPR igual (sin umbral fijo: mayor recobrado con ≤ k DIFFERENT por encima)

| FP permitidos | `ps2` | `libre` | `ps2proto-w1` | `ps3-w1` | `ps3-w3` | `ps3-w10` | `ps3-w20` |
|---|---:|---:|---:|---:|---:|---:|---:|
| ≤ 0 FP (FPR ≤ 0.00 %) | 0 (0.0 %) · t 0.908 | 21 (10.7 %) · t 0.998 | 14 (7.1 %) · t 0.995 | 0 (0.0 %) · t 0.996 | 0 (0.0 %) · t 0.997 | 0 (0.0 %) · t 0.995 | 0 (0.0 %) · t 0.987 |
| ≤ 1 FP (FPR ≤ 0.20 %) | 42 (21.3 %) · t 0.726 | 37 (18.8 %) · t 0.777 | 37 (18.8 %) · t 0.701 | 41 (20.8 %) · t 0.602 | 38 (19.3 %) · t 0.864 | 24 (12.2 %) · t 0.981 | 43 (21.8 %) · t 0.972 |
| ≤ 2 FP (FPR ≤ 0.39 %) | 46 (23.4 %) · t 0.443 | 42 (21.3 %) · t 0.624 | 42 (21.3 %) · t 0.554 | 45 (22.8 %) · t 0.522 | 52 (26.4 %) · t 0.573 | 33 (16.8 %) · t 0.978 | 43 (21.8 %) · t 0.972 |
| ≤ 3 FP (FPR ≤ 0.59 %) | 46 (23.4 %) · t 0.443 | 44 (22.3 %) · t 0.545 | 42 (21.3 %) · t 0.554 | 51 (25.9 %) · t 0.503 | 52 (26.4 %) · t 0.573 | 33 (16.8 %) · t 0.978 | 46 (23.4 %) · t 0.96 |
| ≤ 5 FP (FPR ≤ 0.98 %) | 50 (25.4 %) · t 0.31 | 55 (27.9 %) · t 0.457 | 42 (21.3 %) · t 0.554 | 57 (28.9 %) · t 0.466 | 55 (27.9 %) · t 0.519 | 55 (27.9 %) · t 0.707 | 58 (29.4 %) · t 0.853 |

Recobrado sobre 197 positivos; FPR sobre 510 DIFFERENT. `t` = umbral en la escala de cada modelo (no comparable entre `ps2` y los reentrenados: el prior de la población cambió, §4).

Solo b03 (fuera de muestra también para `ps2`; 104 positivos, 190 DIFFERENT):

| FP permitidos | `ps2` | `libre` | `ps2proto-w1` | `ps3-w1` | `ps3-w3` | `ps3-w10` | `ps3-w20` |
|---|---:|---:|---:|---:|---:|---:|---:|
| ≤ 0 FP | 0 (0.0 %) | 15 (14.4 %) | 9 (8.7 %) | 0 (0.0 %) | 0 (0.0 %) | 0 (0.0 %) | 0 (0.0 %) |
| ≤ 1 FP | 29 (27.9 %) | 26 (25.0 %) | 25 (24.0 %) | 28 (26.9 %) | 26 (25.0 %) | 14 (13.5 %) | 28 (26.9 %) |
| ≤ 2 FP | 29 (27.9 %) | 33 (31.7 %) | 34 (32.7 %) | 30 (28.8 %) | 34 (32.7 %) | 21 (20.2 %) | 28 (26.9 %) |
| ≤ 3 FP | 29 (27.9 %) | 36 (34.6 %) | 34 (32.7 %) | 32 (30.8 %) | 34 (32.7 %) | 21 (20.2 %) | 29 (27.9 %) |

## 2. Fiabilidad por tramo de `p_same` (positivos / decisivos)

| tramo de p | `ps2` | `libre` | `ps2proto-w1` | `ps3-w1` | `ps3-w3` | `ps3-w10` | `ps3-w20` |
|---|---:|---:|---:|---:|---:|---:|---:|
| [0, 0.005) | 4/126 (3 %) | 0/38 (0 %) | 0/37 (0 %) | 0/37 (0 %) | 0/35 (0 %) | 0/34 (0 %) | 0/33 (0 %) |
| [0.005, 0.05) | 57/384 (15 %) | 12/196 (6 %) | 23/237 (10 %) | 15/174 (9 %) | 4/64 (6 %) | 1/16 (6 %) | 0/12 (0 %) |
| [0.05, 0.2) | 54/98 (55 %) | 47/241 (20 %) | 43/201 (21 %) | 43/254 (17 %) | 37/281 (13 %) | 22/191 (12 %) | 16/131 (12 %) |
| [0.2, 0.5) | 37/52 (71 %) | 83/172 (48 %) | 79/172 (46 %) | 84/182 (46 %) | 98/262 (37 %) | 92/358 (26 %) | 84/388 (22 %) |
| [0.5, 0.9) | 3/4 (75 %) | 20/24 (83 %) | 17/24 (71 %) | 19/23 (83 %) | 20/26 (77 %) | 34/56 (61 %) | 42/83 (51 %) |
| [0.9, 1] | 42/43 (98 %) | 35/36 (97 %) | 35/36 (97 %) | 36/37 (97 %) | 38/39 (97 %) | 48/52 (92 %) | 55/60 (92 %) |

### 2.1 Solo la muestra probabilística (colas `gray` + `random`: elegidas por las señales del par)

| tramo de p | `ps2` | `libre` | `ps2proto-w1` | `ps3-w1` | `ps3-w3` | `ps3-w10` | `ps3-w20` |
|---|---:|---:|---:|---:|---:|---:|---:|
| [0, 0.005) | 4/94 (4 %) | 0/18 (0 %) | 0/17 (0 %) | 0/17 (0 %) | 0/16 (0 %) | 0/16 (0 %) | 0/16 (0 %) |
| [0.005, 0.05) | 16/142 (11 %) | 4/95 (4 %) | 6/109 (6 %) | 4/85 (5 %) | 1/40 (2 %) | 1/11 (9 %) | 0/9 (0 %) |
| [0.05, 0.2) | 20/48 (42 %) | 9/95 (9 %) | 10/84 (12 %) | 11/106 (10 %) | 7/108 (6 %) | 6/82 (7 %) | 4/55 (7 %) |
| [0.2, 0.5) | 23/33 (70 %) | 47/105 (45 %) | 44/104 (42 %) | 40/98 (41 %) | 47/142 (33 %) | 32/165 (19 %) | 28/176 (16 %) |
| [0.5, 0.9) | 3/3 (100 %) | 6/7 (86 %) | 5/5 (100 %) | 10/13 (77 %) | 10/13 (77 %) | 23/42 (55 %) | 26/56 (46 %) |
| [0.9, 1] | 1/1 (100 %) | 1/1 (100 %) | 2/2 (100 %) | 2/2 (100 %) | 2/2 (100 %) | 5/5 (100 %) | 9/9 (100 %) |

| modelo | pares decididos | p medio | fracción positiva | p medio positivos | p medio DIFFERENT |
|---|---:|---:|---:|---:|---:|
| `ps2` | 321 | 0.060 | 0.209 | 0.172 | 0.031 |
| `libre` | 321 | 0.165 | 0.209 | 0.328 | 0.122 |
| `ps2proto-w1` | 321 | 0.167 | 0.209 | 0.340 | 0.121 |
| `ps3-w1` | 321 | 0.193 | 0.209 | 0.375 | 0.145 |
| `ps3-w3` | 321 | 0.250 | 0.209 | 0.440 | 0.200 |
| `ps3-w10` | 321 | 0.324 | 0.209 | 0.510 | 0.275 |
| `ps3-w20` | 321 | 0.371 | 0.209 | 0.564 | 0.321 |

La cola `gray` corta en visual [0.80, 0.95) y `random` es uniforme: la mezcla no es la de la población, así que el p medio no tiene por qué igualar la fracción positiva; la tabla por tramos sí compara P(mismo | p).

## 3. Umbrales `psb-v3` para `ps3-w1` (FNR ≤ 2 % en REJECT, FPR ≤ 0.5 % en ACCEPT)

Columna informativa: el `oof.csv` del modelo final (`models/pair_scorer/ps3`), 105,982 filas de entrenamiento fuera de fold de la CV interna de `train_pair_scorer`, 43,165 positivas y 19,652 negativas duras (todas menos `neg_clear`). **No decide el umbral:** con los pares de hoy los folds de esa CV interna están degenerados (tamaños {0: 91746, 1: 3559, 2: 3559, 3: 3559, 4: 3559}: las componentes conexas del grafo de etiquetas forman una gigante), así que la mayoría de esas predicciones sale de un modelo entrenado con el 13 % de las filas (H-334).

| REJECT si p < | FN CLAUDE (fuera de fold) | pares CLAUDE bajo t | FN todas las positivas (oof interno, informativo) | cumple FNR ≤ 2 % (CLAUDE) |
|---|---:|---:|---:|---:|
| 0.0005 | 0/197 = 0.0 % | 32 | 14/43165 = 0.03 % | sí |
| 0.001 | 0/197 = 0.0 % | 33 | 20/43165 = 0.05 % | sí |
| 0.0015 | 0/197 = 0.0 % | 33 | 20/43165 = 0.05 % | sí |
| 0.002 | 0/197 = 0.0 % | 33 | 20/43165 = 0.05 % | sí |
| 0.0025 | 0/197 = 0.0 % | 36 | 20/43165 = 0.05 % | sí |
| 0.003 | 0/197 = 0.0 % | 39 | 20/43165 = 0.05 % | sí |
| 0.004 | 0/197 = 0.0 % | 40 | 27/43165 = 0.06 % | sí |
| 0.005 | 0/197 = 0.0 % | 40 | 30/43165 = 0.07 % | sí |
| 0.006 | 0/197 = 0.0 % | 41 | 52/43165 = 0.12 % | sí |
| 0.008 | 0/197 = 0.0 % | 53 | 54/43165 = 0.13 % | sí |
| 0.01 | 2/197 = 1.0 % | 69 | 114/43165 = 0.26 % | sí |
| 0.015 | 3/197 = 1.5 % | 108 | 334/43165 = 0.77 % | sí |
| 0.02 | 4/197 = 2.0 % | 128 | 663/43165 = 1.54 % | no |

| ACCEPT si p ≥ | ACCEPT CLAUDE | FP / DIFFERENT CLAUDE | precisión | recobrado | FPR negativos duros (oof interno, informativo) | cumple FPR ≤ 0.5 % (CLAUDE) |
|---|---:|---:|---:|---:|---:|---:|
| 0.1 | 430 | 256/510 = 50.20 % | 174/430 = 40.5 % [36–45] | 174/197 = 88.3 % | 3358/19652 = 17.09 % | no |
| 0.15 | 288 | 138/510 = 27.06 % | 150/288 = 52.1 % [46–58] | 150/197 = 76.1 % | 2964/19652 = 15.08 % | no |
| 0.2 | 242 | 103/510 = 20.20 % | 139/242 = 57.4 % [51–64] | 139/197 = 70.6 % | 2381/19652 = 12.12 % | no |
| 0.25 | 223 | 88/510 = 17.25 % | 135/223 = 60.5 % [54–67] | 135/197 = 68.5 % | 1301/19652 = 6.62 % | no |
| 0.3 | 195 | 75/510 = 14.71 % | 120/195 = 61.5 % [55–68] | 120/197 = 60.9 % | 1094/19652 = 5.57 % | no |
| 0.35 | 153 | 50/510 = 9.80 % | 103/153 = 67.3 % [60–74] | 103/197 = 52.3 % | 1065/19652 = 5.42 % | no |
| 0.4 | 126 | 31/510 = 6.08 % | 95/126 = 75.4 % [67–82] | 95/197 = 48.2 % | 837/19652 = 4.26 % | no |
| 0.45 | 97 | 22/510 = 4.31 % | 75/97 = 77.3 % [68–85] | 75/197 = 38.1 % | 757/19652 = 3.85 % | no |
| 0.5 | 60 | 5/510 = 0.98 % | 55/60 = 91.7 % [82–96] | 55/197 = 27.9 % | 597/19652 = 3.04 % | no |
| 0.55 | 46 | 2/510 = 0.39 % | 44/46 = 95.7 % [85–99] | 44/197 = 22.3 % | 514/19652 = 2.62 % | sí |
| 0.6 | 44 | 2/510 = 0.39 % | 42/44 = 95.5 % [85–99] | 42/197 = 21.3 % | 492/19652 = 2.50 % | sí |
| 0.65 | 40 | 1/510 = 0.20 % | 39/40 = 97.5 % [87–100] | 39/197 = 19.8 % | 492/19652 = 2.50 % | sí |
| 0.7 | 39 | 1/510 = 0.20 % | 38/39 = 97.4 % [87–100] | 38/197 = 19.3 % | 162/19652 = 0.82 % | sí |
| 0.75 | 39 | 1/510 = 0.20 % | 38/39 = 97.4 % [87–100] | 38/197 = 19.3 % | 162/19652 = 0.82 % | sí |
| 0.8 | 37 | 1/510 = 0.20 % | 36/37 = 97.3 % [86–100] | 36/197 = 18.3 % | 162/19652 = 0.82 % | sí |
| 0.85 | 37 | 1/510 = 0.20 % | 36/37 = 97.3 % [86–100] | 36/197 = 18.3 % | 162/19652 = 0.82 % | sí |
| 0.9 | 37 | 1/510 = 0.20 % | 36/37 = 97.3 % [86–100] | 36/197 = 18.3 % | 162/19652 = 0.82 % | sí |
| 0.95 | 37 | 1/510 = 0.20 % | 36/37 = 97.3 % [86–100] | 36/197 = 18.3 % | 162/19652 = 0.82 % | sí |

**Regla:** REJECT = mayor valor de la rejilla con FNR ≤ 2 % sobre los positivos CLAUDE fuera de fold; ACCEPT = menor valor de la rejilla con FPR ≤ 0.5 % sobre los DIFFERENT CLAUDE fuera de fold. **`psb-v3` = ACCEPT p ≥ 0.55, REJECT p < 0.015.** Con 197 positivos, FNR ≤ 2 % permite 3 por debajo; con 510 DIFFERENT, FPR ≤ 0.5 % permite 2 por encima: los dos umbrales son ruidosos (un par cambia la decisión).

| modelo · bandas | ACCEPT / REJECT | pares | ACCEPT · precisión | recobrado | FPR ACCEPT | REJECT · FNR | GRAY |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ps2` · `psb-v2` (dentro de muestra b01/b02) | 0.50 / 0.005 | 729 | 47 · 45/47 = 95.7 % [86–99] | 45/197 = 22.8 % | 2/510 = 0.4 % | 130 · 4/197 = 2.0 % | 552/729 = 75.7 % |
| `ps3-w1` · `psb-v3` (fuera de fold) | 0.55 / 0.015 | 729 | 47 · 44/46 = 95.7 % [85–99] | 44/197 = 22.3 % | 2/510 = 0.4 % | 108 · 3/197 = 1.5 % | 574/729 = 78.7 % |

Solo b03 (fuera de muestra para los dos):

| modelo · bandas | pares | AUC | ACCEPT · precisión | recobrado | FPR ACCEPT | REJECT · FNR | GRAY |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ps2` · `psb-v2` | 300 | 0.821 | 31 · 29/31 = 93.5 % [79–98] | 29/104 = 27.9 % | 2/190 = 1.1 % | 32 · 4/104 = 3.8 % | 237/300 = 79.0 % |
| `ps3-w1` · `psb-v3` | 300 | 0.815 | 32 · 30/32 = 93.8 % [80–98] | 30/104 = 28.8 % | 2/190 = 1.1 % | 37 · 1/104 = 1.0 % | 231/300 = 77.0 % |

## 4. Matrices de confusión fuera de fold (`ps3-w1` · `psb-v3`) por lote y por cola

**lote `b01`** — `ps3-w1` · `psb-v3` | `ps2` · `psb-v2`

| etiqueta | ACCEPT (ps3) | GRAY (ps3) | REJECT (ps3) | total |   | ACCEPT (ps2) | GRAY (ps2) | REJECT (ps2) | total  |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SAME | 5 | 18 | 1 | 24 |   | 5 | 19 | 0 | 24 |
| VARIANT | 3 | 7 | 1 | 11 |   | 4 | 7 | 0 | 11 |
| DIFFERENT | 0 | 110 | 40 | 150 |   | 0 | 94 | 56 | 150 |
| UNSURE | 1 | 3 | 2 | 6 |   | 0 | 4 | 2 | 6 |
| **total** | 9 | 138 | 44 | 191 |   | 9 | 124 | 58 | 191 |

**lote `b02`** — `ps3-w1` · `psb-v3` | `ps2` · `psb-v2`

| etiqueta | ACCEPT (ps3) | GRAY (ps3) | REJECT (ps3) | total |   | ACCEPT (ps2) | GRAY (ps2) | REJECT (ps2) | total  |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SAME | 6 | 25 | 0 | 31 |   | 7 | 24 | 0 | 31 |
| VARIANT | 0 | 27 | 0 | 27 |   | 0 | 27 | 0 | 27 |
| DIFFERENT | 0 | 145 | 25 | 170 |   | 0 | 131 | 39 | 170 |
| UNSURE | 0 | 8 | 2 | 10 |   | 0 | 9 | 1 | 10 |
| **total** | 6 | 205 | 27 | 238 |   | 7 | 191 | 40 | 238 |

**lote `b03`** — `ps3-w1` · `psb-v3` | `ps2` · `psb-v2`

| etiqueta | ACCEPT (ps3) | GRAY (ps3) | REJECT (ps3) | total |   | ACCEPT (ps2) | GRAY (ps2) | REJECT (ps2) | total  |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SAME | 29 | 57 | 1 | 87 |   | 28 | 57 | 2 | 87 |
| VARIANT | 1 | 16 | 0 | 17 |   | 1 | 14 | 2 | 17 |
| DIFFERENT | 2 | 154 | 34 | 190 |   | 2 | 161 | 27 | 190 |
| UNSURE | 0 | 4 | 2 | 6 |   | 0 | 5 | 1 | 6 |
| **total** | 32 | 231 | 37 | 300 |   | 31 | 237 | 32 | 300 |

**cola `candidate_pairs:gray`** — `ps3-w1` · `psb-v3` | `ps2` · `psb-v2`

| etiqueta | ACCEPT (ps3) | GRAY (ps3) | REJECT (ps3) | total |   | ACCEPT (ps2) | GRAY (ps2) | REJECT (ps2) | total  |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SAME | 3 | 47 | 1 | 51 |   | 3 | 46 | 2 | 51 |
| VARIANT | 1 | 13 | 0 | 14 |   | 1 | 11 | 2 | 14 |
| DIFFERENT | 0 | 184 | 33 | 217 |   | 0 | 154 | 63 | 217 |
| UNSURE | 0 | 6 | 2 | 8 |   | 0 | 7 | 1 | 8 |
| **total** | 4 | 250 | 36 | 290 |   | 4 | 218 | 68 | 290 |

**cola `candidate_pairs:random`** — `ps3-w1` · `psb-v3` | `ps2` · `psb-v2`

| etiqueta | ACCEPT (ps3) | GRAY (ps3) | REJECT (ps3) | total |   | ACCEPT (ps2) | GRAY (ps2) | REJECT (ps2) | total  |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SAME | 0 | 2 | 0 | 2 |   | 0 | 2 | 0 | 2 |
| VARIANT | 0 | 0 | 0 | 0 |   | 0 | 0 | 0 | 0 |
| DIFFERENT | 0 | 14 | 23 | 37 |   | 0 | 10 | 27 | 37 |
| UNSURE | 0 | 1 | 1 | 2 |   | 0 | 1 | 1 | 2 |
| **total** | 0 | 17 | 24 | 41 |   | 0 | 13 | 28 | 41 |

**cola `clusters_v2:intra`** — `ps3-w1` · `psb-v3` | `ps2` · `psb-v2`

| etiqueta | ACCEPT (ps3) | GRAY (ps3) | REJECT (ps3) | total |   | ACCEPT (ps2) | GRAY (ps2) | REJECT (ps2) | total  |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SAME | 33 | 18 | 0 | 51 |   | 33 | 18 | 0 | 51 |
| VARIANT | 3 | 16 | 1 | 20 |   | 4 | 16 | 0 | 20 |
| DIFFERENT | 1 | 24 | 0 | 25 |   | 1 | 24 | 0 | 25 |
| UNSURE | 1 | 1 | 1 | 3 |   | 0 | 3 | 0 | 3 |
| **total** | 38 | 59 | 2 | 99 |   | 38 | 61 | 0 | 99 |

**cola `pair_decisions:winner_neighbor`** — `ps3-w1` · `psb-v3` | `ps2` · `psb-v2`

| etiqueta | ACCEPT (ps3) | GRAY (ps3) | REJECT (ps3) | total |   | ACCEPT (ps2) | GRAY (ps2) | REJECT (ps2) | total  |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SAME | 4 | 33 | 1 | 38 |   | 4 | 34 | 0 | 38 |
| VARIANT | 0 | 21 | 0 | 21 |   | 0 | 21 | 0 | 21 |
| DIFFERENT | 1 | 187 | 43 | 231 |   | 1 | 198 | 32 | 231 |
| UNSURE | 0 | 7 | 2 | 9 |   | 0 | 7 | 2 | 9 |
| **total** | 5 | 248 | 46 | 299 |   | 5 | 260 | 34 | 299 |

## 5. Positivos de b03 que siguen GRAY en `cv2.5`

Selección: lote `b03`, banda final `GRAY` en `cv2.5`, no decidida por una etiqueta: **41 positivos** (30 SAME + 11 VARIANT; sin p fuera de fold: 0).

| ACCEPT si p ≥ | positivos GRAY → ACCEPT | positivos GRAY → REJECT (p < 0.015) | DIFFERENT GRAY b03 → ACCEPT | DIFFERENT GRAY b03 → REJECT (p < 0.015) | UNSURE GRAY b03 → ACCEPT | DIFFERENT CLAUDE con p → ACCEPT |
|---|---:|---:|---:|---:|---:|---:|
| 0.3 | 16/41 (15 SAME, 1 VARIANT) | 0 | 14/123 | 17/123 | 2/4 | 75/510 |
| 0.4 | 11/41 (10 SAME, 1 VARIANT) | 0 | 8/123 | 17/123 | 1/4 | 31/510 |
| 0.5 | 3/41 (3 SAME, 0 VARIANT) | 0 | 0/123 | 17/123 | 0/4 | 5/510 |
| **0.55** | 0/41 (0 SAME, 0 VARIANT) | 0 | 0/123 | 17/123 | 0/4 | 2/510 |
| 0.6 | 0/41 (0 SAME, 0 VARIANT) | 0 | 0/123 | 17/123 | 0/4 | 2/510 |
| 0.7 | 0/41 (0 SAME, 0 VARIANT) | 0 | 0/123 | 17/123 | 0/4 | 1/510 |

<details><summary>Los positivos GRAY, uno por fila (orden por p de ps3)</summary>

| par | etiqueta | cola | p ps2 | p ps3-w1 (OOF) | banda psb-v3 | títulos A / B |
|---|---:|---:|---:|---:|---:|---:|
| 678923–2119793 | SAME | gray | 0.369 | 0.522 | GRAY | 💪💯🦵BANDAS ELASTICAS EN TELA X3 💪💯🦵 / CINTA BANDA ELASTICA PARA EJERCICIO LT |
| 422640–1042040 | SAME | gray | 0.310 | 0.503 | GRAY | Derma Roller System Rodillo Facial Agu / Derma roller facial agujas de titanio |
| 2090967–2141367 | SAME | gray | 0.310 | 0.503 | GRAY | GUANTES CON LUCES LED / Guante Con Linterna Led Recargable |
| 882662–2099771 | SAME | winner_neighbor | 0.443 | 0.478 | GRAY | Collar de Piedra Onix en Hexágono / COLGANTE ONIX HEXAGONAL |
| 2209273–2220833 | SAME | winner_neighbor | 0.205 | 0.457 | GRAY | NUEVOS AUDIFONOS MINI COOR NEGRO / AUDIFPNOS PARA GIMNACIO ULTIMA GENERAC |
| 1642779–2211723 | SAME | gray | 0.174 | 0.457 | GRAY | NIKE FOUR ONE UNISEX / NIKE FORCÉ 🅰️🅰️🅰️ |
| 1083608–1868163 | SAME | gray | 0.205 | 0.454 | GRAY | EXPRIMIDOR DE NARANJAS FRUTAS ELECTRIC / Exprimidor Eléctrico Recargable |
| 2177340–2230800 | SAME | winner_neighbor | 0.205 | 0.444 | GRAY | RELOJ DEPORTIVO ULTRA MODERNO FUNCIONA / RELOJ PARA HOMBRE bizel |
| 194327–2127690 | VARIANT | gray | 0.205 | 0.444 | GRAY | Perfumero Recargable Portátil -  5 mL / ATOMIZADOR PORTÁTIL RECARGABLE x3 |
| 1694242–2257904 | SAME | gray | 0.118 | 0.441 | GRAY | Barbera Electrica  Vgr  331 / Máquina de afeitar VGR 331 TCL |
| 1828662–2163960 | SAME | gray | 0.030 | 0.441 | GRAY | A106 CAMARA A9 PARA ESPIONAJE / MINI CAMARA ESPIA A9 |
| 333210–1987581 | SAME | gray | 0.151 | 0.398 | GRAY | Gafas Audifonos Inalambricos Bluetooht / Gafas De Sol Auriculares y Bluetooth |
| 2209273–2220854 | SAME | winner_neighbor | 0.064 | 0.395 | GRAY | NUEVOS AUDIFONOS MINI COOR NEGRO / AUDIFONOS DEPORTIVOS BLUETHOTH |
| 1827411–1862389 | SAME | gray | 0.205 | 0.364 | GRAY | ASHAWAGANDHA X1 / Ashawanda Ksm 66 X 100 Softgels |
| 1926626–1926630 | SAME | winner_neighbor | 0.174 | 0.329 | GRAY | IQ BIOLOGY / BIOTINA IQ |
| 1842052–1852059 | SAME | gray | 0.064 | 0.325 | GRAY | Tetera hervidor agua eléctrico plegabl / TETERA PLEGABLE |
| 2220832–2222468 | SAME | winner_neighbor | 0.205 | 0.300 | GRAY | AUDIFONOS PREMIMUM ULTIMA GENERACION V / Auriculares Inalámbricos Bluetooth 5.4 |
| 1685109–1944966 | VARIANT | winner_neighbor | 0.033 | 0.283 | GRAY | Shilajit Gomas Envase De 30 Und / Shilajit Gold Gomas Envase de 60 Und |
| 1685109–1944869 | VARIANT | winner_neighbor | 0.064 | 0.283 | GRAY | Shilajit Gomas Envase De 30 Und / Shilajit Gold Gomas Envase de 60 Und |
| 358172–2149652 | SAME | gray | 0.071 | 0.283 | GRAY | Organizador De Baño Esquinero DROPI CU / Organizador esquinero de baño 4 nivele |
| 1847143–2026025 | SAME | gray | 0.039 | 0.245 | GRAY | Masajeador Muscular Eléctrico con Mang / Masajeador De Espalda Y Cuello |
| 874864–874915 | VARIANT | winner_neighbor | 0.030 | 0.220 | GRAY | ROLL ON ROJO X 1 / ROLL ON AMARILLO X 1 |
| 1635947–2129472 | SAME | gray | 0.030 | 0.193 | GRAY | MINI  GRAMERA CON PILAS / Gramera Balanza Digital De Bolsillo Pe |
| 1186674–2176527 | SAME | winner_neighbor | 0.043 | 0.192 | GRAY | RELOJ DEPORTIVO MULTIFUNCIONAL / RELOJ MODERNO DEPORTIVO MULTIFUNCION |
| 1900120–2118225 | SAME | gray | 0.017 | 0.185 | GRAY | Perchero Zapatero Con Tapa / ZAPATERO PERCHERO 5 EN 1 CON ACRILICO |
| 1685109–2011424 | VARIANT | winner_neighbor | 0.017 | 0.139 | GRAY | Shilajit Gomas Envase De 30 Und / Shilajit Goma |
| 261143–737781 | SAME | winner_neighbor | 0.012 | 0.132 | GRAY | Protector de Sanitario / PROTECTOR DESECHABLE PARA INODORO D |
| 409781–1617926 | VARIANT | winner_neighbor | 0.012 | 0.132 | GRAY | Cortina Mate color rojo / Cortina Flecos para Fiesta |
| 2230764–2230800 | SAME | winner_neighbor | 0.010 | 0.116 | GRAY | NUEVO RELOJ DEPORTIVO TEMPOX / RELOJ PARA HOMBRE bizel |
| 1684374–1944869 | VARIANT | winner_neighbor | 0.013 | 0.112 | GRAY | Shilajit Gomas Envase De 30 Und / Shilajit Gold Gomas Envase de 60 Und |
| 1684374–1944966 | VARIANT | winner_neighbor | 0.013 | 0.112 | GRAY | Shilajit Gomas Envase De 30 Und / Shilajit Gold Gomas Envase de 60 Und |
| 921701–1944716 | SAME | winner_neighbor | 0.013 | 0.112 | GRAY | Cable Lan De Internet Cat6e 10 m / Cable De Red Cat6 Utpunitec Cat6e-10m  |
| 1679797–2208041 | VARIANT | winner_neighbor | 0.017 | 0.110 | GRAY | Manilla USB Android Tipo C iphone / Pulsera Negra |
| 1685109–2142658 | SAME | winner_neighbor | 0.007 | 0.086 | GRAY | Shilajit Gomas Envase De 30 Und / Shilajit Gomas y Premios JSecom |
| 353383–1663935 | SAME | winner_neighbor | 0.013 | 0.075 | GRAY | AQUABUS PORTÁTIL / AquaBus® TERMO PARA AGUA PORTABLE |
| 378736–2142331 | SAME | winner_neighbor | 0.008 | 0.072 | GRAY | REGLA METALICA / Regla de Aluminio 30 CM |
| 1870250–2268900 | SAME | winner_neighbor | 0.010 | 0.061 | GRAY | line mango africano / VITAMINICO LINE.V.L |
| 46503–111757 | VARIANT | winner_neighbor | 0.010 | 0.045 | GRAY | ARBOL MAGICO SAKURA / Arbol Navidad |
| 111757–1064254 | VARIANT | winner_neighbor | 0.010 | 0.045 | GRAY | Arbol Navidad / ARBOL MAGICO SAKURA* |
| 2121229–2230800 | SAME | winner_neighbor | 0.008 | 0.026 | GRAY | Reloj Deportivo Digital Multifuncional / RELOJ PARA HOMBRE bizel |
| 397977–2230800 | SAME | winner_neighbor | 0.008 | 0.023 | GRAY | RELOJ DEPORTIVO MULTIFUNCION 2027 / RELOJ PARA HOMBRE bizel |

</details>

## 6. Población (sin escribir `pair_scores`): pares que el scorer decide en `cv2.5`

`--stage population`: `ps3` puntuado en memoria sobre los 7,587,298 pares entre proveedores de `rv2.1` (modelo `d6eb808b…`); `ps2` leído de `pair_scores` (7,587,298 filas, 2026-09-26 02:02 UTC). Pares decididos por el scorer en `cv2.5` = entre proveedores, GRAY tras reglas, juez y etiquetas (`band = GRAY` o motivo `SCORER_*`): 1,251,418.

| `ps2` · `psb-v2` → `ps3` · `psb-v3` (0.55 / 0.015) | ACCEPT | GRAY | REJECT | total |
|---|---:|---:|---:|---:|
| `ps2` · `psb-v2` ACCEPT | 3,202 | 3,746 | 0 | 6,948 |
| `ps2` · `psb-v2` GRAY | 3,430 | 813,010 | 25,689 | 842,129 |
| `ps2` · `psb-v2` REJECT | 0 | 190,802 | 211,539 | 402,341 |
| **total** | 6,632 | 1,007,558 | 237,228 | 1,251,418 |

| versión | pares entre proveedores | suma de p (pares del mismo producto esperados) | ACCEPT | REJECT | mediana p | p99 |
|---|---:|---:|---:|---:|---:|---:|
| `ps2` · `psb-v2` (guardado) | 7,587,298 | 192,847 | 70,168 | 5,332,137 | — | — |
| `ps3` · `psb-v3` (en memoria) | 7,587,298 | 528,016 | 68,518 | 5,000,332 | 0.00308 | 0.524 |

Suma de p de `ps3` sobre los pares que siguen GRAY con `ps2` en `cv2.5`: 192,284. π_T de `ps3`: visual 0.0402, no_visual 0.0217.

## 7. Entrenamientos por fold

| config | fold | filas de entrenamiento | filas quitadas (pares de prueba) | prueba (CLAUDE) | pos_human | neg_human | AUC CV interna | π_L | π_T visual / sin visual | s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| libre | 0 | 105,150 | 10 | 146 (146) | 0 | 0 | 0.982 | 0.4089 | 0.04017 / 0.02173 | 43.800 |
| libre | 1 | 105,151 | 9 | 146 (146) | 0 | 0 | 0.982 | 0.4089 | 0.04017 / 0.02173 | 38.500 |
| libre | 2 | 105,153 | 7 | 146 (146) | 0 | 0 | 0.982 | 0.4089 | 0.04017 / 0.02173 | 40.300 |
| libre | 3 | 105,151 | 9 | 146 (146) | 0 | 0 | 0.982 | 0.4089 | 0.04017 / 0.02173 | 39.400 |
| libre | 4 | 105,153 | 7 | 145 (145) | 0 | 0 | 0.982 | 0.4089 | 0.04017 / 0.02173 | 36.700 |
| ps2proto-w1 | 0 | 105,551 | 10 | 146 (146) | 79 | 265 | 0.980 | 0.4080 | 0.04017 / 0.02173 | 40.200 |
| ps2proto-w1 | 1 | 105,517 | 9 | 146 (146) | 70 | 248 | 0.980 | 0.4081 | 0.04017 / 0.02173 | 38.500 |
| ps2proto-w1 | 2 | 105,536 | 7 | 146 (146) | 78 | 251 | 0.981 | 0.4081 | 0.04017 / 0.02173 | 39.700 |
| ps2proto-w1 | 3 | 105,532 | 9 | 146 (146) | 77 | 255 | 0.981 | 0.4081 | 0.04017 / 0.02173 | 40.100 |
| ps2proto-w1 | 4 | 105,526 | 7 | 145 (145) | 68 | 261 | 0.981 | 0.4080 | 0.04017 / 0.02173 | 40.400 |
| ps3-w1 | 0 | 105,820 | 10 | 146 (146) | 168 | 398 | 0.980 | 0.4076 | 0.04017 / 0.02173 | 41.400 |
| ps3-w1 | 1 | 105,813 | 9 | 146 (146) | 160 | 406 | 0.979 | 0.4076 | 0.04017 / 0.02173 | 46.100 |
| ps3-w1 | 2 | 105,802 | 7 | 146 (146) | 154 | 409 | 0.981 | 0.4076 | 0.04017 / 0.02173 | 42.600 |
| ps3-w1 | 3 | 105,808 | 9 | 146 (146) | 154 | 413 | 0.980 | 0.4075 | 0.04017 / 0.02173 | 38.600 |
| ps3-w1 | 4 | 105,803 | 7 | 145 (145) | 152 | 414 | 0.980 | 0.4075 | 0.04017 / 0.02173 | 40.200 |
| ps3-w3 | 0 | 105,820 | 10 | 146 (146) | 168 | 398 | 0.980 | 0.4076 | 0.04017 / 0.02173 | 36.500 |
| ps3-w3 | 1 | 105,813 | 9 | 146 (146) | 160 | 406 | 0.979 | 0.4076 | 0.04017 / 0.02173 | 39.100 |
| ps3-w3 | 2 | 105,802 | 7 | 146 (146) | 154 | 409 | 0.981 | 0.4076 | 0.04017 / 0.02173 | 39.000 |
| ps3-w3 | 3 | 105,808 | 9 | 146 (146) | 154 | 413 | 0.980 | 0.4075 | 0.04017 / 0.02173 | 37.900 |
| ps3-w3 | 4 | 105,803 | 7 | 145 (145) | 152 | 414 | 0.980 | 0.4075 | 0.04017 / 0.02173 | 39.400 |
| ps3-w10 | 0 | 105,820 | 10 | 146 (146) | 168 | 398 | 0.979 | 0.4076 | 0.04017 / 0.02173 | 41.600 |
| ps3-w10 | 1 | 105,813 | 9 | 146 (146) | 160 | 406 | 0.978 | 0.4076 | 0.04017 / 0.02173 | 65.300 |
| ps3-w10 | 2 | 105,802 | 7 | 146 (146) | 154 | 409 | 0.980 | 0.4076 | 0.04017 / 0.02173 | 82.800 |
| ps3-w10 | 3 | 105,808 | 9 | 146 (146) | 154 | 413 | 0.979 | 0.4075 | 0.04017 / 0.02173 | 54.000 |
| ps3-w10 | 4 | 105,803 | 7 | 145 (145) | 152 | 414 | 0.979 | 0.4075 | 0.04017 / 0.02173 | 52.600 |
| ps3-w20 | 0 | 105,820 | 10 | 146 (146) | 168 | 398 | 0.978 | 0.4076 | 0.04017 / 0.02173 | 69.000 |
| ps3-w20 | 1 | 105,813 | 9 | 146 (146) | 160 | 406 | 0.977 | 0.4076 | 0.04017 / 0.02173 | 36.600 |
| ps3-w20 | 2 | 105,802 | 7 | 146 (146) | 154 | 409 | 0.979 | 0.4076 | 0.04017 / 0.02173 | 36.400 |
| ps3-w20 | 3 | 105,808 | 9 | 146 (146) | 154 | 413 | 0.978 | 0.4075 | 0.04017 / 0.02173 | 39.000 |
| ps3-w20 | 4 | 105,803 | 7 | 145 (145) | 152 | 414 | 0.978 | 0.4075 | 0.04017 / 0.02173 | 39.500 |
