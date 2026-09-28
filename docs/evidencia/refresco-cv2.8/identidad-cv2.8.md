# Ganadores de `cv2.8` contando identidades `sg-v2` frente a cuentas (muestra estratificada)

- Generado: 2026-09-28 10:54 · BD `mse_dev` · `supplier_groups` sg-v2: 7,947 filas (construida 2026-09-28 11:06 UTC); `suppliers` hoy: 8,037
- Comando: `py scripts/supplier_identity_report.py --build cv2.8 --version sg-v2 --sample 5000 --top 100 --out docs/evidencia/refresco-cv2.8/identidad-cv2.8.md`
- Solo lectura: dos puntuaciones en memoria con la config de `score_winners_v2` (`WINNERS_V1`), una con `--supplier-identity none` y otra con la versión. No escribe `winners_v2`. Sin la cota pesimista `p_low_lb` (no se muestra) y con el soporte del posterior para ≤ 60 proveedores (`smax_k_cap`; 0 = el de `score_winners_v2`). Tiempo: 637.7 s + 21.4 s (total 670 s).
- q desde `pair_scores` `ps2` (build_registry de `cv2.8`: ganadores); 171,938 pares de evidencia con puntuación, builds de pares vigentes ['rv2.3']. π = 0.883 y `q_gray_logit_shift` = 1.74 (winners_v2.breakdown.params del build).
- **Es una muestra, no el build entero (H-373):** 5,001 de 142,465 clústeres PRODUCT con listados vendibles hoy (0 sin vendibles no entran en ninguna medida; 8,957 con ≥ 3 identidades no se puntúan: no son elegibles en ninguna de las dos cuentas); semilla 20260926. Prior, λ y `cluster_of` del build entero; pares y `pair_scores` solo de la muestra. Los candidatos salen de la FDR bayesiana ponderada por N_h / n_h (estima el corte del build: cuentas p ≥ 0.800, identidades p ≥ 0.800). «muestra» = clústeres de la muestra; «≈ build» = estimación ponderada (Horvitz–Thompson por estrato). Los estratos en censo (peso 1) dan cifras exactas.

### Estratos

| estrato | clústeres en el build | en la muestra | peso |
|---|---:|---:|---:|
| top | 100 | 100 | 1.00 |
| cuentas>identidades | 6,417 | 236 | 27.19 |
| candidato | 63,755 | 2,342 | 27.22 |
| k≤2 no candidato | 63,236 | 2,323 | 27.22 |
| ≥ 3 identidades (no se puntúa) | 8,957 | 0 | — |
| sin vendibles | 0 | 0 | — |

## 1. Resumen

| medida | cuentas (muestra) | identidades sg-v2 (muestra) | diferencia (muestra) | cuentas ≈ build | identidades ≈ build | diferencia ≈ build |
|---|---:|---:|---:|---:|---:|---:|
| clústeres con ≤ 2 proveedores | 4,923 | 5,001 | 78 | 131,106 (exacto) | 133,508 (exacto) | 2,402 (exacto) |
| elegibles | 4,900 | 4,979 | 79 | ≈ 130,761 | ≈ 132,909 | ≈ 2,148 |
| candidatos (FDR bayesiana α 0.10) | 2,418 | 2,511 | 93 | ≈ 63,201 | ≈ 65,731 | ≈ 2,530 |
| estado VERIFIED | 1,436 | 1,461 | 25 | ≈ 36,573 | ≈ 37,175 | ≈ 602 |
| estado PENDING | 3,489 | 3,461 | -28 | ≈ 94,866 | ≈ 94,183 | ≈ -684 |
| estado UNVERIFIED | 65 | 69 | 4 | ≈ 1,769 | ≈ 1,878 | ≈ 109 |
| estado REJECTED | 11 | 10 | -1 | ≈ 299 | ≈ 272 | ≈ -27 |
| clústeres con menos identidades que cuentas | 0 | 238 | 238 | 8,823 (exacto) | 8,823 (exacto) | 0 (exacto) |
| FDR del conjunto (ponderada) | 0.038 | 0.035 | — | — | — | — |

Los estados se cuentan sobre los clústeres puntuados (≤ 2 identidades); los 8,957 con ≥ 3 identidades no se puntúan (no son elegibles ni candidatos en ninguna de las dos cuentas).

Comprobación con la lista persistida (`winners_v2` de `cv2.8`, puntuada con las identidades del build): `is_candidate` coincide con la puntuación por identidades en 5,001 de 5,001 clústeres de la muestra (100.0 %); candidatos persistidos 65,430, estimados aquí con identidades ≈ 65,731. Las diferencias vienen de los listados que el loader cambió desde la puntuación y, en la muestra, del corte estimado.

**Cabeza (censo de los 100 primeros entregables):** candidatos contando cuentas 100, contando identidades 100; 2 cambian de k o de candidato: `688292` rank_v2 17 k 2→1 candidato→candidato; `646213` rank_v2 61 k 2→1 candidato→candidato.

## 2. Clústeres cuyo conteo cambia (cuentas → identidades)

| cuentas | identidades | clústeres (muestra) | clústeres ≈ build | candidatos antes (muestra) | candidatos después (muestra) |
|---:|---:|---:|---:|---:|---:|
| 2 | 1 | 160 | ≈ 4,298 | 32 | 63 |
| 3 | 1 | 15 | ≈ 408 | 0 | 6 |
| 3 | 2 | 45 | ≈ 1,224 | 0 | 1 |
| 4 | 1 | 7 | ≈ 190 | 0 | 1 |
| 4 | 2 | 6 | ≈ 163 | 0 | 0 |
| 5 | 2 | 3 | ≈ 82 | 0 | 0 |
| 6 | 2 | 1 | ≈ 27 | 0 | 0 |
| 7 | 2 | 1 | ≈ 27 | 0 | 0 |

Transiciones exactas en el build entero (listados de hoy, sin puntuar): 2 → 1: 4,017, 3 → 1: 479, 3 → 2: 1,420, 4 → 1: 147, 4 → 2: 256, 4 → 3: 641, 5 → 1: 6, 5 → 2: 84, 5 → 3: 141, 5 → 4: 327, 6 → 2: 6, 6 → 3: 30, 6 → 4: 108, 6 → 5: 215, 7 → 2: 4, 7 → 3: 7, 7 → 4: 21, 7 → 5: 91, 7 → 6: 124, 8 → 4: 7, 8 → 5: 25, 8 → 6: 55, 8 → 7: 96, 9 → 4: 2, 9 → 5: 4, 9 → 6: 24, 9 → 7: 22, 9 → 8: 53, 10 → 6: 3, 10 → 7: 17, 10 → 8: 20, 10 → 9: 33, 11 → 7: 4, 11 → 8: 5, 11 → 9: 9, 11 → 10: 33, 12 → 8: 2, 12 → 9: 5, 12 → 10: 17, 12 → 11: 24, 13 → 8: 1, 13 → 9: 3, 13 → 10: 12, 13 → 11: 10, 13 → 12: 16, 14 → 10: 1, 14 → 11: 6, 14 → 12: 9, 14 → 13: 7, 15 → 11: 4, 15 → 12: 4, 15 → 13: 9, 15 → 14: 15, 16 → 10: 1, 16 → 13: 7, 16 → 14: 9, 16 → 15: 7, 17 → 12: 1, 17 → 13: 3, 17 → 14: 5, 17 → 15: 6, 17 → 16: 6, 18 → 14: 2, 18 → 15: 1, 18 → 16: 3, 18 → 17: 5, 19 → 15: 1, 19 → 17: 2, 19 → 18: 3, 20 → 15: 1, 20 → 16: 2, 20 → 17: 2, 20 → 18: 3, 20 → 19: 4, 21 → 16: 1, 21 → 18: 1, 21 → 19: 6, 21 → 20: 1, 22 → 16: 1, 22 → 18: 1, 22 → 19: 2, 22 → 21: 2, 23 → 19: 1, 23 → 20: 2, 23 → 21: 4, 23 → 22: 4, 24 → 20: 2, 24 → 21: 2, 24 → 22: 4, 24 → 23: 1, 25 → 18: 1, 25 → 21: 1, 25 → 23: 1, 26 → 22: 1, 26 → 24: 2, 27 → 22: 1, 27 → 24: 1, 27 → 25: 3, 27 → 26: 2, 28 → 23: 1, 28 → 25: 1, 28 → 26: 2, 29 → 27: 1, 30 → 25: 1, 30 → 28: 1, 30 → 29: 1, 31 → 29: 1, 32 → 27: 1, 32 → 30: 1, 34 → 30: 1, 34 → 32: 2, 35 → 31: 1, 35 → 33: 1, 37 → 33: 1, 38 → 35: 1, 42 → 38: 1, 46 → 43: 1.

Unidades pendientes (otros clústeres o cuentas que podrían ser el mismo producto): 56,433 → 55,321; pares grises pendientes que podrían añadir un proveedor: 103,419 → 101,605 (un par hacia otra cuenta de la misma identidad ya no añade proveedor). Cifras de la muestra.

## 3. Entran 93 candidatos y salen 0 (≈ build: entran 2,530, salen 0)

Entran: k baja 39, p_low sube sin cambiar k 54. Salen: —. «rank» = orden v1 dentro de la muestra.

Ejemplos de los que entran porque sus cuentas son menos identidades:

| cluster_id | título | cuentas → identidades | P(S ≤ 2) antes → después | rank después |
|---|---|---:|---:|---:|
| 620295 | nails repailing | 2 → 1 | 0.409 → 0.996 | 1 |
| 649064 | mega briom x1.000 ml fitovit | 3 → 1 | 0.088 → 0.996 | 2 |
| 686390 | vil calmy biotic manejo estrés | 2 → 1 | 0.483 → 0.996 | 22 |
| 713491 | multi colageno complex + sachet magnesio | 3 → 1 | 0.077 → 0.974 | 1,525 |
| 665280 | cazuela en aluminio mediana 20 | 2 → 1 | 0.769 → 0.983 | 1,531 |
| 725595 | bolso espectacular para hombre vintage | 2 → 1 | 0.253 → 0.978 | 1,562 |
| 723340 | gafas monogafas googles casco moto depor | 2 → 1 | 0.726 → 0.976 | 1,630 |
| 688917 | figura coleccionable set angel stitch am | 2 → 1 | 0.735 → 0.975 | 1,664 |
| 748104 | diadema gt | 2 → 1 | 0.730 → 0.974 | 1,680 |
| 667494 | hipereconomica comunidad | 2 → 1 | 0.741 → 0.973 | 1,692 |
| 626791 | reloj g force digital dama | 2 → 1 | 0.697 → 0.970 | 1,697 |
| 690402 | camisa team yamaha talla l monster moto | 2 → 1 | 0.678 → 0.963 | 1,734 |
| 746281 | brillo bloom kiss bloomshell | 3 → 1 | 0.067 → 0.956 | 1,790 |
| 660711 | pistola sp1-b | 2 → 1 | 0.689 → 0.960 | 1,807 |
| 705377 | funda para pene realista 18,5cm | 2 → 1 | 0.640 → 0.954 | 1,869 |

## 4. Candidatos de 2 cuentas que son un solo proveedor

32 candidatos de `cv2.8` con 2 cuentas pasan a 1 identidad (≈ build 818); siguen siendo candidatos 32. P(S ≤ 2) media 0.828 → 0.996.

| cluster_id | título | cuentas (una identidad) | rank antes → después |
|---|---|---:|---:|
| 732109 | ashwagandha planta natural polvo 100gr | 37945 · 796149 | 2264 → 10 |
| 661853 | vestido de baño bikini hilo br | 405624 · 418066 | 2270 → 24 |
| 643616 | colageno + cafe capuchino | 22984 · 556521 | 2272 → 31 |
| 663718 | serum de concha nacar | 434826 · 442804 | 2273 → 36 |
| 730226 | mc for t triple maca 500 ml | 514281 · 918689 | 2274 → 40 |
| 731108 | espejos moto yamaha fz fazer mt15 nmax p | 245830 · 245925 | 2279 → 55 |
| 669042 | bikini 032 | 405624 · 418066 | 2284 → 58 |
| 688306 | mini pipeta gas portable | 5935 · 333643 | 2287 → 86 |
| 679605 | silicona protector uv3 carro moto 300ml | 245830 · 245925 | 2288 → 99 |
| 729709 | tratamiento para hongos en uñas | 37945 · 796149 | 2289 → 109 |
| 730319 | serum piel sana viraminac relief 30ml | 37945 · 796149 | 2293 → 167 |
| 730539 | melena de león 4200 mg 60 carlyle | 37945 · 796149 | 2296 → 193 |
| 730542 | melena de león 4200 mg 60 uds sin gluten | 37945 · 796149 | 2297 → 194 |
| 728953 | crema dental parodontax whitening 96.4gr | 37945 · 796149 | 2299 → 200 |
| 688292 | chaqueta beisbolera ocklajoma | 114790 · 268744 | 2302 → 209 |
