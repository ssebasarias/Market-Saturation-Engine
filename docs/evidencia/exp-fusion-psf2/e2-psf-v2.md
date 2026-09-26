# E2 · Features `psf-v2` y scorer de experimento `psx1`

- Generado: 2026-09-26 00:31 · rama `exp/fusion-psf2` · commit `56f8896` · 428 s · solo lectura de la BD
- Comando: `py scripts/exp/psf_v2.py --clear-frac 0.15 --pop-frac 0.003906 --same-cat-max 2500 --out docs/evidencia/exp-fusion-psf2/e2-psf-v2.md --oof-csv docs/evidencia/exp-fusion-psf2/e2-oof.csv --model-dir models/pair_scorer/psx1 --manifest-out docs/evidencia/exp-fusion-psf2/manifest-psx1.json`
- Subconjunto de `candidate_pairs`: {'labelled_judged_phash': 15476, 'pos_title_pool': 32830, 'clear_sample': 38293, 'population_sample': 29577, 'same_cat_selected': 2500, 'same_supplier_rows': 2532, 'incident_cross_rows': 388596, 'subset_rows': 496496}.
- Etiquetas CLAUDE en el subconjunto: 1091 de 1262 (210 positivas, 844 DIFFERENT, 37 UNSURE); folds {'products': 1652, 'products_in_several_folds': 0, 'fold_sizes': {0: 219, 1: 218, 2: 218, 3: 218, 4: 218}}.
- `ps2r` = receta de `ps2` (`psf-v1`) reentrenada en cada fold con las etiquetas libres del subconjunto + CLAUDE de los otros folds; `psx1` = lo mismo con `psf-v1` + `psf-v2`. Referencia `ps2` = el modelo desplegado (OOF de la calibración para b01/b02, guardado para b03).

## 1. AUC fuera de fold (UNSURE fuera)

| subconjunto | n (pos) | ps2 (referencia: OOF-600 / guardado b03) | ps2r (CV) | psx1 (CV) |
|---|---:|---:|---:|---:|
| todas | 1054 (210) | 0.871 | 0.867 | 0.865 |
| winners + intra | 386 (130) | 0.837 | 0.845 | 0.831 |
| gray | 282 (65) | 0.816 | 0.807 | 0.823 |
| random | 39 (2) | 0.946 | 0.946 | 0.878 |
| b01 + b02 | 413 (93) | 0.848 | 0.833 | 0.838 |
| b03 | 294 (104) | 0.821 | 0.822 | 0.812 |
| reglas ACCEPT de cv2.3 (TITLE_EXACT + VISUAL_TITLE) | 49 (33) | 0.525 | 0.678 | 0.818 |

ΔAUC `psx1` − `ps2r` (todas) = **-0.0016**, bootstrap pareado 95 % [-0.0150, +0.0115] (1,000 réplicas por par).

## 2. Los 19 falsos ACCEPT de `cv2.3` y los positivos (umbral `psb-v2` ACCEPT p ≥ 0.50)

| scorer | falsos ACCEPT de cv2.3 con p < 0.5 | positivos con p ≥ 0.5 (de 210) | falsos con p ≥ 0.5 (DIFFERENT) | precisión a p ≥ 0.5 | positivos con p < 0.005 |
|---|---:|---:|---:|---:|---:|
| ps2 (referencia: OOF-600 / guardado b03) | 19/19 | 46 | 2 | 0.958 | 7 |
| ps2r (CV) | 8/19 | 143 | 112 | 0.561 | 0 |
| psx1 (CV) | 12/19 | 134 | 98 | 0.578 | 0 |

## 3. Por fold

| config | fold | filas de entrenamiento | quitadas | prueba | AUC interna | π_T | etiquetas por fuente |
|---|---:|---:|---:|---:|---:|---|---|
| ps2r | 0 | 89,532 | 8 | 219 | 0.9913 | {'visual': 0.04225, 'no_visual': 0.02217} | {'neg_clear': 43147, 'neg_human': 664, 'neg_judge': 81, 'neg_same_cat': 2501, 'pos_human': 172, 'pos_judge': 39, 'pos_phash': 14014, 'pos_title': 28922} |
| ps2r | 1 | 89,545 | 11 | 218 | 0.9908 | {'visual': 0.04225, 'no_visual': 0.02217} | {'neg_clear': 43151, 'neg_human': 672, 'neg_judge': 81, 'neg_same_cat': 2501, 'pos_human': 172, 'pos_judge': 39, 'pos_phash': 14016, 'pos_title': 28924} |
| ps2r | 2 | 89,531 | 7 | 218 | 0.9907 | {'visual': 0.04225, 'no_visual': 0.02217} | {'neg_clear': 43141, 'neg_human': 674, 'neg_judge': 81, 'neg_same_cat': 2501, 'pos_human': 166, 'pos_judge': 39, 'pos_phash': 14015, 'pos_title': 28921} |
| ps2r | 3 | 89,546 | 10 | 218 | 0.9908 | {'visual': 0.04225, 'no_visual': 0.02217} | {'neg_clear': 43150, 'neg_human': 674, 'neg_judge': 81, 'neg_same_cat': 2501, 'pos_human': 172, 'pos_judge': 39, 'pos_phash': 14016, 'pos_title': 28923} |
| ps2r | 4 | 89,531 | 7 | 218 | 0.9909 | {'visual': 0.04225, 'no_visual': 0.02217} | {'neg_clear': 43132, 'neg_human': 692, 'neg_judge': 81, 'neg_same_cat': 2501, 'pos_human': 158, 'pos_judge': 39, 'pos_phash': 14014, 'pos_title': 28921} |
| psx1 | 0 | 89,532 | 8 | 219 | 0.9931 | {'visual': 0.04225, 'no_visual': 0.02217} | {'neg_clear': 43147, 'neg_human': 664, 'neg_judge': 81, 'neg_same_cat': 2501, 'pos_human': 172, 'pos_judge': 39, 'pos_phash': 14014, 'pos_title': 28922} |
| psx1 | 1 | 89,545 | 11 | 218 | 0.9933 | {'visual': 0.04225, 'no_visual': 0.02217} | {'neg_clear': 43151, 'neg_human': 672, 'neg_judge': 81, 'neg_same_cat': 2501, 'pos_human': 172, 'pos_judge': 39, 'pos_phash': 14016, 'pos_title': 28924} |
| psx1 | 2 | 89,531 | 7 | 218 | 0.9927 | {'visual': 0.04225, 'no_visual': 0.02217} | {'neg_clear': 43141, 'neg_human': 674, 'neg_judge': 81, 'neg_same_cat': 2501, 'pos_human': 166, 'pos_judge': 39, 'pos_phash': 14015, 'pos_title': 28921} |
| psx1 | 3 | 89,546 | 10 | 218 | 0.9927 | {'visual': 0.04225, 'no_visual': 0.02217} | {'neg_clear': 43150, 'neg_human': 674, 'neg_judge': 81, 'neg_same_cat': 2501, 'pos_human': 172, 'pos_judge': 39, 'pos_phash': 14016, 'pos_title': 28923} |
| psx1 | 4 | 89,531 | 7 | 218 | 0.9930 | {'visual': 0.04225, 'no_visual': 0.02217} | {'neg_clear': 43132, 'neg_human': 692, 'neg_judge': 81, 'neg_same_cat': 2501, 'pos_human': 158, 'pos_judge': 39, 'pos_phash': 14014, 'pos_title': 28921} |

## 4. Modelo final `psx1` (todas las etiquetas)

Importancia (ganancia, fracción): `visual_cos` 0.539, `visual_max_img` 0.235, `title_cos_minilm` 0.104, `rank_title` 0.021, `rank_visual` 0.016, `csls_visual` 0.013, `n_lanes` 0.012, `title_cos_bge` 0.010, `title_tfidf_cos` 0.008, `img_burst_max` 0.006, `kocc_vis_min` 0.006, `log_price_ratio` 0.005, `img_burst_min` 0.005, `price_ratio` 0.004, `kocc_vis_max` 0.003, `csls_minilm` 0.003, `kocc_title_max` 0.003, `volume_ratio` 0.002.

- CV interna (todas las etiquetas del subconjunto): AUC 0.9925; bandas del manifiesto: ACCEPT 0.9, REJECT FNR 0.04650897397776415.
- π_T: {visual: 0.04225, no_visual: 0.02217}.
