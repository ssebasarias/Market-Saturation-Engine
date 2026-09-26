# E5 · Sensibilidad de los ganadores de `cv2.5` a π (cobertura del catálogo) — versión ligera

- Generado: 2026-09-26 00:49 · rama `exp/fusion-psf2` · commit `13c2c92` · 602 s · solo lectura
- Comando: `py scripts/exp/pi_sensitivity_lite.py --build cv2.5 --pis 1.0,0.86,0.75,0.60,0.44 --top 50 --out docs/evidencia/exp-fusion-psf2/e5-pi-qrecal-cv2.5-lite.md --q-recal 1.7286,1.0 --json-out docs/evidencia/exp-fusion-psf2/e5-pi-qrecal-cv2.5-lite.json`
- **`q` recalibrada**: q' = σ(1.7286 + 1.0·logit q) en las unidades grises pendientes (y las imputadas), tras calibrar la imputación con la `q` original; la `q` de una unidad con varios pares es 1 − Π(1 − p), así que aplicar la curva a la unidad es una aproximación. Las filas «siguen / salen / entran» comparan con lo persistido (π = 1, `q` sin recalibrar).
- Reconstruye el posterior de cada clúster desde `winners_v2.breakdown` y el orden desde `ranking_breakdown` (solo cambia la banda de lfdr). Mismas funciones que `score_winners_v2` (`stats.fit_prior`, `posterior_s`, `bayes_fdr_select`, `ranking.lfdr_band`). `refit` = prior de S re-ajustado con π (lo que hace el comando con `--pi`); `fixed` = prior de π = 1 fijo.
- Unidades pendientes truncadas a 10 en `breakdown`: 24,625 clústeres; de ellos 20,789 son elegibles (pueden ser candidatos) y en 20,719 se calibró una `q` común para las unidades que faltan (P(S ≤ 2) con π = 1 = el persistido); el resto usa la `q` media de sus unidades listadas.
- Prior re-ajustado con π = 1: r = 0.15978, μ = 0.30417 (persistido r = 0.15978, μ = 0.30417).
- Reproducción con π = 1: en la corrida sin `--q-recal` (misma imputación); aquí la `q` cambia a propósito.

## 1. Candidatos y entregables por π

`P(S≤2 | k=1)` = cabeza de la lista: k = 1 con foto (ρ = 0.88), sin unidades pendientes, λ del build.

| corrida | prior r / μ / E[S] | P(S≤2 \| k=1) | candidatos | FDR conj. | corte P | entregables | cand. siguen / salen / entran | entreg. siguen / salen / entran | top-50 / 100 / 500 comunes | top-100 persistido aún entregable | k=1 / k=2 | VERIFIED / PENDING / UNVERIFIED |
|---|---|---:|---:|---:|---:|---:|---|---|---|---:|---|---|
| refit:1.0 | 0.1598 / 0.3042 / 1.304 | 0.9994 | 40,533 | 0.0289 | 0.8 | 19,053 | 40,533 / 10,765 / 0 | 19,053 / 5,738 / 0 | 40 / 90 / 434 | 100 | 39,862 / 671 | 21,665 / 16,953 / 1,915 |
| refit:0.86 | 0.1532 / 0.3359 / 1.336 | 0.9948 | 39,255 | 0.0376 | 0.8 | 18,403 | 39,255 / 12,043 / 0 | 18,403 / 6,388 / 0 | 31 / 81 / 406 | 100 | 38,778 / 477 | 21,652 / 15,688 / 1,915 |
| refit:0.75 | 0.1470 / 0.3664 / 1.366 | 0.9868 | 37,648 | 0.0445 | 0.8001 | 17,517 | 37,648 / 13,650 / 0 | 17,517 / 7,274 / 0 | 31 / 81 / 406 | 100 | 37,648 / 0 | 21,174 / 14,560 / 1,914 |
| refit:0.6 | 0.1364 / 0.4195 / 1.420 | 0.9672 | 35,760 | 0.0622 | 0.8 | 16,560 | 35,760 / 15,538 / 0 | 16,560 / 8,231 / 0 | 34 / 84 / 420 | 98 | 35,760 / 0 | 21,174 / 12,672 / 1,914 |
| refit:0.44 | 0.1211 / 0.4993 / 1.499 | 0.9305 | 32,797 | 0.0922 | 0.8 | 15,063 | 32,797 / 18,501 / 0 | 15,063 / 9,728 / 0 | 37 / 87 / 426 | 96 | 32,797 / 0 | 21,135 / 9,748 / 1,914 |

## 2. El top-50 entregable persistido (π = 1) con cada π

Cada celda: P(S ≤ 2) · `rank_v2` (— = deja de ser entregable).

| # | título | k | P persistida | refit:1.0 | refit:0.86 | refit:0.75 | refit:0.6 | refit:0.44 |
|---:|---|---:|---:|---|---|---|---|---|
| 1 | lipoblue boost | 1 | 0.9994 | 0.9994 · 1 | 0.9948 · 1 | 0.9868 · 1 | 0.9672 · 1 | 0.9305 · 1 |
| 2 | reloj kairos dama pulso en acero | 1 | 0.9994 | 0.9994 · 2 | 0.9948 · 2 | 0.9868 · 2 | 0.9672 · 2 | 0.9305 · 2 |
| 3 | reloj joefox bambu cuero estuch | 1 | 0.9994 | 0.9994 · 3 | 0.9948 · 3 | 0.9868 · 3 | 0.9672 · 3 | 0.9305 · 3 |
| 4 | reloj reward metal cronografo | 1 | 0.9994 | 0.9994 · 4 | 0.9948 · 4 | 0.9868 · 4 | 0.9672 · 4 | 0.9305 · 4 |
| 5 | 1320g reloj joefox ana-dig metalico | 1 | 0.9994 | 0.9994 · 5 | 0.9948 · 5 | 0.9868 · 5 | 0.9672 · 5 | 0.9305 · 5 |
| 6 | k5 reloj matrix + linterna y multiherram | 1 | 0.9994 | 0.9994 · 6 | 0.9948 · 6 | 0.9868 · 6 | 0.9672 · 6 | 0.9305 · 6 |
| 7 | smarth g force | 1 | 0.9994 | 0.9994 · 7 | 0.9948 · 7 | 0.9868 · 7 | 0.9672 · 7 | 0.9305 · 7 |
| 8 | 2 combo reloj + perfume | 1 | 0.9994 | 0.9994 · 8 | 0.9948 · 8 | 0.9868 · 8 | 0.9672 · 8 | 0.9305 · 8 |
| 9 | cepillo de dientes eléctrico sónico | 1 | 0.9994 | 0.9994 · 9 | 0.9948 · 9 | 0.9868 · 9 | 0.9672 · 9 | 0.9305 · 9 |
| 10 | malumeta hoverboard 8.5 pulgadas | 1 | 0.9994 | 0.9994 · 10 | 0.9948 · 10 | 0.9868 · 10 | 0.9672 · 10 | 0.9305 · 10 |
| 11 | combo shilajit electric original | 1 | 0.9994 | 0.9994 · 11 | 0.9948 · 11 | 0.9868 · 11 | 0.9672 · 11 | 0.9305 · 11 |
| 12 | semi gaban formal grecia | 1 | 0.9994 | 0.9994 · 12 | 0.9948 · 12 | 0.9868 · 12 | 0.9672 · 12 | 0.9305 · 12 |
| 13 | reposabrazos ajustable giratorio 360 | 1 | 0.9994 | 0.9994 · 13 | 0.9948 · 13 | 0.9868 · 13 | 0.9672 · 13 | 0.9305 · 13 |
| 14 | calzado enfermería fit 030 | 1 | 0.9994 | 0.9994 · 14 | 0.9948 · 14 | 0.9868 · 14 | 0.9672 · 14 | 0.9305 · 14 |
| 15 | combo reloj casio edifice + perfume gold | 1 | 0.9994 | 0.9994 · 15 | 0.9948 · 15 | 0.9868 · 15 | 0.9672 · 15 | 0.9305 · 15 |
| 16 | silla de comedor gongga tapizada | 1 | 0.9994 | 0.9994 · 16 | 0.9948 · 16 | 0.9868 · 16 | 0.9672 · 16 | 0.9305 · 16 |
| 17 | tenis running zoomx vaporfly next 3 | 1 | 0.9990 | 0.9973 · 17 | 0.9893 · 9777 | 0.9787 · 9777 | 0.9558 · 17 | 0.9160 · 17 |
| 18 | reloj joefox rin giratorio | 1 | 0.9989 | 0.9969 · 18 | 0.9884 · 9778 | 0.9773 · 9778 | 0.9538 · 18 | 0.9135 · 18 |
| 19 | cubrelecho unifaz | 1 | 0.9989 | 0.9969 · 19 | 0.9884 · 9779 | 0.9773 · 9779 | 0.9538 · 19 | 0.9135 · 19 |
| 20 | reloj joefox metalico hombre dig | 1 | 0.9987 | 0.9957 · 20 | 0.9853 · 9780 | 0.9728 · 9780 | 0.9474 · 10514 | 0.9054 · 20 |
| 21 | reloj joefox metalico hombre dig | 1 | 0.9987 | 0.9957 · 21 | 0.9853 · 9781 | 0.9728 · 9781 | 0.9474 · 10515 | 0.9054 · 21 |
| 22 | casco deportivo motocross enduro bicicle | 1 | 0.9987 | 0.9957 · 22 | 0.9853 · 9782 | 0.9728 · 9782 | 0.9474 · 10516 | 0.9054 · 22 |
| 23 | colageno con citrato madre pag 2 lleve 3 | 1 | 0.9984 | 0.9931 · 23 | 0.9805 · 9783 | 0.9663 · 9783 | 0.9388 · 10517 | 0.8949 · 10830 |
| 24 | jeans caballero diesel h8 | 1 | 0.9982 | 0.9915 · 24 | 0.9774 · 11115 | 0.9621 · 9784 | 0.9332 · 10518 | 0.8879 · 10832 |
| 25 | calzado mocasín confort titanium slip-on | 1 | 0.9977 | 0.9868 · 11594 | 0.9695 · 11117 | 0.9518 · 9786 | 0.9197 · 10521 | 0.8716 · 10834 |
| 26 | billetera cuero castell trama | 1 | 0.9976 | 0.9906 · 25 | 0.9720 · 11116 | 0.9532 · 9785 | 0.9198 · 10520 | 0.8704 · 10835 |
| 27 | asador tipo barril pequeño en acero inox | 1 | 0.9976 | 0.9871 · 11593 | 0.9689 · 11118 | 0.9504 · 9787 | 0.9173 · 10523 | 0.8683 · 10836 |
| 28 | vibrador conejo barry recargable | 1 | 0.9973 | 0.9892 · 11592 | 0.9685 · 11119 | 0.9481 · 11889 | 0.9126 · 10524 | 0.8612 · 10837 |
| 29 | cama ortopedica para mascotas | 1 | 0.9954 | 0.9680 · 12656 | 0.9394 · 12978 | 0.9130 · 11893 | 0.8700 · 13540 | 0.8119 · 10839 |
| 30 | bolso para dama 20241 | 1 | 0.9935 | 0.9674 · 12657 | 0.9570 · 11120 | 0.9446 · 11891 | 0.9196 · 10522 | 0.8785 · 10833 |
| 31 | kit reloj + audifonos pro2 + estuche + consola | 1 | 0.9920 | 0.9411 · 14785 | 0.9002 · 12979 | 0.8644 · 14847 | 0.8095 · 13541 | 0.7408 · — |
| 32 | chocolatera portátil 4 en 1 eléctrica | 1 | 0.9917 | 0.9580 · 12659 | 0.9531 · 11121 | 0.9450 · 11890 | 0.9257 · 10519 | 0.8901 · 10831 |
| 33 | reloj cartier hombre r2 | 1 | 0.9914 | 0.9380 · 14786 | 0.8954 · 15612 | 0.8585 · 14848 | 0.8021 · 13542 | 0.7320 · — |
| 34 | sabana bambú 400 hilos gris oscuro | 1 | 0.9910 | 0.9218 · 14788 | 0.8809 · 15613 | 0.8454 · 14849 | 0.7909 · — | 0.7230 · — |
| 35 | calzado zapato ortopédico versalles | 1 | 0.9907 | 0.9089 · 14789 | 0.8695 · 15614 | 0.8351 · 14850 | 0.7823 · — | 0.7161 · — |
| 36 | smart watch serie 6 w 26 plus 2022 | 1 | 0.9994 | 0.9994 · 26 | 0.9948 · 17 | 0.9868 · 17 | 0.9672 · 20 | 0.9305 · 23 |
| 37 | marcadores vinilo x9 punta plana | 1 | 0.9994 | 0.9994 · 27 | 0.9948 · 18 | 0.9868 · 18 | 0.9672 · 21 | 0.9305 · 24 |
| 38 | chaqueta en cuero tex m20 para hombre | 1 | 0.9994 | 0.9994 · 28 | 0.9948 · 19 | 0.9868 · 19 | 0.9672 · 22 | 0.9305 · 25 |
| 39 | chaqueta cazadora en gamuza para hombre | 1 | 0.9994 | 0.9994 · 29 | 0.9948 · 20 | 0.9868 · 20 | 0.9672 · 23 | 0.9305 · 26 |
| 40 | kit mascotas-neceser canino | 1 | 0.9994 | 0.9994 · 30 | 0.9948 · 21 | 0.9868 · 21 | 0.9672 · 24 | 0.9305 · 27 |
| 41 | camion montable truck andadera | 1 | 0.9994 | 0.9994 · 31 | 0.9948 · 22 | 0.9868 · 22 | 0.9672 · 25 | 0.9305 · 28 |
| 42 | tenis puma | 1 | 0.9994 | 0.9994 · 32 | 0.9948 · 23 | 0.9868 · 23 | 0.9672 · 26 | 0.9305 · 29 |
| 43 | camas para perro y gato anti-estres m | 1 | 0.9994 | 0.9994 · 33 | 0.9948 · 24 | 0.9868 · 24 | 0.9672 · 27 | 0.9305 · 30 |
| 44 | bolso bandolero + i8 ultrabig2.0 | 1 | 0.9994 | 0.9994 · 34 | 0.9948 · 25 | 0.9868 · 25 | 0.9672 · 28 | 0.9305 · 31 |
| 45 | combo gomas te matcha 3 unds | 1 | 0.9994 | 0.9994 · 35 | 0.9948 · 26 | 0.9868 · 26 | 0.9672 · 29 | 0.9305 · 32 |
| 46 | peluche gato lucyfer | 1 | 0.9994 | 0.9994 · 36 | 0.9948 · 27 | 0.9868 · 27 | 0.9672 · 30 | 0.9305 · 33 |
| 47 | homepod mini | 1 | 0.9994 | 0.9994 · 37 | 0.9948 · 28 | 0.9868 · 28 | 0.9672 · 31 | 0.9305 · 34 |
| 48 | sagrada familia l 08 | 1 | 0.9994 | 0.9994 · 38 | 0.9948 · 29 | 0.9868 · 29 | 0.9672 · 32 | 0.9305 · 35 |
| 49 | lienzos modernos 04 | 1 | 0.9994 | 0.9994 · 39 | 0.9948 · 30 | 0.9868 · 30 | 0.9672 · 33 | 0.9305 · 36 |
| 50 | combo ke-ma capsulas + drenador | 1 | 0.9994 | 0.9994 · 40 | 0.9948 · 31 | 0.9868 · 31 | 0.9672 · 34 | 0.9305 · 37 |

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
| 17 | smart watch serie 6 w 26 plus 2022 | 1 | VERIFIED | 0.9948 | 36 | 0.9994 |
| 18 | marcadores vinilo x9 punta plana | 1 | VERIFIED | 0.9948 | 37 | 0.9994 |
| 19 | chaqueta en cuero tex m20 para hombre | 1 | VERIFIED | 0.9948 | 38 | 0.9994 |
| 20 | chaqueta cazadora en gamuza para hombre | 1 | VERIFIED | 0.9948 | 39 | 0.9994 |
| 21 | kit mascotas-neceser canino | 1 | VERIFIED | 0.9948 | 40 | 0.9994 |
| 22 | camion montable truck andadera | 1 | VERIFIED | 0.9948 | 41 | 0.9994 |
| 23 | tenis puma | 1 | VERIFIED | 0.9948 | 42 | 0.9994 |
| 24 | camas para perro y gato anti-estres m | 1 | VERIFIED | 0.9948 | 43 | 0.9994 |
| 25 | bolso bandolero + i8 ultrabig2.0 | 1 | VERIFIED | 0.9948 | 44 | 0.9994 |
| 26 | combo gomas te matcha 3 unds | 1 | VERIFIED | 0.9948 | 45 | 0.9994 |
| 27 | peluche gato lucyfer | 1 | VERIFIED | 0.9948 | 46 | 0.9994 |
| 28 | homepod mini | 1 | VERIFIED | 0.9948 | 47 | 0.9994 |
| 29 | sagrada familia l 08 | 1 | VERIFIED | 0.9948 | 48 | 0.9994 |
| 30 | lienzos modernos 04 | 1 | VERIFIED | 0.9948 | 49 | 0.9994 |
| 31 | combo ke-ma capsulas + drenador | 1 | VERIFIED | 0.9948 | 50 | 0.9994 |
| 32 | combo centro educativo | 1 | VERIFIED | 0.9948 | 51 | 0.9994 |
| 33 | pulidor sml inalámbrico m7 | 1 | VERIFIED | 0.9948 | 52 | 0.9994 |
| 34 | combo cariñosito + carpa camping | 1 | VERIFIED | 0.9948 | 53 | 0.9994 |
| 35 | bus del deportivo cali | 1 | VERIFIED | 0.9948 | 54 | 0.9994 |
| 36 | bus nacional vamos todos juntos | 1 | VERIFIED | 0.9948 | 55 | 0.9994 |
| 37 | bus cali estrellas | 1 | VERIFIED | 0.9948 | 56 | 0.9994 |
| 38 | bus nacional verede-blanco | 1 | VERIFIED | 0.9948 | 57 | 0.9994 |
| 39 | bus junior tiburon caricatura | 1 | VERIFIED | 0.9948 | 58 | 0.9994 |
| 40 | ropon ovejero piel durazno unicolor ca | 1 | VERIFIED | 0.9948 | 59 | 0.9994 |
| 41 | bus cootranshuila un piso | 1 | VERIFIED | 0.9948 | 60 | 0.9994 |
| 42 | combo 3 lady g force + estuche original | 1 | VERIFIED | 0.9948 | 61 | 0.9994 |
| 43 | kit masajeador + crema depilatoria cara | 1 | VERIFIED | 0.9948 | 62 | 0.9994 |
| 44 | combo de halloween | 1 | VERIFIED | 0.9948 | 63 | 0.9994 |
| 45 | combo rasurador dama + limpiador facial | 1 | VERIFIED | 0.9948 | 64 | 0.9994 |
| 46 | maleta con pantalla smart led | 1 | VERIFIED | 0.9948 | 65 | 0.9994 |
| 47 | combo tableta dino + organeta teclado | 1 | VERIFIED | 0.9948 | 66 | 0.9994 |
| 48 | reloj joefox cuatro en uno | 1 | VERIFIED | 0.9948 | 67 | 0.9994 |
| 49 | seis estrellas enojadas | 1 | VERIFIED | 0.9948 | 68 | 0.9994 |
| 50 | cartera dama corcho | 1 | VERIFIED | 0.9948 | 69 | 0.9994 |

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
| 17 | smart watch serie 6 w 26 plus 2022 | 1 | VERIFIED | 0.9868 | 36 | 0.9994 |
| 18 | marcadores vinilo x9 punta plana | 1 | VERIFIED | 0.9868 | 37 | 0.9994 |
| 19 | chaqueta en cuero tex m20 para hombre | 1 | VERIFIED | 0.9868 | 38 | 0.9994 |
| 20 | chaqueta cazadora en gamuza para hombre | 1 | VERIFIED | 0.9868 | 39 | 0.9994 |
| 21 | kit mascotas-neceser canino | 1 | VERIFIED | 0.9868 | 40 | 0.9994 |
| 22 | camion montable truck andadera | 1 | VERIFIED | 0.9868 | 41 | 0.9994 |
| 23 | tenis puma | 1 | VERIFIED | 0.9868 | 42 | 0.9994 |
| 24 | camas para perro y gato anti-estres m | 1 | VERIFIED | 0.9868 | 43 | 0.9994 |
| 25 | bolso bandolero + i8 ultrabig2.0 | 1 | VERIFIED | 0.9868 | 44 | 0.9994 |
| 26 | combo gomas te matcha 3 unds | 1 | VERIFIED | 0.9868 | 45 | 0.9994 |
| 27 | peluche gato lucyfer | 1 | VERIFIED | 0.9868 | 46 | 0.9994 |
| 28 | homepod mini | 1 | VERIFIED | 0.9868 | 47 | 0.9994 |
| 29 | sagrada familia l 08 | 1 | VERIFIED | 0.9868 | 48 | 0.9994 |
| 30 | lienzos modernos 04 | 1 | VERIFIED | 0.9868 | 49 | 0.9994 |
| 31 | combo ke-ma capsulas + drenador | 1 | VERIFIED | 0.9868 | 50 | 0.9994 |
| 32 | combo centro educativo | 1 | VERIFIED | 0.9868 | 51 | 0.9994 |
| 33 | pulidor sml inalámbrico m7 | 1 | VERIFIED | 0.9868 | 52 | 0.9994 |
| 34 | combo cariñosito + carpa camping | 1 | VERIFIED | 0.9868 | 53 | 0.9994 |
| 35 | bus del deportivo cali | 1 | VERIFIED | 0.9868 | 54 | 0.9994 |
| 36 | bus nacional vamos todos juntos | 1 | VERIFIED | 0.9868 | 55 | 0.9994 |
| 37 | bus cali estrellas | 1 | VERIFIED | 0.9868 | 56 | 0.9994 |
| 38 | bus nacional verede-blanco | 1 | VERIFIED | 0.9868 | 57 | 0.9994 |
| 39 | bus junior tiburon caricatura | 1 | VERIFIED | 0.9868 | 58 | 0.9994 |
| 40 | ropon ovejero piel durazno unicolor ca | 1 | VERIFIED | 0.9868 | 59 | 0.9994 |
| 41 | bus cootranshuila un piso | 1 | VERIFIED | 0.9868 | 60 | 0.9994 |
| 42 | combo 3 lady g force + estuche original | 1 | VERIFIED | 0.9868 | 61 | 0.9994 |
| 43 | kit masajeador + crema depilatoria cara | 1 | VERIFIED | 0.9868 | 62 | 0.9994 |
| 44 | combo de halloween | 1 | VERIFIED | 0.9868 | 63 | 0.9994 |
| 45 | combo rasurador dama + limpiador facial | 1 | VERIFIED | 0.9868 | 64 | 0.9994 |
| 46 | maleta con pantalla smart led | 1 | VERIFIED | 0.9868 | 65 | 0.9994 |
| 47 | combo tableta dino + organeta teclado | 1 | VERIFIED | 0.9868 | 66 | 0.9994 |
| 48 | reloj joefox cuatro en uno | 1 | VERIFIED | 0.9868 | 67 | 0.9994 |
| 49 | seis estrellas enojadas | 1 | VERIFIED | 0.9868 | 68 | 0.9994 |
| 50 | cartera dama corcho | 1 | VERIFIED | 0.9868 | 69 | 0.9994 |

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
| 17 | tenis running zoomx vaporfly next 3 | 1 | PENDING | 0.9558 | 17 | 0.9990 |
| 18 | reloj joefox rin giratorio | 1 | PENDING | 0.9538 | 18 | 0.9989 |
| 19 | cubrelecho unifaz | 1 | PENDING | 0.9538 | 19 | 0.9989 |
| 20 | smart watch serie 6 w 26 plus 2022 | 1 | VERIFIED | 0.9672 | 36 | 0.9994 |
| 21 | marcadores vinilo x9 punta plana | 1 | VERIFIED | 0.9672 | 37 | 0.9994 |
| 22 | chaqueta en cuero tex m20 para hombre | 1 | VERIFIED | 0.9672 | 38 | 0.9994 |
| 23 | chaqueta cazadora en gamuza para hombre | 1 | VERIFIED | 0.9672 | 39 | 0.9994 |
| 24 | kit mascotas-neceser canino | 1 | VERIFIED | 0.9672 | 40 | 0.9994 |
| 25 | camion montable truck andadera | 1 | VERIFIED | 0.9672 | 41 | 0.9994 |
| 26 | tenis puma | 1 | VERIFIED | 0.9672 | 42 | 0.9994 |
| 27 | camas para perro y gato anti-estres m | 1 | VERIFIED | 0.9672 | 43 | 0.9994 |
| 28 | bolso bandolero + i8 ultrabig2.0 | 1 | VERIFIED | 0.9672 | 44 | 0.9994 |
| 29 | combo gomas te matcha 3 unds | 1 | VERIFIED | 0.9672 | 45 | 0.9994 |
| 30 | peluche gato lucyfer | 1 | VERIFIED | 0.9672 | 46 | 0.9994 |
| 31 | homepod mini | 1 | VERIFIED | 0.9672 | 47 | 0.9994 |
| 32 | sagrada familia l 08 | 1 | VERIFIED | 0.9672 | 48 | 0.9994 |
| 33 | lienzos modernos 04 | 1 | VERIFIED | 0.9672 | 49 | 0.9994 |
| 34 | combo ke-ma capsulas + drenador | 1 | VERIFIED | 0.9672 | 50 | 0.9994 |
| 35 | combo centro educativo | 1 | VERIFIED | 0.9672 | 51 | 0.9994 |
| 36 | pulidor sml inalámbrico m7 | 1 | VERIFIED | 0.9672 | 52 | 0.9994 |
| 37 | combo cariñosito + carpa camping | 1 | VERIFIED | 0.9672 | 53 | 0.9994 |
| 38 | bus del deportivo cali | 1 | VERIFIED | 0.9672 | 54 | 0.9994 |
| 39 | bus nacional vamos todos juntos | 1 | VERIFIED | 0.9672 | 55 | 0.9994 |
| 40 | bus cali estrellas | 1 | VERIFIED | 0.9672 | 56 | 0.9994 |
| 41 | bus nacional verede-blanco | 1 | VERIFIED | 0.9672 | 57 | 0.9994 |
| 42 | bus junior tiburon caricatura | 1 | VERIFIED | 0.9672 | 58 | 0.9994 |
| 43 | ropon ovejero piel durazno unicolor ca | 1 | VERIFIED | 0.9672 | 59 | 0.9994 |
| 44 | bus cootranshuila un piso | 1 | VERIFIED | 0.9672 | 60 | 0.9994 |
| 45 | combo 3 lady g force + estuche original | 1 | VERIFIED | 0.9672 | 61 | 0.9994 |
| 46 | kit masajeador + crema depilatoria cara | 1 | VERIFIED | 0.9672 | 62 | 0.9994 |
| 47 | combo de halloween | 1 | VERIFIED | 0.9672 | 63 | 0.9994 |
| 48 | combo rasurador dama + limpiador facial | 1 | VERIFIED | 0.9672 | 64 | 0.9994 |
| 49 | maleta con pantalla smart led | 1 | VERIFIED | 0.9672 | 65 | 0.9994 |
| 50 | combo tableta dino + organeta teclado | 1 | VERIFIED | 0.9672 | 66 | 0.9994 |

## 3. Top-50 entregable con `refit:0.44`

| rank_v2 | título | k | estado | P(S≤2) | rank_v2 persistido | P persistida |
|---:|---|---:|---|---:|---:|---:|
| 1 | lipoblue boost | 1 | VERIFIED | 0.9305 | 1 | 0.9994 |
| 2 | reloj kairos dama pulso en acero | 1 | VERIFIED | 0.9305 | 2 | 0.9994 |
| 3 | reloj joefox bambu cuero estuch | 1 | VERIFIED | 0.9305 | 3 | 0.9994 |
| 4 | reloj reward metal cronografo | 1 | VERIFIED | 0.9305 | 4 | 0.9994 |
| 5 | 1320g reloj joefox ana-dig metalico | 1 | VERIFIED | 0.9305 | 5 | 0.9994 |
| 6 | k5 reloj matrix + linterna y multiherram | 1 | VERIFIED | 0.9305 | 6 | 0.9994 |
| 7 | smarth g force | 1 | VERIFIED | 0.9305 | 7 | 0.9994 |
| 8 | 2 combo reloj + perfume | 1 | VERIFIED | 0.9305 | 8 | 0.9994 |
| 9 | cepillo de dientes eléctrico sónico | 1 | VERIFIED | 0.9305 | 9 | 0.9994 |
| 10 | malumeta hoverboard 8.5 pulgadas | 1 | VERIFIED | 0.9305 | 10 | 0.9994 |
| 11 | combo shilajit electric original | 1 | VERIFIED | 0.9305 | 11 | 0.9994 |
| 12 | semi gaban formal grecia | 1 | VERIFIED | 0.9305 | 12 | 0.9994 |
| 13 | reposabrazos ajustable giratorio 360 | 1 | VERIFIED | 0.9305 | 13 | 0.9994 |
| 14 | calzado enfermería fit 030 | 1 | VERIFIED | 0.9305 | 14 | 0.9994 |
| 15 | combo reloj casio edifice + perfume gold | 1 | VERIFIED | 0.9305 | 15 | 0.9994 |
| 16 | silla de comedor gongga tapizada | 1 | VERIFIED | 0.9305 | 16 | 0.9994 |
| 17 | tenis running zoomx vaporfly next 3 | 1 | PENDING | 0.9160 | 17 | 0.9990 |
| 18 | reloj joefox rin giratorio | 1 | PENDING | 0.9135 | 18 | 0.9989 |
| 19 | cubrelecho unifaz | 1 | PENDING | 0.9135 | 19 | 0.9989 |
| 20 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9054 | 20 | 0.9987 |
| 21 | reloj joefox metalico hombre dig | 1 | PENDING | 0.9054 | 21 | 0.9987 |
| 22 | casco deportivo motocross enduro bicicle | 1 | PENDING | 0.9054 | 22 | 0.9987 |
| 23 | smart watch serie 6 w 26 plus 2022 | 1 | VERIFIED | 0.9305 | 36 | 0.9994 |
| 24 | marcadores vinilo x9 punta plana | 1 | VERIFIED | 0.9305 | 37 | 0.9994 |
| 25 | chaqueta en cuero tex m20 para hombre | 1 | VERIFIED | 0.9305 | 38 | 0.9994 |
| 26 | chaqueta cazadora en gamuza para hombre | 1 | VERIFIED | 0.9305 | 39 | 0.9994 |
| 27 | kit mascotas-neceser canino | 1 | VERIFIED | 0.9305 | 40 | 0.9994 |
| 28 | camion montable truck andadera | 1 | VERIFIED | 0.9305 | 41 | 0.9994 |
| 29 | tenis puma | 1 | VERIFIED | 0.9305 | 42 | 0.9994 |
| 30 | camas para perro y gato anti-estres m | 1 | VERIFIED | 0.9305 | 43 | 0.9994 |
| 31 | bolso bandolero + i8 ultrabig2.0 | 1 | VERIFIED | 0.9305 | 44 | 0.9994 |
| 32 | combo gomas te matcha 3 unds | 1 | VERIFIED | 0.9305 | 45 | 0.9994 |
| 33 | peluche gato lucyfer | 1 | VERIFIED | 0.9305 | 46 | 0.9994 |
| 34 | homepod mini | 1 | VERIFIED | 0.9305 | 47 | 0.9994 |
| 35 | sagrada familia l 08 | 1 | VERIFIED | 0.9305 | 48 | 0.9994 |
| 36 | lienzos modernos 04 | 1 | VERIFIED | 0.9305 | 49 | 0.9994 |
| 37 | combo ke-ma capsulas + drenador | 1 | VERIFIED | 0.9305 | 50 | 0.9994 |
| 38 | combo centro educativo | 1 | VERIFIED | 0.9305 | 51 | 0.9994 |
| 39 | pulidor sml inalámbrico m7 | 1 | VERIFIED | 0.9305 | 52 | 0.9994 |
| 40 | combo cariñosito + carpa camping | 1 | VERIFIED | 0.9305 | 53 | 0.9994 |
| 41 | bus del deportivo cali | 1 | VERIFIED | 0.9305 | 54 | 0.9994 |
| 42 | bus nacional vamos todos juntos | 1 | VERIFIED | 0.9305 | 55 | 0.9994 |
| 43 | bus cali estrellas | 1 | VERIFIED | 0.9305 | 56 | 0.9994 |
| 44 | bus nacional verede-blanco | 1 | VERIFIED | 0.9305 | 57 | 0.9994 |
| 45 | bus junior tiburon caricatura | 1 | VERIFIED | 0.9305 | 58 | 0.9994 |
| 46 | ropon ovejero piel durazno unicolor ca | 1 | VERIFIED | 0.9305 | 59 | 0.9994 |
| 47 | bus cootranshuila un piso | 1 | VERIFIED | 0.9305 | 60 | 0.9994 |
| 48 | combo 3 lady g force + estuche original | 1 | VERIFIED | 0.9305 | 61 | 0.9994 |
| 49 | kit masajeador + crema depilatoria cara | 1 | VERIFIED | 0.9305 | 62 | 0.9994 |
| 50 | combo de halloween | 1 | VERIFIED | 0.9305 | 63 | 0.9994 |
