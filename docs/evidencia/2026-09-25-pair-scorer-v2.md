# Evidencia — Decider v2: scorer por pares calibrado (`ps1`)

- Fecha: 2026-09-25 03:26–04:30 (hora local). Agente: `agente-scorer`. Rama `feat/pair-scorer-v2`
  (worktree `../mse-wt-scorer`, base `desarrollo@0f475d8`). Solo CPU (la GPU la usa la extracción de conceptos).
- BD: `mse_dev` (`localhost:5434`). Pares: `candidate_pairs` build `rv2.1` (746,806; 701,545 entre proveedores).
  Clustering de referencia: `cv2.1` (`pair_decisions`, `clusters_v2`, `cluster_membership_v2`).
- Diseño y cómo re-ejecutar: [`docs/pair-scorer-v2.md`](../pair-scorer-v2.md). Hallazgos H-160…H-169 y decisiones
  (propuestas) D-140…D-146 en `docs/bitacora/`.
- **Procedencia de las cifras:** todas salen de `py scripts/pair_scorer_report.py --version ps1 --build cv2.1` →
  [`pair-scorer/tablas-ps1.md`](pair-scorer/tablas-ps1.md) (lee el manifiesto
  [`pair-scorer/manifest-ps1.json`](pair-scorer/manifest-ps1.json) que escribe `train_pair_scorer`, y hace SQL de
  solo lectura), de [`pair-scorer/analisis-ps1.json`](pair-scorer/analisis-ps1.json), del resumen
  [`pair-scorer/score-ps1.json`](pair-scorer/score-ps1.json) y de los logs `pair-scorer/run-*.txt`. Las pocas cifras
  derivadas a mano (horas de GPU) dicen de dónde salen.

## 0. Comandos y tiempos

| paso | comando | tiempo |
|---|---|---|
| migración | `py manage.py migrate saturation_engine 0018` (`0018_pair_scores`, depende de `0017_merge_0015_0016`) | < 1 s |
| entrenamiento | `py manage.py train_pair_scorer --version ps1` (8 variantes × 5 folds + modelo final + calibración + priors) | 24.8 s de reloj (12.6 s de entrenamiento) |
| puntuación | `py manage.py score_candidate_pairs --version ps1 --summary-json docs/evidencia/pair-scorer/score-ps1.json` | 19.0 s (COPY de 701,545 filas: ≈ 10 s) |
| reporte | `py scripts/pair_scorer_report.py --version ps1 --build cv2.1` | ≈ 15 s |
| tests | `py -m pytest -q tests/` | 727 passed (22 puros + 2 de BD nuevos) |

Re-ejecutar `train_pair_scorer --force` y `score_candidate_pairs` da los mismos números (determinista: semilla 42; la
segunda puntuación reemplazó las 701,545 filas de `ps1` y la suma de p siguió en 8,072.8).

## 1. Etiquetas (`tablas-ps1.md` §1)

**4,901 etiquetas = 1,492 positivas + 3,409 negativas**, todas sobre pares de `candidate_pairs` (el scorer solo ve esos).

| fuente | definición | filas |
|---|---|---|
| `pos_phash` (a) | pHash ≤ 2 entre proveedores tras quitar fotos genéricas y de fondo plano (`free_positive_pairs(max_hamming=2)`: 747 pares, 4 fuera de `candidate_pairs`) | 743 |
| `pos_title` (b) | `title_core` idéntico entre proveedores y visual ≥ 0.70 (1,955 pares con `title_core` igual; 1,013 sin visual quedan fuera) | 840 |
| `pos_judge` (c) | último veredicto de confianza (qwen3:8b; pj-v1/pjl-v1/pj-v2) SAME/VARIANT con confianza ≥ 0.7 | 40 |
| `pos_human` (d) | `pair_labels` HUMAN SAME/VARIANT | 0 (tabla vacía) |
| `neg_same_cat` (a) | mismo proveedor, `title_core` distinto, categorías Dropi disjuntas (sin las genéricas); 4,471 → 132 excluidos por misma foto → 4,339 → tope 200 por proveedor | 1,834 (222 proveedores) |
| `neg_clear` (b) | entre proveedores, visual < 0.60 y MiniLM < 0.50 (11,178 disponibles), tope = nº de positivas | 1,492 |
| `neg_judge` (c) | último veredicto pj-v2 DIFFERENT_MODEL, confianza ≥ 0.8 y conflicto concreto | 83 |
| `neg_human` (d) | `pair_labels` HUMAN DIFFERENT | 0 |

- Solapes: 120 pares son `pos_phash` y `pos_title` a la vez; 7 pares del juez también son `pos_title`/`pos_phash`.
- Conflictos descartados: 2 (`pos_title` + `neg_judge`: título idéntico que el juez llama «otro modelo»).
- Un proveedor (192984) aportaba 2,507 de los 4,339 negativos (a): sin tope sería la mitad de los negativos duros (H-163).
- Sesgos de las fuentes (`tablas-ps1.md` §1, «Sesgos de cada fuente»): tienen foto el 98.8 % de `pos_phash` y el 100 % de
  `pos_title`, frente al 67.6 % de `neg_same_cat` y el 63.2 % de todos los pares entre proveedores; solo **31 positivas
  no tienen foto** (H-164). «Volumen igual» aparece en el 8.8 % de `neg_same_cat` frente al 1.3 % de `pos_title`
  (proveedores que repiten una caja, H-162). El concepto está en ambos lados en el 56.5 % de `pos_title` y el 3.3 % de
  `neg_same_cat` (H-165).

## 2. Features (`psf-v1`) y anti-fuga

Features del modelo `ps1` (18): `visual_cos`, `visual_max_img`, `title_cos_minilm`, `title_cos_bge`, `token_jaccard`,
`title_core_equal`, `price_ratio`, `log_price_ratio` (= |log pa/pb|), `phash_min_hamming`, `mutual_visual`,
`mutual_title`, `rank_visual`, `rank_title`, `n_lanes` (carriles kNN), `has_visual`, `both_have_image`,
`weight_ratio`, `volume_ratio`. Faltante = NaN, nunca 0/1 (precio < 1,000 COP = marcador → NaN; peso/volumen
marcador ya es NULL por la higiene). `same_dominio` se calcula pero **no entra** en `ps1` (H-165).

Anti-fuga (D-141):

1. **Grupos enmascarados.** Título = {`title_cos_minilm`, `title_cos_bge`, `token_jaccard`, `title_core_equal`,
   `rank_title`, `mutual_title`, `n_lanes`} para las filas `pos_title`; pHash = {`phash_min_hamming`} para las filas
   `pos_phash`. `n_lanes` cuenta solo los tres carriles kNN: contar `title_core_exact` y `phash` lo ponía en los dos
   grupos y su ausencia marcaba a las positivas.
2. **Enmascarado balanceado por patrón.** Cada negativa recibe un patrón (ninguno / título / pHash / ambos) sacado sin
   reemplazo de los patrones de las positivas de su estrato con/sin foto; así P(patrón | y, foto) no depende de y. Con
   foto, positivas y negativas quedan igual; en total: positivas {ninguno 0.022, título 0.480, pHash 0.415, ambos
   0.083}, negativas {0.142, 0.396, 0.393, 0.069} (la diferencia viene del estrato sin foto, donde 22 de las 31
   positivas son del juez y no se enmascaran).
3. **Rangos «como si fuera entre proveedores»** para los 45,261 pares del mismo proveedor: el rango guardado viene de la
   lista del propio proveedor (k = 10; presente en 0.368, media 3.94, máximo 10); el recalculado es la posición que el
   par tendría entre los vecinos de otros proveedores (k = 50; presente en 0.416, media 4.09, máximo 50). Para los pares
   entre proveedores el recálculo coincide al 100 % con lo guardado.
4. **Pesos balanceados dentro de cada estrato con/sin foto** y **copias sin foto** (visual, pHash, peso y volumen a
   NaN; `has_visual` = 0) del 50 % de las filas de cada clase que conservan el título: 896 copias. Nunca entran en las
   métricas.
5. **Monotonía** (+1 visual, título, Jaccard, `title_core_equal`, precio, peso, volumen, mutuos; −1 pHash y rangos).

## 3. Validación cruzada (`tablas-ps1.md` §2–§3)

GroupKFold (5) sobre las **componentes conexas del grafo de pares etiquetados** (todo par que comparte un producto,
directa o indirectamente, cae en el mismo fold): 5,731 productos, **0 productos en más de un fold**, folds de 980–981
filas (269–358 positivas). LightGBM: 300 árboles, 15 hojas, `min_child_samples` 50, `learning_rate` 0.05,
submuestreo 0.8.

| variante | ROC-AUC | ROC-AUC duros | PR-AUC | AUC con foto | AUC sin foto | Brier | ECE | AUC OOF etiquetas del juez |
|---|---|---|---|---|---|---|---|---|
| **ps1** | **0.9630 ± 0.0101** | **0.9344 ± 0.0158** | 0.9225 ± 0.0255 | 0.9713 ± 0.0097 | 0.9561 ± 0.0543 | 0.0728 ± 0.0111 | 0.0291 ± 0.0101 | **0.855** |
| sin enmascarar | 0.9987 ± 0.0014 | 0.9978 ± 0.0022 | 0.9975 ± 0.0026 | 0.9998 ± 0.0002 | 0.9545 ± 0.0551 | 0.0080 ± 0.0034 | 0.0074 ± 0.0033 | 0.791 |
| enmascarado ingenuo | 0.9975 ± 0.0016 | 0.9956 ± 0.0026 | 0.9948 ± 0.0033 | 0.9995 ± 0.0005 | 0.9591 ± 0.0548 | 0.0131 ± 0.0056 | 0.0115 ± 0.0032 | 0.781 |
| sin copias sin foto | 0.9722 ± 0.0091 | 0.9504 ± 0.0152 | 0.9349 ± 0.0251 | 0.9713 ± 0.0095 | 0.9623 ± 0.0471 | 0.0627 ± 0.0115 | 0.0280 ± 0.0070 | 0.838 |
| con `same_dominio` | 0.9706 ± 0.0093 | 0.9483 ± 0.0129 | 0.9428 ± 0.0201 | 0.9793 ± 0.0076 | 0.9602 ± 0.0439 | 0.0624 ± 0.0089 | 0.0286 ± 0.0022 | 0.895 |
| rangos crudos del mismo proveedor | 0.9675 ± 0.0094 | 0.9424 ± 0.0150 | 0.9303 ± 0.0219 | 0.9732 ± 0.0085 | 0.9585 ± 0.0515 | 0.0683 ± 0.0108 | 0.0296 ± 0.0080 | 0.861 |
| sin monotonía | 0.9706 ± 0.0101 | 0.9479 ± 0.0165 | 0.9351 ± 0.0281 | 0.9752 ± 0.0091 | 0.9470 ± 0.0494 | 0.0631 ± 0.0125 | 0.0266 ± 0.0076 | 0.864 |
| sin etiquetas del juez | 0.9680 ± 0.0091 | 0.9421 ± 0.0149 | 0.9339 ± 0.0233 | 0.9754 ± 0.0088 | 0.9350 ± 0.0875 | 0.0675 ± 0.0117 | 0.0292 ± 0.0126 | — |

- «Duros» = sin los negativos claros (b). La PR-AUC «dura» es idéntica a la total porque los negativos claros quedan
  por debajo de todas las positivas (p ≈ 0): quitarlos no cambia la precisión en ningún punto de la curva; el FPR sí.
- ps1: precisión @ recall 0.90 = 0.764 ± 0.054 (FPR 0.122 ± 0.029; en duros 0.216 ± 0.038); @ recall 0.95 = 0.722 ±
  0.057 (FPR 0.160 ± 0.035; duros 0.285 ± 0.051). La precisión depende de la mezcla de las etiquetas (30 % positivas).
- **Sin enmascarar, la AUC sube a 0.999 y cae la generalización a las etiquetas del juez (0.791 frente a 0.855).** El
  enmascarado ingenuo es igual de malo (0.9975 / 0.781): el NaN delata a la positiva (H-161). Las variantes que suben la
  AUC con atajos de las fuentes (rangos crudos, `same_dominio`) se explican en H-162/H-165; sin monotonía y sin copias
  la AUC sube 0.008–0.009, un costo aceptado a cambio de extrapolar bien a la zona gris (sin foto, 37 % de los pares).

## 4. Calibración (`tablas-ps1.md` §4)

- Isotónica sobre las puntuaciones fuera de fold (cada bloque encogido hacia la tasa base con 2 pseudo-observaciones;
  60 nudos). Validación cruzada de la calibración (isotónica ajustada en los otros 4 folds): **Brier 0.0728, ECE 0.0136**
  en conjunto (ECE por fold 0.0291 ± 0.0101).
- Tabla de fiabilidad (OOF, mezcla de las etiquetas π_L = 0.3044):

| tramo de p | n | p media | tasa de positivas |
|---|---|---|---|
| [0.0, 0.1) | 2,691 | 0.013 | 0.012 |
| [0.1, 0.2) | 159 | 0.164 | 0.182 |
| [0.2, 0.3) | 130 | 0.239 | 0.292 |
| [0.3, 0.4) | 158 | 0.361 | 0.354 |
| [0.4, 0.5) | 309 | 0.437 | 0.482 |
| [0.5, 0.6) | 272 | 0.529 | 0.474 |
| [0.6, 0.7) | 65 | 0.609 | 0.492 |
| [0.7, 0.8) | 169 | 0.744 | 0.787 |
| [0.8, 0.9) | 294 | 0.854 | 0.878 |
| [0.9, 1.0] | 654 | 0.976 | 0.972 |

- Por estrato, llevando cada uno a su propia mezcla de etiquetas (con foto π = 0.3465, sin foto π = 0.0453), la ECE es
  **0.023 con foto y 0.026 sin foto**: el cociente de verosimilitud aprendido vale en los dos estratos, que es lo que
  necesita el cambio de prior por estrato.
- **Prior de la población puntuada** (pares candidatos entre proveedores, `tablas-ps1.md` §4.2):

| estrato | pares | EM (Saerens) | MPE (cola alta, TPR 0.5) | ancla de reglas (ACCEPT de `BANDS_V1` / pares) | π_T usado |
|---|---|---|---|---|---|
| con foto | 443,547 | 0.01090 | 0.03073 | 0.02052 (9,101) | **0.02052** |
| sin foto | 257,998 | 0.00000 | 0.01684 | 0.00876 (2,259) | **0.00876** |

  El EM colapsa (sin foto llega a 0): los negativos etiquetados son más difíciles que los negativos típicos de la
  población, así que el supuesto de «solo cambia el prior» no se cumple; el MPE sobreestima si hay negativos por encima
  del umbral y subestima si las positivas reales son más difíciles que las libres. Se usa el ancla de reglas, que queda
  entre los dos, y se reporta la sensibilidad (§6, H-166). `p_same = shift(p_L, π_L → π_T[estrato])`.

## 5. Bandas y su error (`tablas-ps1.md` §5; fuera de fold, escala π_T)

| banda | umbral | error en las etiquetas (OOF) |
|---|---|---|
| ACCEPT | p ≥ **0.90** (el arranque ya cumple FPR ≤ 1 %) | FPR en negativos duros **0.0005**, en todos 0.0003; recall 0.248 (351 de 743 `pos_phash`, 83 de 840 `pos_title`, 7 de 40 `pos_judge`) |
| REJECT nominal | p < 0.05 | **FNR 0.255**: 283 de 840 `pos_title`, 88 de 743 `pos_phash`, 10 de 40 `pos_judge` |
| REJECT por FNR (propuesto) | p < **0.00378** (≤ 2 % de las positivas debajo) | FNR 0.019 (9 `pos_title`, 20 `pos_phash`, **0 `pos_judge`**); rechaza el 100 % de `neg_clear`, 1,123 de 1,834 `neg_same_cat` y 18 de 83 `neg_judge` |

Mediana de p (π_T) por fuente: `pos_phash` 0.703, `pos_title` 0.104 (evaluadas con el título enmascarado), `pos_judge`
0.113, `neg_judge` 0.017, `neg_same_cat` 0.0019, `neg_clear` ≈ 0.

## 6. Zona gris antes / después (`tablas-ps1.md` §8–§9)

`pair_scores` (`ps1`): 701,545 filas; p mediana 0.00132, p99 0.280, p99.9 0.922; Σ p = 8,072.8 (7,023.7 con foto,
1,049.0 sin foto).

**Los 159,617 pares GRAY de `cv2.1` (tras el juez) bajo las bandas de ps1:**

| motivo | GRAY | → ACCEPT | → REJECT (p<0.05) | siguen GRAY (nominal) | → REJECT (p<0.0038) | siguen GRAY (FNR) | Σ p |
|---|---|---|---|---|---|---|---|
| todas | 159,617 | **133** | 145,247 | **14,237** | **84,880** | **74,604** | 3,845.8 |
| `GRAY_VISUAL` | 138,739 | 133 | 125,745 | 12,861 | 80,483 | 58,123 | 3,537.0 |
| `GRAY_NO_VISUAL` | 20,732 | 0 | 19,362 | 1,370 | 4,348 | 16,384 | 306.8 |
| `JUDGE_WEAK_DIFFERENT` | 125 | 0 | 120 | 5 | 46 | 79 | 1.7 |
| `JUDGE_UNSURE` | 21 | 0 | 20 | 1 | 3 | 18 | 0.3 |

| zona gris | pares |
|---|---|
| `BANDS_V1` (sin juez) | 159,711 |
| `cv2.1` tras el juez | 159,617 |
| reglas + ps1 sobre los GRAY, bandas nominales | 14,237 (−91 %) |
| **reglas + ps1 sobre los GRAY, rechazo por FNR (propuesta)** | **74,604 (−53 %)** |

- Duplicados esperados que se pierden al rechazar: Σ p = **1,317.3** con p < 0.05 frente a **217.8** con p < 0.0038.
- De los 12 pares que el juez llamó SAME en `cv2.1`, el rechazo nominal descarta 7 y el rechazo por FNR 0 (p media 0.042).
- Costo del juez sobre lo que queda (a 11.53 s/par, H-067): 74,604 pares ≈ 239 h de GPU; 14,237 ≈ 46 h (cuentas a mano
  sobre la tabla).
- Sensibilidad al prior (mismos umbrales): π_T × 0.5 → 0 ACCEPT, 97,197 REJECT (FNR); × 2 → 133 ACCEPT, 28,373 REJECT;
  π_T = EM → 109,185 REJECT; π_T = MPE → 32,672 REJECT. **El tamaño de la zona gris que queda depende del prior en un
  factor ~3**: sin etiquetas humanas aleatorias no se puede fijar mejor (H-166).
- Contra las reglas: de los 11,360 ACCEPT de `BANDS_V1`, ps1 deja 4,002 bajo p < 0.05 y 554 bajo p < 0.0038 (VISUAL_TITLE
  2,664 / 473; TEXT_ONLY 715 / 47; TITLE_EXACT 535 / 23; PHASH 69 / 10; VISUAL_HIGH 8 / 0). De los 530,474 REJECT, ps1
  acepta 0 (H-168).

## 7. Control con el juez (`tablas-ps1.md` §7)

280 pares entre proveedores con veredicto pj-v2 (qwen3:8b). Modelo entrenado **sin ninguna etiqueta del juez**:
SAME/VARIANT frente a DIFFERENT_MODEL (n = 170, 39 «mismos») **ROC-AUC 0.865** (con foto 0.900, sin foto 0.899);
acuerdo con p ≥ 0.5 del 81.8 %. p media por relación: SAME 0.306, VARIANT 0.598, DIFFERENT_MODEL 0.098, DIFFERENT
0.050, UNSURE 0.077. ps1 fuera de fold sobre sus 123 filas del juez: ROC-AUC 0.855 (p media 0.289 en positivas, 0.061 en
negativas). El juez está sesgado a «distinto» (H-067), así que es un control semi-independiente, no una verdad.

## 8. Importancia (ganancia normalizada del modelo final, `tablas-ps1.md` §6)

`visual_cos` 0.526 · `visual_max_img` 0.185 · `title_cos_bge` 0.075 · `n_lanes` 0.051 · `price_ratio` 0.043 ·
`volume_ratio` 0.027 · `rank_title` 0.026 · `token_jaccard` 0.016 · `log_price_ratio` 0.012 · `title_cos_minilm` 0.010 ·
`rank_visual` 0.009 · `phash_min_hamming` 0.008 · `mutual_visual` 0.007 · `weight_ratio` 0.004 · `has_visual` 0.003 ·
`mutual_title` 0.0002 · `title_core_equal` 0 · `both_have_image` 0. `title_core_equal` vale 0 por diseño: casi todas las
positivas con título idéntico son `pos_title` y tienen el título enmascarado; bge-m3 aporta más que MiniLM.

## 9. Candidatos a ganador (`tablas-ps1.md` §11)

| concepto | valor |
|---|---|
| clústeres PRODUCT de `cv2.1` con ≤ 2 proveedores | 20,815 |
| … con pares GRAY pendientes que añadirían un proveedor | 13,974 (243,616 incidencias clúster–par) |
| tocados por un ACCEPT de ps1 (ganarían un proveedor) | 151 |
| con todos sus pendientes en REJECT (p < 0.05 / p < 0.0038) | 9,035 / 1,703 |
| **Σ p sobre pendientes = proveedores extra esperados** (ingenuo / sin repetir proveedor: Σ_s 1 − Π(1 − p)) | **5,356.2 / 5,175.2** |
| clústeres con E[extra] ≥ 0.5 / ≥ 1 | 2,652 / 1,456 |
| clústeres con n_proveedores + E[extra] ≥ 3 | 934 |
| clústeres con P(ningún proveedor extra) ≥ 0.9 / < 0.5 | 7,575 / 2,191 |

E[extra] en los 13,974 con pendientes: mediana 0.084, p90 1.033, p99 3.818, máximo 10.31. Clústeres de 1 proveedor:
12,120 con pendientes, E media 0.255; de 2 proveedores: 1,854, E media 1.127. El detalle por clúster queda en
`models/pair_scorer/ps1/clusters-e-extra-cv2.1.csv` (no versionado; lo regenera el script) para que la fase 4 use p como
`q` por par (D-145).

## 10. Ejemplos (`tablas-ps1.md` §10)

- GRAY → ACCEPT (p = 0.922): «timbre con cámara wifi inalámbrico» ↔ «timbre inteligente inalámbrico con cámara»
  (visual 0.942); «estufa eléctrica 2 puestos 5 niveles» ↔ «cocina eléctrica 2 puesto» (0.951); «kit parrillero x 18
  piezas» ↔ «juego utensilios bbq 18 pz» (0.948). Dudoso: «watch onn google tv» ↔ «watch on android smart tv full hd».
- GRAY → REJECT incluso con p < 0.0038 (los de mayor `fused`, todos sin foto con MiniLM ≈ 0.95): «batidora» ↔
  «rallador», «saca corchos eléctrico» ↔ «lonchera eléctrica», «deportivo tache» ↔ «deportivo velez».
- ACCEPT por reglas con p < 0.05: «morral 2533» ↔ «morral 219» (modelos distintos: acierto de ps1), «picador de verduras»
  ↔ «rallador de verduras» (TEXT_ONLY: acierto), «ralph lauren» ↔ «ralph lauren» sin foto (título genérico), pero también
  «cafetera expreso 6 tazas» ↔ «cafetera italiana 6 tazas» y «organizador esquinero de baño» ↔ «… 5 piezas», que pueden
  ser el mismo producto (H-168).

## 11. Limitaciones

1. **Sin etiquetas humanas** (`pair_labels` vacía): ni la precisión de ps1 ni la de las reglas está medida en la
   población; las métricas son sobre etiquetas libres, más fáciles que la zona gris.
2. **Positivas fáciles:** misma foto o mismo título. El título se aprende solo de pares con la misma foto (E2) y el
   modelo desconfía de «foto parecida + título igual» (VISUAL_TITLE) más que las reglas.
3. **Régimen sin foto casi sin supervisión:** 31 positivas reales; lo sostienen las copias sin foto de pares con foto.
4. **Prior no identificable** (EM colapsa, MPE sesgado): se ancla en las reglas; la zona gris resultante varía ×3 con el
   prior.
5. **Sesgo del juez** hacia «distinto» y su conocimiento de las señales (pj-v2 recibe visual y pHash): el control con el
   juez no es independiente de las features.
6. **Negativos del mismo proveedor** (fotos plantilla, cajas repetidas): corregidos con rangos recalculados, monotonía y
   exclusión de misma foto, pero siguen siendo más difíciles en lo visual que los negativos entre proveedores.
7. `same_dominio` fuera hasta que el concepto cubra todo el catálogo (hoy 4.3 % de los pares entre proveedores).
