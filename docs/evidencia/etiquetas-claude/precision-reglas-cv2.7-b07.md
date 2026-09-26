# Precisión por regla de las bandas frente a las etiquetas CLAUDE

- Generado: 2026-09-26 09:09 · BD `mse_dev` · build `cv2.7` · scorer `ps2` (ACCEPT p ≥ 0.5, REJECT p < 0.005)
- Comando: `py scripts/label_rule_precision_report.py --build cv2.7 --scorer ps2 --out docs/evidencia/etiquetas-claude/precision-reglas-cv2.7-b07.md`
- Etiquetas CLAUDE: 1954 pares (b01 300, b02 300, b03 300, b04 362, b05 292, b06 300, b07 100); en `candidate_pairs`: 1752; con decisión en `cv2.7`: 1946; con `p_same` de `ps2`: 1752.
- Regla recalculada con `BANDS_V1` sobre las señales de `candidate_pairs` (`label_calibration.rule_bands`); diferencias con `band_initial` guardado: **23**.
- Precisión de ACCEPT = (SAME + VARIANT) / (SAME + VARIANT + DIFFERENT); de REJECT = DIFFERENT / (DIFFERENT + SAME + VARIANT). Entre corchetes, Wilson 95 %. UNSURE fuera de las dos.
- Sesgo de colas: `winner_neighbor` e `intra` buscan pares difíciles alrededor de los candidatos a ganador; `gray` es una muestra (orden md5) de los pares con visual en [0.80, 0.95); `random`, de todos los pares candidatos entre proveedores. Solo las dos últimas estiman tasas (§5).

## 1. Precisión por regla (motivo de las señales, todas las colas)

Última columna: pares entre proveedores del build `cv2.7` cuya banda final quedó con ese motivo (decididos por las reglas; los que después decidió el scorer cuentan en §3).

**ACCEPT**

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión | pares en cv2.7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `TITLE_EXACT` | 62 | 32 | 14 | 15 | 1 | 46/61 = 75.4 % [63–84] | 25,960 |
| `PHASH` | 22 | 17 | 2 | 2 | 1 | 19/21 = 90.5 % [71–97] | 16,935 |
| `VISUAL_HIGH` | 102 | 76 | 13 | 10 | 3 | 89/99 = 89.9 % [82–94] | 83,952 |
| `VISUAL_TITLE` | 122 | 44 | 17 | 59 | 2 | 61/120 = 50.8 % [42–60] | 236,237 |
| `VISUAL_JACCARD` | 0 | 0 | 0 | 0 | 0 | — | 1,448 |
| `TEXT_ONLY` | 3 | 0 | 1 | 2 | 0 | 1/3 = 33.3 % [6–79] | 1,032 |

**REJECT**

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión | pares en cv2.7 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `PRICE_GAP` | 271 | 24 | 8 | 222 | 17 | 222/254 = 87.4 % [83–91] | 1,223,508 |
| `LOW_SIGNAL` | 536 | 7 | 3 | 499 | 27 | 499/509 = 98.0 % [96–99] | 4,252,727 |
| `NO_VISUAL_LOW_TITLE` | 216 | 2 | 2 | 206 | 6 | 206/210 = 98.1 % [95–99] | 677,639 |

**GRAY** (de las señales; en el build los decide después el scorer o el juez)

| motivo | pares | SAME | VARIANT | DIFFERENT | UNSURE | positivos |
|---|---:|---:|---:|---:|---:|---:|
| `GRAY_VISUAL` | 539 | 74 | 32 | 422 | 11 | 106/528 = 20.1 % positivos |
| `GRAY_NO_VISUAL` | 81 | 4 | 5 | 61 | 11 | 9/70 = 12.9 % positivos |

Todas las reglas de ACCEPT juntas: 216/304 = 71.1 % [66–76] (UNSURE 7); falsos ACCEPT: **88**. Positivos (SAME/VARIANT) que las señales dejan GRAY: **115** de 377.

## 2. Por cola de origen

### `pair_decisions:winner_neighbor` (301 pares: SAME 38 / VARIANT 21 / DIFFERENT 233 / UNSURE 9)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `TITLE_EXACT` | 1 | 0 | 1 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| `PHASH` | 2 | 2 | 0 | 0 | 0 | 2/2 = 100.0 % [34–100] |
| `VISUAL_HIGH` | 1 | 1 | 0 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| `VISUAL_TITLE` | 3 | 2 | 0 | 1 | 0 | 2/3 = 66.7 % [21–94] |
| `PRICE_GAP` | 1 | 0 | 0 | 1 | 0 | 1/1 = 100.0 % [21–100] |
| `LOW_SIGNAL` | 20 | 0 | 0 | 20 | 0 | 20/20 = 100.0 % [84–100] |
| `NO_VISUAL_LOW_TITLE` | 3 | 0 | 0 | 3 | 0 | 3/3 = 100.0 % [44–100] |
| `GRAY_VISUAL` | 230 | 29 | 18 | 179 | 4 | 47/226 = 20.8 % positivos |
| `GRAY_NO_VISUAL` | 40 | 4 | 2 | 29 | 5 | 6/35 = 17.1 % positivos |

### `clusters_v2:intra` (99 pares: SAME 51 / VARIANT 20 / DIFFERENT 25 / UNSURE 3)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `TITLE_EXACT` | 53 | 28 | 12 | 12 | 1 | 40/52 = 76.9 % [64–86] |
| `PHASH` | 19 | 14 | 2 | 2 | 1 | 16/18 = 88.9 % [67–97] |
| `VISUAL_HIGH` | 1 | 1 | 0 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| `VISUAL_TITLE` | 11 | 8 | 2 | 0 | 1 | 10/10 = 100.0 % [72–100] |
| `TEXT_ONLY` | 3 | 0 | 1 | 2 | 0 | 1/3 = 33.3 % [6–79] |
| `GRAY_NO_VISUAL` | 12 | 0 | 3 | 9 | 0 | 3/12 = 25.0 % positivos |

### `candidate_pairs:gray` (400 pares: SAME 51 / VARIANT 15 / DIFFERENT 324 / UNSURE 10)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `TITLE_EXACT` | 1 | 0 | 1 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| `PHASH` | 1 | 1 | 0 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| `VISUAL_TITLE` | 13 | 6 | 2 | 5 | 0 | 8/13 = 61.5 % [36–82] |
| `PRICE_GAP` | 12 | 0 | 0 | 12 | 0 | 12/12 = 100.0 % [76–100] |
| `NO_VISUAL_LOW_TITLE` | 130 | 2 | 1 | 123 | 4 | 123/126 = 97.6 % [93–99] |
| `GRAY_VISUAL` | 243 | 42 | 11 | 184 | 6 | 53/237 = 22.4 % positivos |

### `candidate_pairs:random` (100 pares: SAME 2 / VARIANT 1 / DIFFERENT 94 / UNSURE 3)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `PRICE_GAP` | 2 | 0 | 0 | 2 | 0 | 2/2 = 100.0 % [34–100] |
| `LOW_SIGNAL` | 15 | 0 | 0 | 14 | 1 | 14/14 = 100.0 % [78–100] |
| `NO_VISUAL_LOW_TITLE` | 70 | 0 | 1 | 68 | 1 | 68/69 = 98.6 % [92–100] |
| `GRAY_VISUAL` | 11 | 2 | 0 | 9 | 0 | 2/11 = 18.2 % positivos |
| `GRAY_NO_VISUAL` | 2 | 0 | 0 | 1 | 1 | 0/1 = 0.0 % positivos |

### `rule:low_signal` (100 pares: SAME 4 / VARIANT 0 / DIFFERENT 94 / UNSURE 2)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `LOW_SIGNAL` | 100 | 4 | 0 | 94 | 2 | 94/98 = 95.9 % [90–98] |

### `rule:price_gap` (100 pares: SAME 24 / VARIANT 6 / DIFFERENT 53 / UNSURE 17)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `PRICE_GAP` | 100 | 24 | 6 | 53 | 17 | 53/83 = 63.9 % [53–73] |

### `rule:visual_high` (100 pares: SAME 74 / VARIANT 13 / DIFFERENT 10 / UNSURE 3)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `VISUAL_HIGH` | 100 | 74 | 13 | 10 | 3 | 87/97 = 89.7 % [82–94] |

### `rule:visual_title` (100 pares: SAME 31 / VARIANT 12 / DIFFERENT 56 / UNSURE 1)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `TITLE_EXACT` | 6 | 3 | 0 | 3 | 0 | 3/6 = 50.0 % [19–81] |
| `VISUAL_TITLE` | 94 | 28 | 12 | 53 | 1 | 40/93 = 43.0 % [33–53] |

### `verif:text` (70 pares: SAME 3 / VARIANT 1 / DIFFERENT 55 / UNSURE 11)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `TITLE_EXACT` | 1 | 1 | 0 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| `VISUAL_TITLE` | 1 | 0 | 1 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| `PRICE_GAP` | 16 | 0 | 0 | 16 | 0 | 16/16 = 100.0 % [81–100] |
| `LOW_SIGNAL` | 46 | 2 | 0 | 36 | 8 | 36/38 = 94.7 % [83–99] |
| `GRAY_NO_VISUAL` | 6 | 0 | 0 | 3 | 3 | 0/3 = 0.0 % positivos |

### `verif:top` (584 pares: SAME 2 / VARIANT 8 / DIFFERENT 554 / UNSURE 20)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `PRICE_GAP` | 140 | 0 | 2 | 138 | 0 | 138/140 = 98.6 % [95–100] |
| `LOW_SIGNAL` | 355 | 1 | 3 | 335 | 16 | 335/339 = 98.8 % [97–100] |
| `NO_VISUAL_LOW_TITLE` | 13 | 0 | 0 | 12 | 1 | 12/12 = 100.0 % [76–100] |
| `GRAY_VISUAL` | 55 | 1 | 3 | 50 | 1 | 4/54 = 7.4 % positivos |
| `GRAY_NO_VISUAL` | 21 | 0 | 0 | 19 | 2 | 0/19 = 0.0 % positivos |

## 3. Banda final de `cv2.7` por fuente (`band_source`) y motivo

| fuente | banda | motivo | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CLAUDE | ACCEPT | `HUMAN_SAME` | 212 | 146 | 66 | 0 | 0 | 212/212 = 100.0 % [98–100] |
| CLAUDE | REJECT | `HUMAN_DIFFERENT` | 1,010 | 0 | 0 | 1,010 | 0 | 1010/1010 = 100.0 % [100–100] |
| GRAY (sin decidir) | GRAY | `GRAY_GENERIC_TITLE` | 1 | 0 | 0 | 0 | 1 | — positivos |
| GRAY (sin decidir) | GRAY | `GRAY_NO_VISUAL` | 10 | 0 | 0 | 3 | 7 | 0/3 = 0.0 % positivos |
| GRAY (sin decidir) | GRAY | `GRAY_PLACEHOLDER_PHOTO` | 1 | 0 | 0 | 0 | 1 | — positivos |
| GRAY (sin decidir) | GRAY | `GRAY_VISUAL` | 14 | 0 | 0 | 5 | 9 | 0/5 = 0.0 % positivos |
| RULES | ACCEPT | `VISUAL_HIGH` | 100 | 74 | 13 | 10 | 3 | 87/97 = 89.7 % [82–94] |
| RULES | ACCEPT | `VISUAL_TITLE` | 101 | 31 | 12 | 56 | 2 | 43/99 = 43.4 % [34–53] |
| RULES | REJECT | `LOW_SIGNAL` | 294 | 4 | 0 | 263 | 27 | 263/267 = 98.5 % [96–99] |
| RULES | REJECT | `NO_VISUAL_LOW_TITLE` | 15 | 0 | 0 | 9 | 6 | 9/9 = 100.0 % [70–100] |
| RULES | REJECT | `PRICE_GAP` | 176 | 24 | 6 | 129 | 17 | 129/159 = 81.1 % [74–86] |
| SCORER | REJECT | `SCORER_REJECT` | 12 | 0 | 0 | 9 | 3 | 9/9 = 100.0 % [70–100] |

Banda final decidida: ACCEPT 413 (falsos 66, precisión 342/408 = 83.8 % [80–87]); REJECT 1507 (positivos rechazados 34); GRAY 26 (positivos 0, DIFFERENT 8, UNSURE 18).

- `SCORER_ACCEPT` (ps2): 0 pares; precisión —; UNSURE 0.
- `SCORER_REJECT` (ps2): 12 pares; precisión 9/9 = 100.0 % [70–100]; UNSURE 3.

## 4. El scorer `ps2` solo (bandas `psb-v1` sobre `p_same`, sin reglas)

| cola | pares | ACCEPT | precisión ACCEPT | REJECT | FNR (positivos en REJECT) | GRAY | fracción GRAY | AUC | p medio positivos | p medio DIFFERENT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| (todas) | 1,954 | 112 | 103/110 = 93.6 % [87–97] | 698 | 8/377 = 2.1 % | 942 | 942/1954 = 48.2 % | 0.917 | 0.341 | 0.026 |
| pair_decisions:winner_neighbor | 301 | 5 | 4/5 = 80.0 % [38–96] | 40 | 1/59 = 1.7 % | 253 | 253/301 = 84.1 % | 0.802 | 0.115 | 0.022 |
| clusters_v2:intra | 99 | 39 | 38/39 = 97.4 % [87–100] | 0 | 0/71 = 0.0 % | 60 | 60/99 = 60.6 % | 0.909 | 0.552 | 0.082 |
| candidate_pairs:gray | 400 | 5 | 5/5 = 100.0 % [57–100] | 62 | 4/66 = 6.1 % | 203 | 203/400 = 50.8 % | 0.829 | 0.178 | 0.034 |
| candidate_pairs:random | 100 | 0 | — | 21 | 0/3 = 0.0 % | 13 | 13/100 = 13.0 % | 0.900 | 0.102 | 0.023 |

## 5. Estimación poblacional (colas `random` y `gray`)

Marco (hoy): 10,441,913 pares candidatos entre proveedores vendibles. Estrato **G** = visual en [0.80, 0.95) (2,343,551 pares), muestreado por la cola `gray` (orden md5) y los pares `random` que caen en G (281 pares etiquetados); estrato **R** = el resto (8,098,362), solo con los pares `random` fuera de G (89). Intervalos: Wilson 95 % de la proporción de la muestra, multiplicada por el tamaño del estrato. Con tan pocos positivos en R, esas cifras son órdenes de magnitud.

| estrato | pares en el universo | muestra decisiva | positivos | tasa de positivos | positivos estimados [IC] | de esos, ACCEPT final en cv2.7 |
|---|---:|---:|---:|---:|---:|---:|
| G | 2,343,551 | 275 | 65 | 65/275 = 23.6 % [19–29] | 553,930 [445,267–679,617] | 65/65 = 100.0 % [94–100] |
| R | 8,098,362 | 86 | 1 | 1/86 = 1.2 % [0–6] | 94,167 [16,646–509,918] | 1/1 = 100.0 % [21–100] |

Reglas de ACCEPT dentro de G (pares de `cv2.7` aceptados por esa regla con visual en [0.80, 0.95) × precisión en la muestra de G):

| regla | pares en G (cv2.7) | muestra en G | precisión en la muestra | falsos ACCEPT estimados [IC] |
|---|---:|---:|---:|---:|
| `TITLE_EXACT` | 14,509 | 1 | 1/1 = 100.0 % [21–100] | 0 [0–11,512] |
| `PHASH` | 4,018 | 1 | 1/1 = 100.0 % [21–100] | 0 [0–3,188] |
| `VISUAL_TITLE` | 206,264 | 13 | 8/13 = 61.5 % [36–82] | 79,332 [36,528–132,994] |
| `VISUAL_JACCARD` | 1,302 | 0 | — | — |

## 6. Ejemplos

### 6.1 Falsos ACCEPT (DIFFERENT aceptado por una regla de las señales)

**`TITLE_EXACT`** (15)

| par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 233371-861558 | DIFFERENT | visual_title | Temporizador de huevos ‖ Temporizador de Huevos | `temporizador de huevos` | 0.811 | 1.000 | 1.000 | 1.000 | 24 | 0.719 | 0.064 | 42568.0/109032.0 | [conf=alta] A huevo rojo que cambia de color en el agua; B temporizador mecánico de cuerda |
| 1328862-1644114 | DIFFERENT | visual_title | Organizador De Huevos ‖ Organizador de huevos | `organizador de huevos` | 0.823 | 1.000 | 1.000 | 1.000 | 32 | 0.697 | 0.118 | 36055.0/42478.0 | [conf=alta] A dispensador rodante blanco de 4 niveles; B cajones abatibles de 3 niveles pa |
| 1824634-1824808 | DIFFERENT | intra | Reloj Dama G-force Mujer Digital Deporti ‖ Reloj Dama G-force Mujer Digital Deporti | `reloj dama g-force mujer digital deporti` | — | 1.000 | 1.000 | 1.000 | — | 0.833 | 0.082 | 12108.0/44131.0 | [conf=alta] A caja cuadrada transparente WR 5ATM; B caja tonel con pantalla holográfica; o |
| 1824740-1824808 | DIFFERENT | intra | Reloj Dama G-force Mujer Digital Deporti ‖ Reloj Dama G-force Mujer Digital Deporti | `reloj dama g-force mujer digital deporti` | — | 1.000 | 1.000 | 1.000 | — | 1.000 | 0.098 | 12108.0/44131.0 | [conf=alta] A caja tonel transparente con 4 botones WR 3ATM; B modelo G-FRC Sport holográf |
| 1824746-1824808 | DIFFERENT | intra | Reloj Dama G-force Mujer Digital Deporti ‖ Reloj Dama G-force Mujer Digital Deporti | `reloj dama g-force mujer digital deporti` | — | 1.000 | 1.000 | 1.000 | — | 0.833 | 0.082 | 12108.0/44131.0 | [conf=alta] A caja tonel negra transparente WR 3ATM; B modelo G-FRC Sport holográfico blan |
| 1931826-2085735 | DIFFERENT | intra | YERBA MAGIC X3 ‖ YERBA MAGIC | `yerba magic` | 0.793 | 0.874 | 0.806 | 1.000 | 22 | 0.333 | 0.017 | 434826.0/346800.0 | [conf=alta] A bolsas de polvo Peach Mango con sobres x3; B frasco de 60 cápsulas de yerba  |
| 1939822-1941136 | DIFFERENT | intra | Reloj Naviforce Original Nf5062 Analogo ‖ Reloj Naviforce Original Nf9250 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.941 | 0.098 | 12108.0/44131.0 | [conf=alta] Naviforce NF5062 de dama oro rosa vs NF9250 dorado de caballero; otro modelo |
| 1941136-1941466 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf8070 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.773 | 0.031 | 44131.0/12108.0 | [conf=alta] Naviforce NF9250 dorado de acero vs NF8070 tonel azul con correa de silicona;  |
| 1941136-1941471 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf8070 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.773 | 0.031 | 44131.0/12108.0 | [conf=alta] Naviforce NF9250 dorado de acero vs NF8070 tonel dorado con correa de silicona |
| 1941136-1947471 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf9235 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.773 | 0.070 | 44131.0/12108.0 | [conf=alta] Naviforce NF9250 analógico dorado de acero vs NF9235 análogo-digital negro con |
| 1941136-1947477 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf9235 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.773 | 0.070 | 44131.0/12108.0 | [conf=alta] Naviforce NF9250 analógico dorado de acero vs NF9235 análogo-digital con corre |
| 1941136-1948103 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf8057 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.773 | 0.031 | 44131.0/12108.0 | [conf=alta] Naviforce NF9250 dorado de acero vs NF8057 cronógrafo negro con correa de cuer |
| 1941136-1949143 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf6103 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.823 | 0.054 | 44131.0/12108.0 | [conf=alta] Naviforce NF9250 dorado de caballero vs NF6103 de dama rosa con correa de sili |
| 1941136-1949148 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf6103 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.823 | 0.070 | 44131.0/12108.0 | [conf=alta] Naviforce NF9250 dorado de acero vs NF6103 negro con correa de silicona; otro  |
| 2031655-2181924 | DIFFERENT | visual_title | SET DE HERRAMIENTAS 37 PIEZAS ‖ Set de Herramientas 46 Piezas | `set de herramientas` | 0.829 | 0.952 | 0.836 | 1.000 | 36 | 0.684 | 0.064 | 67745.0/668029.0 | [conf=alta] 37 piezas en maletín verde vs 46 piezas en maletín negro; otro kit |

**`PHASH`** (2)

| par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2074309-2126398 | DIFFERENT | intra | OXYLAKY PETS - Regulador Estado de Ánimo ‖ OXYLAKY PETS - Articulaciones | `oxylaky pets regulador estado de animo` ‖ `oxylaky pets articulaciones` | 0.923 | 0.687 | 0.718 | 0.286 | 2 | 0.931 | 0.205 | 614533.0/806227.0 | [conf=alta] misma marca Oxylaky y frasco gotero pero A es regulador de ánimo (verde) y B a |
| 2231160-2234044 | DIFFERENT | intra | LUBRICANTE TITAN GEL ‖ RETARDANTE TITAN GEL | `lubricante titan gel` ‖ `retardante titan gel` | 1.000 | 0.881 | 0.798 | 0.500 | 0 | 1.000 | 0.908 | 625426.0/441247.0 | [conf=media] misma foto de tarro Titan Gel pero A es lubricante y B retardante; A vende am |

**`VISUAL_HIGH`** (10)

| par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 289850-1666507 | DIFFERENT | visual_high | COMBO COCINA 2 ‖ CESTA DE SILICONA | `combo cocina 2` ‖ `cesta de silicona` | 0.956 | 0.289 | 0.469 | 0.000 | 28 | 0.325 | 0.151 | 47.0/183325.0 | [conf=media] A es COMBO COCINA 2 a 76900 (varios artículos); B solo la cesta/tabla plegabl |
| 711560-1713360 | DIFFERENT | visual_high | AirPods Pro 1.a Generación ‖ Audifonos pro 2 | `airpods pro 1 a generacion` ‖ `audifonos pro 2` | 0.966 | 0.331 | 0.648 | 0.143 | 26 | 0.736 | 0.908 | 20670.0/427410.0 | [conf=media] fotos casi iguales pero A dice AirPods Pro 1a generación y B Pro 2; otra gene |
| 1476234-2129697 | DIFFERENT | visual_high | Cámara De Seguridad Ip Robótica Exterio ‖ Cámara De Seguridad Solar Wifi Exterior | `camara de seguridad ip robotica exterio` ‖ `camara de seguridad solar wifi exterior` | 0.955 | 0.527 | 0.663 | 0.333 | 28 | 0.262 | 0.205 | 325736.0/20055.0 | [conf=alta] A cámara solar PTZ blanca de un lente; B cámara solar con luces policía y lent |
| 1747225-2156079 | DIFFERENT | visual_high | Cámara Bombillo Wifi 360 ‖ CAMARA SEGURIDAD TIPO BOMBILLO DOBLE LEN | `camara bombillo wifi 360` ‖ `camara seguridad tipo bombillo doble len` | 0.963 | 0.480 | 0.672 | 0.250 | 32 | 0.561 | 0.310 | 36223.0/204867.0 | [conf=alta] A cámara bombillo de un lente; B cámara bombillo de doble lente |
| 1793898-1998483 | DIFFERENT | visual_high | ARMARIO 4 CUERPOS ‖ Closet Armario 3, 4 modulos y Tipo L | `armario 4 cuerpos` ‖ `closet armario 3 4 modulos y tipo` | 0.958 | 0.608 | 0.679 | 0.250 | 40 | 0.786 | 0.205 | 299898.0/10777.0 | [conf=baja] A armario de 4 cuerpos negro; foto B es armario de 3 cuerpos y título multimod |
| 1831041-2151584 | DIFFERENT | visual_high | Corrector De Postura Entrelazado Zo ‖ Corrector De Postura Espalda Ajustable | `corrector de postura entrelazado zo` ‖ `corrector de postura espalda ajustable` | 0.958 | 0.778 | 0.717 | 0.429 | 30 | 0.583 | 0.726 | 121731.0/28373.0 | [conf=media] A corrector de tiras cruzadas entrelazadas; B chaleco completo con varillas e |
| 1859916-1945890 | DIFFERENT | visual_high | Cinturón para Cólicos Zo ‖ VENDA DE COLICOS | `cinturon para colicos zo` ‖ `venda de colicos` | 0.953 | 0.323 | 0.545 | 0.167 | 30 | 0.725 | 0.310 | 449814.0/72962.0 | [conf=media] A cinturón térmico USB de un botón y almohadilla ovalada; B dos botones (calo |
| 2011744-2012842 | DIFFERENT | visual_high | Juego Set De Maquillaje Para Niña Cute B ‖ JUEGO SET DE MAQUILLAJE PARA NIÑA | `juego set de maquillaje para nina cute b` ‖ `juego set de maquillaje para nina` | 0.961 | 0.915 | 0.881 | 0.750 | 18 | 0.795 | 0.450 | 43728.0/34715.0 | [conf=media] A set con varita corazón alada al centro; B Cute Beauty con espejo ovalado al |
| 2107200-2184881 | DIFFERENT | visual_high | ORGANIZADOR ZAPATERO 6 NIVELES ESTANTE ‖ VA Zapatero 8 niveles | `organizador zapatero 6 niveles estante` ‖ `zapatero 8 niveles` | 0.957 | 0.750 | 0.765 | 0.333 | 32 | 0.662 | 0.908 | 92800.0/215864.0 | [conf=alta] zapatero metálico mismo diseño pero 6 niveles frente a 8 niveles |
| 2125540-2264724 | DIFFERENT | visual_high | CEPILLO LIMPIEZA INHALAMBRICO   9 EN 1 ‖ Cepillo Limpieza Electrico Giratorio | `cepillo limpieza inhalambrico 9 en 1` ‖ `cepillo limpieza electrico giratorio` | 0.972 | 0.771 | 0.663 | 0.250 | 18 | 0.441 | 0.908 | 115279.0/192984.0 | [conf=media] cepillo giratorio telescópico de otro modelo; A indicador verde y 9 cabezales |

**`VISUAL_TITLE`** (59)

| par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 90695-1843129 | DIFFERENT | visual_title | PANTALONETA HOMBRE AZUL REY L ‖ BOTA RECTA DAMA AZUL REY M | `pantaloneta hombre` ‖ `bota recta dama` | 0.836 | 0.873 | 0.681 | 0.000 | 24 | 0.788 | 0.030 | 13296.0/542294.0 | [conf=alta] A pantaloneta corta; B pantalón bota recta largo; otra prenda |
| 140969-2150351 | DIFFERENT | visual_title | Base Soporte Para Tv De 14 Hasta 43" ‖ Soporte De Televisor 14¨ a  55¨ | `base soporte para tv de 14 hasta 43` ‖ `soporte de televisor 14 a 55` | 0.800 | 0.898 | 0.805 | 0.273 | 30 | 0.972 | 0.008 | 20505.0/103626.0 | [conf=media] A soporte con placa en X y doble brazo 14-43 pulgadas; B brazo simple con pla |
| 192833-2031409 | DIFFERENT | gray | CEPILLO SECADOR 5 EN 1 ‖ DI Cepillo Secador 5 En 1 Lujo | `cepillo secador 5 en 1` ‖ `cepillo secador 5 en 1 lujo` | 0.893 | 0.967 | 0.941 | 0.833 | 32 | 0.604 | 0.310 | 35040.0/73779.0 | [conf=media] A cepillo 5 en 1 gris/fucsia con cepillos planos; B blanco/dorado con otra ca |
| 274638-412958 | DIFFERENT | visual_title | Bebedero Portátil Para Mascotas Perros O ‖ Bebedero Para Mascotas  Antiderrame | `bebedero portatil para mascotas perros` ‖ `bebedero para mascotas antiderrame` | 0.792 | 0.906 | 0.806 | 0.500 | 26 | 1.000 | 0.030 | 15026.0/34004.0 | [conf=alta] A botella portátil con bebedero plegable; B plato antiderrame de piso; otro pr |
| 308961-2225779 | DIFFERENT | visual_title | Llavero Linterna Led, Recargable ‖ linterna llavero encendedor | `llavero linterna led recargable` ‖ `linterna llavero encendedor` | 0.783 | 0.868 | 0.793 | 0.400 | 26 | 0.500 | 0.006 | 13704.0/539491.0 | [conf=alta] A linterna llavero COB cuadrada vs B linterna llavero con encendedor y forma d |
| 468089-1035936 | DIFFERENT | visual_title | Perfume 212 VIP Black hombre ‖ PERFUME 212 VIP BLACK | `perfume 212 vip hombre` ‖ `perfume 212 vip` | 0.889 | 0.924 | 0.951 | 0.750 | 24 | 0.377 | 0.174 | 97432.0/217490.0 | [conf=media] foto A es 212 VIP Black Extra frasco plateado; B es 212 VIP Black frasco negr |
| 488359-626724 | DIFFERENT | visual_title | Reloj curren 8495 Dorado Cronógrafo ‖ Reloj Curren 8363 Original | `reloj curren 8495 cronografo` ‖ `reloj curren 8363 original` | 0.870 | 0.922 | 0.748 | 0.333 | 30 | 1.000 | 0.039 | 9671.0/73285.0 | [conf=alta] Curren 8495 dorado vs Curren 8363 azul con bisel taquímetro; otra referencia y |
| 551056-1634791 | DIFFERENT | visual_title | ORGANIZADOR DE LAVADORA ‖ Estante organizador de lavadora | `organizador de lavadora` ‖ `estante organizador de lavadora` | 0.906 | 0.977 | 0.886 | 0.750 | 30 | 0.952 | 0.174 | 128025.0/42478.0 | [conf=media] A estante blanco tubular con barandas curvas; B estante negro de marco cuadra |
| 600300-1638183 | DIFFERENT | visual_title | Nivel Laser 5 Líneas DW ‖ Nivel Laser 12 Lineas | `nivel laser 5 lineas dw` ‖ `nivel laser 12 lineas` | 0.811 | 0.906 | 0.781 | 0.500 | 26 | 0.776 | 0.030 | 104332.0/293523.0 | [conf=alta] A nivel láser DeWalt 5 líneas con trípode y maletín; B nivel láser 12 líneas 3 |
| 627367-2260274 | DIFFERENT | visual_title | Lámpara Led Panel Solar y Sensor ‖ Lámpara Solar 3 Cabezas 192 LED Sensor | `lampara led panel solar y sensor` ‖ `lampara solar 3 cabezas 192 led sensor` | 0.859 | 0.874 | 0.766 | 0.444 | 32 | 0.926 | 0.064 | 72844.0/115279.0 | [conf=alta] A lámpara solar tipo cámara falsa con control; B lámpara solar de 3 cabezas co |
| 656919-1851207 | DIFFERENT | visual_title | CEPILLO DE BAÑO PARA MASCOTAS ‖ TE Cepillo Para Mascotas | `cepillo de bano para mascotas` ‖ `cepillo para mascotas` | 0.857 | 0.903 | 0.918 | 0.600 | 26 | 0.303 | 0.064 | 6257.0/73779.0 | [conf=alta] A cepillo de silicona con dispensador de champú; B cepillo de púas autolimpiab |
| 702727-1945434 | DIFFERENT | visual_title | Fuente De Agua Para Mascotas ‖ Fuente De Agua Automatica Para Mascotas | `fuente de agua para mascotas` ‖ `fuente de agua automatica para mascotas` | 0.807 | 0.965 | 0.922 | 0.833 | 32 | 0.930 | 0.118 | 39512.0/125258.0 | [conf=alta] fuente para mascotas; A transparente NPET con grifo vs B blanca con tapa de ac |
| 711560-790148 | DIFFERENT | gray | AirPods Pro 1.a Generación ‖ AIRPODS PRO SEGUNDA GENERACIÓN | `airpods pro 1 a generacion` ‖ `airpods pro segunda generacion` | 0.873 | 0.913 | 0.807 | 0.500 | 28 | 0.745 | 0.151 | 20670.0/153610.0 | [conf=media] AirPods Pro 1ra generación vs AirPods Pro 2da generación; otra generación seg |
| 735109-1815445 | DIFFERENT | visual_title | SET DE CUCHARONES UTENCILIOS DE COCINA ‖ Set De Utensilios De Cocina Ollas 13 PZS | `set de cucharones utencilios de cocina` ‖ `set de utensilios de cocina ollas` | 0.804 | 0.909 | 0.656 | 0.429 | 24 | 0.692 | 0.012 | 151479.0/39300.0 | [conf=alta] A set de utensilios de silicona con mango de madera; B batería de ollas de 13  |
| 749779-1354638 | DIFFERENT | visual_title | Organizador De Huevos Deslizante Para Ne ‖ Dispesador Organizador De Huevos | `organizador de huevos deslizante para ne` ‖ `dispesador organizador de huevos` | 0.784 | 0.932 | 0.776 | 0.429 | 18 | 0.665 | 0.008 | 74094.0/125258.0 | [conf=alta] dispensador de huevos rodante; A de 2 niveles blanco vs B de 4 niveles beige |
| 752292-2268421 | DIFFERENT | visual_title | Humidificador Led Estilo Hongo Nube ‖ HUMIDIFICADOR NUBE CN | `humidificador led estilo hongo nube` ‖ `humidificador nube cn` | 0.847 | 0.898 | 0.784 | 0.333 | 36 | 0.600 | 0.043 | 147066.0/365543.0 | [conf=media] ambos humidificadores nube de lluvia; A base de madera y un botón; B base bla |
| 891751-1906748 | DIFFERENT | visual_title | MAQUINA DE COSER CON MESA ‖ Maquina Pequeña de Coser Portatil | `maquina de coser con mesa` ‖ `maquina pequena de coser portatil` | 0.946 | 0.874 | 0.733 | 0.429 | 30 | 0.508 | 0.151 | 96165.0/43728.0 | [conf=media] misma mini máquina blanca y lila; A incluye mesa extensible (título y foto) y |
| 919127-1009712 | DIFFERENT | visual_title | Dispensador De Jabón Para Platos ‖ Dispensador de jabón cocina | `dispensador de jabon para platos` ‖ `dispensador de jabon cocina` | 0.894 | 0.915 | 0.874 | 0.500 | 30 | 0.401 | 0.071 | 13544.0/251236.0 | [conf=alta] A dispensador con portaesponja y compartimento de esponjilla; B dispensador de |
| 932775-1648645 | DIFFERENT | visual_title | MOUSE WEIBO ERGONOMICO WB-881 ‖ MOUSE ERGONOMICO INALAMBRICO | `mouse weibo ergonomico` ‖ `mouse ergonomico inalambrico` | 0.924 | 0.884 | 0.748 | 0.500 | 18 | 0.844 | 0.310 | 6338.0/449813.0 | [conf=media] ambos mouse verticales; A negro brillante con franja roja; B mate con luz inf |
| 947416-1896940 | DIFFERENT | visual_title | Fumigadora de Varillas 25 Ltrs ST 900 ‖ FUMIGADORA DE CAÑON STHIL SR430  20 LT | `fumigadora de varillas 25 ltrs st 900` ‖ `fumigadora de canon sthil` | 0.826 | 0.887 | 0.663 | 0.222 | 32 | 0.831 | 0.013 | 104332.0/589952.0 | [conf=alta] A fumigadora de espalda con varillas 25 L; B atomizadora de cañón Stihl SR430  |
| 959386-1529351 | DIFFERENT | visual_title | Reloj Curren 8415 ‖ Reloj Original Mujer Curren 9095 | `reloj curren 8415` ‖ `reloj original mujer curren 9095` | 0.832 | 0.879 | 0.750 | 0.333 | 32 | 0.590 | 0.010 | 73285.0/9671.0 | [conf=alta] Curren 8415 cronógrafo de hombre vs Curren 9095 de mujer esfera celeste; otro  |
| 1063656-1671221 | DIFFERENT | visual_title | Proyector astronauta imágenes ‖ PROYECTOR ASTRONAUTA XL731 | `proyector astronauta imagenes` ‖ `proyector astronauta` | 0.801 | 0.889 | 0.899 | 0.667 | 36 | 0.545 | 0.030 | 55394.0/35040.0 | [conf=alta] proyector astronauta; A con traje verde azulado y diseño magnético vs B blanco |
| 1093913-2082634 | DIFFERENT | visual_title | Corrector Postura Chaleco entrelazado ‖ CORRECTOR   POSTURA FAJA | `corrector postura chaleco entrelazado` ‖ `corrector postura faja` | 0.930 | 0.947 | 0.633 | 0.400 | 28 | 0.621 | 0.174 | 7689.0/69935.0 | [conf=media] corrector de postura; A tirantes entrelazados en X con faja vs B chaleco de m |
| 1101593-2210492 | DIFFERENT | visual_title | Inflador De Llantas Portable Compresor ‖ Compresor Inflador Alta Potencia | `inflador de llantas portable compresor` ‖ `compresor inflador alta potencia` | 0.811 | 0.882 | 0.773 | 0.286 | 32 | 0.587 | 0.030 | 13704.0/13657.0 | [conf=alta] A inflador digital portátil con asa vs B compresor de doble cilindro en maletí |
| 1105432-2086072 | DIFFERENT | visual_title | Lampara inteligente luz led ‖ Lampara con Sensor Luz Blanca Calida | `lampara inteligente luz led` ‖ `lampara con sensor luz calida` | 0.849 | 0.871 | 0.707 | 0.286 | 28 | 0.857 | 0.008 | 274620.0/11471.0 | [conf=alta] A 3 luces COB con control remoto; B lámpara redonda con sensor de movimiento r |
| 1122005-2011980 | DIFFERENT | gray | Maleta Antirrobo Puerto Usb Bolso Cruzad ‖ Mochila Sling Antirrobo Con Puerto USB | `maleta antirrobo puerto usb bolso cruzad` ‖ `mochila sling antirrobo con puerto usb` | 0.908 | 0.900 | 0.740 | 0.333 | 28 | 0.745 | 0.205 | 3598.0/13544.0 | [conf=alta] ambos bolsos sling antirrobo con USB pero otro diseño; A frente liso Fashion c |
| 1153628-2078664 | DIFFERENT | visual_title | FILTRO DE AGUA DE GRIFO PURIFICADOR ‖ Filtro de Agua para Grifo con Cerámica | `filtro de agua de grifo purificador` ‖ `filtro de agua para grifo con ceramica` | 0.845 | 0.934 | 0.791 | 0.500 | 26 | 0.450 | 0.030 | 7669.0/179249.0 | [conf=alta] A minifiltro de grifo con tapa de color y 5 capas; B purificador blanco de cer |
| 1207692-2048195 | DIFFERENT | visual_title | Cepillo Secador Alisador 5 En 1 ‖ CEPILLO ALISADOR 3 EN 1 | `cepillo secador alisador 5 en 1` ‖ `cepillo alisador 3 en 1` | 0.852 | 0.877 | 0.852 | 0.571 | 28 | 0.422 | 0.033 | 61333.0/536068.0 | [conf=alta] A secador moldeador 5 en 1 con cabezales intercambiables; B cepillo One Step d |
| 1252971-2048859 | DIFFERENT | visual_title | Linterna de cabeza ‖ LINTERNA XJ-5206 | `linterna de cabeza` ‖ `linterna` | 0.784 | 0.874 | 0.785 | 0.333 | 30 | 0.741 | 0.008 | 325176.0/35040.0 | [conf=alta] A linterna de cabeza COB delgada; B linterna XJ-5206 grande de foco redondo |
| 1508427-1835794 | DIFFERENT | visual_title | CEPILLO CRECIMIENTO CABELLO ‖ DI Cepillo p/ Crecimiento Cabello | `cepillo crecimiento cabello` ‖ `cepillo p crecimiento cabello` | 0.792 | 0.986 | 0.902 | 0.750 | 20 | 0.723 | 0.030 | 304596.0/215864.0 | [conf=media] ambos cepillos de luz roja; A modelo Breo rojo con disco trasero; B gris con  |
| 1581885-2241917 | DIFFERENT | visual_title | Aspiradora Portátil 2021XX ‖ Aspiradora Portátil Inalámbrica 4 | `aspiradora portatil` ‖ `aspiradora portatil inalambrica 4` | 0.924 | 0.902 | 0.816 | 0.500 | 18 | 0.310 | 0.071 | 72962.0/179249.0 | [conf=alta] aspiradora de mano; A blanca 2021XX vs B plateada/morada 4 en 1 con más boquil |
| 1586258-1961534 | DIFFERENT | visual_title | Afilador de Cuchillos Mini-s ‖ Afilador de cuchillos | `afilador de cuchillos mini-s` ‖ `afilador de cuchillos` | 0.814 | 0.905 | 0.802 | 0.750 | 26 | 0.588 | 0.010 | 72962.0/610173.0 | [conf=alta] A afilador blanco con ventosa; B afilador rojo y negro con mango |
| 1657488-1872413 | DIFFERENT | visual_title | Hidrolavadora 6 Chorros Portátil Recarga ‖ Hidrolavadora 6 chorros mas Accesorios | `hidrolavadora 6 chorros portatil recarga` ‖ `hidrolavadora 6 chorros mas accesorios` | 0.857 | 0.894 | 0.847 | 0.429 | 32 | 0.587 | 0.118 | 58998.0/10929.0 | [conf=media] ambas hidrolavadoras inalámbricas de 6 chorros; A otro cuerpo con gatillo ama |
| 1662682-1941922 | DIFFERENT | visual_title | Extractor Nasal Bebes Limpiador de Moco ‖ EXTRACTOR NASAL V-147 | `extractor nasal bebes limpiador de moco` ‖ `extractor nasal` | 0.847 | 0.911 | 0.786 | 0.333 | 28 | 0.604 | 0.043 | 263354.0/72962.0 | [conf=alta] A aspirador nasal manual de succión con tubo; B aspirador nasal eléctrico de b |
| 1672456-1743995 | DIFFERENT | visual_title | Reloj Despertador Pantalla Digital ‖ Reloj Despertador Digital Con Proyector | `reloj despertador pantalla digital` ‖ `reloj despertador digital con proyector` | 0.788 | 0.926 | 0.856 | 0.500 | 38 | 0.904 | 0.030 | 450743.0/12108.0 | [conf=alta] A despertador blanco con cargador inalámbrico; B reloj espejo con proyector |
| 1678574-1899861 | DIFFERENT | visual_title | Combo corrector de postura + masajeador ‖ CORRECTOR DE POSTURA COMPLETO | `combo corrector de postura + masajeador` ‖ `corrector de postura completo` | 0.952 | 0.881 | 0.741 | 0.429 | 28 | 0.409 | 0.450 | 19698.0/42478.0 | [conf=media] A es combo corrector + masajeador; B solo el corrector de postura; combo vs c |
| 1685465-2268480 | DIFFERENT | visual_title | ORGANIZADOR DE BAÑO ‖ ORGANIZADOR DE BAÑO ESQUINERO CN | `organizador de bano` ‖ `organizador de bano esquinero cn` | 0.824 | 0.930 | 0.791 | 0.600 | 30 | 0.889 | 0.030 | 125109.0/365543.0 | [conf=alta] A estante de 3 niveles con postes 34x87 cm; B repisa esquinera triangular de p |
| 1713468-1846837 | DIFFERENT | visual_title | Filtro Purificador De Agua ‖ Filtro purificador de agua para grifo | `filtro purificador de agua` ‖ `filtro purificador de agua para grifo` | 0.849 | 0.971 | 0.863 | 0.667 | 26 | 0.882 | 0.033 | 394103.0/370953.0 | [conf=alta] A filtro blanco Water purifier de cerámica; B filtro verde de 6 capas con cuer |
| 1716718-2104734 | DIFFERENT | visual_title | Luz Led Stop Trasera Para Bicicleta ‖ LUZ TRASERA BICICLETA ROJA DC-918 | `luz led stop trasera para bicicleta` ‖ `luz trasera bicicleta` | 0.843 | 0.885 | 0.812 | 0.500 | 22 | 0.533 | 0.030 | 394103.0/147195.0 | [conf=alta] A luz redonda plateada con lente blanco; B luz trasera roja rectangular USB |
| 1745093-1921703 | DIFFERENT | visual_title | Perfume Versace Eros EDT ‖ Perfume Versace Eros Flame EDT | `perfume versace eros edt` ‖ `perfume versace eros flame edt` | 0.926 | 0.900 | 0.916 | 0.800 | 28 | 0.857 | 0.310 | 513124.0/645088.0 | [conf=alta] Versace Eros azul vs Eros Flame rojo; otra fragancia y otro frasco |
| 1749184-1760466 | DIFFERENT | visual_title | CEPILLO SECADOR DE AGUACATE ‖ Cepillo Secador Giratorio Voluminizador | `cepillo secador de aguacate` ‖ `cepillo secador giratorio voluminizador` | 0.808 | 0.881 | 0.706 | 0.333 | 26 | 0.300 | 0.002 | 273638.0/325736.0 | [conf=media] A cepillo Avocado 3D Power verde; B cepillo One Step negro y fucsia; otra mar |
| 1799618-2210446 | DIFFERENT | visual_title | Silla Camping ‖ Set De Camping Plegable | `silla camping` ‖ `set de camping plegable` | 0.850 | 0.899 | 0.680 | 0.200 | 30 | 0.291 | 0.030 | 17792.0/13544.0 | [conf=alta] A silla de camping individual; B set de 2 sillas con nevera y sombrilla |
| 1822850-2244744 | DIFFERENT | visual_title | Organizador cubiertos ‖ ORGANIZADOR DE CUBIERTOS EXPANDIBLE | `organizador cubiertos expandible` ‖ `organizador de cubiertos expandible` | 0.897 | 0.985 | 0.973 | 0.750 | 32 | 0.842 | 0.310 | 144205.0/556357.0 | [conf=media] A organizador gris con ranuras inclinadas para cubiertos; B organizador negro |
| 1847126-1862945 | DIFFERENT | winner_neighbor | Shilajit Gold Satoomi - Black Days ‖ Shilajit Satoomi - Black Days | `shilajit gold satoomi days` ‖ `shilajit satoomi days` | 0.907 | 0.915 | 0.952 | 0.750 | 24 | 1.000 | 0.726 | 472000.0/320651.0 | [conf=media] misma marca Satoomi pero A Gold 600 mg frasco dorado y B resina negra 500 mg |
| 1860246-2088654 | DIFFERENT | visual_title | Taladro Percutor 48V 2 Baterias ‖ Taladro Inalambrico 48V 2 Baterias | `taladro percutor 48v 2 baterias` ‖ `taladro inalambrico 48v 2 baterias` | 0.828 | 0.983 | 0.841 | 0.667 | 24 | 0.744 | 0.030 | 121731.0/174332.0 | [conf=media] taladro 48V 2 baterías; A percutor angular en maletín con brocas vs B IT BLUE |
| 1877202-2187799 | DIFFERENT | visual_title | Reloj Curren 8475 Original Para Hombre ‖ Reloj Original Curren 8455 | `reloj curren 8475 original para hombre` ‖ `reloj original curren 8455` | 0.794 | 0.900 | 0.888 | 0.429 | 32 | 0.864 | 0.043 | 73285.0/633914.0 | [conf=alta] Curren 8475 cronógrafo negro y oro rosa vs Curren 8455 plateado de esfera azul |
| 1877467-2025335 | DIFFERENT | visual_title | Dispensador de  Granos 7L ‖ VA Dispensador de granos 134 | `dispensador de granos` ‖ `dispensador de granos 134` | 0.826 | 0.880 | 0.666 | 0.750 | 30 | 0.947 | 0.008 | 217564.0/73779.0 | [conf=alta] A dispensador de granos redondo giratorio 7 L vs B dispensador triple de cerea |
| 1885904-1920508 | DIFFERENT | visual_title | Lampara Solar de 3 Cabezas 192 LED ‖ Lampara Solar de Borde x 4 Und | `lampara solar de 3 cabezas 192 led` ‖ `lampara solar de borde` | 0.799 | 0.870 | 0.621 | 0.375 | 28 | 0.526 | 0.002 | 43728.0/328617.0 | [conf=alta] A lámpara solar de 3 cabezas 192 LED; B luces solares de borde para escalón x4 |
| 1889190-2135084 | DIFFERENT | gray | BOTA TIMBERLAND ‖ TIMBERLAND | `bota timberland` ‖ `timberland` | 0.819 | 0.903 | 0.810 | 0.500 | 24 | 0.921 | 0.030 | 457749.0/145338.0 | [conf=alta] A es bota Timberland dama de caña alta negra y rosa; B es Timberland baja tipo |
| 1891221-2083974 | DIFFERENT | visual_title | Juego de Mesa Set Poker Tipo Casino Texa ‖ JUEGO DE POKER EN ESTUCHE | `juego de mesa set poker tipo casino texa` ‖ `juego de poker en estuche` | 0.839 | 0.910 | 0.660 | 0.300 | 24 | 0.382 | 0.010 | 106656.0/35040.0 | [conf=alta] A set Texas Holdem en lata con tapete; B set de fichas en maletín de aluminio |
| 1909494-2057485 | DIFFERENT | visual_title | INICIADOR DE BATERIA ‖ Iniciador compresor de batería | `iniciador de bateria` ‖ `iniciador compresor de bateria` | 0.854 | 0.956 | 0.872 | 0.750 | 28 | 0.742 | 0.043 | 436795.0/12557.0 | [conf=alta] A arrancador de batería amarillo solo en maletín vs B kit arrancador + compres |
| 1911759-1918357 | DIFFERENT | visual_title | COMPRESOR DE AIRE RECARGABLE 3668 ‖ Compresor De Aire 260 Psi Estilo Llanta | `compresor de aire recargable 3668` ‖ `compresor de aire 260 psi estilo llanta` | 0.803 | 0.883 | 0.587 | 0.333 | 40 | 0.357 | 0.006 | 151479.0/39300.0 | [conf=alta] A compresor recargable con pantalla digital; B compresor 12V en forma de llant |
| 1977888-2098070 | DIFFERENT | visual_title | Set de chaleco y pantalón vena ‖ CONJUNTO BLUSON Y PANTALON | `set de chaleco y pantalon vena` ‖ `conjunto bluson y pantalon` | 0.819 | 0.927 | 0.603 | 0.250 | 28 | 0.831 | 0.017 | 103912.0/106453.0 | [conf=alta] A chaleco y pantalón negro; B blusón manga corta y pantalón ancho; otra prenda |
| 2026313-2229074 | DIFFERENT | visual_title | CARGADOR BATERIA INICIADOR CARRO MOTO ‖ CARGADOR DE BATERIA DE CARRO | `cargador bateria iniciador carro moto` ‖ `cargador de bateria de carro` | 0.890 | 0.904 | 0.840 | 0.500 | 30 | 0.733 | 0.071 | 322002.0/13657.0 | [conf=alta] cargador de batería rojo; A Foxsur vertical compacto vs B cargador horizontal  |
| 2035528-2217905 | DIFFERENT | visual_title | Mini Teclado Inalambrico Air Mouse ‖ COMBO TECLADO MOUSE INALAMBRICO RECARGA | `mini teclado inalambrico air mouse` ‖ `combo teclado mouse inalambrico recarga` | 0.784 | 0.893 | 0.803 | 0.429 | 34 | 0.465 | 0.008 | 570121.0/35040.0 | [conf=alta] A mini teclado i8 con touchpad vs B combo teclado de teclas redondas + mouse |
| 2050402-2156610 | DIFFERENT | visual_title | Set de Utencilios 21 Piezas ‖ SET DE UTENSILIOS 12 PIEZAS 038 | `set de utencilios` ‖ `set de utensilios 038` | 0.818 | 0.876 | 0.698 | 0.400 | 36 | 0.827 | 0.030 | 22343.0/894235.0 | [conf=alta] A set 21 piezas silicona beige; B set 12 piezas negro mango madera con vaso má |
| 2078309-2099895 | DIFFERENT | gray | PROYECTOR ASTRONAUTA GALAXIA CON DISCOS ‖ Astronauta Nébula Proyector galaxias | `proyector astronauta galaxia con discos` ‖ `astronauta nebula proyector galaxias` | 0.864 | 0.873 | 0.790 | 0.286 | 20 | 0.950 | 0.043 | 85343.0/668029.0 | [conf=alta] A astronauta de pie con discos intercambiables; B astronauta sentado con guita |
| 2108016-2201727 | DIFFERENT | visual_title | RELOJ CURREN 8415 ‖ Reloj Curren 8398 Cuero Hombre | `reloj curren 8415` ‖ `reloj curren 8398 cuero hombre` | 0.847 | 0.918 | 0.762 | 0.333 | 26 | 1.000 | 0.071 | 264653.0/73285.0 | [conf=alta] Curren 8415 plateado con correa de acero vs Curren 8398 esfera verde y correa  |
| 2162091-2189754 | DIFFERENT | visual_title | Reloj Curren 8291 En Cuero Original ‖ Reloj Curren Original 8437 | `reloj curren 8291 en cuero original` ‖ `reloj curren original 8437` | 0.833 | 0.961 | 0.826 | 0.429 | 32 | 0.723 | 0.064 | 484213.0/633914.0 | [conf=alta] Curren 8291 cronógrafo en cuero café vs Curren 8437 octogonal azul en silicona |

**`TEXT_ONLY`** (2)

| par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 678233-878167 | DIFFERENT | intra | Pipeta Gas Butano Recarga Cuadrada Und ‖ Pipeta Gas Butano Recarga Soplete Encend | `pipeta gas butano recarga cuadrada und` ‖ `pipeta gas butano recarga soplete encend` | — | 0.965 | 0.780 | 0.500 | — | 0.694 | 0.014 | 106656.0/147195.0 | [conf=alta] A pipeta Floppi cuadrada pequeña 18 ml; B aerosol Floppi alargado universal; o |
| 1892092-2003991 | DIFFERENT | intra | cortina de baño en tela ‖ Cortina De Baño A-021 | `cortina de bano en tela` ‖ `cortina de bano` | — | 0.964 | 0.884 | 0.600 | — | 0.916 | 0.028 | 6606.0/73779.0 | [conf=alta] A Homeline vinilo azul 1.50x2.00 ref 604; B Naonao PEVA estampada 180x180; otr |

### 6.2 Positivos rechazados (SAME/VARIANT en una regla de REJECT o en `SCORER_REJECT`)

| motivo | par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `PRICE_GAP` | 30960-46726 | SAME | price_gap | Masajeador Eléctrico Mimo Relajante ‖ Mini Masajeador Para Cuello Cabeza | `masajeador electrico mimo relajante` ‖ `mini masajeador para cuello cabeza` | 0.932 | 0.423 | 0.672 | 0.125 | 24 | 0.133 | 0.071 | 4454.0/6006.0 | [conf=alta] mismo mini masajeador Mimo de tres patas con tapa blanca; mismos colores |
| `PRICE_GAP` | 91887-1476367 | SAME | price_gap | Cepillo Secador  De Aire Voluminizador ‖ Cepillo Giratorio De Aire Caliente Para | `cepillo secador de aire voluminizador` ‖ `cepillo giratorio de aire caliente` | 0.936 | 0.805 | 0.725 | 0.429 | 20 | 0.184 | 0.118 | 13704.0/325736.0 | [conf=media] mismo cepillo secador One Step negro y rosado con caja; precio B 5x mayor sin |
| `PRICE_GAP` | 96415-578972 | SAME | price_gap | Mini Lavadora Portátil Giratoria USB ‖ Mini  Centrifugado Lavadora Portátil | `mini lavadora portatil giratoria usb` ‖ `mini centrifugado lavadora portatil` | 0.941 | 0.906 | 0.782 | 0.500 | 32 | 0.236 | 0.151 | 8705.0/39512.0 | [conf=media] misma mini lavadora de turbina blanca con aspas de 6 brazos; precio A 4x mayo |
| `PRICE_GAP` | 99109-1864867 | SAME | price_gap | Mini Cámara Wifi Espia Redonda Hd 1080p ‖ Mini cámara WIFI | `mini camara wifi espia redonda hd 1080p` ‖ `mini camara wifi` | 0.974 | 0.864 | 0.787 | 0.429 | 24 | 0.212 | 0.726 | 8705.0/152882.0 | [conf=media] misma mini cámara WiFi redonda negra tipo A9 con lente frontal; precio A 4.7x |
| `LOW_SIGNAL` | 137551-326520 | SAME | low_signal | Parches Para El Dolor De Vertebras X10 ‖ Parches Para Dolor Vertebral X10 Unds | `parches para el dolor de vertebras` ‖ `parches para dolor vertebral` | 0.733 | 0.917 | 0.924 | 0.429 | 32 | 0.800 | 0.043 | 8705.0/6150.0 | [conf=baja] mismo parche anatómico en forma de nube x10 para vértebras; A foto de uso gené |
| `PRICE_GAP` | 241343-1921204 | SAME | price_gap | Brasier Sujetador Adhesivo Invisible Lev ‖ Tapapezon Autoadherible Reutilizable Dis | `brasier sujetador adhesivo invisible lev` ‖ `tapapezon autoadherible reutilizable dis` | 0.959 | 0.222 | 0.521 | 0.000 | 30 | 0.213 | 0.118 | 32016.0/192984.0 | [conf=media] mismo adhesivo de silicona con orejas de conejo y agujeros de corazón; precio |
| `PRICE_GAP` | 274796-399371 | SAME | price_gap | Mini Cámara Espía A9 Gravador Voz Wifi ‖ Camara A9 Con Imán Y Wifi, Recargable | `mini camara espia a9 gravador voz wifi` ‖ `camara a9 con iman y wifi recargable` | 0.968 | 0.639 | 0.704 | 0.273 | 32 | 0.198 | 0.309 | 52203.0/78620.0 | [conf=alta] misma mini cámara WiFi A9 redonda negra en ambos títulos y fotos; precio A 5x  |
| `LOW_SIGNAL` | 314656-670711 | VARIANT | top | Cama Antiestres Para Mascotas ‖ Camas para perro y gato Anti-estres  M | `cama antiestres para mascotas` ‖ `camas para perro y gato anti-estres` | 0.783 | 0.857 | 0.857 | 0.111 | — | 0.381 | 0.004 | 54262.0/164821.0 | [conf=baja] B sin fotos (403) pero texto = cama dona antiestrés talla M; A cama dona Comfy |
| `PRICE_GAP` | 314656-670768 | VARIANT | top | Cama Antiestres Para Mascotas ‖ EN MODIFICACION | `cama antiestres para mascotas` ‖ `camas para perro y gato anti-estres` | 0.779 | 0.861 | 0.837 | 0.111 | 30 | 0.148 | 0.008 | 54262.0/164821.0 | [conf=media] misma cama dona peluda antiestrés gris/beige; B es la talla XXL |
| `PRICE_GAP` | 327239-1020991 | VARIANT | price_gap | Patillera Profesional Recargable ‖ Máquina patillera buda | `patillera profesional recargable` ‖ `maquina patillera buda` | 0.931 | 0.522 | 0.650 | 0.200 | 28 | 0.240 | 0.030 | 8705.0/7151.0 | [conf=baja] patillera T9 vintage; A grabado de Buda con cargador de batería; B título buda |
| `NO_VISUAL_LOW_TITLE` | 363288-2263327 | SAME | gray | Cepillo Limpiador Giratorio 5 En 1 Hogar ‖ CEPILLO DE LIMPIEZA MULTIFUNCIONAL | `cepillo limpiador giratorio 5 en 1 hogar` ‖ `cepillo de limpieza multifuncional` | — | — | — | — | — | — | — | nan/nan | [conf=media] mismo cepillo eléctrico blanco 5 en 1 recargable USB; B solo muestra la caja  |
| `PRICE_GAP` | 438953-532652 | SAME | price_gap | Bolso Manos Libres Tipo Pechero Para Hom ‖ Bolso Manos Libres Mini Morral | `bolso manos libres tipo pechero para hom` ‖ `bolso manos libres mini morral` | 0.972 | 0.911 | 0.675 | 0.333 | 28 | 0.244 | 0.726 | 36055.0/13704.0 | [conf=media] misma pechera antirrobo FASHION con candado de clave y USB; precio A 4x mayor |
| `NO_VISUAL_LOW_TITLE` | 452306-1890359 | VARIANT | random | Dispensador de agua Automático ‖ Dispensador de agua para botellón | `dispensador de agua automatico` ‖ `dispensador de agua para botellon` | — | — | — | — | — | — | — | nan/nan | [conf=media] mismo dispensador USB de botellón con pico de acero; colores invertidos blanc |
| `PRICE_GAP` | 572709-1255524 | SAME | price_gap | Plancha Keratina ‖ Plancha Remington Keratina original | `plancha keratina` ‖ `plancha remington keratina original` | 0.932 | 0.866 | 0.790 | 0.500 | 28 | 0.227 | 0.064 | 136436.0/75.0 | [conf=media] misma plancha Remington Keratin Therapy rosada con caja igual; B dice origina |
| `PRICE_GAP` | 594861-1878088 | VARIANT | price_gap | Cloud ‖ Ariana Grande Cloud Pink x 100 ML ORIGIN | `cloud` ‖ `ariana grande cloud x origin` | 0.939 | 0.403 | 0.480 | 0.200 | 20 | 0.189 | 0.067 | 72678.0/168060.0 | [conf=media] misma línea Ariana Grande Cloud y mismo frasco nube; A Cloud clásico lila y B |
| `PRICE_GAP` | 599949-1831899 | SAME | price_gap | ALMOHADA MULTIFUNCIONAL ‖ COJÍN ELITE DREAMS HEART ORTOPEDICO | `almohada multifuncional` ‖ `cojin elite dreams heart ortopedico` | 0.936 | 0.126 | 0.433 | 0.000 | 28 | 0.193 | 0.043 | 144205.0/366773.0 | [conf=media] misma almohada de rodillas forma corazón; funda blanca con ribete azul; A mue |
| `LOW_SIGNAL` | 612813-820013 | SAME | text | Peluche Gato Lucifer Muñeco 45cm Juguet ‖ Peluche Gato lucyfer | `peluche gato lucifer muneco juguet` ‖ `peluche gato lucyfer` | 0.716 | 0.723 | 0.801 | 0.333 | 34 | 0.929 | 0.033 | 149736.0/20728.0 | [conf=media] mismo peluche Lucifer: vientre crema; patas blancas con almohadilla gris; boz |
| `PRICE_GAP` | 619543-680823 | VARIANT | price_gap | bolso antirobo puerto usb ‖ MALETA ANTIROBO USB CANDADO IMPERMEABLE | `bolso antirobo puerto usb` ‖ `maleta antirobo usb candado impermeable` | 0.963 | 0.713 | 0.763 | 0.286 | 22 | 0.070 | 0.064 | 120696.0/161787.0 | [conf=media] mismo bolso pecho antirrobo FASHION con USB y candado; A negro/café y B negro |
| `PRICE_GAP` | 620530-680823 | SAME | price_gap | Bolso Manos Libres Tipo Pechero Para Hom ‖ MALETA ANTIROBO USB CANDADO IMPERMEABLE | `bolso manos libres tipo pechero para hom` ‖ `maleta antirobo usb candado impermeable` | 0.969 | 0.564 | 0.522 | 0.000 | 28 | 0.070 | 0.118 | 151319.0/161787.0 | [conf=media] misma pechera antirrobo FASHION con candado de clave y USB; precio B 14x mayo |
| `PRICE_GAP` | 623508-1820149 | SAME | price_gap | Audifonos Inalámbricos Bluetooth Portabl ‖ AURICULARES XIAOMI REDMI AIRDOTS | `audifonos inalambricos bluetooth portabl` ‖ `auriculares xiaomi redmi airdots` | 0.963 | 0.265 | 0.583 | 0.000 | 16 | 0.167 | 0.174 | 12108.0/6338.0 | [conf=media] mismos Redmi AirDots negros con estuche ovalado; título A genérico y precio 6 |
| `LOW_SIGNAL` | 670711-1236427 | VARIANT | top | Camas para perro y gato Anti-estres  M ‖ CAMA PARA MASCOTAS EN DONA ANTIESTRES | `camas para perro y gato anti-estres` ‖ `cama para mascotas en dona antiestres` | 0.751 | 0.862 | 0.755 | 0.091 | — | 0.542 | 0.008 | 164821.0/328392.0 | [conf=baja] A sin fotos (403) pero texto = cama dona antiestrés talla M igual a 670768; B  |
| `PRICE_GAP` | 670768-1236427 | VARIANT | top | EN MODIFICACION ‖ CAMA PARA MASCOTAS EN DONA ANTIESTRES | `camas para perro y gato anti-estres` ‖ `cama para mascotas en dona antiestres` | 0.747 | 0.862 | 0.733 | 0.091 | 32 | 0.211 | 0.008 | 164821.0/328392.0 | [conf=media] misma cama dona peluda antiestrés; A es talla XXL 120 cm y B talla sin indica |
| `PRICE_GAP` | 680823-1469791 | SAME | price_gap | MALETA ANTIROBO USB CANDADO IMPERMEABLE ‖ Bolso Anti Robo De Cuero Con Usb | `maleta antirobo usb candado impermeable` ‖ `bolso anti robo de cuero con usb` | 0.970 | 0.786 | 0.731 | 0.091 | 26 | 0.056 | 0.071 | 161787.0/3195.0 | [conf=media] mismo bolso cruzado FASHION con candado de clave y puerto USB; precio A 17x m |
| `PRICE_GAP` | 680823-1964500 | VARIANT | price_gap | MALETA ANTIROBO USB CANDADO IMPERMEABLE ‖ A101  Bolso Antirrobo Fashion Dorado | `maleta antirobo usb candado impermeable` ‖ `bolso antirrobo fashion` | 0.955 | 0.630 | 0.638 | 0.000 | 22 | 0.061 | 0.118 | 161787.0/49923.0 | [conf=media] mismo bolso cruzado FASHION con candado y USB; B es la versión con ribete dor |
| `PRICE_GAP` | 729196-1036853 | SAME | price_gap | Set Bandas Teratubos Para Deporte ‖ Bandas de entrenamiento tubulares | `set bandas teratubos para deporte` ‖ `bandas de entrenamiento tubulares` | 0.954 | 0.528 | 0.681 | 0.125 | 22 | 0.188 | 0.033 | 152545.0/144205.0 | [conf=media] mismo kit de 11 piezas: 5 tubos de colores; 2 manijas; 2 tobilleras; anclaje  |
| `PRICE_GAP` | 772727-1201402 | SAME | price_gap | Mascara Protector Facial Antiempañante ‖ Careta De Protección Industrial | `mascara protector facial antiempanante` ‖ `careta de proteccion industrial` | 0.933 | 0.284 | 0.551 | 0.000 | 28 | 0.230 | 0.071 | 7165.0/318991.0 | [conf=media] misma careta facial completa de visor transparente y marco negro con filtros; |
| `LOW_SIGNAL` | 820013-1596273 | SAME | top | Peluche Gato lucyfer ‖ Peluche Gato Lucifer | `peluche gato lucyfer` ‖ `peluche gato lucifer` | 0.684 | 0.784 | 0.913 | 0.500 | 26 | 0.662 | 0.002 | 20728.0/333643.0 | [conf=media] mismo peluche gato Lucifer (nariz rosa; oreja morada; ojos verdes; bozal punt |
| `PRICE_GAP` | 919001-2153848 | SAME | price_gap | Faja corrector de postura embarazadas ‖ Faja de maternidad | `faja corrector de postura embarazadas` ‖ `faja de maternidad` | 0.967 | 0.682 | 0.680 | 0.333 | 10 | 0.242 | 0.310 | 39300.0/775799.0 | [conf=alta] misma faja de maternidad negra con banda superior y franjas elásticas; misma f |
| `NO_VISUAL_LOW_TITLE` | 1007893-1092719 | VARIANT | gray | Cepillo keratina ‖ Cepillo Secador Y Moldeador De Aguacate | `cepillo keratina` ‖ `cepillo secador y moldeador de aguacate` | — | — | — | — | — | — | — | nan/nan | [conf=media] mismo cepillo secador one step 2000W; A edición dorada Keratin 3D Pro y B edi |
| `PRICE_GAP` | 1476367-1972888 | SAME | price_gap | Cepillo Giratorio De Aire Caliente Para ‖ Cepillo Giratorio Para Cabello One Step | `cepillo giratorio de aire caliente` ‖ `cepillo giratorio para cabello one step` | 0.939 | 0.691 | 0.714 | 0.222 | 28 | 0.180 | 0.043 | 325736.0/677046.0 | [conf=alta] mismo cepillo secador One Step negro con rosado y cerdas mixtas |
| `LOW_SIGNAL` | 1569763-2230158 | SAME | low_signal | Combo Plancha y Cepillo Secador Aguacate ‖ COMBO PLANCHA Y CEPILLO | `combo plancha y cepillo secador aguacate` ‖ `combo plancha y cepillo` | 0.759 | 0.921 | 0.819 | 0.667 | 26 | 0.846 | 0.010 | 136436.0/922501.0 | [conf=media] mismo combo aguacate Shine Therapy (plancha verde + cepillo); solo cambia la  |
| `PRICE_GAP` | 1587515-1908708 | SAME | price_gap | MINI PLANCHA VIAJERA ‖ Mini Plancha Para Cabello | `mini plancha viajera` ‖ `mini plancha para cabello` | 0.939 | 0.492 | 0.813 | 0.400 | 28 | 0.169 | 0.205 | 366531.0/394103.0 | [conf=media] misma mini plancha de viaje con botón redondo blanco y placas cerámicas; B en |
| `PRICE_GAP` | 1674205-1685016 | SAME | price_gap | ZAPATERO 6 NIVELES ‖ ORGANIZADOR DE ZAPATOS 6 NIVELES | `zapatero 6 niveles` ‖ `organizador de zapatos 6 niveles` | 0.972 | 0.558 | 0.798 | 0.333 | 26 | 0.183 | 0.310 | 469966.0/478151.0 | [conf=media] mismo zapatero metálico de 6 niveles con asas en arco y conectores negros; pr |
| `PRICE_GAP` | 1674205-1877197 | SAME | price_gap | ZAPATERO 6 NIVELES ‖ Organizador Zapatero Metálico 6 | `zapatero 6 niveles` ‖ `organizador zapatero metalico 6` | 0.972 | 0.571 | 0.724 | 0.400 | 26 | 0.168 | 0.205 | 469966.0/3897.0 | [conf=media] mismo zapatero metálico de 6 niveles con asas en arco y conectores negros; pr |
| `PRICE_GAP` | 1674205-1947172 | SAME | price_gap | ZAPATERO 6 NIVELES ‖ ORGANIZADOR ZAPATOS 6 NIVELES ESTANTE AC | `zapatero 6 niveles` ‖ `organizador zapatos 6 niveles estante ac` | 0.978 | 0.553 | 0.739 | 0.286 | 24 | 0.144 | 0.450 | 469966.0/92800.0 | [conf=media] mismo zapatero de 6 niveles con asas en arco y conectores negros; precio A 7x |
| `PRICE_GAP` | 1681183-2126594 | SAME | price_gap | Quita Motas Eléctrico Recargable ‖ REMOVEDOR PELUSAS QUITAMOTAS RECARGABLE | `quita motas electrico recargable` ‖ `removedor pelusas quitamotas recargable` | 0.949 | 0.377 | 0.745 | 0.143 | 28 | 0.230 | 0.205 | 287299.0/566708.0 | [conf=alta] mismo quitamotas verde recargable; mismo cabezal y mango; misma serie de fotos |
| `LOW_SIGNAL` | 1724282-1923992 | SAME | low_signal | Micrófono Inalámbrico K9 ‖ MICROFONO SOLAPA SENCILLO K9 TIPO C + P | `microfono inalambrico k9` ‖ `microfono solapa sencillo k9 tipo c + p` | 0.768 | 0.880 | 0.734 | 0.222 | 30 | 0.769 | 0.007 | 449814.0/537179.0 | [conf=media] mismo micrófono de solapa K9 sencillo con receptor; A no precisa conector y B |
| `PRICE_GAP` | 1748310-1776014 | SAME | price_gap | Termo Digital 500 Ml ‖ Termo Led Digital De Acero Inoxidable | `termo digital` ‖ `termo led digital de acero inoxidable` | 0.962 | 0.388 | 0.684 | 0.333 | 30 | 0.238 | 0.205 | 512987.0/174332.0 | [conf=alta] mismo termo digital LED de acero en los mismos 6 colores; misma tapa con panta |
| `PRICE_GAP` | 1760380-1828464 | SAME | price_gap | Camaras De Seguridad Tipo Bombillo Wifi ‖ CAMARA BOMBILLO | `camaras de seguridad tipo bombillo wifi` ‖ `camara bombillo` | 0.966 | 0.384 | 0.718 | 0.143 | 26 | 0.167 | 0.205 | 325736.0/15048.0 | [conf=media] misma cámara bombillo E27 blanca con domo y 8 LEDs; A 6x más cara con título  |
| `LOW_SIGNAL` | 1857302-2263009 | VARIANT | top | PUMA PALERMO NEGRO ‖ KD PUMA PALERMO BLANCO NEGRO | `puma palermo` ‖ `kd puma palermo` | 0.754 | 0.929 | 0.900 | 0.667 | 30 | 0.386 | 0.030 | 569227.0/99695.0 | [conf=media] mismo modelo Puma Palermo (puntera en T; suela goma; etiqueta dorada); B en b |
| `LOW_SIGNAL` | 1857302-2263011 | SAME | text | PUMA PALERMO NEGRO ‖ KD PUMA PALERMO NEGRO BLANCO | `puma palermo` ‖ `kd puma palermo` | 0.777 | 0.907 | 0.905 | 0.667 | 28 | 0.386 | 0.043 | 569227.0/99695.0 | [conf=media] mismo Puma Palermo negro de gamuza con franja blanca y suela goma (desc. de A |
| `PRICE_GAP` | 1891788-2106019 | VARIANT | price_gap | Maquina Peluqueria Cortadora De Pelo Wae ‖ Maquina Patillera Afeitadora Corte T9 | `maquina peluqueria cortadora de pelo wae` ‖ `maquina patillera afeitadora corte t9` | 0.942 | 0.669 | 0.642 | 0.100 | 28 | 0.226 | 0.200 | 12108.0/106656.0 | [conf=media] misma patillera T9 con grabado de dragón y cuchilla T; A en tono bronce y B d |
| `NO_VISUAL_LOW_TITLE` | 1900120-2118225 | SAME | gray | Perchero Zapatero Con Tapa ‖ ZAPATERO PERCHERO 5 EN 1 CON ACRILICO | `perchero zapatero con tapa` ‖ `zapatero perchero 5 en 1 con acrilico` | — | — | — | — | — | — | — | nan/nan | [conf=media] mismo perchero de 8 ganchos con 4 cajones acrílicos y repisa; cambia solo el  |
| `LOW_SIGNAL` | 2012100-2031402 | SAME | low_signal | Capibara ‖ DI Capybara Mano | `capibara` ‖ `capybara mano` | 0.711 | 0.857 | 0.733 | 0.000 | 32 | 0.972 | 0.010 | 21472.0/215864.0 | [conf=media] mismo peluche capibara brazalete de muñeca con tortuga verde a la espalda; ca |
| `PRICE_GAP` | 2037043-2208580 | SAME | price_gap | Mini Aspiradora Portátil 3 en 1 – Multiu ‖ MINI ASPIRADORA 3 EN 1 EM | `mini aspiradora portatil 3 en 1 multiu` ‖ `mini aspiradora 3 en 1 em` | 0.947 | 0.941 | 0.912 | 0.625 | 20 | 0.148 | 0.310 | 308761.0/35040.0 | [conf=media] misma aspiradora 3 en 1 AS-228 negra con la misma caja y boquillas; B muestra |
| `PRICE_GAP` | 2111901-2165232 | VARIANT | price_gap | adidas bounce 2.0 ‖ Tenis Adidas Hrt Blanco Violeta | `adidas bounce 2.0` ‖ `tenis adidas hrt` | 0.936 | 0.412 | 0.514 | 0.200 | 26 | 0.071 | 0.071 | 510288.0/72363.0 | [conf=media] mismo tenis réplica Adidas blanco de malla con talón curvo; A franjas celeste |

### 6.3 Positivos que `cv2.7` deja GRAY (sin fusionar)

0 pares (motivo de las señales: ). `p_same` de `ps2`: mediana nan, ≥ 0.5 en 0, ≥ 0.5 en 0.

| par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|

## 7. `PHASH`: ¿fotos plantilla del proveedor?

Para cada par etiquetado que aceptó `PHASH`: cuántos otros productos tienen una foto a Hamming ≤ 4 de alguna foto de cada lado (`image_hashes`, 217,865 fotos con pHash) y cuántos son del mismo proveedor. Una guarda «foto compartida por ≥ k productos del proveedor» no actuaría sobre estos pares.

| par | etiqueta | pHash | lado A: otros productos con la foto | lado B | títulos |
|---|---:|---:|---:|---:|---:|
| 101026-1012367 | VARIANT | 0 | 1 (0 del mismo proveedor) | 2 (1 del mismo proveedor) | LABIAL 5 EN 1 VELVET ROJO #1 ‖ LABIAL 5 EN 1 RED Y NUDE 32.5g |
| 307952-1552337 | SAME | 0 | 1 (0 del mismo proveedor) | 1 (0 del mismo proveedor) | NAILS REPAILING ‖ NAIL GROWTH X2 UND |
| 652021-890137 | SAME | 0 | 1 (0 del mismo proveedor) | 1 (0 del mismo proveedor) | TONO A TONO BEIGS ‖ tono a tono beisg |
| 1546381-1591555 | SAME | 0 | 7 (0 del mismo proveedor) | 5 (0 del mismo proveedor) | Peluche Realista Nutria Bebe E ‖ DI Peluche Antiestres Dormilon |
| 1650613-1875200 | UNSURE | 0 | 25 (11 del mismo proveedor) | 25 (13 del mismo proveedor) | PRIV Multishop ‖ SuperMagnesio x 2 |
| 1684659-2027259 | SAME | 4 | 1 (0 del mismo proveedor) | 1 (0 del mismo proveedor) | Llavero quita motas 33077W ‖ Llavero Quita Motas Reutilizab |
| 1904802-1935038 | SAME | 0 | 3 (1 del mismo proveedor) | 2 (0 del mismo proveedor) | Lapiz de maquillaje 4 en 1 ‖ LAPIZ 4 EN 1 MAQUILLAJE |
| 2043197-2043199 | SAME | 0 | 1 (0 del mismo proveedor) | 1 (0 del mismo proveedor) | Huevo De Dragon Articulado Fig ‖ Huevo De Dragon Articulado Fig |
| 2074309-2126398 | DIFFERENT | 2 | 5 (0 del mismo proveedor) | 4 (0 del mismo proveedor) | OXYLAKY PETS - Regulador Estad ‖ OXYLAKY PETS - Articulaciones |
| 2140773-2140836 | VARIANT | 0 | 1 (0 del mismo proveedor) | 1 (0 del mismo proveedor) | ESPEJO ACRILICO DECORATIVO PAR ‖ ESPEJO ACRILICO DECORAZION HOG |
| 2162762-2162909 | SAME | 0 | 14 (6 del mismo proveedor) | 14 (7 del mismo proveedor) | Masculinidad enfoque maca ‖ Suplemento hombre vitalidad ma |
| 2171104-2171137 | SAME | 0 | 14 (7 del mismo proveedor) | 14 (6 del mismo proveedor) | Inhalador Nasal Rinitis Forel ‖ Inhalador Congestión Nasal For |
| 2171114-2171164 | SAME | 0 | 14 (7 del mismo proveedor) | 14 (6 del mismo proveedor) | Inhalador Forel Nasal Portable ‖ Portable Forel Inhalador Nasal |
| 2171123-2171145 | SAME | 0 | 14 (7 del mismo proveedor) | 14 (6 del mismo proveedor) | Inhalador Portable Nariz Forel ‖ Forel Inhalador Para Congestió |
| 2171154-2171164 | SAME | 0 | 14 (7 del mismo proveedor) | 14 (6 del mismo proveedor) | Forel Inhalador Portable Nasal ‖ Portable Forel Inhalador Nasal |
| 2179271-2179285 | SAME | 0 | 11 (7 del mismo proveedor) | 11 (3 del mismo proveedor) | Probiotico 120 Billion NewRhyt ‖ Probioticos CFU NewRhythm 120  |
| 2183731-2183737 | SAME | 0 | 12 (7 del mismo proveedor) | 12 (4 del mismo proveedor) | Ashwagandha Polvo 100GR Planta ‖ Polvo Natural Ashwagandha 100G |
| 2183737-2183757 | SAME | 0 | 12 (4 del mismo proveedor) | 12 (7 del mismo proveedor) | Polvo Natural Ashwagandha 100G ‖ Planta Ashwagandha Polvo Natur |
| 2209273-2222461 | SAME | 0 | 3 (1 del mismo proveedor) | 3 (1 del mismo proveedor) | NUEVOS AUDIFONOS MINI COOR NEG ‖ Auriculares Inalámbricos Bluet |
| 2220832-2220847 | SAME | 0 | 3 (1 del mismo proveedor) | 3 (1 del mismo proveedor) | AUDIFONOS PREMIMUM ULTIMA GENE ‖ AUDIFONOS BLUETHOOTH INALAMBRI |
| 2222057-2231479 | SAME | 0 | 1 (0 del mismo proveedor) | 1 (0 del mismo proveedor) | CONCHA QLION ‖ POTENCIADOR CAPSULA Q-LION |
| 2231160-2234044 | DIFFERENT | 0 | 6 (2 del mismo proveedor) | 6 (3 del mismo proveedor) | LUBRICANTE TITAN GEL ‖ RETARDANTE TITAN GEL |

## 8. Cobertura del visual (por qué hay tantos pares «sin visual»)

| listados activos vendibles (hoy) | con URL de foto | con embedding visual | con foto y sin embedding | … creados antes de hoy | con foto y sin filas en product_images |
|---|---:|---:|---:|---:|---:|
| 191,061 | 188,535 | 178,859 | 9,676 | 5,005 | 3,374 |

En `cv2.7`, pares aceptados sin visual: `TITLE_EXACT` 2,726, `TEXT_ONLY` 1,032.
