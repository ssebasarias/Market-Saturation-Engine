# Tablas — scorer por pares `ps1` (features `psf-v1`)

Generado por `py scripts/pair_scorer_report.py --version ps1 --build cv2.1` a partir de `docs/evidencia/pair-scorer/manifest-ps1.json` (entrenado 2026-09-25T04:09:30-0500) y de SQL sobre `pair_scores`, `pair_decisions`, `candidate_pairs`, `clusters_v2`, `cluster_membership_v2` y `products`. Nada escrito a mano.

## 1. Etiquetas por procedencia

Pares candidatos: 746,806 (701,545 entre proveedores). Etiquetas usadas: **4,901** = 1,492 positivas + 3,409 negativas.

| fuente | definición | filas con esta fuente | filas con fuente principal |
|---|---|---|---|
| pos_phash | (a) pHash ≤ 2 entre proveedores, sin fotos genéricas ni de fondo plano | 743 | 739 |
| pos_title | (b) `title_core` idéntico entre proveedores y visual ≥ 0.70 | 840 | 713 |
| pos_judge | (c) juez qwen3:8b SAME/VARIANT, confianza ≥ 0.7 (pj-v1/pjl-v1/pj-v2) | 40 | 40 |
| pos_human | (d) humano SAME/VARIANT | 0 | 0 |
| neg_same_cat | (a) mismo proveedor, `title_core` distinto, categorías Dropi disjuntas | 1,834 | 1,834 |
| neg_clear | (b) entre proveedores, visual < 0.60 y MiniLM < 0.50 (tope = nº de positivas) | 1,492 | 1,492 |
| neg_judge | (c) juez pj-v2 DIFFERENT_MODEL, confianza ≥ 0.8, conflicto concreto | 83 | 83 |
| neg_human | (d) humano DIFFERENT | 0 | 0 |

Combinaciones de fuentes (una fila puede tener varias):

| combinación | filas |
|---|---|
| neg_same_cat | 1,834 |
| neg_clear | 1,492 |
| pos_title | 713 |
| pos_phash | 619 |
| pos_phash+pos_title | 120 |
| neg_judge | 83 |
| pos_judge | 33 |
| pos_judge+pos_phash+pos_title | 4 |
| pos_judge+pos_title | 3 |

Embudo de cada fuente:

| paso | pares | paso | pares |
|---|---|---|---|
| pHash ≤ 2 (free_positive_pairs) | 747 | no están en candidate_pairs | 4 |
| `title_core` igual entre proveedores | 1,955 | sin visual (no etiquetables) | 1,013 |
| pares del mismo proveedor | 45,261 | con `title_core` distinto | 43,494 |
| … y categorías disjuntas | 4,471 | excluidos por misma foto (pHash ≤ 4 o visual ≥ 0.97) | 132 |
| … tras excluir misma foto | 4,339 | usados con tope 200/proveedor | 1,834 |
| negativos claros disponibles | 11,178 | usados (tope) | 1,492 |
| pares con veredicto del juez de confianza | 397 | conflictos positivo/negativo descartados | 2 |

Veredictos del juez por destino: `{"none": 232, "neg": 85, "pos": 40, "none_same_supplier_skipped": 23, "pos_same_supplier_skipped": 4, "neg_same_supplier_skipped": 9, "pos_not_in_candidates": 1, "neg_not_in_candidates": 2, "none_not_in_candidates": 1}`. Proveedores más representados en los negativos (a) antes del tope: `{"192984": 2507, "12108": 398, "23306": 90, "53474": 83, "786": 82}`; proveedores tras el tope: 222. Conflictos: `{"pos_title+neg_judge": 2}`.

Sesgos de cada fuente (proporción de filas):

| fuente | n | con foto | concepto en ambos | volumen conocido | volumen igual | peso igual | precio igual |
|---|---|---|---|---|---|---|---|
| neg_clear | 1,492 | 1.000 | 0.017 | 0.197 | 0.003 | 0.006 | 0.011 |
| neg_judge | 83 | 0.289 | 0.145 | 0.072 | 0.000 | 0.012 | 0.012 |
| neg_same_cat | 1,834 | 0.676 | 0.033 | 0.213 | 0.088 | 0.054 | 0.049 |
| pos_judge | 40 | 0.450 | 0.575 | 0.200 | 0.100 | 0.075 | 0.175 |
| pos_phash | 739 | 0.988 | 0.275 | 0.260 | 0.055 | 0.065 | 0.143 |
| pos_title | 713 | 1.000 | 0.565 | 0.146 | 0.013 | 0.007 | 0.070 |
| (todos los pares entre proveedores) | 701,545 | 0.632 | 0.043 | 0.143 | — | — | — |

Rango visual de los 45,261 pares del mismo proveedor: guardado en `candidate_pairs` (lista propia del proveedor, k = 10) presente en 0.368, media 3.94, máximo 10; recalculado entre otros proveedores (k = 50) presente en 0.416, media 4.09, máximo 50; media de los pares entre proveedores 16.09.

## 2. Folds (GroupKFold por componente conexa del grafo de pares etiquetados)

Productos en las etiquetas: 5,731; **productos que aparecen en más de un fold: 0**.

| fold | filas | positivas | negativas | neg_clear | neg_judge | neg_same_cat | pos_judge | pos_phash | pos_title |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 981 | 274 | 707 | 369 | 18 | 320 | 11 | 157 | 106 |
| 1 | 980 | 269 | 711 | 291 | 25 | 395 | 13 | 110 | 146 |
| 2 | 980 | 358 | 622 | 286 | 6 | 330 | 7 | 174 | 177 |
| 3 | 980 | 288 | 692 | 247 | 25 | 420 | 7 | 147 | 134 |
| 4 | 980 | 303 | 677 | 299 | 9 | 369 | 2 | 151 | 150 |

## 3. Validación cruzada (media ± sd sobre 5 folds; solo filas reales, nunca las copias aumentadas)

| variante | filas | copias | ROC-AUC | ROC-AUC duros | PR-AUC | PR-AUC duros | AUC con foto | AUC sin foto | Brier | ECE | AUC OOF etiquetas del juez |
|---|---|---|---|---|---|---|---|---|---|---|---|
| **ps1** (enmascarado balanceado + copias sin foto + monotonía) | 4,901 | 896 | 0.9630 ± 0.0101 | 0.9344 ± 0.0158 | 0.9225 ± 0.0255 | 0.9225 ± 0.0255 | 0.9713 ± 0.0097 | 0.9561 ± 0.0543 | 0.0728 ± 0.0111 | 0.0291 ± 0.0101 | 0.855 |
| sin enmascarar | 4,901 | 2,108 | 0.9987 ± 0.0014 | 0.9978 ± 0.0022 | 0.9975 ± 0.0026 | 0.9975 ± 0.0026 | 0.9998 ± 0.0002 | 0.9545 ± 0.0551 | 0.0080 ± 0.0034 | 0.0074 ± 0.0033 | 0.791 |
| enmascarado ingenuo (solo positivas) | 4,901 | 1,688 | 0.9975 ± 0.0016 | 0.9956 ± 0.0026 | 0.9948 ± 0.0033 | 0.9948 ± 0.0033 | 0.9995 ± 0.0005 | 0.9591 ± 0.0548 | 0.0131 ± 0.0056 | 0.0115 ± 0.0032 | 0.781 |
| sin copias sin foto | 4,901 | 0 | 0.9722 ± 0.0091 | 0.9504 ± 0.0152 | 0.9349 ± 0.0251 | 0.9349 ± 0.0251 | 0.9713 ± 0.0095 | 0.9623 ± 0.0471 | 0.0627 ± 0.0115 | 0.0280 ± 0.0070 | 0.838 |
| con `same_dominio` | 4,901 | 896 | 0.9706 ± 0.0093 | 0.9483 ± 0.0129 | 0.9428 ± 0.0201 | 0.9428 ± 0.0201 | 0.9793 ± 0.0076 | 0.9602 ± 0.0439 | 0.0624 ± 0.0089 | 0.0286 ± 0.0022 | 0.895 |
| rangos crudos del mismo proveedor | 4,901 | 896 | 0.9675 ± 0.0094 | 0.9424 ± 0.0150 | 0.9303 ± 0.0219 | 0.9303 ± 0.0219 | 0.9732 ± 0.0085 | 0.9585 ± 0.0515 | 0.0683 ± 0.0108 | 0.0296 ± 0.0080 | 0.861 |
| sin restricciones de monotonía | 4,901 | 896 | 0.9706 ± 0.0101 | 0.9479 ± 0.0165 | 0.9351 ± 0.0281 | 0.9351 ± 0.0281 | 0.9752 ± 0.0091 | 0.9470 ± 0.0494 | 0.0631 ± 0.0125 | 0.0266 ± 0.0076 | 0.864 |
| sin etiquetas del juez | 4,785 | 879 | 0.9680 ± 0.0091 | 0.9421 ± 0.0149 | 0.9339 ± 0.0233 | 0.9339 ± 0.0233 | 0.9754 ± 0.0088 | 0.9350 ± 0.0875 | 0.0675 ± 0.0117 | 0.0292 ± 0.0126 | — |

«Duros» = sin los negativos claros (b), que son separables por construcción. Brier y ECE sobre probabilidades calibradas por validación cruzada (isotónica ajustada en los otros 4 folds), con la mezcla de clases de las etiquetas (π_L).

| métrica (ps1) | media ± sd |
|---|---|
| precisión @ recall 0.90 | 0.7643 ± 0.0537 |
| FPR @ recall 0.90 | 0.1223 ± 0.0291 |
| precisión @ recall 0.95 | 0.7224 ± 0.0567 |
| FPR @ recall 0.95 | 0.1604 ± 0.0353 |
| precisión @ recall 0.90 (duros) | 0.7643 ± 0.0537 |
| FPR @ recall 0.90 (duros) | 0.2162 ± 0.0382 |
| precisión @ recall 0.95 (duros) | 0.7224 ± 0.0567 |
| FPR @ recall 0.95 (duros) | 0.2848 ± 0.0508 |

La precisión depende de la mezcla de clases de las etiquetas (30 % positivas); el FPR no.

Enmascarado de ps1: patrón (ninguno / título / pHash / ambos) en positivas `{"none": 0.022, "title": 0.48, "phash": 0.415, "both": 0.083}` y en negativas `{"none": 0.142, "title": 0.396, "phash": 0.393, "both": 0.069}` (se igualan dentro de cada estrato con/sin foto); filas con título enmascarado 2,424, con pHash enmascarado 2,318.

## 4. Calibración

π_L (positivas en las etiquetas) = 0.3044. Brier OOF 0.0728, ECE OOF 0.0136 (isotónica con validación cruzada). Nudos de la isotónica final: 60.

### 4.1 Tabla de fiabilidad (OOF, escala π_L)

**todas**

| tramo de p | n | p media | tasa de positivas | |dif.| |
|---|---|---|---|---|
| [0.0, 0.1) | 2,691 | 0.013 | 0.012 | 0.001 |
| [0.1, 0.2) | 159 | 0.164 | 0.182 | 0.019 |
| [0.2, 0.3) | 130 | 0.239 | 0.292 | 0.053 |
| [0.3, 0.4) | 158 | 0.361 | 0.354 | 0.006 |
| [0.4, 0.5) | 309 | 0.437 | 0.482 | 0.045 |
| [0.5, 0.6) | 272 | 0.529 | 0.474 | 0.054 |
| [0.6, 0.7) | 65 | 0.609 | 0.492 | 0.117 |
| [0.7, 0.8) | 169 | 0.744 | 0.787 | 0.043 |
| [0.8, 0.9) | 294 | 0.854 | 0.878 | 0.023 |
| [0.9, 1.0] | 654 | 0.976 | 0.972 | 0.003 |

**con foto**

| tramo de p | n | p media | tasa de positivas | |dif.| |
|---|---|---|---|---|
| [0.0, 0.1) | 2,365 | 0.009 | 0.013 | 0.004 |
| [0.1, 0.2) | 82 | 0.163 | 0.354 | 0.191 |
| [0.2, 0.3) | 92 | 0.240 | 0.413 | 0.173 |
| [0.3, 0.4) | 114 | 0.364 | 0.491 | 0.127 |
| [0.4, 0.5) | 247 | 0.436 | 0.579 | 0.143 |
| [0.5, 0.6) | 192 | 0.532 | 0.661 | 0.129 |
| [0.6, 0.7) | 43 | 0.609 | 0.651 | 0.042 |
| [0.7, 0.8) | 153 | 0.744 | 0.830 | 0.086 |
| [0.8, 0.9) | 276 | 0.855 | 0.895 | 0.040 |
| [0.9, 1.0] | 653 | 0.976 | 0.972 | 0.003 |

**sin foto**

| tramo de p | n | p media | tasa de positivas | |dif.| |
|---|---|---|---|---|
| [0.0, 0.1) | 326 | 0.046 | 0.003 | 0.043 |
| [0.1, 0.2) | 77 | 0.165 | 0.000 | 0.165 |
| [0.2, 0.3) | 38 | 0.237 | 0.000 | 0.237 |
| [0.3, 0.4) | 44 | 0.352 | 0.000 | 0.352 |
| [0.4, 0.5) | 62 | 0.439 | 0.097 | 0.343 |
| [0.5, 0.6) | 80 | 0.520 | 0.025 | 0.495 |
| [0.6, 0.7) | 22 | 0.608 | 0.182 | 0.426 |
| [0.7, 0.8) | 16 | 0.742 | 0.375 | 0.367 |
| [0.8, 0.9) | 18 | 0.840 | 0.611 | 0.229 |
| [0.9, 1.0] | 1 | 0.904 | 1.000 | 0.096 |

**con foto, llevado al prior de las etiquetas de su estrato (π = 0.3465; ECE 0.0232)**

| tramo de p | n | p media | tasa de positivas | |dif.| |
|---|---|---|---|---|
| [0.0, 0.1) | 2,346 | 0.010 | 0.013 | 0.003 |
| [0.1, 0.2) | 74 | 0.162 | 0.324 | 0.162 |
| [0.2, 0.3) | 98 | 0.249 | 0.367 | 0.118 |
| [0.3, 0.4) | 45 | 0.337 | 0.267 | 0.070 |
| [0.4, 0.5) | 268 | 0.455 | 0.575 | 0.120 |
| [0.5, 0.6) | 207 | 0.548 | 0.628 | 0.080 |
| [0.6, 0.7) | 97 | 0.637 | 0.680 | 0.044 |
| [0.7, 0.8) | 118 | 0.768 | 0.847 | 0.079 |
| [0.8, 0.9) | 220 | 0.854 | 0.855 | 0.000 |
| [0.9, 1.0] | 744 | 0.971 | 0.969 | 0.002 |

**sin foto, llevado al prior de las etiquetas de su estrato (π = 0.0453; ECE 0.0258)**

| tramo de p | n | p media | tasa de positivas | |dif.| |
|---|---|---|---|---|
| [0.0, 0.1) | 572 | 0.025 | 0.014 | 0.011 |
| [0.1, 0.2) | 77 | 0.119 | 0.065 | 0.054 |
| [0.2, 0.3) | 16 | 0.239 | 0.375 | 0.136 |
| [0.3, 0.4) | 13 | 0.341 | 0.538 | 0.197 |
| [0.4, 0.5) | 5 | 0.433 | 0.800 | 0.367 |
| [0.5, 0.6) | 1 | 0.506 | 1.000 | 0.494 |
| [0.6, 0.7) | 0 | — | — | — |
| [0.7, 0.8) | 0 | — | — | — |
| [0.8, 0.9) | 0 | — | — | — |
| [0.9, 1.0] | 0 | — | — | — |

### 4.2 Prior de la población puntuada (pares candidatos entre proveedores)

| estrato | pares | EM (Saerens) | MPE (cola alta) | ancla de reglas | pares ACCEPT por reglas | π_T usado | método |
|---|---|---|---|---|---|---|---|
| visual | 443,547 | 0.01090 | 0.03073 | 0.02052 | 9,101 | 0.02052 | rules_anchor |
| no_visual | 257,998 | 0.00000 | 0.01684 | 0.00876 | 2,259 | 0.00876 | rules_anchor |

## 5. Bandas (escala π_T) evaluadas fuera de fold

ACCEPT si p ≥ **0.9000** (arranca en 0.90 y sube hasta FPR ≤ 0.01 en negativos duros: FPR duros 0.0005, FPR todos 0.0003, recall 0.2480). REJECT nominal si p < **0.05**; REJECT por FNR si p < **0.00378** (el mayor umbral que deja ≤ 2% de las positivas debajo).

**rechazo nominal p < 0.05** — recall en ACCEPT 0.2480; FNR (positivas en REJECT) 0.2547; FPR en ACCEPT 0.0003 (duros 0.0005); negativas en REJECT 0.9642.

| fuente | n | ACCEPT | GRAY | REJECT |
|---|---|---|---|---|
| neg_clear | 1,492 | 0 | 0 | 1,492 |
| neg_judge | 83 | 1 | 16 | 66 |
| neg_same_cat | 1,834 | 0 | 105 | 1,729 |
| pos_judge | 40 | 7 | 23 | 10 |
| pos_phash | 743 | 351 | 304 | 88 |
| pos_title | 840 | 83 | 474 | 283 |

**rechazo por FNR p < 0.00378** — recall en ACCEPT 0.2480; FNR (positivas en REJECT) 0.0194; FPR en ACCEPT 0.0003 (duros 0.0005); negativas en REJECT 0.7724.

| fuente | n | ACCEPT | GRAY | REJECT |
|---|---|---|---|---|
| neg_clear | 1,492 | 0 | 0 | 1,492 |
| neg_judge | 83 | 1 | 64 | 18 |
| neg_same_cat | 1,834 | 0 | 711 | 1,123 |
| pos_judge | 40 | 7 | 33 | 0 |
| pos_phash | 743 | 351 | 372 | 20 |
| pos_title | 840 | 83 | 748 | 9 |

Cuantiles de p (π_T, fuera de fold) por fuente principal:

| fuente | n | q05 | q10 | q25 | q50 | q75 | q90 |
|---|---|---|---|---|---|---|---|
| neg_clear | 1,492 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 0.0000 |
| neg_judge | 83 | 0.0012 | 0.0013 | 0.0044 | 0.0167 | 0.0320 | 0.1685 |
| neg_same_cat | 1,834 | 0.0000 | 0.0000 | 0.0003 | 0.0019 | 0.0143 | 0.0367 |
| pos_judge | 40 | 0.0149 | 0.0188 | 0.0489 | 0.1129 | 0.4227 | 0.9031 |
| pos_phash | 739 | 0.0203 | 0.0445 | 0.2788 | 0.7034 | 0.9065 | 0.9313 |
| pos_title | 713 | 0.0143 | 0.0270 | 0.0364 | 0.1044 | 0.2381 | 0.3964 |

## 6. Importancia de las features (ganancia normalizada)

| feature | modelo final | media de los 5 folds |
|---|---|---|
| visual_cos | 0.5256 | 0.5183 |
| visual_max_img | 0.1845 | 0.1823 |
| title_cos_bge | 0.0747 | 0.0725 |
| n_lanes | 0.0509 | 0.0567 |
| price_ratio | 0.0427 | 0.0326 |
| volume_ratio | 0.0269 | 0.0281 |
| rank_title | 0.0257 | 0.0272 |
| token_jaccard | 0.0160 | 0.0158 |
| log_price_ratio | 0.0118 | 0.0235 |
| title_cos_minilm | 0.0102 | 0.0112 |
| rank_visual | 0.0086 | 0.0114 |
| phash_min_hamming | 0.0079 | 0.0078 |
| mutual_visual | 0.0069 | 0.0044 |
| weight_ratio | 0.0043 | 0.0047 |
| has_visual | 0.0030 | 0.0032 |
| mutual_title | 0.0002 | 0.0003 |
| title_core_equal | 0.0000 | 0.0000 |
| both_have_image | 0.0000 | 0.0000 |

## 7. Control semi-independiente con el juez (pj-v2, qwen3:8b, pares entre proveedores)

Pares con veredicto pj-v2: 280.

**modelo sin etiquetas del juez (independiente del juez)** — SAME/VARIANT frente a DIFFERENT_MODEL: n = 170 (39 mismos), ROC-AUC 0.865 (con foto 0.900, sin foto 0.899), acuerdo con p ≥ 0.5: 0.818.

| relación del juez | n | p media | p mediana | p ≥ 0.5 |
|---|---|---|---|---|
| SAME | 25 | 0.3060 | 0.1352 | 5 |
| VARIANT | 14 | 0.5975 | 0.4641 | 6 |
| DIFFERENT_MODEL | 131 | 0.0976 | 0.0250 | 3 |
| DIFFERENT | 87 | 0.0500 | 0.0092 | 1 |
| UNSURE | 23 | 0.0768 | 0.0286 | 0 |

**modelo ps1 (vio 123 de estas etiquetas)** — SAME/VARIANT frente a DIFFERENT_MODEL: n = 170 (39 mismos), ROC-AUC 0.877 (con foto 0.921, sin foto 0.934), acuerdo con p ≥ 0.5: 0.829.

| relación del juez | n | p media | p mediana | p ≥ 0.5 |
|---|---|---|---|---|
| SAME | 25 | 0.2456 | 0.0811 | 5 |
| VARIANT | 14 | 0.4873 | 0.5276 | 7 |
| DIFFERENT_MODEL | 131 | 0.0536 | 0.0130 | 2 |
| DIFFERENT | 87 | 0.0250 | 0.0045 | 0 |
| UNSURE | 23 | 0.0358 | 0.0161 | 0 |

ps1 fuera de fold sobre las 123 filas con etiqueta del juez (40 positivas): ROC-AUC 0.855; p media 0.2895 en positivas y 0.0615 en negativas.

## 8. Pares candidatos entre proveedores: `pair_scores` (ps1) frente a las bandas `BANDS_V1` (cv2.1)

Pares puntuados: 701,545; con decisión en `cv2.1`: 701,545. Suma de p = 8,072.8 (con foto 7,023.7, sin foto 1,049.0).

**bandas nominales (ACCEPT ≥ 0.90, REJECT < 0.05)** — filas: banda inicial de `cv2.1` (reglas, antes del juez); columnas: banda del scorer.

| BANDS_V1 \ ps1 | ACCEPT | GRAY | REJECT | total |
|---|---|---|---|---|
| ACCEPT | 1,474 | 5,884 | 4,002 | 11,360 |
| GRAY | 133 | 14,255 | 145,323 | 159,711 |
| REJECT | 0 | 390 | 530,084 | 530,474 |
| total | 1,607 | 20,529 | 679,409 | 701,545 |

**bandas con rechazo por FNR (ACCEPT ≥ 0.90, REJECT < 0.00378)** — filas: banda inicial de `cv2.1` (reglas, antes del juez); columnas: banda del scorer.

| BANDS_V1 \ ps1 | ACCEPT | GRAY | REJECT | total |
|---|---|---|---|---|
| ACCEPT | 1,474 | 9,332 | 554 | 11,360 |
| GRAY | 133 | 74,681 | 84,897 | 159,711 |
| REJECT | 0 | 68,057 | 462,417 | 530,474 |
| total | 1,607 | 152,070 | 547,868 | 701,545 |

ACCEPT por reglas (banda inicial) según el motivo y la banda de ps1:

| motivo | pares | ps1 ACCEPT | ps1 GRAY (nominal) | ps1 REJECT (p<0.05) | ps1 REJECT (p<0.0038) | p mediana |
|---|---|---|---|---|---|---|
| PHASH | 855 | 396 | 390 | 69 | 10 | 0.7446 |
| TEXT_ONLY | 1,246 | 0 | 531 | 715 | 47 | 0.0282 |
| TITLE_EXACT | 1,855 | 196 | 1,124 | 535 | 23 | 0.1016 |
| VISUAL_HIGH | 2,791 | 803 | 1,980 | 8 | 0 | 0.7446 |
| VISUAL_JACCARD | 28 | 1 | 16 | 11 | 1 | 0.1198 |
| VISUAL_TITLE | 4,585 | 78 | 1,843 | 2,664 | 473 | 0.0373 |

## 9. La zona gris de `cv2.1` (159,617 pares GRAY tras el juez) bajo las bandas calibradas

| motivo | pares GRAY | → ACCEPT | → REJECT (p<0.05) | siguen GRAY (nominal) | → REJECT (p<0.0038) | siguen GRAY (FNR) | Σ p (duplicados esperados) | p mediana |
|---|---|---|---|---|---|---|---|---|
| todas | 159,617 | 133 | 145,247 | 14,237 | 84,880 | 74,604 | 3,845.8163 | 0.0035 |
| GRAY_NO_VISUAL | 20,732 | 0 | 19,362 | 1,370 | 4,348 | 16,384 | 306.7584 | 0.0130 |
| GRAY_VISUAL | 138,739 | 133 | 125,745 | 12,861 | 80,483 | 58,123 | 3,537.0206 | 0.0035 |
| JUDGE_UNSURE | 21 | 0 | 20 | 1 | 3 | 18 | 0.3313 | 0.0161 |
| JUDGE_WEAK_DIFFERENT | 125 | 0 | 120 | 5 | 46 | 79 | 1.7061 | 0.0073 |

Duplicados esperados que se perderían al rechazar: nominal Σ p = 1,317.3; con el umbral por FNR Σ p = 217.8.

| zona gris | pares |
|---|---|
| BANDS_V1 inicial (sin juez, `cv2.1` band_initial) | 159,711 |
| `cv2.1` tras el juez | 159,617 |
| ps1 solo, bandas nominales (todos los pares) | 20,529 |
| ps1 solo, rechazo por FNR (todos los pares) | 152,070 |
| propuesta: reglas + ps1 solo sobre los GRAY, nominal | 14,237 |
| propuesta: reglas + ps1 solo sobre los GRAY, rechazo por FNR | 74,604 |

Sensibilidad al prior (mismos umbrales, pares GRAY de la tabla anterior):

| prior | → ACCEPT | → REJECT (p<0.05) | → REJECT (p<0.0038) | Σ p |
|---|---|---|---|---|
| π_T × 0.5 | 0 | 150,132 | 97,197 | 2,192.8 |
| π_T × 1.0 | 133 | 145,247 | 84,880 | 3,845.8 |
| π_T × 2.0 | 133 | 126,416 | 28,373 | 6,628.1 |
| π_T = em | 0 | 150,150 | 109,185 | 2,138.7 |
| π_T = mpe | 133 | 134,228 | 32,672 | 5,417.9 |

Pares con veredicto del juez en `cv2.1` (240): p de ps1 por relación.

| relación | n | p media | p mediana | ps1 ACCEPT | ps1 REJECT (p<0.05) | ps1 REJECT (p<0.0038) |
|---|---|---|---|---|---|---|
| DIFFERENT | 83 | 0.0121 | 0.0045 | 0 | 79 | 37 |
| DIFFERENT_MODEL | 120 | 0.0273 | 0.0130 | 0 | 109 | 26 |
| SAME | 12 | 0.0417 | 0.0282 | 0 | 7 | 0 |
| UNSURE | 21 | 0.0158 | 0.0161 | 0 | 20 | 3 |
| VARIANT | 4 | 0.2584 | 0.1350 | 0 | 1 | 0 |

## 10. Ejemplos (muestra reproducible: orden por md5 del par)

**GRAY de `cv2.1` → ACCEPT (p ≥ 0.90)**

| pid A (prov.) | título A | pid B (prov.) | título B | visual | MiniLM | bge | pHash | precio | motivo cv2.1 | p ps1 |
|---|---|---|---|---|---|---|---|---|---|---|
| 2073639 (668029) | timbre con cámara wifi inalámbrico | 2135292 (21996) | timbre inteligente inalámbrico con cámar | 0.942 | 0.817 | 0.809 | 24 | 0.707 | GRAY_VISUAL | 0.922 |
| 30388 (4454) | estufa eléctrica 2 puestos 5 niveles | 1205371 (306565) | cocina eléctrica 2 puesto | 0.951 | 0.660 | 0.833 | 22 | 0.998 | GRAY_VISUAL | 0.922 |
| 1492386 (142287) | montale starry night | 1953236 (6385) | perfume motale starry nights | 0.953 | 0.686 | 0.746 | 28 | 0.782 | GRAY_VISUAL | 0.922 |
| 2075149 (298547) | combo tapete de cocina x2 | 2152095 (232067) | tapete x 2 absorvente y antideslizante | 0.937 | 0.650 | 0.690 | 16 | 0.859 | GRAY_VISUAL | 0.922 |
| 225892 (13704) | kit de marcadores de 48 rotuladores | 461084 (4173) | kit de marcadores doble punta set de 48u | 0.948 | 0.860 | 0.798 | 12 | 0.623 | GRAY_VISUAL | 0.922 |
| 1793901 (58998) | organizador para baño 2 niveles inodoro | 1965635 (671538) | repisa organizador de baño multifunción | 0.948 | 0.774 | 0.720 | 14 | 0.962 | GRAY_VISUAL | 0.922 |
| 1723716 (12108) | set utensilios asados parrilero acero in | 1860796 (35040) | set de asados | 0.932 | 0.431 | 0.689 | 6 | 0.619 | GRAY_VISUAL | 0.922 |
| 435243 (13704) | organizador de ropa y zapatos armario | 2119404 (176882) | armario esqueleto 3 secciones | 0.944 | 0.454 | 0.556 | 6 | 0.998 | GRAY_VISUAL | 0.922 |
| 1510929 (101456) | watch onn google tv | 2164936 (796149) | watch on android smart tv full hd 8gb | 0.901 | 0.586 | 0.685 | 14 | 0.778 | GRAY_VISUAL | 0.922 |
| 2099859 (204867) | kit parrillero x 18 piezas acero asados | 2150417 (73779) | juego utensilios bbq 18 pz | 0.948 | 0.506 | 0.653 | 12 | 0.919 | GRAY_VISUAL | 0.922 |

**GRAY de `cv2.1` → REJECT también con el umbral estricto (p < 0.0038), los de mayor `fused`**

| pid A (prov.) | título A | pid B (prov.) | título B | visual | MiniLM | bge | pHash | precio | motivo cv2.1 | p ps1 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1375558 (55716) | cat caucho | 2144781 (233898) | pestañina cat | — | 0.950 | 0.551 | — | 0.257 | JUDGE_WEAK_DIFFERENT | 0.001 |
| 1573560 (93931) | batidora | 1889870 (21586) | rallador | — | 0.950 | 0.541 | — | 0.429 | JUDGE_WEAK_DIFFERENT | 0.001 |
| 72712 (5935) | lámpara luz led | 1564784 (42478) | lámpara uv estelirizadora | — | 0.949 | 0.639 | — | 0.350 | JUDGE_WEAK_DIFFERENT | 0.001 |
| 538997 (125749) | deportivo amparo | 1352842 (351360) | enterizo deportivo | — | 0.949 | 0.599 | — | 0.800 | JUDGE_WEAK_DIFFERENT | 0.001 |
| 1767426 (81860) | deportivo mat unixes | 2003982 (248897) | deportivo velez | — | 0.949 | 0.567 | — | 0.823 | GRAY_NO_VISUAL | 0.001 |
| 1731326 (99516) | deportivo tache | 2003982 (248897) | deportivo velez | — | 0.949 | 0.608 | — | 0.722 | GRAY_NO_VISUAL | 0.002 |
| 110287 (10929) | dispensador recargable agua botellon | 912888 (218558) | dispensador de agua táctil | — | 0.948 | 0.740 | — | 0.288 | GRAY_NO_VISUAL | 0.002 |
| 1513827 (45331) | asiento silla masajeador para carro | 1774305 (469966) | silla de bebe para carro | — | 0.948 | 0.730 | — | 0.356 | GRAY_NO_VISUAL | 0.002 |
| 1583826 (366531) | cepillo secador redondo | 2074297 (668649) | cepillo alisador aguacate | — | 0.948 | 0.642 | — | 0.271 | GRAY_NO_VISUAL | 0.001 |
| 277793 (35004) | saca corchos eléctrico | 1993973 (13352) | lonchera eléctrica | — | 0.948 | 0.656 | — | 0.557 | GRAY_NO_VISUAL | 0.002 |

**ACCEPT por reglas (banda inicial) que ps1 deja en REJECT nominal (p < 0.05)**

| pid A (prov.) | título A | pid B (prov.) | título B | visual | MiniLM | bge | pHash | precio | motivo cv2.1 | p ps1 |
|---|---|---|---|---|---|---|---|---|---|---|
| 1926328 (648004) | adidas samba blanco negro | 1989060 (34669) | adidas samba colores dama | 0.812 | 0.897 | 0.806 | 22 | 0.338 | VISUAL_TITLE | 0.009 |
| 429654 (12108) | piano organeta pollito animales musical | 1825038 (8705) | piano musical diseño de osos y animales | 0.862 | 0.871 | 0.692 | 20 | 0.501 | VISUAL_TITLE | 0.017 |
| 1847154 (3839) | juego de cuchillos | 1962176 (37358) | juego de cuchillos antiadherentes | 0.890 | 0.939 | 0.809 | 24 | 0.429 | VISUAL_TITLE | 0.030 |
| 1872622 (73779) | morral 2533 | 1953514 (376846) | morral 219 | 0.815 | 0.910 | 0.627 | 30 | 0.985 | VISUAL_TITLE | 0.009 |
| 1790099 (116787) | picador de verduras | 2114491 (277515) | rallador de verduras | — | 0.981 | 0.773 | — | 0.293 | TEXT_ONLY | 0.004 |
| 369495 (13544) | filtro de agua para grifo 3 piezas | 2000800 (106656) | filtro purificador de agua para grifo | — | 0.851 | 0.805 | — | 0.431 | TEXT_ONLY | 0.013 |
| 311386 (65024) | ralph lauren | 1900579 (622983) | ralph lauren | — | 1.000 | 1.000 | — | 0.445 | TITLE_EXACT | 0.028 |
| 590628 (29640) | organizador de cubiertos | 1883512 (172923) | organizador de cubiertos | — | 1.000 | 1.000 | — | 0.489 | TITLE_EXACT | 0.028 |
| 1669717 (144205) | cafetera expreso 6 tazas | 1807349 (35040) | cafetera italiana 6 tazas | 0.825 | 0.871 | 0.868 | 28 | 0.624 | VISUAL_TITLE | 0.028 |
| 1057820 (274620) | organizador esquinero de baño | 2140220 (74080) | organizador esquinero de baño 5 piezas | 0.830 | 0.812 | 0.877 | 22 | 0.933 | TITLE_EXACT | 0.037 |

## 11. Clústeres candidatos a ganador (PRODUCT de `cv2.1` con ≤ 2 proveedores)

| concepto | valor |
|---|---|
| clústeres PRODUCT con ≤ 2 proveedores | 20,815 |
| … con pares GRAY pendientes que añadirían un proveedor | 13,974 |
| pares pendientes (clúster, par) | 243,616 |
| clústeres con ≥ 1 par pendiente que ps1 acepta (p ≥ 0.90) | 151 |
| clústeres con TODOS sus pendientes en REJECT nominal (p < 0.05) | 9,035 |
| clústeres con TODOS sus pendientes en REJECT por FNR (p < 0.0038) | 1,703 |
| Σ p sobre pendientes (proveedores extra esperados, ingenuo) | 5,356.2 |
| Σ por proveedor nuevo de 1 − Π(1 − p) (sin contar dos veces un proveedor) | 5,175.2 |
| clústeres con E[extra] ≥ 0.5 (dedup) | 2,652 |
| clústeres con E[extra] ≥ 1 (dedup) | 1,456 |
| clústeres con n_proveedores + E[extra] ≥ 3 | 934 |
| clústeres con P(ningún proveedor extra) ≥ 0.9 (independencia) | 7,575 |
| clústeres con P(ningún proveedor extra) < 0.5 | 2,191 |

E[proveedores extra] (dedup) en los 13,974 clústeres con pendientes: mediana 0.084, p75 0.328, p90 1.033, p99 3.818, máximo 10.31. Los 6,841 clústeres sin pendientes tienen E = 0.

| E[extra] (dedup) | clústeres |
|---|---|
| [0, 0.01] | 2,054 |
| (0.01, 0.05] | 3,482 |
| (0.05, 0.1] | 1,936 |
| (0.1, 0.25] | 2,368 |
| (0.25, 0.5] | 1,482 |
| (0.5, 1] | 1,196 |
| (1, 2] | 843 |
| > 2 | 613 |

| proveedores del clúster | clústeres con pendientes | Σ E[extra] | E media | P(ninguno) media |
|---|---|---|---|---|
| 1 | 12,120 | 3,085.180 | 0.255 | 0.830 |
| 2 | 1,854 | 2,090.032 | 1.127 | 0.505 |

