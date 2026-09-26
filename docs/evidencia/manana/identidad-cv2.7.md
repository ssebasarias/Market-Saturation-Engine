# Ganadores de `cv2.7` contando identidades `sg-v1` frente a cuentas (muestra estratificada)

- Generado: 2026-09-26 08:24 · BD `mse_dev` · `supplier_groups` sg-v1: 7,547 filas (construida 2026-09-26 07:53 UTC); `suppliers` hoy: 7,638
- Comando: `py scripts/supplier_identity_report.py --build cv2.7 --version sg-v1 --sample 5000 --top 100 --out docs/evidencia/manana/identidad-cv2.7.md`
- Solo lectura: dos puntuaciones en memoria con la config de `score_winners_v2` (`WINNERS_V1`), una con `--supplier-identity none` y otra con la versión. No escribe `winners_v2`. Sin la cota pesimista `p_low_lb` (no se muestra) y con el soporte del posterior para ≤ 60 proveedores (`smax_k_cap`; 0 = el de `score_winners_v2`). Tiempo: 251.1 s + 16.9 s (total 275 s).
- q desde `pair_scores` `ps2` (build_registry de `cv2.7`: ganadores); 232,044 pares de evidencia con puntuación, builds de pares vigentes ['rv2.2']. π = 0.6897 y `q_gray_logit_shift` = 1.73 (winners_v2.breakdown.params del build).
- **Es una muestra, no el build entero (H-373):** 5,000 de 116,310 clústeres PRODUCT con listados vendibles hoy (0 sin vendibles no entran en ninguna medida; 7,397 con ≥ 3 identidades no se puntúan: no son elegibles en ninguna de las dos cuentas); semilla 20260926. Prior, λ y `cluster_of` del build entero; pares y `pair_scores` solo de la muestra. Los candidatos salen de la FDR bayesiana ponderada por N_h / n_h (estima el corte del build: cuentas p ≥ 0.803, identidades p ≥ 0.800). «muestra» = clústeres de la muestra; «≈ build» = estimación ponderada (Horvitz–Thompson por estrato). Los estratos en censo (peso 1) dan cifras exactas.

### Estratos

| estrato | clústeres en el build | en la muestra | peso |
|---|---:|---:|---:|
| top | 100 | 100 | 1.00 |
| cuentas>identidades | 1,624 | 1,624 | 1.00 |
| candidato | 49,329 | 1,508 | 32.71 |
| k≤2 no candidato | 57,860 | 1,768 | 32.73 |
| ≥ 3 identidades (no se puntúa) | 7,397 | 0 | — |
| sin vendibles | 0 | 0 | — |

## 1. Resumen

| medida | cuentas (muestra) | identidades sg-v1 (muestra) | diferencia (muestra) | cuentas ≈ build | identidades ≈ build | diferencia ≈ build |
|---|---:|---:|---:|---:|---:|---:|
| clústeres con ≤ 2 proveedores | 4,457 | 5,000 | 543 | 108,370 (exacto) | 108,913 (exacto) | 543 (exacto) |
| elegibles | 4,440 | 4,985 | 545 | ≈ 108,004 | ≈ 108,549 | ≈ 545 |
| candidatos (FDR bayesiana α 0.10) | 1,594 | 1,987 | 393 | ≈ 49,035 | ≈ 49,998 | ≈ 964 |
| estado VERIFIED | 1,202 | 1,242 | 40 | ≈ 29,362 | ≈ 29,688 | ≈ 325 |
| estado PENDING | 3,712 | 3,673 | -39 | ≈ 76,928 | ≈ 76,572 | ≈ -356 |
| estado UNVERIFIED | 81 | 82 | 1 | ≈ 2,618 | ≈ 2,651 | ≈ 33 |
| estado REJECTED | 5 | 3 | -2 | ≈ 5 | ≈ 3 | ≈ -2 |
| clústeres con menos identidades que cuentas | 0 | 1,626 | 1,626 | 2,104 (exacto) | 2,104 (exacto) | 0 (exacto) |
| FDR del conjunto (ponderada) | 0.054 | 0.053 | — | — | — | — |

Los estados se cuentan sobre los clústeres puntuados (≤ 2 identidades); los 7,397 con ≥ 3 identidades no se puntúan (no son elegibles ni candidatos en ninguna de las dos cuentas).

Comprobación con la lista persistida (`winners_v2` de `cv2.7`, puntuada con las identidades del build): `is_candidate` coincide con la puntuación por identidades en 4,994 de 5,000 clústeres de la muestra (99.9 %); candidatos persistidos 49,802, estimados aquí con identidades ≈ 49,998. Las diferencias vienen de los listados que el loader cambió desde la puntuación y, en la muestra, del corte estimado.

**Cabeza (censo de los 100 primeros entregables):** candidatos contando cuentas 98, contando identidades 100; 2 cambian de k o de candidato: `492789` rank_v2 40 k 2→1 no→candidato; `508208` rank_v2 65 k 2→1 no→candidato.

## 2. Clústeres cuyo conteo cambia (cuentas → identidades)

| cuentas | identidades | clústeres (muestra) | clústeres ≈ build | candidatos antes (muestra) | candidatos después (muestra) |
|---:|---:|---:|---:|---:|---:|
| 2 | 1 | 1,083 | ≈ 1,083 | 0 | 346 |
| 3 | 1 | 95 | ≈ 95 | 0 | 23 |
| 3 | 2 | 369 | ≈ 369 | 0 | 0 |
| 4 | 1 | 20 | ≈ 20 | 0 | 6 |
| 4 | 2 | 40 | ≈ 40 | 0 | 0 |
| 5 | 1 | 4 | ≈ 4 | 0 | 0 |
| 5 | 2 | 14 | ≈ 14 | 0 | 0 |
| 6 | 2 | 1 | ≈ 1 | 0 | 0 |

Transiciones exactas en el build entero (listados de hoy, sin puntuar): 2 → 1: 1,083, 3 → 1: 95, 3 → 2: 369, 4 → 1: 20, 4 → 2: 40, 4 → 3: 140, 5 → 1: 4, 5 → 2: 14, 5 → 3: 12, 5 → 4: 81, 6 → 2: 1, 6 → 3: 6, 6 → 4: 8, 6 → 5: 45, 7 → 3: 1, 7 → 4: 2, 7 → 5: 15, 7 → 6: 33, 8 → 4: 1, 8 → 6: 10, 8 → 7: 23, 9 → 7: 4, 9 → 8: 18, 10 → 7: 2, 10 → 8: 1, 10 → 9: 12, 11 → 8: 1, 11 → 9: 5, 11 → 10: 10, 12 → 9: 1, 12 → 10: 2, 12 → 11: 11, 13 → 12: 1, 14 → 13: 5, 15 → 12: 1, 15 → 13: 1, 15 → 14: 3, 16 → 13: 1, 16 → 14: 1, 16 → 15: 3, 17 → 14: 1, 17 → 16: 1, 20 → 19: 3, 21 → 20: 2, 22 → 19: 1, 22 → 21: 1, 23 → 22: 2, 24 → 23: 1, 26 → 25: 1, 28 → 27: 1, 29 → 28: 1, 33 → 32: 1, 34 → 33: 1, 35 → 34: 1.

El estrato `cuentas>identidades` (≤ 2 identidades) está en censo, como la cabeza: los candidatos antes y después de esta tabla son los del build entero para esas transiciones.

Unidades pendientes (otros clústeres o cuentas que podrían ser el mismo producto): 61,829 → 59,370; pares grises pendientes que podrían añadir un proveedor: 132,092 → 125,216 (un par hacia otra cuenta de la misma identidad ya no añade proveedor). Cifras de la muestra.

## 3. Entran 393 candidatos y salen 0 (≈ build: entran 964, salen 0)

Entran: k baja 375, p_low sube sin cambiar k 18. Salen: —. «rank» = orden v1 dentro de la muestra.

Ejemplos de los que entran porque sus cuentas son menos identidades:

| cluster_id | título | cuentas → identidades | P(S ≤ 2) antes → después | rank después |
|---|---|---:|---:|---:|
| 504793 | audifonos manoslibres speed song sg 151 | 2 → 1 | 0.666 → 0.978 | 1 |
| 527512 | ashwagandha con proteina creatina | 4 → 1 | 0.002 → 0.978 | 2 |
| 526987 | uro gomitas envase de 60 y obsequio | 4 → 1 | 0.002 → 0.978 | 3 |
| 565314 | pulmosan nh hereda helix 120ml | 2 → 1 | 0.666 → 0.978 | 4 |
| 527507 | ashwagandha con proteina vegan | 3 → 1 | 0.036 → 0.978 | 5 |
| 527503 | nad resveratrol con proteina creatina | 3 → 1 | 0.044 → 0.978 | 6 |
| 527563 | shilajit de ashwaganda y proteinavegan | 2 → 1 | 0.026 → 0.978 | 7 |
| 509244 | artr3fin x 350 ml | 2 → 1 | 0.666 → 0.978 | 9 |
| 489554 | collar de piedra onix en hexágono | 2 → 1 | 0.561 → 0.978 | 10 |
| 498485 | ultrax x30 | 3 → 1 | 0.063 → 0.978 | 11 |
| 533080 | nitroxs x 60 capsulas | 2 → 1 | 0.666 → 0.978 | 13 |
| 495151 | photenx x 500 ml fitovit | 2 → 1 | 0.666 → 0.978 | 14 |
| 507205 | serum de acido kojico | 2 → 1 | 0.666 → 0.978 | 15 |
| 573256 | bolso mujer estilo que te acompañ siempr | 2 → 1 | 0.666 → 0.978 | 17 |
| 520753 | shilajit satoomi con rino black days | 2 → 1 | 0.666 → 0.978 | 19 |

## 4. Candidatos de 2 cuentas que son un solo proveedor

0 candidatos de `cv2.7` con 2 cuentas pasan a 1 identidad (≈ build 0); siguen siendo candidatos 0. P(S ≤ 2) media 0.000 → 0.000.

| cluster_id | título | cuentas (una identidad) | rank antes → después |
|---|---|---:|---:|
