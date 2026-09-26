# E5 · Sensibilidad de los ganadores de `cv2.5` a π (cobertura del catálogo) — versión ligera

- Generado: 2026-09-26 00:28 · rama `exp/fusion-psf2` · commit `56f8896` · 599 s · solo lectura
- Comando: `py scripts/exp/pi_sensitivity_lite.py --build cv2.5 --pis 1.0,0.86,0.75,0.60,0.44 --fixed-prior-pis 0.44,0.60 --top 50 --out docs/evidencia/exp-fusion-psf2/e5-pi-cv2.5-lite.md --json-out docs/evidencia/exp-fusion-psf2/e5-pi-cv2.5-lite.json`
- Reconstruye el posterior de cada clúster desde `winners_v2.breakdown` y el orden desde `ranking_breakdown` (solo cambia la banda de lfdr). Mismas funciones que `score_winners_v2` (`stats.fit_prior`, `posterior_s`, `bayes_fdr_select`, `ranking.lfdr_band`). `refit` = prior de S re-ajustado con π (lo que hace el comando con `--pi`); `fixed` = prior de π = 1 fijo.
- Unidades pendientes truncadas a 10 en `breakdown`: 24,625 clústeres; de ellos 20,789 son elegibles (pueden ser candidatos) y en 20,719 se calibró una `q` común para las unidades que faltan (P(S ≤ 2) con π = 1 = el persistido); el resto usa la `q` media de sus unidades listadas.
- Prior re-ajustado con π = 1: r = 0.15978, μ = 0.30417 (persistido r = 0.15978, μ = 0.30417).
- Reproducción con π = 1 (clústeres elegibles; `q` guardadas con 4 decimales): |ΔP| máx 2.10e-04 (p99 7.97e-05); candidatos distintos 0; entregables distintos 0; `rank_v2` igual en 5,335 de 24,791 (|Δ rank_v2| mediana 1, p90 3: los empates exactos de puntuación se desempatan por P(S ≤ 2) y el `product_id` más antiguo, y aquí P lleva el redondeo de las `q` guardadas).

## 1. Candidatos y entregables por π

`P(S≤2 | k=1)` = cabeza de la lista: k = 1 con foto (ρ = 0.88), sin unidades pendientes, λ del build.

| corrida | prior r / μ / E[S] | P(S≤2 \| k=1) | candidatos | FDR conj. | corte P | entregables | cand. siguen / salen / entran | entreg. siguen / salen / entran | top-50 / 100 / 500 comunes | top-100 persistido aún entregable | k=1 / k=2 | VERIFIED / PENDING / UNVERIFIED |
|---|---|---:|---:|---:|---:|---:|---|---|---|---:|---|---|
| refit:1.0 | 0.1598 / 0.3042 / 1.304 | 0.9994 | 51,298 | 0.0274 | 0.8 | 24,791 | 51,298 / 0 / 0 | 24,791 / 0 / 0 | 50 / 100 / 500 | 100 | 50,142 / 1,156 | 21,665 / 27,718 / 1,915 |
| refit:0.86 | 0.1532 / 0.3359 / 1.336 | 0.9948 | 50,016 | 0.0350 | 0.8 | 24,084 | 50,016 / 1,282 / 0 | 24,084 / 707 / 0 | 42 / 92 / 437 | 100 | 49,418 / 598 | 21,652 / 26,449 / 1,915 |
| refit:0.75 | 0.1470 / 0.3664 / 1.366 | 0.9868 | 48,623 | 0.0423 | 0.8 | 23,271 | 48,623 / 2,675 / 0 | 23,271 / 1,520 / 0 | 42 / 92 / 439 | 100 | 48,623 / 0 | 21,174 / 25,535 / 1,914 |
| refit:0.6 | 0.1364 / 0.4195 / 1.420 | 0.9672 | 47,028 | 0.0612 | 0.8001 | 22,405 | 47,028 / 4,270 / 0 | 22,405 / 2,386 / 0 | 45 / 95 / 477 | 100 | 47,028 / 0 | 21,174 / 23,940 / 1,914 |
| refit:0.44 | 0.1211 / 0.4993 / 1.499 | 0.9305 | 44,353 | 0.0937 | 0.8 | 20,997 | 44,353 / 6,945 / 0 | 20,997 / 3,794 / 0 | 46 / 96 / 482 | 100 | 44,353 / 0 | 21,135 / 21,304 / 1,914 |
| fixed:0.44 | 0.1598 / 0.3042 / 1.304 | 0.9447 | 46,094 | 0.0798 | 0.8 | 21,922 | 46,094 / 5,204 / 0 | 21,922 / 2,869 / 0 | 48 / 98 / 469 | 100 | 46,094 / 0 | 21,135 / 23,045 / 1,914 |
| fixed:0.6 | 0.1598 / 0.3042 / 1.304 | 0.9719 | 47,732 | 0.0558 | 0.8 | 22,782 | 47,732 / 3,566 / 0 | 22,782 / 2,009 / 0 | 46 / 96 / 482 | 100 | 47,732 / 0 | 21,174 / 24,644 / 1,914 |

## 2. El top-50 entregable persistido (π = 1) con cada π

Cada celda: P(S ≤ 2) · `rank_v2` (— = deja de ser entregable).

| # | título | k | P persistida | refit:1.0 | refit:0.86 | refit:0.75 | refit:0.6 | refit:0.44 | fixed:0.44 | fixed:0.6 |
|---:|---|---:|---:|---|---|---|---|---|---|---|
| 1 | lipoblue boost | 1 | 0.9994 | 0.9994 · 1 | 0.9948 · 1 | 0.9868 · 1 | 0.9672 · 1 | 0.9305 · 2 | 0.9447 · 2 | 0.9719 · 2 |
| 2 | reloj kairos dama pulso en acero | 1 | 0.9994 | 0.9994 · 2 | 0.9948 · 2 | 0.9868 · 2 | 0.9672 · 2 | 0.9305 · 3 | 0.9447 · 3 | 0.9719 · 3 |
| 3 | reloj joefox bambu cuero estuch | 1 | 0.9994 | 0.9994 · 3 | 0.9948 · 3 | 0.9868 · 3 | 0.9672 · 3 | 0.9305 · 4 | 0.9447 · 4 | 0.9719 · 4 |
| 4 | reloj reward metal cronografo | 1 | 0.9994 | 0.9994 · 4 | 0.9948 · 4 | 0.9868 · 4 | 0.9672 · 4 | 0.9305 · 5 | 0.9447 · 5 | 0.9719 · 5 |
| 5 | 1320g reloj joefox ana-dig metalico | 1 | 0.9994 | 0.9994 · 5 | 0.9948 · 5 | 0.9868 · 5 | 0.9672 · 5 | 0.9305 · 6 | 0.9447 · 6 | 0.9719 · 6 |
| 6 | k5 reloj matrix + linterna y multiherram | 1 | 0.9994 | 0.9994 · 6 | 0.9948 · 6 | 0.9868 · 6 | 0.9672 · 6 | 0.9305 · 7 | 0.9447 · 7 | 0.9719 · 7 |
| 7 | smarth g force | 1 | 0.9994 | 0.9994 · 7 | 0.9948 · 7 | 0.9868 · 7 | 0.9672 · 7 | 0.9305 · 8 | 0.9447 · 8 | 0.9719 · 8 |
| 8 | 2 combo reloj + perfume | 1 | 0.9994 | 0.9994 · 8 | 0.9948 · 8 | 0.9868 · 8 | 0.9672 · 8 | 0.9305 · 9 | 0.9447 · 9 | 0.9719 · 9 |
| 9 | cepillo de dientes eléctrico sónico | 1 | 0.9994 | 0.9994 · 9 | 0.9948 · 9 | 0.9868 · 9 | 0.9672 · 9 | 0.9305 · 10 | 0.9447 · 10 | 0.9719 · 10 |
| 10 | malumeta hoverboard 8.5 pulgadas | 1 | 0.9994 | 0.9994 · 10 | 0.9948 · 10 | 0.9868 · 10 | 0.9672 · 10 | 0.9305 · 11 | 0.9447 · 11 | 0.9719 · 11 |
| 11 | combo shilajit electric original | 1 | 0.9994 | 0.9994 · 11 | 0.9948 · 11 | 0.9868 · 11 | 0.9672 · 11 | 0.9305 · 12 | 0.9447 · 12 | 0.9719 · 12 |
| 12 | semi gaban formal grecia | 1 | 0.9994 | 0.9994 · 12 | 0.9948 · 12 | 0.9868 · 12 | 0.9672 · 12 | 0.9305 · 13 | 0.9447 · 13 | 0.9719 · 13 |
| 13 | reposabrazos ajustable giratorio 360 | 1 | 0.9994 | 0.9994 · 13 | 0.9948 · 13 | 0.9868 · 13 | 0.9672 · 13 | 0.9305 · 14 | 0.9447 · 14 | 0.9719 · 14 |
| 14 | calzado enfermería fit 030 | 1 | 0.9994 | 0.9994 · 14 | 0.9948 · 14 | 0.9868 · 14 | 0.9672 · 14 | 0.9305 · 15 | 0.9447 · 15 | 0.9719 · 15 |
| 15 | combo reloj casio edifice + perfume gold | 1 | 0.9994 | 0.9994 · 15 | 0.9948 · 15 | 0.9868 · 15 | 0.9672 · 15 | 0.9305 · 16 | 0.9447 · 16 | 0.9719 · 16 |
| 16 | silla de comedor gongga tapizada | 1 | 0.9994 | 0.9994 · 16 | 0.9948 · 16 | 0.9868 · 16 | 0.9672 · 16 | 0.9305 · 17 | 0.9447 · 17 | 0.9719 · 17 |
| 17 | tenis running zoomx vaporfly next 3 | 1 | 0.9990 | 0.9990 · 17 | 0.9938 · 17 | 0.9853 · 17 | 0.9651 · 17 | 0.9279 · 18 | 0.9425 · 18 | 0.9701 · 18 |
| 18 | reloj joefox rin giratorio | 1 | 0.9989 | 0.9989 · 18 | 0.9936 · 18 | 0.9850 · 18 | 0.9647 · 18 | 0.9274 · 19 | 0.9421 · 19 | 0.9697 · 19 |
| 19 | cubrelecho unifaz | 1 | 0.9989 | 0.9989 · 19 | 0.9936 · 19 | 0.9850 · 19 | 0.9647 · 19 | 0.9274 · 20 | 0.9421 · 20 | 0.9697 · 20 |
| 20 | reloj joefox metalico hombre dig | 1 | 0.9987 | 0.9987 · 20 | 0.9930 · 20 | 0.9842 · 20 | 0.9635 · 20 | 0.9259 · 21 | 0.9408 · 21 | 0.9687 · 21 |
| 21 | reloj joefox metalico hombre dig | 1 | 0.9987 | 0.9987 · 21 | 0.9930 · 21 | 0.9842 · 21 | 0.9635 · 21 | 0.9259 · 22 | 0.9408 · 22 | 0.9687 · 22 |
| 22 | casco deportivo motocross enduro bicicle | 1 | 0.9987 | 0.9987 · 22 | 0.9930 · 22 | 0.9842 · 22 | 0.9635 · 22 | 0.9259 · 23 | 0.9408 · 23 | 0.9687 · 23 |
| 23 | colageno con citrato madre pag 2 lleve 3 | 1 | 0.9984 | 0.9984 · 23 | 0.9923 · 23 | 0.9831 · 23 | 0.9620 · 23 | 0.9240 · 24 | 0.9392 · 24 | 0.9673 · 24 |
| 24 | jeans caballero diesel h8 | 1 | 0.9982 | 0.9982 · 24 | 0.9918 · 24 | 0.9824 · 24 | 0.9610 · 24 | 0.9227 · 26 | 0.9381 · 25 | 0.9664 · 25 |
| 25 | calzado mocasín confort titanium slip-on | 1 | 0.9977 | 0.9977 · 25 | 0.9906 · 25 | 0.9806 · 25 | 0.9586 · 26 | 0.9196 · 28 | 0.9356 · 28 | 0.9643 · 27 |
| 26 | billetera cuero castell trama | 1 | 0.9976 | 0.9976 · 26 | 0.9903 · 26 | 0.9801 · 27 | 0.9578 · 29 | 0.9186 · 30 | 0.9348 · 30 | 0.9636 · 29 |
| 27 | asador tipo barril pequeño en acero inox | 1 | 0.9976 | 0.9976 · 27 | 0.9903 · 27 | 0.9801 · 26 | 0.9579 · 28 | 0.9187 · 29 | 0.9349 · 29 | 0.9637 · 28 |
| 28 | vibrador conejo barry recargable | 1 | 0.9973 | 0.9973 · 28 | 0.9895 · 11840 | 0.9790 · 11910 | 0.9561 · 30 | 0.9165 · 31 | 0.9330 · 31 | 0.9622 · 31 |
| 29 | cama ortopedica para mascotas | 1 | 0.9954 | 0.9954 · 29 | 0.9856 · 11843 | 0.9735 · 11911 | 0.9487 · 13586 | 0.9072 · 32 | 0.9252 · 32 | 0.9555 · 32 |
| 30 | bolso para dama 20241 | 1 | 0.9935 | 0.9936 · 30 | 0.9879 · 11841 | 0.9790 · 11909 | 0.9584 · 27 | 0.9209 · 27 | 0.9359 · 27 | 0.9636 · 30 |
| 31 | kit reloj + audifonos pro2 + estuche + consola | 1 | 0.9920 | 0.9920 · 31 | 0.9781 · 14374 | 0.9630 · 11912 | 0.9342 · 13587 | 0.8892 · 14761 | 0.9100 · 33 | 0.9427 · 14437 |
| 32 | chocolatera portátil 4 en 1 eléctrica | 1 | 0.9917 | 0.9918 · 32 | 0.9871 · 11842 | 0.9791 · 11908 | 0.9595 · 25 | 0.9231 · 25 | 0.9374 · 26 | 0.9644 · 26 |
| 33 | reloj cartier hombre r2 | 1 | 0.9914 | 0.9914 · 33 | 0.9770 · 14376 | 0.9614 · 11915 | 0.9320 · 13590 | 0.8864 · 14765 | 0.9077 · 36 | 0.9408 · 14440 |
| 34 | sabana bambú 400 hilos gris oscuro | 1 | 0.9910 | 0.9910 · 34 | 0.9769 · 14377 | 0.9617 · 11914 | 0.9327 · 13589 | 0.8875 · 14764 | 0.9085 · 35 | 0.9413 · 14439 |
| 35 | calzado zapato ortopédico versalles | 1 | 0.9907 | 0.9907 · 35 | 0.9770 · 14375 | 0.9620 · 11913 | 0.9334 · 13588 | 0.8886 · 14762 | 0.9093 · 34 | 0.9419 · 14438 |
| 36 | smart watch serie 6 w 26 plus 2022 | 1 | 0.9994 | 0.9994 · 36 | 0.9948 · 28 | 0.9868 · 28 | 0.9672 · 31 | 0.9305 · 33 | 0.9447 · 38 | 0.9719 · 33 |
| 37 | marcadores vinilo x9 punta plana | 1 | 0.9994 | 0.9994 · 37 | 0.9948 · 29 | 0.9868 · 29 | 0.9672 · 32 | 0.9305 · 34 | 0.9447 · 39 | 0.9719 · 34 |
| 38 | chaqueta en cuero tex m20 para hombre | 1 | 0.9994 | 0.9994 · 38 | 0.9948 · 30 | 0.9868 · 30 | 0.9672 · 33 | 0.9305 · 35 | 0.9447 · 40 | 0.9719 · 35 |
| 39 | chaqueta cazadora en gamuza para hombre | 1 | 0.9994 | 0.9994 · 39 | 0.9948 · 31 | 0.9868 · 31 | 0.9672 · 34 | 0.9305 · 36 | 0.9447 · 41 | 0.9719 · 36 |
| 40 | kit mascotas-neceser canino | 1 | 0.9994 | 0.9994 · 40 | 0.9948 · 32 | 0.9868 · 32 | 0.9672 · 35 | 0.9305 · 37 | 0.9447 · 42 | 0.9719 · 37 |
| 41 | camion montable truck andadera | 1 | 0.9994 | 0.9994 · 41 | 0.9948 · 33 | 0.9868 · 33 | 0.9672 · 36 | 0.9305 · 38 | 0.9447 · 43 | 0.9719 · 38 |
| 42 | tenis puma | 1 | 0.9994 | 0.9994 · 42 | 0.9948 · 34 | 0.9868 · 34 | 0.9672 · 37 | 0.9305 · 39 | 0.9447 · 44 | 0.9719 · 39 |
| 43 | camas para perro y gato anti-estres m | 1 | 0.9994 | 0.9994 · 43 | 0.9948 · 35 | 0.9868 · 35 | 0.9672 · 38 | 0.9305 · 40 | 0.9447 · 45 | 0.9719 · 40 |
| 44 | bolso bandolero + i8 ultrabig2.0 | 1 | 0.9994 | 0.9994 · 44 | 0.9948 · 36 | 0.9868 · 36 | 0.9672 · 39 | 0.9305 · 41 | 0.9447 · 46 | 0.9719 · 41 |
| 45 | combo gomas te matcha 3 unds | 1 | 0.9994 | 0.9994 · 45 | 0.9948 · 37 | 0.9868 · 37 | 0.9672 · 40 | 0.9305 · 42 | 0.9447 · 47 | 0.9719 · 42 |
| 46 | peluche gato lucyfer | 1 | 0.9994 | 0.9994 · 46 | 0.9948 · 38 | 0.9868 · 38 | 0.9672 · 41 | 0.9305 · 43 | 0.9447 · 48 | 0.9719 · 43 |
| 47 | homepod mini | 1 | 0.9994 | 0.9994 · 47 | 0.9948 · 39 | 0.9868 · 39 | 0.9672 · 42 | 0.9305 · 44 | 0.9447 · 49 | 0.9719 · 44 |
| 48 | sagrada familia l 08 | 1 | 0.9994 | 0.9994 · 48 | 0.9948 · 40 | 0.9868 · 40 | 0.9672 · 43 | 0.9305 · 45 | 0.9447 · 50 | 0.9719 · 45 |
| 49 | lienzos modernos 04 | 1 | 0.9994 | 0.9994 · 49 | 0.9948 · 41 | 0.9868 · 41 | 0.9672 · 44 | 0.9305 · 46 | 0.9447 · 51 | 0.9719 · 46 |
| 50 | combo ke-ma capsulas + drenador | 1 | 0.9994 | 0.9994 · 50 | 0.9948 · 42 | 0.9868 · 42 | 0.9672 · 45 | 0.9305 · 47 | 0.9447 · 52 | 0.9719 · 47 |

## 3. Top-50 entregable con `refit:0.86`

| rank_v2 | título | k | estado | P(S≤2) | rank_v2 persistido | P persistida |
|---:|---|---:|---|---:|---:|---:|
| 1 | lipoblue boost | 1 | VERIFIED | 0.9948 | 1 | 0.9994 |
| 2 | reloj kairos dama pulso en acero | 1 | VERIFIED | 0.9948 | 2 | 0.9994 |
| 3 | reloj joefox bambu cuero estuch | 1 | VERIFIED | 0.9948 | 3 | 0.9994 |
| 4 | reloj reward metal cronografo | 1 | VERIFIED | 0.9948 | 4 | 0.9994 |
| 5 | 1320g reloj joefox ana-dig metalico | 1 | VERIFIED | 0.9948 | 5 | 0.9994 |
| 6 | k5 reloj matrix + linterna y multiherram | 1 | VERIFIED | 0.9948 | 6 | 0.9994 |
| 7 | smarth g force | 1 | VERIFIED | 0.9948 | 7 | 0.9994 |
| 8 | 2 combo reloj + perfume | 1 | VERIFIED | 0.9948 | 8 | 0.9994 |
| 9 | cepillo de dientes eléctrico sónico | 1 | VERIFIED | 0.9948 | 9 | 0.9994 |
| 10 | malumeta hoverboard 8.5 pulgadas | 1 | VERIFIED | 0.9948 | 10 | 0.9994 |
| 11 | combo shilajit electric original | 1 | VERIFIED | 0.9948 | 11 | 0.9994 |
| 12 | semi gaban formal grecia | 1 | VERIFIED | 0.9948 | 12 | 0.9994 |
| 13 | reposabrazos ajustable giratorio 360 | 1 | VERIFIED | 0.9948 | 13 | 0.9994 |
| 14 | calzado enfermería fit 030 | 1 | VERIFIED | 0.9948 | 14 | 0.9994 |
| 15 | combo reloj casio edifice + perfume gold | 1 | VERIFIED | 0.9948 | 15 | 0.9994 |
| 16 | silla de comedor gongga tapizada | 1 | VERIFIED | 0.9948 | 16 | 0.9994 |
| 17 | tenis running zoomx vaporfly next 3 | 1 | PENDING | 0.9938 | 17 | 0.9990 |
| 18 | reloj joefox rin giratorio | 1 | PENDING | 0.9936 | 18 | 0.9989 |
| 19 | cubrelecho unifaz | 1 | PENDING | 0.9936 | 19 | 0.9989 |
| 20 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9930 | 20 | 0.9987 |
| 21 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9930 | 21 | 0.9987 |
| 22 | casco deportivo motocross enduro bicicle | 1 | PENDING | 0.9930 | 22 | 0.9987 |
| 23 | colageno con citrato madre pag 2 lleve 3 | 1 | PENDING | 0.9923 | 23 | 0.9984 |
| 24 | jeans caballero diesel h8 | 1 | PENDING | 0.9918 | 24 | 0.9982 |
| 25 | calzado mocasín confort titanium slip-on | 1 | PENDING | 0.9906 | 25 | 0.9977 |
| 26 | billetera cuero castell trama | 1 | PENDING | 0.9903 | 26 | 0.9976 |
| 27 | asador tipo barril pequeño en acero inox | 1 | PENDING | 0.9903 | 27 | 0.9976 |
| 28 | smart watch serie 6 w 26 plus 2022 | 1 | VERIFIED | 0.9948 | 36 | 0.9994 |
| 29 | marcadores vinilo x9 punta plana | 1 | VERIFIED | 0.9948 | 37 | 0.9994 |
| 30 | chaqueta en cuero tex m20 para hombre | 1 | VERIFIED | 0.9948 | 38 | 0.9994 |
| 31 | chaqueta cazadora en gamuza para hombre | 1 | VERIFIED | 0.9948 | 39 | 0.9994 |
| 32 | kit mascotas-neceser canino | 1 | VERIFIED | 0.9948 | 40 | 0.9994 |
| 33 | camion montable truck andadera | 1 | VERIFIED | 0.9948 | 41 | 0.9994 |
| 34 | tenis puma | 1 | VERIFIED | 0.9948 | 42 | 0.9994 |
| 35 | camas para perro y gato anti-estres m | 1 | VERIFIED | 0.9948 | 43 | 0.9994 |
| 36 | bolso bandolero + i8 ultrabig2.0 | 1 | VERIFIED | 0.9948 | 44 | 0.9994 |
| 37 | combo gomas te matcha 3 unds | 1 | VERIFIED | 0.9948 | 45 | 0.9994 |
| 38 | peluche gato lucyfer | 1 | VERIFIED | 0.9948 | 46 | 0.9994 |
| 39 | homepod mini | 1 | VERIFIED | 0.9948 | 47 | 0.9994 |
| 40 | sagrada familia l 08 | 1 | VERIFIED | 0.9948 | 48 | 0.9994 |
| 41 | lienzos modernos 04 | 1 | VERIFIED | 0.9948 | 49 | 0.9994 |
| 42 | combo ke-ma capsulas + drenador | 1 | VERIFIED | 0.9948 | 50 | 0.9994 |
| 43 | combo centro educativo | 1 | VERIFIED | 0.9948 | 51 | 0.9994 |
| 44 | pulidor sml inalámbrico m7 | 1 | VERIFIED | 0.9948 | 52 | 0.9994 |
| 45 | combo cariñosito + carpa camping | 1 | VERIFIED | 0.9948 | 53 | 0.9994 |
| 46 | bus del deportivo cali | 1 | VERIFIED | 0.9948 | 54 | 0.9994 |
| 47 | bus nacional vamos todos juntos | 1 | VERIFIED | 0.9948 | 55 | 0.9994 |
| 48 | bus cali estrellas | 1 | VERIFIED | 0.9948 | 56 | 0.9994 |
| 49 | bus nacional verede-blanco | 1 | VERIFIED | 0.9948 | 57 | 0.9994 |
| 50 | bus junior tiburon caricatura | 1 | VERIFIED | 0.9948 | 58 | 0.9994 |

## 3. Top-50 entregable con `refit:0.75`

| rank_v2 | título | k | estado | P(S≤2) | rank_v2 persistido | P persistida |
|---:|---|---:|---|---:|---:|---:|
| 1 | lipoblue boost | 1 | VERIFIED | 0.9868 | 1 | 0.9994 |
| 2 | reloj kairos dama pulso en acero | 1 | VERIFIED | 0.9868 | 2 | 0.9994 |
| 3 | reloj joefox bambu cuero estuch | 1 | VERIFIED | 0.9868 | 3 | 0.9994 |
| 4 | reloj reward metal cronografo | 1 | VERIFIED | 0.9868 | 4 | 0.9994 |
| 5 | 1320g reloj joefox ana-dig metalico | 1 | VERIFIED | 0.9868 | 5 | 0.9994 |
| 6 | k5 reloj matrix + linterna y multiherram | 1 | VERIFIED | 0.9868 | 6 | 0.9994 |
| 7 | smarth g force | 1 | VERIFIED | 0.9868 | 7 | 0.9994 |
| 8 | 2 combo reloj + perfume | 1 | VERIFIED | 0.9868 | 8 | 0.9994 |
| 9 | cepillo de dientes eléctrico sónico | 1 | VERIFIED | 0.9868 | 9 | 0.9994 |
| 10 | malumeta hoverboard 8.5 pulgadas | 1 | VERIFIED | 0.9868 | 10 | 0.9994 |
| 11 | combo shilajit electric original | 1 | VERIFIED | 0.9868 | 11 | 0.9994 |
| 12 | semi gaban formal grecia | 1 | VERIFIED | 0.9868 | 12 | 0.9994 |
| 13 | reposabrazos ajustable giratorio 360 | 1 | VERIFIED | 0.9868 | 13 | 0.9994 |
| 14 | calzado enfermería fit 030 | 1 | VERIFIED | 0.9868 | 14 | 0.9994 |
| 15 | combo reloj casio edifice + perfume gold | 1 | VERIFIED | 0.9868 | 15 | 0.9994 |
| 16 | silla de comedor gongga tapizada | 1 | VERIFIED | 0.9868 | 16 | 0.9994 |
| 17 | tenis running zoomx vaporfly next 3 | 1 | PENDING | 0.9853 | 17 | 0.9990 |
| 18 | reloj joefox rin giratorio | 1 | PENDING | 0.9850 | 18 | 0.9989 |
| 19 | cubrelecho unifaz | 1 | PENDING | 0.9850 | 19 | 0.9989 |
| 20 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9842 | 20 | 0.9987 |
| 21 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9842 | 21 | 0.9987 |
| 22 | casco deportivo motocross enduro bicicle | 1 | PENDING | 0.9842 | 22 | 0.9987 |
| 23 | colageno con citrato madre pag 2 lleve 3 | 1 | PENDING | 0.9831 | 23 | 0.9984 |
| 24 | jeans caballero diesel h8 | 1 | PENDING | 0.9824 | 24 | 0.9982 |
| 25 | calzado mocasín confort titanium slip-on | 1 | PENDING | 0.9806 | 25 | 0.9977 |
| 26 | asador tipo barril pequeño en acero inox | 1 | PENDING | 0.9801 | 27 | 0.9976 |
| 27 | billetera cuero castell trama | 1 | PENDING | 0.9801 | 26 | 0.9976 |
| 28 | smart watch serie 6 w 26 plus 2022 | 1 | VERIFIED | 0.9868 | 36 | 0.9994 |
| 29 | marcadores vinilo x9 punta plana | 1 | VERIFIED | 0.9868 | 37 | 0.9994 |
| 30 | chaqueta en cuero tex m20 para hombre | 1 | VERIFIED | 0.9868 | 38 | 0.9994 |
| 31 | chaqueta cazadora en gamuza para hombre | 1 | VERIFIED | 0.9868 | 39 | 0.9994 |
| 32 | kit mascotas-neceser canino | 1 | VERIFIED | 0.9868 | 40 | 0.9994 |
| 33 | camion montable truck andadera | 1 | VERIFIED | 0.9868 | 41 | 0.9994 |
| 34 | tenis puma | 1 | VERIFIED | 0.9868 | 42 | 0.9994 |
| 35 | camas para perro y gato anti-estres m | 1 | VERIFIED | 0.9868 | 43 | 0.9994 |
| 36 | bolso bandolero + i8 ultrabig2.0 | 1 | VERIFIED | 0.9868 | 44 | 0.9994 |
| 37 | combo gomas te matcha 3 unds | 1 | VERIFIED | 0.9868 | 45 | 0.9994 |
| 38 | peluche gato lucyfer | 1 | VERIFIED | 0.9868 | 46 | 0.9994 |
| 39 | homepod mini | 1 | VERIFIED | 0.9868 | 47 | 0.9994 |
| 40 | sagrada familia l 08 | 1 | VERIFIED | 0.9868 | 48 | 0.9994 |
| 41 | lienzos modernos 04 | 1 | VERIFIED | 0.9868 | 49 | 0.9994 |
| 42 | combo ke-ma capsulas + drenador | 1 | VERIFIED | 0.9868 | 50 | 0.9994 |
| 43 | combo centro educativo | 1 | VERIFIED | 0.9868 | 51 | 0.9994 |
| 44 | pulidor sml inalámbrico m7 | 1 | VERIFIED | 0.9868 | 52 | 0.9994 |
| 45 | combo cariñosito + carpa camping | 1 | VERIFIED | 0.9868 | 53 | 0.9994 |
| 46 | bus del deportivo cali | 1 | VERIFIED | 0.9868 | 54 | 0.9994 |
| 47 | bus nacional vamos todos juntos | 1 | VERIFIED | 0.9868 | 55 | 0.9994 |
| 48 | bus cali estrellas | 1 | VERIFIED | 0.9868 | 56 | 0.9994 |
| 49 | bus nacional verede-blanco | 1 | VERIFIED | 0.9868 | 57 | 0.9994 |
| 50 | bus junior tiburon caricatura | 1 | VERIFIED | 0.9868 | 58 | 0.9994 |

## 3. Top-50 entregable con `refit:0.6`

| rank_v2 | título | k | estado | P(S≤2) | rank_v2 persistido | P persistida |
|---:|---|---:|---|---:|---:|---:|
| 1 | lipoblue boost | 1 | VERIFIED | 0.9672 | 1 | 0.9994 |
| 2 | reloj kairos dama pulso en acero | 1 | VERIFIED | 0.9672 | 2 | 0.9994 |
| 3 | reloj joefox bambu cuero estuch | 1 | VERIFIED | 0.9672 | 3 | 0.9994 |
| 4 | reloj reward metal cronografo | 1 | VERIFIED | 0.9672 | 4 | 0.9994 |
| 5 | 1320g reloj joefox ana-dig metalico | 1 | VERIFIED | 0.9672 | 5 | 0.9994 |
| 6 | k5 reloj matrix + linterna y multiherram | 1 | VERIFIED | 0.9672 | 6 | 0.9994 |
| 7 | smarth g force | 1 | VERIFIED | 0.9672 | 7 | 0.9994 |
| 8 | 2 combo reloj + perfume | 1 | VERIFIED | 0.9672 | 8 | 0.9994 |
| 9 | cepillo de dientes eléctrico sónico | 1 | VERIFIED | 0.9672 | 9 | 0.9994 |
| 10 | malumeta hoverboard 8.5 pulgadas | 1 | VERIFIED | 0.9672 | 10 | 0.9994 |
| 11 | combo shilajit electric original | 1 | VERIFIED | 0.9672 | 11 | 0.9994 |
| 12 | semi gaban formal grecia | 1 | VERIFIED | 0.9672 | 12 | 0.9994 |
| 13 | reposabrazos ajustable giratorio 360 | 1 | VERIFIED | 0.9672 | 13 | 0.9994 |
| 14 | calzado enfermería fit 030 | 1 | VERIFIED | 0.9672 | 14 | 0.9994 |
| 15 | combo reloj casio edifice + perfume gold | 1 | VERIFIED | 0.9672 | 15 | 0.9994 |
| 16 | silla de comedor gongga tapizada | 1 | VERIFIED | 0.9672 | 16 | 0.9994 |
| 17 | tenis running zoomx vaporfly next 3 | 1 | PENDING | 0.9651 | 17 | 0.9990 |
| 18 | reloj joefox rin giratorio | 1 | PENDING | 0.9647 | 18 | 0.9989 |
| 19 | cubrelecho unifaz | 1 | PENDING | 0.9647 | 19 | 0.9989 |
| 20 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9635 | 20 | 0.9987 |
| 21 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9635 | 21 | 0.9987 |
| 22 | casco deportivo motocross enduro bicicle | 1 | PENDING | 0.9635 | 22 | 0.9987 |
| 23 | colageno con citrato madre pag 2 lleve 3 | 1 | PENDING | 0.9620 | 23 | 0.9984 |
| 24 | jeans caballero diesel h8 | 1 | PENDING | 0.9610 | 24 | 0.9982 |
| 25 | chocolatera portátil 4 en 1 eléctrica | 1 | PENDING | 0.9595 | 32 | 0.9917 |
| 26 | calzado mocasín confort titanium slip-on | 1 | PENDING | 0.9586 | 25 | 0.9977 |
| 27 | bolso para dama 20241 | 1 | PENDING | 0.9584 | 30 | 0.9935 |
| 28 | asador tipo barril pequeño en acero inox | 1 | PENDING | 0.9579 | 27 | 0.9976 |
| 29 | billetera cuero castell trama | 1 | PENDING | 0.9578 | 26 | 0.9976 |
| 30 | vibrador conejo barry recargable | 1 | PENDING | 0.9561 | 28 | 0.9973 |
| 31 | smart watch serie 6 w 26 plus 2022 | 1 | VERIFIED | 0.9672 | 36 | 0.9994 |
| 32 | marcadores vinilo x9 punta plana | 1 | VERIFIED | 0.9672 | 37 | 0.9994 |
| 33 | chaqueta en cuero tex m20 para hombre | 1 | VERIFIED | 0.9672 | 38 | 0.9994 |
| 34 | chaqueta cazadora en gamuza para hombre | 1 | VERIFIED | 0.9672 | 39 | 0.9994 |
| 35 | kit mascotas-neceser canino | 1 | VERIFIED | 0.9672 | 40 | 0.9994 |
| 36 | camion montable truck andadera | 1 | VERIFIED | 0.9672 | 41 | 0.9994 |
| 37 | tenis puma | 1 | VERIFIED | 0.9672 | 42 | 0.9994 |
| 38 | camas para perro y gato anti-estres m | 1 | VERIFIED | 0.9672 | 43 | 0.9994 |
| 39 | bolso bandolero + i8 ultrabig2.0 | 1 | VERIFIED | 0.9672 | 44 | 0.9994 |
| 40 | combo gomas te matcha 3 unds | 1 | VERIFIED | 0.9672 | 45 | 0.9994 |
| 41 | peluche gato lucyfer | 1 | VERIFIED | 0.9672 | 46 | 0.9994 |
| 42 | homepod mini | 1 | VERIFIED | 0.9672 | 47 | 0.9994 |
| 43 | sagrada familia l 08 | 1 | VERIFIED | 0.9672 | 48 | 0.9994 |
| 44 | lienzos modernos 04 | 1 | VERIFIED | 0.9672 | 49 | 0.9994 |
| 45 | combo ke-ma capsulas + drenador | 1 | VERIFIED | 0.9672 | 50 | 0.9994 |
| 46 | combo centro educativo | 1 | VERIFIED | 0.9672 | 51 | 0.9994 |
| 47 | pulidor sml inalámbrico m7 | 1 | VERIFIED | 0.9672 | 52 | 0.9994 |
| 48 | combo cariñosito + carpa camping | 1 | VERIFIED | 0.9672 | 53 | 0.9994 |
| 49 | bus del deportivo cali | 1 | VERIFIED | 0.9672 | 54 | 0.9994 |
| 50 | bus nacional vamos todos juntos | 1 | VERIFIED | 0.9672 | 55 | 0.9994 |

## 3. Top-50 entregable con `refit:0.44`

| rank_v2 | título | k | estado | P(S≤2) | rank_v2 persistido | P persistida |
|---:|---|---:|---|---:|---:|---:|
| 1 | colección combo vélez dama | 1 | PENDING | 0.9106 | 14357 | 0.9897 |
| 2 | lipoblue boost | 1 | VERIFIED | 0.9305 | 1 | 0.9994 |
| 3 | reloj kairos dama pulso en acero | 1 | VERIFIED | 0.9305 | 2 | 0.9994 |
| 4 | reloj joefox bambu cuero estuch | 1 | VERIFIED | 0.9305 | 3 | 0.9994 |
| 5 | reloj reward metal cronografo | 1 | VERIFIED | 0.9305 | 4 | 0.9994 |
| 6 | 1320g reloj joefox ana-dig metalico | 1 | VERIFIED | 0.9305 | 5 | 0.9994 |
| 7 | k5 reloj matrix + linterna y multiherram | 1 | VERIFIED | 0.9305 | 6 | 0.9994 |
| 8 | smarth g force | 1 | VERIFIED | 0.9305 | 7 | 0.9994 |
| 9 | 2 combo reloj + perfume | 1 | VERIFIED | 0.9305 | 8 | 0.9994 |
| 10 | cepillo de dientes eléctrico sónico | 1 | VERIFIED | 0.9305 | 9 | 0.9994 |
| 11 | malumeta hoverboard 8.5 pulgadas | 1 | VERIFIED | 0.9305 | 10 | 0.9994 |
| 12 | combo shilajit electric original | 1 | VERIFIED | 0.9305 | 11 | 0.9994 |
| 13 | semi gaban formal grecia | 1 | VERIFIED | 0.9305 | 12 | 0.9994 |
| 14 | reposabrazos ajustable giratorio 360 | 1 | VERIFIED | 0.9305 | 13 | 0.9994 |
| 15 | calzado enfermería fit 030 | 1 | VERIFIED | 0.9305 | 14 | 0.9994 |
| 16 | combo reloj casio edifice + perfume gold | 1 | VERIFIED | 0.9305 | 15 | 0.9994 |
| 17 | silla de comedor gongga tapizada | 1 | VERIFIED | 0.9305 | 16 | 0.9994 |
| 18 | tenis running zoomx vaporfly next 3 | 1 | PENDING | 0.9279 | 17 | 0.9990 |
| 19 | reloj joefox rin giratorio | 1 | PENDING | 0.9274 | 18 | 0.9989 |
| 20 | cubrelecho unifaz | 1 | PENDING | 0.9274 | 19 | 0.9989 |
| 21 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9259 | 20 | 0.9987 |
| 22 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9259 | 21 | 0.9987 |
| 23 | casco deportivo motocross enduro bicicle | 1 | PENDING | 0.9259 | 22 | 0.9987 |
| 24 | colageno con citrato madre pag 2 lleve 3 | 1 | PENDING | 0.9240 | 23 | 0.9984 |
| 25 | chocolatera portátil 4 en 1 eléctrica | 1 | PENDING | 0.9231 | 32 | 0.9917 |
| 26 | jeans caballero diesel h8 | 1 | PENDING | 0.9227 | 24 | 0.9982 |
| 27 | bolso para dama 20241 | 1 | PENDING | 0.9209 | 30 | 0.9935 |
| 28 | calzado mocasín confort titanium slip-on | 1 | PENDING | 0.9196 | 25 | 0.9977 |
| 29 | asador tipo barril pequeño en acero inox | 1 | PENDING | 0.9187 | 27 | 0.9976 |
| 30 | billetera cuero castell trama | 1 | PENDING | 0.9186 | 26 | 0.9976 |
| 31 | vibrador conejo barry recargable | 1 | PENDING | 0.9165 | 28 | 0.9973 |
| 32 | cama ortopedica para mascotas | 1 | PENDING | 0.9072 | 29 | 0.9954 |
| 33 | smart watch serie 6 w 26 plus 2022 | 1 | VERIFIED | 0.9305 | 36 | 0.9994 |
| 34 | marcadores vinilo x9 punta plana | 1 | VERIFIED | 0.9305 | 37 | 0.9994 |
| 35 | chaqueta en cuero tex m20 para hombre | 1 | VERIFIED | 0.9305 | 38 | 0.9994 |
| 36 | chaqueta cazadora en gamuza para hombre | 1 | VERIFIED | 0.9305 | 39 | 0.9994 |
| 37 | kit mascotas-neceser canino | 1 | VERIFIED | 0.9305 | 40 | 0.9994 |
| 38 | camion montable truck andadera | 1 | VERIFIED | 0.9305 | 41 | 0.9994 |
| 39 | tenis puma | 1 | VERIFIED | 0.9305 | 42 | 0.9994 |
| 40 | camas para perro y gato anti-estres m | 1 | VERIFIED | 0.9305 | 43 | 0.9994 |
| 41 | bolso bandolero + i8 ultrabig2.0 | 1 | VERIFIED | 0.9305 | 44 | 0.9994 |
| 42 | combo gomas te matcha 3 unds | 1 | VERIFIED | 0.9305 | 45 | 0.9994 |
| 43 | peluche gato lucyfer | 1 | VERIFIED | 0.9305 | 46 | 0.9994 |
| 44 | homepod mini | 1 | VERIFIED | 0.9305 | 47 | 0.9994 |
| 45 | sagrada familia l 08 | 1 | VERIFIED | 0.9305 | 48 | 0.9994 |
| 46 | lienzos modernos 04 | 1 | VERIFIED | 0.9305 | 49 | 0.9994 |
| 47 | combo ke-ma capsulas + drenador | 1 | VERIFIED | 0.9305 | 50 | 0.9994 |
| 48 | combo centro educativo | 1 | VERIFIED | 0.9305 | 51 | 0.9994 |
| 49 | pulidor sml inalámbrico m7 | 1 | VERIFIED | 0.9305 | 52 | 0.9994 |
| 50 | combo cariñosito + carpa camping | 1 | VERIFIED | 0.9305 | 53 | 0.9994 |

## 3. Top-50 entregable con `fixed:0.44`

| rank_v2 | título | k | estado | P(S≤2) | rank_v2 persistido | P persistida |
|---:|---|---:|---|---:|---:|---:|
| 1 | colección combo vélez dama | 1 | PENDING | 0.9270 | 14357 | 0.9897 |
| 2 | lipoblue boost | 1 | VERIFIED | 0.9447 | 1 | 0.9994 |
| 3 | reloj kairos dama pulso en acero | 1 | VERIFIED | 0.9447 | 2 | 0.9994 |
| 4 | reloj joefox bambu cuero estuch | 1 | VERIFIED | 0.9447 | 3 | 0.9994 |
| 5 | reloj reward metal cronografo | 1 | VERIFIED | 0.9447 | 4 | 0.9994 |
| 6 | 1320g reloj joefox ana-dig metalico | 1 | VERIFIED | 0.9447 | 5 | 0.9994 |
| 7 | k5 reloj matrix + linterna y multiherram | 1 | VERIFIED | 0.9447 | 6 | 0.9994 |
| 8 | smarth g force | 1 | VERIFIED | 0.9447 | 7 | 0.9994 |
| 9 | 2 combo reloj + perfume | 1 | VERIFIED | 0.9447 | 8 | 0.9994 |
| 10 | cepillo de dientes eléctrico sónico | 1 | VERIFIED | 0.9447 | 9 | 0.9994 |
| 11 | malumeta hoverboard 8.5 pulgadas | 1 | VERIFIED | 0.9447 | 10 | 0.9994 |
| 12 | combo shilajit electric original | 1 | VERIFIED | 0.9447 | 11 | 0.9994 |
| 13 | semi gaban formal grecia | 1 | VERIFIED | 0.9447 | 12 | 0.9994 |
| 14 | reposabrazos ajustable giratorio 360 | 1 | VERIFIED | 0.9447 | 13 | 0.9994 |
| 15 | calzado enfermería fit 030 | 1 | VERIFIED | 0.9447 | 14 | 0.9994 |
| 16 | combo reloj casio edifice + perfume gold | 1 | VERIFIED | 0.9447 | 15 | 0.9994 |
| 17 | silla de comedor gongga tapizada | 1 | VERIFIED | 0.9447 | 16 | 0.9994 |
| 18 | tenis running zoomx vaporfly next 3 | 1 | PENDING | 0.9425 | 17 | 0.9990 |
| 19 | reloj joefox rin giratorio | 1 | PENDING | 0.9421 | 18 | 0.9989 |
| 20 | cubrelecho unifaz | 1 | PENDING | 0.9421 | 19 | 0.9989 |
| 21 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9408 | 20 | 0.9987 |
| 22 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9408 | 21 | 0.9987 |
| 23 | casco deportivo motocross enduro bicicle | 1 | PENDING | 0.9408 | 22 | 0.9987 |
| 24 | colageno con citrato madre pag 2 lleve 3 | 1 | PENDING | 0.9392 | 23 | 0.9984 |
| 25 | jeans caballero diesel h8 | 1 | PENDING | 0.9381 | 24 | 0.9982 |
| 26 | chocolatera portátil 4 en 1 eléctrica | 1 | PENDING | 0.9374 | 32 | 0.9917 |
| 27 | bolso para dama 20241 | 1 | PENDING | 0.9359 | 30 | 0.9935 |
| 28 | calzado mocasín confort titanium slip-on | 1 | PENDING | 0.9356 | 25 | 0.9977 |
| 29 | asador tipo barril pequeño en acero inox | 1 | PENDING | 0.9349 | 27 | 0.9976 |
| 30 | billetera cuero castell trama | 1 | PENDING | 0.9348 | 26 | 0.9976 |
| 31 | vibrador conejo barry recargable | 1 | PENDING | 0.9330 | 28 | 0.9973 |
| 32 | cama ortopedica para mascotas | 1 | PENDING | 0.9252 | 29 | 0.9954 |
| 33 | kit reloj + audifonos pro2 + estuche + consola | 1 | PENDING | 0.9100 | 31 | 0.9920 |
| 34 | calzado zapato ortopédico versalles | 1 | PENDING | 0.9093 | 35 | 0.9907 |
| 35 | sabana bambú 400 hilos gris oscuro | 1 | PENDING | 0.9085 | 34 | 0.9910 |
| 36 | reloj cartier hombre r2 | 1 | PENDING | 0.9077 | 33 | 0.9914 |
| 37 | silla plegable reclinable gravedad cero | 1 | PENDING | 0.9070 | 15988 | 0.9788 |
| 38 | smart watch serie 6 w 26 plus 2022 | 1 | VERIFIED | 0.9447 | 36 | 0.9994 |
| 39 | marcadores vinilo x9 punta plana | 1 | VERIFIED | 0.9447 | 37 | 0.9994 |
| 40 | chaqueta en cuero tex m20 para hombre | 1 | VERIFIED | 0.9447 | 38 | 0.9994 |
| 41 | chaqueta cazadora en gamuza para hombre | 1 | VERIFIED | 0.9447 | 39 | 0.9994 |
| 42 | kit mascotas-neceser canino | 1 | VERIFIED | 0.9447 | 40 | 0.9994 |
| 43 | camion montable truck andadera | 1 | VERIFIED | 0.9447 | 41 | 0.9994 |
| 44 | tenis puma | 1 | VERIFIED | 0.9447 | 42 | 0.9994 |
| 45 | camas para perro y gato anti-estres m | 1 | VERIFIED | 0.9447 | 43 | 0.9994 |
| 46 | bolso bandolero + i8 ultrabig2.0 | 1 | VERIFIED | 0.9447 | 44 | 0.9994 |
| 47 | combo gomas te matcha 3 unds | 1 | VERIFIED | 0.9447 | 45 | 0.9994 |
| 48 | peluche gato lucyfer | 1 | VERIFIED | 0.9447 | 46 | 0.9994 |
| 49 | homepod mini | 1 | VERIFIED | 0.9447 | 47 | 0.9994 |
| 50 | sagrada familia l 08 | 1 | VERIFIED | 0.9447 | 48 | 0.9994 |

## 3. Top-50 entregable con `fixed:0.6`

| rank_v2 | título | k | estado | P(S≤2) | rank_v2 persistido | P persistida |
|---:|---|---:|---|---:|---:|---:|
| 1 | colección combo vélez dama | 1 | PENDING | 0.9557 | 14357 | 0.9897 |
| 2 | lipoblue boost | 1 | VERIFIED | 0.9719 | 1 | 0.9994 |
| 3 | reloj kairos dama pulso en acero | 1 | VERIFIED | 0.9719 | 2 | 0.9994 |
| 4 | reloj joefox bambu cuero estuch | 1 | VERIFIED | 0.9719 | 3 | 0.9994 |
| 5 | reloj reward metal cronografo | 1 | VERIFIED | 0.9719 | 4 | 0.9994 |
| 6 | 1320g reloj joefox ana-dig metalico | 1 | VERIFIED | 0.9719 | 5 | 0.9994 |
| 7 | k5 reloj matrix + linterna y multiherram | 1 | VERIFIED | 0.9719 | 6 | 0.9994 |
| 8 | smarth g force | 1 | VERIFIED | 0.9719 | 7 | 0.9994 |
| 9 | 2 combo reloj + perfume | 1 | VERIFIED | 0.9719 | 8 | 0.9994 |
| 10 | cepillo de dientes eléctrico sónico | 1 | VERIFIED | 0.9719 | 9 | 0.9994 |
| 11 | malumeta hoverboard 8.5 pulgadas | 1 | VERIFIED | 0.9719 | 10 | 0.9994 |
| 12 | combo shilajit electric original | 1 | VERIFIED | 0.9719 | 11 | 0.9994 |
| 13 | semi gaban formal grecia | 1 | VERIFIED | 0.9719 | 12 | 0.9994 |
| 14 | reposabrazos ajustable giratorio 360 | 1 | VERIFIED | 0.9719 | 13 | 0.9994 |
| 15 | calzado enfermería fit 030 | 1 | VERIFIED | 0.9719 | 14 | 0.9994 |
| 16 | combo reloj casio edifice + perfume gold | 1 | VERIFIED | 0.9719 | 15 | 0.9994 |
| 17 | silla de comedor gongga tapizada | 1 | VERIFIED | 0.9719 | 16 | 0.9994 |
| 18 | tenis running zoomx vaporfly next 3 | 1 | PENDING | 0.9701 | 17 | 0.9990 |
| 19 | reloj joefox rin giratorio | 1 | PENDING | 0.9697 | 18 | 0.9989 |
| 20 | cubrelecho unifaz | 1 | PENDING | 0.9697 | 19 | 0.9989 |
| 21 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9687 | 20 | 0.9987 |
| 22 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9687 | 21 | 0.9987 |
| 23 | casco deportivo motocross enduro bicicle | 1 | PENDING | 0.9687 | 22 | 0.9987 |
| 24 | colageno con citrato madre pag 2 lleve 3 | 1 | PENDING | 0.9673 | 23 | 0.9984 |
| 25 | jeans caballero diesel h8 | 1 | PENDING | 0.9664 | 24 | 0.9982 |
| 26 | chocolatera portátil 4 en 1 eléctrica | 1 | PENDING | 0.9644 | 32 | 0.9917 |
| 27 | calzado mocasín confort titanium slip-on | 1 | PENDING | 0.9643 | 25 | 0.9977 |
| 28 | asador tipo barril pequeño en acero inox | 1 | PENDING | 0.9637 | 27 | 0.9976 |
| 29 | billetera cuero castell trama | 1 | PENDING | 0.9636 | 26 | 0.9976 |
| 30 | bolso para dama 20241 | 1 | PENDING | 0.9636 | 30 | 0.9935 |
| 31 | vibrador conejo barry recargable | 1 | PENDING | 0.9622 | 28 | 0.9973 |
| 32 | cama ortopedica para mascotas | 1 | PENDING | 0.9555 | 29 | 0.9954 |
| 33 | smart watch serie 6 w 26 plus 2022 | 1 | VERIFIED | 0.9719 | 36 | 0.9994 |
| 34 | marcadores vinilo x9 punta plana | 1 | VERIFIED | 0.9719 | 37 | 0.9994 |
| 35 | chaqueta en cuero tex m20 para hombre | 1 | VERIFIED | 0.9719 | 38 | 0.9994 |
| 36 | chaqueta cazadora en gamuza para hombre | 1 | VERIFIED | 0.9719 | 39 | 0.9994 |
| 37 | kit mascotas-neceser canino | 1 | VERIFIED | 0.9719 | 40 | 0.9994 |
| 38 | camion montable truck andadera | 1 | VERIFIED | 0.9719 | 41 | 0.9994 |
| 39 | tenis puma | 1 | VERIFIED | 0.9719 | 42 | 0.9994 |
| 40 | camas para perro y gato anti-estres m | 1 | VERIFIED | 0.9719 | 43 | 0.9994 |
| 41 | bolso bandolero + i8 ultrabig2.0 | 1 | VERIFIED | 0.9719 | 44 | 0.9994 |
| 42 | combo gomas te matcha 3 unds | 1 | VERIFIED | 0.9719 | 45 | 0.9994 |
| 43 | peluche gato lucyfer | 1 | VERIFIED | 0.9719 | 46 | 0.9994 |
| 44 | homepod mini | 1 | VERIFIED | 0.9719 | 47 | 0.9994 |
| 45 | sagrada familia l 08 | 1 | VERIFIED | 0.9719 | 48 | 0.9994 |
| 46 | lienzos modernos 04 | 1 | VERIFIED | 0.9719 | 49 | 0.9994 |
| 47 | combo ke-ma capsulas + drenador | 1 | VERIFIED | 0.9719 | 50 | 0.9994 |
| 48 | combo centro educativo | 1 | VERIFIED | 0.9719 | 51 | 0.9994 |
| 49 | pulidor sml inalámbrico m7 | 1 | VERIFIED | 0.9719 | 52 | 0.9994 |
| 50 | combo cariñosito + carpa camping | 1 | VERIFIED | 0.9719 | 53 | 0.9994 |
