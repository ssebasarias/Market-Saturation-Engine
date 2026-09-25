# Scorer: `ps1` frente a `ps2` con validación cruzada sobre las etiquetas CLAUDE

- Generado: 2026-09-25 09:18 · BD `mse_dev` · pares `rv2.1` · 600 pares CLAUDE (95 positivos, 486 DIFFERENT, 19 UNSURE) · 118 s
- Comando: `py scripts/calib_scorer_cv.py --weights 1,5,20 --out docs/evidencia/calibracion/scorer-cv.md --oof-csv docs/evidencia/calibracion/scorer-cv-oof.csv`
- Folds: GroupKFold (5) sobre componentes conexas de los pares etiquetados; productos en dos folds: 0; tamaños {0: 120, 1: 120, 2: 120, 3: 120, 4: 120}.
- En cada fold se entrena el scorer completo (etiquetas libres + CLAUDE de los otros folds, CV interna, isotónica, prior anclado en las reglas) sin ninguna fila de los pares de prueba, y se puntúan esos pares (`Scorer.p_same`, escala de la población). `libre` = sin etiquetas CLAUDE; `ps2-wN` = con CLAUDE, peso N. `ps1` = `pair_scores` guardado (sin CLAUDE; con las etiquetas libres de esos pares).
- UNSURE: fuera de AUC, precisión y FNR; dentro de la fracción GRAY.

## 1. Métricas (bandas `psb-v1`: ACCEPT p ≥ 0.90, REJECT p < 0.00378)

| modelo | AUC | ACCEPT | precisión ACCEPT | recobrado ACCEPT | REJECT | FNR REJECT | GRAY | p medio positivos | p medio DIFFERENT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `ps1` | 0.875 | 10 | 10/10 = 100.0 % [72–100] | 10/95 = 10.5 % | 182 | 1/95 = 1.1 % | 408/600 = 68.0 % | 0.194 | 0.017 |
| `libre` | 0.870 | 4 | 4/4 = 100.0 % [51–100] | 4/95 = 4.2 % | 177 | 3/95 = 3.2 % | 419/600 = 69.8 % | 0.183 | 0.017 |
| `ps2-w1` | 0.877 | 0 | — | 0/95 = 0.0 % | 142 | 1/95 = 1.1 % | 458/600 = 76.3 % | 0.219 | 0.024 |
| `ps2-w5` | 0.860 | 0 | — | 0/95 = 0.0 % | 102 | 1/95 = 1.1 % | 498/600 = 83.0 % | 0.284 | 0.043 |
| `ps2-w20` | 0.848 | 0 | — | 0/95 = 0.0 % | 88 | 1/95 = 1.1 % | 512/600 = 85.3 % | 0.293 | 0.054 |

### 1.1 Por cola de origen (AUC · recobrado ACCEPT · FNR REJECT · GRAY)

| cola | `ps1` | `libre` | `ps2-w1` | `ps2-w5` | `ps2-w20` |
|---|---:|---:|---:|---:|---:|
| `candidate_pairs:gray` (250, 28 pos) | 0.906 · 2/28 · 1 · 140 | 0.905 · 1/28 · 1 · 168 | 0.914 · 0/28 · 1 · 183 | 0.916 · 0/28 · 1 · 209 | 0.909 · 0/28 · 1 · 209 |
| `candidate_pairs:random` (100, 3 pos) | 0.933 · 0/3 · 0 · 26 | 0.887 · 0/3 · 1 · 24 | 0.938 · 0/3 · 0 · 30 | 0.913 · 0/3 · 0 · 41 | 0.892 · 0/3 · 0 · 55 |
| `clusters_v2:intra` (62, 35 pos) | 0.770 · 8/35 · 0 · 54 | 0.751 · 3/35 · 0 · 59 | 0.670 · 0/35 · 0 · 62 | 0.726 · 0/35 · 0 · 62 | 0.741 · 0/35 · 0 · 62 |
| `pair_decisions:winner_neighbor` (188, 29 pos) | 0.736 · 0/29 · 0 · 188 | 0.737 · 0/29 · 1 · 168 | 0.763 · 0/29 · 0 · 183 | 0.715 · 0/29 · 0 · 186 | 0.708 · 0/29 · 0 · 186 |

## 2. Fiabilidad por tramo de `p_same` (positivos / decisivos en el tramo)

Las colas seleccionan pares por sus señales, no por su etiqueta: dentro de un tramo de p la fracción de positivos observada estima P(mismo | p) si el scorer está calibrado.

| tramo de p | `ps1` | `libre` | `ps2-w1` | `ps2-w5` | `ps2-w20` |
|---|---:|---:|---:|---:|---:|
| [0, 0.00378) | 1/179 (1 %) | 3/173 (2 %) | 1/139 (1 %) | 1/97 (1 %) | 1/84 (1 %) |
| [0.00378, 0.05) | 44/317 (14 %) | 38/317 (12 %) | 30/331 (9 %) | 26/344 (8 %) | 30/334 (9 %) |
| [0.05, 0.2) | 29/61 (48 %) | 33/68 (49 %) | 37/73 (51 %) | 27/68 (40 %) | 19/86 (22 %) |
| [0.2, 0.5) | 8/11 (73 %) | 10/12 (83 %) | 10/21 (48 %) | 17/44 (39 %) | 20/43 (47 %) |
| [0.5, 0.9) | 3/3 (100 %) | 7/7 (100 %) | 17/17 (100 %) | 24/28 (86 %) | 25/34 (74 %) |
| [0.9, 1] | 10/10 (100 %) | 4/4 (100 %) | 0/0 | 0/0 | 0/0 |

### 2.1 Solo la muestra probabilística (colas `gray` + `random`)

Las colas `winner_neighbor` e `intra` eligen pares por la estructura de los clústeres; `gray` (orden md5 dentro de visual [0.80, 0.95)) y `random` solo por las señales del par.

| tramo de p | `ps1` | `libre` | `ps2-w1` | `ps2-w5` | `ps2-w20` |
|---|---:|---:|---:|---:|---:|
| [0, 0.00378) | 1/179 (1 %) | 2/155 (1 %) | 1/134 (1 %) | 1/96 (1 %) | 1/82 (1 %) |
| [0.00378, 0.05) | 10/121 (8 %) | 8/142 (6 %) | 4/149 (3 %) | 3/179 (2 %) | 4/182 (2 %) |
| [0.05, 0.2) | 9/29 (31 %) | 10/33 (30 %) | 12/35 (34 %) | 7/28 (25 %) | 7/40 (18 %) |
| [0.2, 0.5) | 8/10 (80 %) | 9/10 (90 %) | 7/17 (41 %) | 8/24 (33 %) | 7/18 (39 %) |
| [0.5, 0.9) | 1/1 (100 %) | 1/1 (100 %) | 7/7 (100 %) | 12/15 (80 %) | 12/20 (60 %) |
| [0.9, 1] | 2/2 (100 %) | 1/1 (100 %) | 0/0 | 0/0 | 0/0 |

## 3. Umbrales propuestos (`psb-v2`)

| modelo | REJECT: mayor t con FNR ≤ 2 % (CLAUDE) | positivos bajo t | pares bajo t | ACCEPT: menor t (rejilla) con precisión ≥ 95 % | TP/ACCEPT | … con precisión ≥ 90 % | TP/ACCEPT  |
|---|---:|---:|---:|---:|---:|---:|---:|
| `ps1` | 0.004 | 1 | 182 | 0.400 | 13/13 | 0.300 | 17/18 |
| `libre` | 0.003 | 1 | 133 | 0.300 | 18/18 | 0.300 | 18/18 |
| `ps2-w1` | 0.005 | 1 | 161 | 0.400 | 18/18 | 0.400 | 18/18 |
| `ps2-w5` | 0.008 | 1 | 165 | — | — | 0.600 | 23/25 |
| `ps2-w20` | 0.010 | 1 | 145 | — | — | — | — |

Rejilla de ACCEPT: 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95. El umbral de REJECT por FNR se lee sobre 95 positivos: con FNR ≤ 2 % se permite como mucho 1 positivo(s) por debajo, así que es ruidoso; `train_pair_scorer` calcula además `reject_below_fnr` sobre todas las positivas fuera de fold (libres + CLAUDE), el criterio de D-144 (tabla 4).

## 4. Entrenamientos por fold

| config | fold | filas de entrenamiento | filas quitadas (pares de prueba) | prueba | pos_human | neg_human | AUC CV interna | reject_below_fnr (D-144) | π_T |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| libre | 0 | 4,896 | 5 | 120 | 0 | 0 | 0.964 | 0.004 | visual 0.0205, no_visual 0.0088 |
| libre | 1 | 4,900 | 1 | 120 | 0 | 0 | 0.963 | 0.005 | visual 0.0205, no_visual 0.0088 |
| libre | 2 | 4,897 | 4 | 120 | 0 | 0 | 0.962 | 0.006 | visual 0.0205, no_visual 0.0088 |
| libre | 3 | 4,897 | 4 | 120 | 0 | 0 | 0.964 | 0.004 | visual 0.0205, no_visual 0.0088 |
| libre | 4 | 4,899 | 2 | 120 | 0 | 0 | 0.962 | 0.005 | visual 0.0205, no_visual 0.0088 |
| ps2-w1 | 0 | 5,411 | 5 | 120 | 68 | 397 | 0.954 | 0.006 | visual 0.0205, no_visual 0.0088 |
| ps2-w1 | 1 | 5,415 | 2 | 120 | 78 | 386 | 0.955 | 0.004 | visual 0.0205, no_visual 0.0088 |
| ps2-w1 | 2 | 5,416 | 4 | 120 | 73 | 393 | 0.952 | 0.004 | visual 0.0205, no_visual 0.0088 |
| ps2-w1 | 3 | 5,420 | 4 | 120 | 83 | 381 | 0.950 | 0.005 | visual 0.0205, no_visual 0.0088 |
| ps2-w1 | 4 | 5,418 | 2 | 120 | 78 | 387 | 0.951 | 0.004 | visual 0.0205, no_visual 0.0088 |
| ps2-w5 | 0 | 5,411 | 5 | 120 | 68 | 397 | 0.947 | 0.007 | visual 0.0205, no_visual 0.0088 |
| ps2-w5 | 1 | 5,415 | 2 | 120 | 78 | 386 | 0.946 | 0.006 | visual 0.0205, no_visual 0.0088 |
| ps2-w5 | 2 | 5,416 | 4 | 120 | 73 | 393 | 0.946 | 0.006 | visual 0.0205, no_visual 0.0088 |
| ps2-w5 | 3 | 5,420 | 4 | 120 | 83 | 381 | 0.942 | 0.007 | visual 0.0205, no_visual 0.0088 |
| ps2-w5 | 4 | 5,418 | 2 | 120 | 78 | 387 | 0.944 | 0.004 | visual 0.0205, no_visual 0.0088 |
| ps2-w20 | 0 | 5,411 | 5 | 120 | 68 | 397 | 0.935 | 0.006 | visual 0.0205, no_visual 0.0088 |
| ps2-w20 | 1 | 5,415 | 2 | 120 | 78 | 386 | 0.932 | 0.007 | visual 0.0205, no_visual 0.0088 |
| ps2-w20 | 2 | 5,416 | 4 | 120 | 73 | 393 | 0.936 | 0.006 | visual 0.0205, no_visual 0.0088 |
| ps2-w20 | 3 | 5,420 | 4 | 120 | 83 | 381 | 0.930 | 0.005 | visual 0.0205, no_visual 0.0088 |
| ps2-w20 | 4 | 5,418 | 2 | 120 | 78 | 387 | 0.931 | 0.006 | visual 0.0205, no_visual 0.0088 |
