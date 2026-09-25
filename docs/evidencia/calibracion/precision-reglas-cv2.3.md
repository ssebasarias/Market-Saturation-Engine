# Precisión por regla de las bandas frente a las etiquetas CLAUDE

- Generado: 2026-09-25 09:15 · BD `mse_dev` · build `cv2.3` · scorer `ps1` (ACCEPT p ≥ 0.9, REJECT p < 0.00378)
- Comando: `py scripts/label_rule_precision_report.py --build cv2.3 --scorer ps1 --out docs/evidencia/calibracion/precision-reglas-cv2.3.md`
- Etiquetas CLAUDE: 600 pares (b01 300, b02 300); en `candidate_pairs`: 600; con decisión en `cv2.3`: 600; con `p_same` de `ps1`: 600.
- Regla recalculada con `BANDS_V1` sobre las señales de `candidate_pairs` (`label_calibration.rule_bands`); diferencias con `band_initial` guardado: **0**.
- Precisión de ACCEPT = (SAME + VARIANT) / (SAME + VARIANT + DIFFERENT); de REJECT = DIFFERENT / (DIFFERENT + SAME + VARIANT). Entre corchetes, Wilson 95 %. UNSURE fuera de las dos.
- Sesgo de colas: `winner_neighbor` e `intra` buscan pares difíciles alrededor de los candidatos a ganador; `gray` es una muestra (orden md5) de los pares con visual en [0.80, 0.95); `random`, de todos los pares candidatos entre proveedores. Solo las dos últimas estiman tasas (§5).

## 1. Precisión por regla (motivo de las señales, todas las colas)

Última columna: pares entre proveedores del build `cv2.3` cuya banda final quedó con ese motivo (decididos por las reglas; los que después decidió el scorer cuentan en §3).

**ACCEPT**

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión | pares en cv2.3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `TITLE_EXACT` | 36 | 10 | 13 | 12 | 1 | 23/35 = 65.7 % [49–79] | 1,855 |
| `PHASH` | 7 | 4 | 1 | 1 | 1 | 5/6 = 83.3 % [44–97] | 855 |
| `VISUAL_HIGH` | 0 | 0 | 0 | 0 | 0 | — | 2,791 |
| `VISUAL_TITLE` | 15 | 7 | 3 | 5 | 0 | 10/15 = 66.7 % [42–85] | 4,585 |
| `VISUAL_JACCARD` | 0 | 0 | 0 | 0 | 0 | — | 28 |
| `TEXT_ONLY` | 4 | 0 | 1 | 2 | 1 | 1/3 = 33.3 % [6–79] | 1,246 |

**REJECT**

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión | pares en cv2.3 |
|---|---:|---:|---:|---:|---:|---:|---:|
| `PRICE_GAP` | 33 | 0 | 0 | 32 | 1 | 32/32 = 100.0 % [89–100] | 111,380 |
| `LOW_SIGNAL` | 24 | 0 | 0 | 23 | 1 | 23/23 = 100.0 % [86–100] | 228,485 |
| `NO_VISUAL_LOW_TITLE` | 30 | 0 | 0 | 30 | 0 | 30/30 = 100.0 % [89–100] | 190,609 |

**GRAY** (de las señales; en el build los decide después el scorer o el juez)

| motivo | pares | SAME | VARIANT | DIFFERENT | UNSURE | positivos |
|---|---:|---:|---:|---:|---:|---:|
| `GRAY_VISUAL` | 382 | 31 | 18 | 324 | 9 | 49/373 = 13.1 % positivos |
| `GRAY_NO_VISUAL` | 69 | 3 | 4 | 57 | 5 | 7/64 = 10.9 % positivos |

Todas las reglas de ACCEPT juntas: 39/59 = 66.1 % [53–77] (UNSURE 3); falsos ACCEPT: **20**. Positivos (SAME/VARIANT) que las señales dejan GRAY: **56** de 95.

## 2. Por cola de origen

### `pair_decisions:winner_neighbor` (188 pares: SAME 18 / VARIANT 11 / DIFFERENT 151 / UNSURE 8)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `GRAY_VISUAL` | 138 | 15 | 11 | 108 | 4 | 26/134 = 19.4 % positivos |
| `GRAY_NO_VISUAL` | 50 | 3 | 0 | 43 | 4 | 3/46 = 6.5 % positivos |

### `clusters_v2:intra` (62 pares: SAME 16 / VARIANT 19 / DIFFERENT 24 / UNSURE 3)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `TITLE_EXACT` | 35 | 10 | 12 | 12 | 1 | 22/34 = 64.7 % [48–79] |
| `PHASH` | 6 | 3 | 1 | 1 | 1 | 4/5 = 80.0 % [38–96] |
| `VISUAL_TITLE` | 5 | 3 | 2 | 0 | 0 | 5/5 = 100.0 % [57–100] |
| `TEXT_ONLY` | 4 | 0 | 1 | 2 | 1 | 1/3 = 33.3 % [6–79] |
| `GRAY_NO_VISUAL` | 12 | 0 | 3 | 9 | 0 | 3/12 = 25.0 % positivos |

### `candidate_pairs:gray` (250 pares: SAME 19 / VARIANT 9 / DIFFERENT 217 / UNSURE 5)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `TITLE_EXACT` | 1 | 0 | 1 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| `PHASH` | 1 | 1 | 0 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| `VISUAL_TITLE` | 10 | 4 | 1 | 5 | 0 | 5/10 = 50.0 % [24–76] |
| `PRICE_GAP` | 22 | 0 | 0 | 21 | 1 | 21/21 = 100.0 % [85–100] |
| `GRAY_VISUAL` | 216 | 14 | 7 | 191 | 4 | 21/212 = 9.9 % positivos |

### `candidate_pairs:random` (100 pares: SAME 2 / VARIANT 1 / DIFFERENT 94 / UNSURE 3)

| regla | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|
| `PRICE_GAP` | 11 | 0 | 0 | 11 | 0 | 11/11 = 100.0 % [74–100] |
| `LOW_SIGNAL` | 24 | 0 | 0 | 23 | 1 | 23/23 = 100.0 % [86–100] |
| `NO_VISUAL_LOW_TITLE` | 30 | 0 | 0 | 30 | 0 | 30/30 = 100.0 % [89–100] |
| `GRAY_VISUAL` | 28 | 2 | 0 | 25 | 1 | 2/27 = 7.4 % positivos |
| `GRAY_NO_VISUAL` | 7 | 0 | 1 | 5 | 1 | 1/6 = 16.7 % positivos |

## 3. Banda final de `cv2.3` por fuente (`band_source`) y motivo

| fuente | banda | motivo | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| GRAY (sin decidir) | GRAY | `GRAY_NO_VISUAL` | 68 | 3 | 4 | 56 | 5 | 7/63 = 11.1 % positivos |
| GRAY (sin decidir) | GRAY | `GRAY_VISUAL` | 279 | 30 | 17 | 224 | 8 | 47/271 = 17.3 % positivos |
| RULES | ACCEPT | `PHASH` | 7 | 4 | 1 | 1 | 1 | 5/6 = 83.3 % [44–97] |
| RULES | ACCEPT | `TEXT_ONLY` | 4 | 0 | 1 | 2 | 1 | 1/3 = 33.3 % [6–79] |
| RULES | ACCEPT | `TITLE_EXACT` | 36 | 10 | 13 | 12 | 1 | 23/35 = 65.7 % [49–79] |
| RULES | ACCEPT | `VISUAL_TITLE` | 15 | 7 | 3 | 5 | 0 | 10/15 = 66.7 % [42–85] |
| RULES | REJECT | `LOW_SIGNAL` | 24 | 0 | 0 | 23 | 1 | 23/23 = 100.0 % [86–100] |
| RULES | REJECT | `NO_VISUAL_LOW_TITLE` | 30 | 0 | 0 | 30 | 0 | 30/30 = 100.0 % [89–100] |
| RULES | REJECT | `PRICE_GAP` | 33 | 0 | 0 | 32 | 1 | 32/32 = 100.0 % [89–100] |
| SCORER | ACCEPT | `SCORER_ACCEPT` | 1 | 1 | 0 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| SCORER | REJECT | `SCORER_REJECT` | 103 | 0 | 1 | 101 | 1 | 101/102 = 99.0 % [95–100] |

Banda final decidida: ACCEPT 63 (falsos 20, precisión 40/60 = 66.7 % [54–77]); REJECT 190 (positivos rechazados 1); GRAY 347 (positivos 54, DIFFERENT 280, UNSURE 13).

- `SCORER_ACCEPT` (ps1): 1 pares; precisión 1/1 = 100.0 % [21–100]; UNSURE 0.
- `SCORER_REJECT` (ps1): 103 pares; precisión 101/102 = 99.0 % [95–100]; UNSURE 1.

## 4. El scorer `ps1` solo (bandas `psb-v1` sobre `p_same`, sin reglas)

| cola | pares | ACCEPT | precisión ACCEPT | REJECT | FNR (positivos en REJECT) | GRAY | fracción GRAY | AUC | p medio positivos | p medio DIFFERENT |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| (todas) | 600 | 10 | 10/10 = 100.0 % [72–100] | 182 | 1/95 = 1.1 % | 408 | 408/600 = 68.0 % | 0.875 | 0.194 | 0.017 |
| pair_decisions:winner_neighbor | 188 | 0 | — | 0 | 0/29 = 0.0 % | 188 | 188/188 = 100.0 % | 0.736 | 0.024 | 0.010 |
| clusters_v2:intra | 62 | 8 | 8/8 = 100.0 % [68–100] | 0 | 0/35 = 0.0 % | 54 | 54/62 = 87.1 % | 0.770 | 0.319 | 0.067 |
| candidate_pairs:gray | 250 | 2 | 2/2 = 100.0 % [34–100] | 108 | 1/28 = 3.6 % | 140 | 140/250 = 56.0 % | 0.906 | 0.222 | 0.020 |
| candidate_pairs:random | 100 | 0 | — | 74 | 0/3 = 0.0 % | 26 | 26/100 = 26.0 % | 0.933 | 0.110 | 0.009 |

## 5. Estimación poblacional (colas `random` y `gray`)

Marco (hoy): 701,545 pares candidatos entre proveedores vendibles. Estrato **G** = visual en [0.80, 0.95) (111,761 pares), muestreado por la cola `gray` (orden md5) y los pares `random` que caen en G (274 pares etiquetados); estrato **R** = el resto (589,784), solo con los pares `random` fuera de G (76). Intervalos: Wilson 95 % de la proporción de la muestra, multiplicada por el tamaño del estrato. Con tan pocos positivos en R, esas cifras son órdenes de magnitud.

| estrato | pares en el universo | muestra decisiva | positivos | tasa de positivos | positivos estimados [IC] | de esos, ACCEPT final en cv2.3 |
|---|---:|---:|---:|---:|---:|---:|
| G | 111,761 | 268 | 30 | 30/268 = 11.2 % [8–16] | 12,511 [8,890–17,357] | 8/30 = 26.7 % [14–44] |
| R | 589,784 | 74 | 1 | 1/74 = 1.4 % [0–7] | 7,970 [1,409–42,851] | 0/1 = 0.0 % [0–79] |

Reglas de ACCEPT dentro de G (pares de `cv2.3` aceptados por esa regla con visual en [0.80, 0.95) × precisión en la muestra de G):

| regla | pares en G (cv2.3) | muestra en G | precisión en la muestra | falsos ACCEPT estimados [IC] |
|---|---:|---:|---:|---:|
| `TITLE_EXACT` | 491 | 1 | 1/1 = 100.0 % [21–100] | 0 [0–390] |
| `PHASH` | 373 | 1 | 1/1 = 100.0 % [21–100] | 0 [0–296] |
| `VISUAL_TITLE` | 4,002 | 10 | 5/10 = 50.0 % [24–76] | 2,001 [947–3,055] |
| `VISUAL_JACCARD` | 27 | 0 | — | — |

## 6. Ejemplos

### 6.1 Falsos ACCEPT (DIFFERENT aceptado por una regla de las señales)

**`TITLE_EXACT`** (12)

| par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1824634-1824808 | DIFFERENT | intra | Reloj Dama G-force Mujer Digital Deporti ‖ Reloj Dama G-force Mujer Digital Deporti | `reloj dama g-force mujer digital deporti` | — | 1.000 | 1.000 | 1.000 | — | 0.833 | 0.102 | 12108/44131 | [conf=alta] A caja cuadrada transparente WR 5ATM; B caja tonel con pantalla holográfica; o |
| 1824740-1824808 | DIFFERENT | intra | Reloj Dama G-force Mujer Digital Deporti ‖ Reloj Dama G-force Mujer Digital Deporti | `reloj dama g-force mujer digital deporti` | — | 1.000 | 1.000 | 1.000 | — | 1.000 | 0.141 | 12108/44131 | [conf=alta] A caja tonel transparente con 4 botones WR 3ATM; B modelo G-FRC Sport holográf |
| 1824746-1824808 | DIFFERENT | intra | Reloj Dama G-force Mujer Digital Deporti ‖ Reloj Dama G-force Mujer Digital Deporti | `reloj dama g-force mujer digital deporti` | — | 1.000 | 1.000 | 1.000 | — | 0.833 | 0.102 | 12108/44131 | [conf=alta] A caja tonel negra transparente WR 3ATM; B modelo G-FRC Sport holográfico blan |
| 1931826-2085735 | DIFFERENT | intra | YERBA MAGIC X3 ‖ YERBA MAGIC | `yerba magic` | 0.793 | 0.874 | 0.806 | 1.000 | 22 | 0.333 | 0.010 | 434826/346800 | [conf=alta] A bolsas de polvo Peach Mango con sobres x3; B frasco de 60 cápsulas de yerba  |
| 1939822-1941136 | DIFFERENT | intra | Reloj Naviforce Original Nf5062 Analogo ‖ Reloj Naviforce Original Nf9250 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.941 | 0.141 | 12108/44131 | [conf=alta] Naviforce NF5062 de dama oro rosa vs NF9250 dorado de caballero; otro modelo |
| 1941136-1941466 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf8070 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.773 | 0.087 | 44131/12108 | [conf=alta] Naviforce NF9250 dorado de acero vs NF8070 tonel azul con correa de silicona;  |
| 1941136-1941471 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf8070 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.773 | 0.087 | 44131/12108 | [conf=alta] Naviforce NF9250 dorado de acero vs NF8070 tonel dorado con correa de silicona |
| 1941136-1947471 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf9235 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.773 | 0.087 | 44131/12108 | [conf=alta] Naviforce NF9250 analógico dorado de acero vs NF9235 análogo-digital negro con |
| 1941136-1947477 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf9235 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.773 | 0.087 | 44131/12108 | [conf=alta] Naviforce NF9250 analógico dorado de acero vs NF9235 análogo-digital con corre |
| 1941136-1948103 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf8057 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.773 | 0.087 | 44131/12108 | [conf=alta] Naviforce NF9250 dorado de acero vs NF8057 cronógrafo negro con correa de cuer |
| 1941136-1949143 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf6103 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.823 | 0.102 | 44131/12108 | [conf=alta] Naviforce NF9250 dorado de caballero vs NF6103 de dama rosa con correa de sili |
| 1941136-1949148 | DIFFERENT | intra | Reloj Naviforce Original Nf9250 Analogo ‖ Reloj Naviforce Original Nf6103 Analogo | `reloj naviforce original analogo` | — | 1.000 | 1.000 | 1.000 | — | 0.823 | 0.102 | 44131/12108 | [conf=alta] Naviforce NF9250 dorado de acero vs NF6103 negro con correa de silicona; otro  |

**`PHASH`** (1)

| par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2074309-2126398 | DIFFERENT | intra | OXYLAKY PETS - Regulador Estado de Ánimo ‖ OXYLAKY PETS - Articulaciones | `oxylaky pets regulador estado de animo` ‖ `oxylaky pets articulaciones` | 0.923 | 0.687 | 0.718 | 0.286 | 2 | 0.931 | 0.211 | 614533/806227 | [conf=alta] misma marca Oxylaky y frasco gotero pero A es regulador de ánimo (verde) y B a |

**`VISUAL_TITLE`** (5)

| par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 342584-535090 | DIFFERENT | gray | Lampara Solar Exterior Con Control ‖ Lampara solar led x 1 | `lampara solar exterior con control` ‖ `lampara solar led` | 0.848 | 0.869 | 0.681 | 0.333 | 38 | 0.500 | 0.017 | 7689/124150 | [conf=alta] A lámpara solar COB con panel separado y control; B aplique solar 100 LED con  |
| 711560-790148 | DIFFERENT | gray | AirPods Pro 1.a Generación ‖ AIRPODS PRO SEGUNDA GENERACIÓN | `airpods pro 1 a generacion` ‖ `airpods pro segunda generacion` | 0.873 | 0.913 | 0.807 | 0.500 | 28 | 0.745 | 0.064 | 20670/153610 | [conf=media] AirPods Pro 1ra generación vs AirPods Pro 2da generación; otra generación seg |
| 1415567-1571946 | DIFFERENT | gray | Corrector Postura Chaleco entrelazado ‖ sujetador corrección de postura | `corrector postura chaleco entrelazado` ‖ `sujetador correccion de postura` | 0.804 | 0.915 | 0.659 | 0.143 | 26 | 0.792 | 0.003 | 231330/384900 | [conf=alta] A chaleco corrector con correas entrelazadas y faja; B brasier corrector de po |
| 1889190-2135084 | DIFFERENT | gray | BOTA TIMBERLAND ‖ TIMBERLAND | `bota timberland` ‖ `timberland` | 0.819 | 0.903 | 0.810 | 0.500 | 24 | 0.921 | 0.044 | 457749/145338 | [conf=alta] A es bota Timberland dama de caña alta negra y rosa; B es Timberland baja tipo |
| 2078309-2099895 | DIFFERENT | gray | PROYECTOR ASTRONAUTA GALAXIA CON DISCOS ‖ Astronauta Nébula Proyector galaxias | `proyector astronauta galaxia con discos` ‖ `astronauta nebula proyector galaxias` | 0.864 | 0.873 | 0.790 | 0.286 | 20 | 0.950 | 0.064 | 85343/668029 | [conf=alta] A astronauta de pie con discos intercambiables; B astronauta sentado con guita |

**`TEXT_ONLY`** (2)

| par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 678233-878167 | DIFFERENT | intra | Pipeta Gas Butano Recarga Cuadrada Und ‖ Pipeta Gas Butano Recarga Soplete Encend | `pipeta gas butano recarga cuadrada und` ‖ `pipeta gas butano recarga soplete encend` | — | 0.965 | 0.780 | 0.500 | — | 0.694 | 0.019 | 106656/147195 | [conf=alta] A pipeta Floppi cuadrada pequeña 18 ml; B aerosol Floppi alargado universal; o |
| 1892092-2003991 | DIFFERENT | intra | cortina de baño en tela ‖ Cortina De Baño A-021 | `cortina de bano en tela` ‖ `cortina de bano` | — | 0.964 | 0.884 | 0.600 | — | 0.916 | 0.050 | 6606/73779 | [conf=alta] A Homeline vinilo azul 1.50x2.00 ref 604; B Naonao PEVA estampada 180x180; otr |

### 6.2 Positivos rechazados (SAME/VARIANT en una regla de REJECT o en `SCORER_REJECT`)

| motivo | par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `SCORER_REJECT` | 1007893-1092719 | VARIANT | gray | Cepillo keratina ‖ Cepillo Secador Y Moldeador De Aguacate | `cepillo keratina` ‖ `cepillo secador y moldeador de aguacate` | 0.813 | 0.748 | 0.490 | 0.143 | 26 | 0.857 | 0.002 | 174533/287299 | [conf=media] mismo cepillo secador one step 2000W; A edición dorada Keratin 3D Pro y B edi |

### 6.3 Positivos que `cv2.3` deja GRAY (sin fusionar)

54 pares (motivo de las señales: `GRAY_VISUAL` 47, `GRAY_NO_VISUAL` 7). `p_same` de `ps1`: mediana 0.037, ≥ 0.5 en 0, ≥ 0.9 en 0.

| par | etiqueta | cola | títulos A ‖ B | title_core | visual_cos | title_cos_minilm | title_cos_bge | jaccard | pHash | price_ratio | p_same | proveedores | razón del anotador |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 342738-1922742 | VARIANT | gray | Bleu de Chanel ‖ Perfume Bleu de Chanel EDP | `bleu de chanel` ‖ `perfume bleu de chanel edp` | 0.942 | 0.657 | 0.842 | 0.600 | 14 | 0.618 | 0.395 | 72678/645088 | [conf=media] mismo perfume Bleu de Chanel 100 ml; foto A es EDT y B es EDP; cambia la conc |
| 707214-1707784 | SAME | gray | Maleta Expandible Deportiva ‖ Bolso de viaje expandible | `maleta expandible deportiva` ‖ `bolso de viaje expandible` | 0.946 | 0.693 | 0.800 | 0.167 | 12 | 0.851 | 0.395 | 97530/3242 | [conf=alta] mismo bolso plegable expandible con parche de marca y banda para maleta; misma |
| 1843638-2000988 | SAME | gray | Patineta 5 En 1 Scooter Niños ‖ Patineta Musical Mariquita Led 5 En 1 | `patineta 5 en 1 scooter ninos` ‖ `patineta musical mariquita led 5 en 1` | 0.948 | 0.315 | 0.693 | 0.444 | 18 | 0.900 | 0.395 | 333643/640540 | [conf=alta] mismo scooter 5 en 1 con cabeza de mariquita; asiento y barra de empuje; cambi |
| 1896562-1959220 | VARIANT | gray | SILLON INFLABLE DE RELAJACION ‖ Sofá Inflable Reposa Brazo Silla Descans | `sillon inflable de relajacion` ‖ `sofa inflable reposa brazo silla descans` | 0.938 | 0.282 | 0.759 | 0.111 | 22 | 0.872 | 0.280 | 39222/36223 | [conf=alta] mismo sillón inflable en forma de S con cojín cilíndrico; cambia el color (bei |
| 731650-1776953 | SAME | random | Audífono P9 ‖ Audifonos Inalambricos Bluetooth P9 | `audifono p9` ‖ `audifonos inalambricos bluetooth p9` | 0.929 | 0.614 | 0.834 | 0.200 | 16 | 0.963 | 0.280 | 41742/192984 | [conf=media] mismo audífono de diadema P9 clon de AirPods Max; A muestra caja P9 Plus que  |
| 2847-488515 | VARIANT | gray | Pinza Rizadora Encrespador de cabello ‖ Pinza Rizador Encrespador Ondulador Curl | `pinza rizadora encrespador de cabello` ‖ `pinza rizador encrespador ondulador curl` | 0.922 | 0.533 | 0.845 | 0.250 | 24 | 0.682 | 0.280 | 917/35799 | [conf=alta] mismo rizador espiral con punta blanca y botón redondo; cambia el color azul v |
| 416176-1845588 | SAME | gray | PAPEL FREIDORA ‖ Papel antiadherente para freidora de air | `papel freidora` ‖ `papel antiadherente para freidora de air` | 0.935 | 0.504 | 0.749 | 0.333 | 26 | 0.714 | 0.173 | 100837/3839 | [conf=media] mismo forro redondo desechable de papel para freidora de aire; cantidad por p |
| 91312-1967997 | VARIANT | gray | SHORT DAMA AZUL OSCURO S ‖ SHORT DAMA AVENA S | `short dama` ‖ `short dama avena` | 0.905 | 0.847 | 0.787 | 0.667 | 8 | 0.917 | 0.173 | 13296/637940 | [conf=alta] mismo short de algodón perchado con cordón y misma foto en gancho; cambia el c |
| 1913375-2075149 | SAME | gray | TAPETE ABSORBENTE DUO cuadrado ‖ COMBO TAPETE DE COCINA X2 | `tapete absorbente duo cuadrado` ‖ `combo tapete de cocina` | 0.903 | 0.615 | 0.594 | 0.143 | 24 | 0.721 | 0.111 | 183128/298547 | [conf=media] mismo set x2 de tapetes absorbentes Happiness largo y corto; descripción A ha |
| 921746-1426569 | SAME | gray | Organizador Estante  Repisa Inodoro 2 ni ‖ Bandeja organizadora de baño de 2 nivele | `organizador estante repisa inodoro 2 ni` ‖ `bandeja organizadora de bano de 2 nivele` | 0.911 | 0.483 | 0.687 | 0.091 | 20 | 0.881 | 0.111 | 4173/15048 | [conf=alta] mismo estante de 2 niveles sobre inodoro con tubos y ventosas; B usa la misma  |
| 91312-1972486 | VARIANT | gray | SHORT DAMA AZUL OSCURO S ‖ SHORT DAMA ROSA BARBY XL | `short dama` ‖ `short dama rosa barby` | 0.902 | 0.727 | 0.684 | 0.500 | 8 | 0.682 | 0.111 | 13296/637940 | [conf=alta] mismo short de algodón perchado con cordón y misma foto en gancho; cambia colo |
| 1819428-1820529 | VARIANT | intra | Reloj Niñas Digital Tapa Infantil Luces ‖ Reloj Niños Digital Tapa Infantil Luces | `reloj ninas digital tapa infantil luces` ‖ `reloj ninos digital tapa infantil luces` | — | 0.945 | 0.958 | 0.714 | — | 1.000 | 0.102 | 12108/44131 | [conf=alta] mismo reloj de tapa ovalada abatible con luces; cambia el personaje (Blancanie |
| 1819457-1820529 | VARIANT | intra | Reloj Niñas Digital Tapa Infantil Luces ‖ Reloj Niños Digital Tapa Infantil Luces | `reloj ninas digital tapa infantil luces` ‖ `reloj ninos digital tapa infantil luces` | — | 0.945 | 0.958 | 0.714 | — | 1.000 | 0.102 | 12108/44131 | [conf=alta] mismo reloj de tapa ovalada abatible con luces; cambia el personaje (Barbie vs |
| 1818126-1820529 | VARIANT | intra | Reloj Niñas Digital Tapa Infantil Luces ‖ Reloj Niños Digital Tapa Infantil Luces | `reloj ninas digital tapa infantil luces` ‖ `reloj ninos digital tapa infantil luces` | — | 0.945 | 0.958 | 0.714 | — | 1.000 | 0.102 | 12108/44131 | [conf=alta] mismo reloj de tapa ovalada abatible con luces y pantalla 11:24; cambia el per |
| 2100866-2141268 | VARIANT | gray | Portacomidas lonchera Practico y Moderno ‖ DI Set  Lonchera Termica x 4 Tazas | `portacomidas lonchera practico y moderno` ‖ `set lonchera termica tazas` | 0.913 | 0.531 | 0.548 | 0.125 | 28 | 0.833 | 0.064 | 43728/73779 | [conf=media] misma bolsa beige LUNCH BOX con 4 recipientes; tapas de A con asa y B planas; |
| 648541-2091095 | VARIANT | winner_neighbor | ACEITE DE JENGIBRE PARA UÑAS ‖ 7 DIAS ANTI HONGO X2 UND | `aceite de jengibre para unas` ‖ `7 dias anti hongo` | 0.922 | 0.186 | 0.347 | 0.000 | 26 | 0.707 | 0.064 | 54262/839 | [conf=alta] mismo frasco gotero 7 Days Nail Fungus Treatment Jaysuing; B es el pack x2 |
| 419391-1888509 | SAME | gray | Limpiador 7 En 1 Para Audífonos Teclado ‖ Set Limpiador 7 en 1 | `limpiador 7 en 1 para audifonos teclado` ‖ `set limpiador 7 en 1` | 0.892 | 0.593 | 0.742 | 0.500 | 20 | 0.833 | 0.064 | 7165/280688 | [conf=alta] mismo kit limpiador 7 en 1 blanco con cepillo; spray; lápiz y aro extractor de |
| 443112-830189 | SAME | gray | Rodillera ortopédica deportiva ‖ RODILLERA ORTOPEDICA   COMPRESION | `rodillera ortopedica deportiva` ‖ `rodillera ortopedica compresion` | 0.889 | 0.835 | 0.741 | 0.500 | 24 | 0.722 | 0.057 | 42310/122459 | [conf=alta] misma rodillera negra con líneas verdes y dos correas cruzadas tipo Jingba |
| 1649375-1740097 | SAME | winner_neighbor | Set 12 Barras Limpieza Drenaje Tuberia ‖ Barras de Limpieza para sifones | `set barras limpieza drenaje tuberia` ‖ `barras de limpieza para sifones` | 0.913 | 0.702 | 0.656 | 0.250 | 26 | 0.575 | 0.057 | 192984/14644 | [conf=alta] mismo blíster Sani Sticks de 12 barras azules para desagüe |
| 630023-1866957 | VARIANT | winner_neighbor | CERA EN PERLAS ‖ Cera Española Perlas Depilatorias VerdeO | `cera en perlas` ‖ `cera espanola perlas depilatorias verdeo` | 0.894 | 0.795 | 0.756 | 0.333 | 22 | 0.527 | 0.044 | 128025/192984 | [conf=media] misma cera depilatoria en perlas genérica en varios aromas y colores; B verde |
| 164975-253017 | VARIANT | winner_neighbor | Borrador De Cristal Depilación ‖ Depiladora de vello | `borrador de cristal depilacion` ‖ `depiladora de vello` | 0.913 | 0.414 | 0.645 | 0.167 | 22 | 0.588 | 0.044 | 32016/31894 | [conf=media] mismo borrador de cristal ovalado; B en carcasas metalizadas de colores y neg |
| 1686800-1953236 | SAME | gray | MONTALE STARRY NIGHT  100ML ‖ PERFUME MOTALE STARRY NIGHTS | `montale starry night` ‖ `perfume motale starry nights` | 0.866 | 0.597 | 0.771 | 0.167 | 24 | 0.873 | 0.044 | 162728/6385 | [conf=alta] mismo perfume Montale Starry Nights 100 ml; mismo frasco degradado y caja dora |
| 1940371-2145357 | VARIANT | winner_neighbor | PERFILADOR DE CEJAS INDIVIDUAL BAOL ‖ Kit Hojilla Perfilador De Cejas Set 3 Pi | `perfilador de cejas individual baol` ‖ `kit hojilla perfilador de cejas set pi` | 0.900 | 0.683 | 0.645 | 0.333 | 30 | 0.286 | 0.044 | 644905/233898 | [conf=media] mismo perfilador de cejas desechable con muesca en el mango; A unidad suelta; |
| 721661-1444129 | SAME | random | INTERCOMUNICADOR Casco bt12 ‖ Intercomunicador para casco de moto | `intercomunicador casco bt12` ‖ `intercomunicador para casco de moto` | 0.884 | 0.655 | 0.754 | 0.333 | 26 | 0.989 | 0.044 | 55394/61333 | [conf=alta] mismo intercomunicador BT12 para casco; misma unidad con botones + - y audífon |
| 1589256-2150765 | SAME | winner_neighbor | BANDA ANTIFIEBRE ‖ Parche de fiebre gel de enfriamiento | `banda antifiebre` ‖ `parche de fiebre gel de enfriamiento` | 0.889 | 0.608 | 0.486 | 0.000 | 22 | 0.825 | 0.044 | 64834/308761 | [conf=alta] misma caja Colling Gel Patch de 6 láminas con bebé; mismo parche refrescante p |
| 1654362-2091406 | SAME | gray | Audífonos inalámbricos 2da generación ‖ AUNDIFONOS PRO 2DA GENERACION CON ANC | `audifonos inalambricos 2da generacion` ‖ `aundifonos pro 2da generacion con anc` | 0.860 | 0.629 | 0.750 | 0.250 | 28 | 0.931 | 0.044 | 187148/153610 | [conf=media] mismo clon AirPods Pro 2da generación con ANC; A solo 1 foto con caja |
| 156706-2021177 | SAME | gray | GEEMY 3EN1 ‖ Maquina Afeitar Electrica 3 En 1 Gm566 | `geemy 3en1` ‖ `maquina afeitar electrica 3 en 1` | 0.907 | 0.255 | 0.608 | 0.000 | 10 | 0.818 | 0.037 | 32477/409447 | [conf=alta] misma afeitadora Geemy GM-566 3 en 1 azul; misma caja y cabezales; modelo GM56 |
| 1894463-2020491 | SAME | gray | Xtreme 4 jbl grande 32 cmtro con correa ‖ PARLANTE JBL XTREME 4 | `xtreme 4 jbl grande 32 cmtro con correa` ‖ `parlante jbl xtreme 4` | 0.889 | 0.574 | 0.717 | 0.333 | 32 | 0.968 | 0.037 | 14070/112108 | [conf=media] mismo parlante réplica JBL Xtreme 4 con correa; B muestra varios colores; mis |
| 1039279-1565889 | SAME | winner_neighbor | Audifonos manos libres Jack 3.5mm ‖ AUDIFONOS MANOS LIBRES NIA AN-502 | `audifonos manos libres jack` ‖ `audifonos manos libres nia` | 0.862 | 0.735 | 0.667 | 0.600 | 12 | 0.588 | 0.037 | 147195/72663 | [conf=alta] mismos audífonos NIA 502 blancos jack 3.5 mm; misma caja ControlTalk en ambos |
| 1071119-2080438 | SAME | winner_neighbor | Labiador escarchador coctelero te-2 ‖ Michelador 3 Bandejas | `labiador escarchador coctelero te-2` ‖ `michelador 3 bandejas` | 0.914 | 0.350 | 0.492 | 0.000 | 28 | 0.800 | 0.037 | 144205/671741 | [conf=alta] mismo escarchador negro de 3 bandejas giratorias con esponja; mismas fotos del |
| 256948-725761 | SAME | winner_neighbor | Guantes De Cocina Asados Protectora De C ‖ Hot Hands | `guantes de cocina asados protectora de c` ‖ `hot hands` | 0.885 | 0.367 | 0.463 | 0.000 | 36 | 0.722 | 0.037 | 20505/4454 | [conf=alta] mismos guantes Hot Hands rojos de silicona en la misma caja set de 2 |
| 303258-2107172 | SAME | winner_neighbor | Pegante Trampa Ratones Green Farm/unidad ‖ TRAMPA PEGA DE RATA | `pegante trampa ratones green farm unidad` ‖ `trampa pega de rata` | 0.916 | 0.340 | 0.711 | 0.111 | 26 | 0.250 | 0.037 | 6150/556357 | [conf=media] misma trampa adhesiva tipo libro verde con pegante amarillo; cambia la marca  |
| 207518-2076673 | VARIANT | winner_neighbor | PROTECTOR DE TECLADO DE 15 PULGADA ‖ Protector para teclado de 14 pulgadas | `protector de teclado` ‖ `protector para teclado` | 0.775 | 0.988 | 0.874 | 0.500 | 26 | 1.000 | 0.037 | 33447/553114 | [conf=media] mismo protector de teclado de silicona transparente universal; A 15 pulgadas  |
| 193361-1688324 | SAME | winner_neighbor | CREMA BEEVENOM ‖ Beevana crema dolores y articulaciones 4 | `crema beevenom` ‖ `beevana crema dolores y articulaciones 4` | 0.884 | 0.396 | 0.581 | 0.143 | 38 | 0.312 | 0.030 | 839/205895 | [conf=media] misma crema Beevana Ultra Strength Arthritis bee venom; A foto render; título |
| 1669222-2071696 | VARIANT | winner_neighbor | NH ADVANCE X30 ‖ Vitamina C con Zinc 30Und Natural H. X2 | `nh advance` ‖ `vitamina c con zinc 30und natural h` | 0.894 | 0.122 | 0.518 | 0.000 | 22 | 0.262 | 0.030 | 302619/498287 | [conf=alta] mismo NH Advance vitamina C + zinc 30 tabletas; B es pack x2 |
| 1869759-1922584 | SAME | gray | Phantom (Paco Rabanne) 150 ML 1.1 ‖ Perfume Paco Rabanne Phantom EDT | `phantom paco rabanne 1.1` ‖ `perfume paco rabanne phantom edt` | 0.868 | 0.507 | 0.779 | 0.500 | 28 | 0.860 | 0.030 | 593509/645088 | [conf=media] mismo frasco robot Phantom y caja; A dice 150 ml pero la caja y 3.4 fl oz ind |
| 469589-911417 | SAME | gray | Molde Freidora Aire X6 und ‖ Set x6 Cestas Silicona Air Fryer 64047 | `molde freidora aire` ‖ `set cestas silicona air fryer 64047` | 0.875 | 0.611 | 0.550 | 0.000 | 22 | 0.800 | 0.028 | 75159/11082 | [conf=media] mismo set x6 de cestas de silicona con orejas; medidas casi iguales; cambia e |
| 1972511-2129909 | SAME | winner_neighbor | BLOOD SUGAR COMPLEX ‖ BLOOD SUGAR COMPLEX 60 CAPSULAS | `blood sugar complex` ‖ `blood sugar complex 60 capsulas` | — | 0.873 | 0.810 | 0.600 | — | 0.667 | 0.019 | 146280/844431 | [conf=alta] mismo frasco Toplux Blood Sugar Complex 60 cápsulas con la misma etiqueta roja |
| 1110825-1804301 | SAME | winner_neighbor | HORNY GOAT WEED ‖ HORNY GOAT WEED X 100 CAPSULAS | `horny goat weed` ‖ `horny goat weed capsulas` | — | 0.885 | 0.771 | 0.750 | — | 0.733 | 0.019 | 287689/354615 | [conf=alta] mismo frasco BMVINVOL Horny Goat Weed 100 cápsulas 8 en 1 |
| 643576-882318 | SAME | winner_neighbor | Vaper 5000 Puff 5% De Nicotina ‖ Vape Vaporizador hyde 5000 puff | `vaper 5000 puff 5% de nicotina` ‖ `vape vaporizador hyde 5000 puff` | 0.838 | 0.520 | 0.712 | 0.222 | 24 | 0.562 | 0.017 | 121272/230743 | [conf=alta] mismo vape Hyde Rebel Pro 5000 puff; misma carcasa con puntos y boquilla; solo |
| 1772579-2139639 | VARIANT | winner_neighbor | TRULY COCO CLOUD 30 ml serum ‖ Aceite After Shave Oil 60ml Envase origi | `truly coco cloud serum` ‖ `aceite after shave oil envase origi` | 0.861 | 0.233 | 0.494 | 0.000 | 22 | 0.485 | 0.017 | 44666/75 | [conf=media] misma línea Truly after shave oil; A Coco Cloud 30 ml y B 60 ml calidad 1.1 c |
| 96468-2088319 | SAME | winner_neighbor | Soplete Gas Flameador Encendedor Recarga ‖ Soplete Encendedor Flameador Recargable | `soplete gas flameador encendedor recarga` ‖ `soplete encendedor flameador recargable` | — | 0.890 | 0.927 | 0.500 | — | 0.450 | 0.016 | 8705/106656 | [conf=media] mismo soplete angular con cadena y tapa en cuerpo transparente de colores; A  |
| 1992250-2074121 | VARIANT | winner_neighbor | SACHET BICHOTA X6 UNIDADES ‖ Bichota Sachets | `sachet bichota` ‖ `bichota sachets` | 0.891 | 0.402 | 0.778 | 0.333 | — | 0.625 | 0.010 | 625426/18762 | [conf=media] B sin fotos; ambos sachets Bichota por título y texto; A x6 unidades y B caja |
| 164975-1943484 | VARIANT | winner_neighbor | Borrador De Cristal Depilación ‖ Piedra Depiladora Afeitadora Corporal | `borrador de cristal depilacion` ‖ `piedra depiladora afeitadora corporal` | 0.858 | 0.447 | 0.632 | 0.000 | 20 | 0.642 | 0.010 | 32016/192984 | [conf=media] mismo borrador de cristal ovalado; B en colores metalizados y rosa mate |
| 193361-1849807 | SAME | winner_neighbor | CREMA BEEVENOM ‖ BEEVANA | `crema beevenom` ‖ `beevana` | 0.861 | 0.360 | 0.603 | 0.000 | — | 0.630 | 0.009 | 839/197958 | [conf=media] sin foto en lado B; descripción B dice Beevana Ultra Strength igual que el fr |
| 283680-1656804 | SAME | winner_neighbor | Destapador De Botellas En Acero Automáti ‖ VA Destapador de botellas gris | `destapador de botellas en acero automati` ‖ `destapador de botellas` | 0.801 | 0.794 | 0.755 | 0.500 | 38 | 0.694 | 0.009 | 37751/73779 | [conf=alta] mismo destapador automático cilíndrico de acero que se presiona sobre la tapa |
| 1959982-2034686 | VARIANT | winner_neighbor | MELENA DE LEÓN x 100 caps ‖ Melena De León 100 Cap - Enfoque x3 | `melena de leon caps` ‖ `melena de leon 100 cap enfoque` | 0.791 | 0.856 | 0.855 | 0.429 | 26 | 0.375 | 0.009 | 289273/498287 | [conf=alta] mismo frasco Melena de León Naturalsplast 100 cáps; B es el pack x3 (precio ~3 |
| 452306-1890359 | VARIANT | random | Dispensador de agua Automático ‖ Dispensador de agua para botellón | `dispensador de agua automatico` ‖ `dispensador de agua para botellon` | — | 0.773 | 0.775 | 0.500 | — | 0.556 | 0.006 | 45331/597539 | [conf=media] mismo dispensador USB de botellón con pico de acero; colores invertidos blanc |
| 371663-1640249 | SAME | winner_neighbor | Hamaca Arnes Soporte Perros Y Gatos Limp ‖ Arnes Tipo Hamaca Malla Aseo Cortar Uñas | `hamaca arnes soporte perros y gatos limp` ‖ `arnes tipo hamaca malla aseo cortar unas` | 0.813 | 0.361 | 0.704 | 0.167 | 26 | 0.888 | 0.004 | 30954/192984 | [conf=media] misma hamaca de aseo con 4 huecos y ganchos S; A ofrece varios colores y B mu |
| 164975-259898 | VARIANT | winner_neighbor | Borrador De Cristal Depilación ‖ Depilador corporal de cristal piedra | `borrador de cristal depilacion` ‖ `depilador corporal de cristal piedra` | 0.810 | 0.806 | 0.769 | 0.286 | 30 | 0.391 | 0.004 | 32016/35655 | [conf=media] mismo borrador de cristal ovalado para depilar; cambia color y acabado de la  |
| 1500659-1620392 | SAME | winner_neighbor | 15 Day Cleanse X 30 Cap X 1 ‖ 15 DAY UNIDAD | `15 day cleanse cap x 1` ‖ `day unidad` | 0.804 | 0.498 | 0.677 | 0.143 | 32 | 0.859 | 0.004 | 346940/355798 | [conf=alta] mismo frasco 15 Day Cleanse Mila Mi Amor 30 cápsulas; ambos por unidad |
| 1583360-2057318 | SAME | winner_neighbor | MARY RUTH´S LIQUID MORNING ‖ MARY RUTH FRESA | `mary ruth s liquid morning` ‖ `mary ruth fresa` | 0.825 | 0.709 | 0.596 | 0.333 | 28 | 0.973 | 0.004 | 346940/35040 | [conf=media] mismo MaryRuth's Liquid Morning Multivitamin frasco rojo; B dice fresa pero l |
| 1752413-2151611 | SAME | winner_neighbor | Exprimidor De Tubos Multiuso ‖ Exprimidor de crema dental | `exprimidor de tubos multiuso` ‖ `exprimidor de crema dental` | 0.816 | 0.356 | 0.678 | 0.333 | 24 | 0.909 | 0.004 | 13544/32318 | [conf=alta] mismo exprimidor de tubos rojo con palanca giratoria; mismo molde |
| 2093931-2152922 | SAME | winner_neighbor | DROPI CUP,CREMA FORGE ‖ Forge Skin | `dropi cup crema forge` ‖ `forge skin` | 0.810 | 0.501 | 0.560 | 0.200 | 30 | 0.727 | 0.004 | 434826/205895 | [conf=alta] mismo frasco Forge Skin bálsamo facial de sebo para hombre 50 g |

## 7. `PHASH`: ¿fotos plantilla del proveedor?

Para cada par etiquetado que aceptó `PHASH`: cuántos otros productos tienen una foto a Hamming ≤ 4 de alguna foto de cada lado (`image_hashes`, 62,120 fotos con pHash) y cuántos son del mismo proveedor. Una guarda «foto compartida por ≥ k productos del proveedor» no actuaría sobre estos pares.

| par | etiqueta | pHash | lado A: otros productos con la foto | lado B | títulos |
|---|---:|---:|---:|---:|---:|
| 1546381-1591555 | SAME | 0 | 3 (0 del mismo proveedor) | 1 (0 del mismo proveedor) | Peluche Realista Nutria Bebe E ‖ DI Peluche Antiestres Dormilon |
| 1650613-1875200 | UNSURE | 0 | 1 (0 del mismo proveedor) | 1 (0 del mismo proveedor) | PRIV Multishop ‖ SuperMagnesio x 2 |
| 1684659-2027259 | SAME | 4 | 1 (0 del mismo proveedor) | 1 (0 del mismo proveedor) | Llavero quita motas 33077W ‖ Llavero Quita Motas Reutilizab |
| 1904802-1935038 | SAME | 0 | 1 (0 del mismo proveedor) | 1 (0 del mismo proveedor) | Lapiz de maquillaje 4 en 1 ‖ LAPIZ 4 EN 1 MAQUILLAJE |
| 2074309-2126398 | DIFFERENT | 2 | 2 (0 del mismo proveedor) | 2 (0 del mismo proveedor) | OXYLAKY PETS - Regulador Estad ‖ OXYLAKY PETS - Articulaciones |
| 2140773-2140836 | VARIANT | 0 | 1 (0 del mismo proveedor) | 1 (0 del mismo proveedor) | ESPEJO ACRILICO DECORATIVO PAR ‖ ESPEJO ACRILICO DECORAZION HOG |
| 2162762-2162909 | SAME | 0 | 3 (1 del mismo proveedor) | 3 (1 del mismo proveedor) | Masculinidad enfoque maca ‖ Suplemento hombre vitalidad ma |

## 8. Cobertura del visual (por qué hay tantos pares «sin visual»)

| listados activos vendibles (hoy) | con URL de foto | con embedding visual | con foto y sin embedding | … creados antes de hoy | con foto y sin filas en product_images |
|---|---:|---:|---:|---:|---:|
| 39,222 | 38,747 | 19,373 | 19,374 | 6,231 | 5,858 |

En `cv2.3`, pares aceptados sin visual: `TITLE_EXACT` 1,013, `TEXT_ONLY` 1,246.
