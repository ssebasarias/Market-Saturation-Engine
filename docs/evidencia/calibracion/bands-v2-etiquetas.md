# `bands-v2` + scorer frente a las etiquetas CLAUDE

- Generado: 2026-09-25 09:20 · BD `mse_dev` · referencia `cv2.3` · catálogo de hoy (40,119 listados activos vendibles) para el contexto de bands-v2
- Comando: `py scripts/bands_v2_eval_report.py --build cv2.3 --oof-csv docs/evidencia/calibracion/scorer-cv-oof.csv --out docs/evidencia/calibracion/bands-v2-etiquetas.md`
- 600 pares (95 positivos, 486 DIFFERENT, 19 UNSURE). `ps2` de los pares etiquetados = `p_ps2-w1` fuera de fold (`scorer-cv-oof.csv`); `ps1` = `pair_scores` guardado. Sin etiquetas y sin juez (ningún par etiquetado tiene veredicto de confianza).
- Umbrales: `psb-v1` ACCEPT p ≥ 0.9, REJECT p < 0.00378; `psb-v2` ACCEPT p ≥ 0.5, REJECT p < 0.005 (D-212).
- Referencia: `cv2.3` tiene 20 falsos ACCEPT y 54 positivos GRAY entre estos pares.

## 1. Solo reglas (banda de las señales)

| reglas | ACCEPT | correctos | falsos | precisión ACCEPT | recobrado de positivos | positivos en REJECT | GRAY | % GRAY | falsos ACCEPT de cv2.3 corregidos | positivos GRAY de cv2.3 aceptados |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bands-v1` | 62 | 39 | 20 | 39/59 = 66.1 % [53–77] | 39/95 = 41.1 % | 0 | 451 | 75.2 % | 0/20 | 0/54 |
| `bands-v2` | 25 | 22 | 1 | 22/23 = 95.7 % [79–99] | 22/95 = 23.2 % | 0 | 488 | 81.3 % | 19/20 | 0/54 |
| `v2 sin guarda de título genérico` | 35 | 29 | 4 | 29/33 = 87.9 % [73–95] | 29/95 = 30.5 % | 0 | 478 | 79.7 % | 16/20 | 0/54 |
| `v2 sin guarda de códigos` | 25 | 22 | 1 | 22/23 = 95.7 % [79–99] | 22/95 = 23.2 % | 0 | 488 | 81.3 % | 19/20 | 0/54 |
| `v2 sin guarda de foto pendiente` | 28 | 22 | 3 | 22/25 = 88.0 % [70–96] | 22/95 = 23.2 % | 0 | 485 | 80.8 % | 17/20 | 0/54 |
| `v2 con VISUAL_TITLE` | 41 | 32 | 7 | 32/39 = 82.1 % [67–91] | 32/95 = 33.7 % | 0 | 472 | 78.7 % | 13/20 | 0/54 |
| `v2 con TITLE_EXACT visual ≥ 0.70` | 26 | 22 | 2 | 22/24 = 91.7 % [74–98] | 22/95 = 23.2 % | 0 | 487 | 81.2 % | 18/20 | 0/54 |
| `v2 + TITLE_EXACT sin visual solo sin foto` | 18 | 15 | 1 | 15/16 = 93.8 % [72–99] | 15/95 = 15.8 % | 0 | 495 | 82.5 % | 19/20 | 0/54 |

## 2. Reglas + scorer (paso 5b del build sobre lo que sigue GRAY entre proveedores)

| combinación | ACCEPT | correctos | falsos | precisión ACCEPT | recobrado de positivos | positivos en REJECT | GRAY | % GRAY | falsos ACCEPT de cv2.3 corregidos | positivos GRAY de cv2.3 aceptados |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bands-v1` + `ps1 · psb-v1` | 63 | 40 | 20 | 40/60 = 66.7 % [54–77] | 40/95 = 42.1 % | 1 | 347 | 57.8 % | 0/20 | 0/54 |
| `bands-v1` + `ps2 · psb-v1` | 62 | 39 | 20 | 39/59 = 66.1 % [53–77] | 39/95 = 41.1 % | 1 | 386 | 64.3 % | 0/20 | 0/54 |
| `bands-v1` + `ps2 · psb-v2` | 66 | 43 | 20 | 43/63 = 68.3 % [56–78] | 43/95 = 45.3 % | 1 | 367 | 61.2 % | 0/20 | 3/54 |
| `bands-v1` + `ps1 · psb-v2` | 63 | 40 | 20 | 40/60 = 66.7 % [54–77] | 40/95 = 42.1 % | 7 | 257 | 42.8 % | 0/20 | 0/54 |
| `bands-v2` + `ps1 · psb-v1` | 26 | 23 | 1 | 23/24 = 95.8 % [80–99] | 23/95 = 24.2 % | 1 | 383 | 63.8 % | 19/20 | 0/54 |
| `bands-v2` + `ps2 · psb-v1` | 25 | 22 | 1 | 22/23 = 95.7 % [79–99] | 22/95 = 23.2 % | 1 | 423 | 70.5 % | 19/20 | 0/54 |
| `bands-v2` + `ps2 · psb-v2` | 30 | 27 | 1 | 27/28 = 96.4 % [82–99] | 27/95 = 28.4 % | 1 | 402 | 67.0 % | 19/20 | 3/54 |
| `bands-v2` + `ps1 · psb-v2` | 26 | 23 | 1 | 23/24 = 95.8 % [80–99] | 23/95 = 24.2 % | 7 | 293 | 48.8 % | 19/20 | 0/54 |
| `v2 con VISUAL_TITLE` + `ps1 · psb-v1` | 42 | 33 | 7 | 33/40 = 82.5 % [68–91] | 33/95 = 34.7 % | 1 | 368 | 61.3 % | 13/20 | 0/54 |
| `v2 con VISUAL_TITLE` + `ps2 · psb-v1` | 41 | 32 | 7 | 32/39 = 82.1 % [67–91] | 32/95 = 33.7 % | 1 | 407 | 67.8 % | 13/20 | 0/54 |
| `v2 con VISUAL_TITLE` + `ps2 · psb-v2` | 45 | 36 | 7 | 36/43 = 83.7 % [70–92] | 36/95 = 37.9 % | 1 | 388 | 64.7 % | 13/20 | 3/54 |
| `v2 con VISUAL_TITLE` + `ps1 · psb-v2` | 42 | 33 | 7 | 33/40 = 82.5 % [68–91] | 33/95 = 34.7 % | 7 | 278 | 46.3 % | 13/20 | 0/54 |

### 2.1 Por cola de origen (base `bands-v1` + `ps1 · psb-v1` → propuesta `bands-v2` + `ps2 · psb-v2`)

| cola | pares | positivos | ACCEPT correctos/falsos | positivos en REJECT | GRAY |
|---|---:|---:|---:|---:|---:|
| `candidate_pairs:gray` | 250 | 28 | 8/5 → 7/0 | 1 → 1 | 127 → 164 |
| `candidate_pairs:random` | 100 | 3 | 0/0 → 0/0 | 0 → 0 | 20 → 22 |
| `clusters_v2:intra` | 62 | 35 | 32/15 → 20/1 | 0 → 0 | 12 → 39 |
| `pair_decisions:winner_neighbor` | 188 | 29 | 0/0 → 0/0 | 0 → 0 | 188 → 177 |

### 2.2 Por lote (las guardas se diseñaron sobre todo con los errores del lote b01)

| lote | combinación | ACCEPT correctos | falsos | precisión | recobrado | positivos en REJECT | GRAY |
|---|---:|---:|---:|---:|---:|---:|---:|
| b01 | `bands-v1` + `ps1 · psb-v1` | 18 | 9 | 18/27 = 66.7 % [48–81] | 18/36 = 50.0 % | 0 | 144 |
| b01 | `bands-v2` + `ps2 · psb-v2` | 16 | 1 | 16/17 = 94.1 % [73–99] | 16/36 = 44.4 % | 0 | 162 |
| b02 | `bands-v1` + `ps1 · psb-v1` | 22 | 11 | 22/33 = 66.7 % [50–80] | 22/59 = 37.3 % | 1 | 203 |
| b02 | `bands-v2` + `ps2 · psb-v2` | 11 | 0 | 11/11 = 100.0 % [74–100] | 11/59 = 18.6 % | 1 | 240 |

## 3. Qué pares toca cada guarda (etiquetas de los pares que `bands-v1` aceptaba y `bands-v2` no)

| motivo en bands-v2 | pares | SAME | VARIANT | DIFFERENT | UNSURE | regla de bands-v1 |
|---|---:|---:|---:|---:|---:|---:|
| `GRAY_GENERIC_TITLE` | 10 | 0 | 7 | 3 | 0 | TITLE_EXACT |
| `GRAY_MODEL_CODE` | 8 | 0 | 0 | 8 | 0 | TITLE_EXACT |
| `GRAY_TEXT_IMAGE_PENDING` | 3 | 0 | 0 | 2 | 1 | TEXT_ONLY |
| `GRAY_TITLE_LOW_VISUAL` | 1 | 0 | 0 | 1 | 0 | TITLE_EXACT |
| `GRAY_VISUAL_TITLE` | 15 | 7 | 3 | 5 | 0 | VISUAL_TITLE |

Pares que `bands-v2` acepta y `bands-v1` no: 0.

## 4. Los falsos ACCEPT y los positivos GRAY de `cv2.3`, uno por uno (propuesta `bands-v2` + `ps2 · psb-v2`)

**Falsos ACCEPT de cv2.3** (20): corregidos 19.

| par | motivo en cv2.3 | banda / motivo propuesta | p ps2 (fuera de fold) | títulos |
|---|---:|---:|---:|---:|
| 342584-535090 | VISUAL_TITLE | GRAY / GRAY_VISUAL_TITLE | 0.034 | Lampara Solar Exterior Con Control ‖ Lampara solar led x 1 |
| 678233-878167 | TEXT_ONLY | GRAY / GRAY_TEXT_IMAGE_PENDING | 0.016 | Pipeta Gas Butano Recarga Cuadrada ‖ Pipeta Gas Butano Recarga Soplete  |
| 711560-790148 | VISUAL_TITLE | GRAY / GRAY_VISUAL_TITLE | 0.126 | AirPods Pro 1.a Generación ‖ AIRPODS PRO SEGUNDA GENERACIÓN |
| 1415567-1571946 | VISUAL_TITLE | REJECT / SCORER_REJECT | 0.005 | Corrector Postura Chaleco entrelaz ‖ sujetador corrección de postura |
| 1824634-1824808 | TITLE_EXACT | GRAY / GRAY_GENERIC_TITLE | 0.081 | Reloj Dama G-force Mujer Digital D ‖ Reloj Dama G-force Mujer Digital D |
| 1824740-1824808 | TITLE_EXACT | GRAY / GRAY_GENERIC_TITLE | 0.118 | Reloj Dama G-force Mujer Digital D ‖ Reloj Dama G-force Mujer Digital D |
| 1824746-1824808 | TITLE_EXACT | GRAY / GRAY_GENERIC_TITLE | 0.081 | Reloj Dama G-force Mujer Digital D ‖ Reloj Dama G-force Mujer Digital D |
| 1889190-2135084 | VISUAL_TITLE | GRAY / GRAY_VISUAL_TITLE | 0.068 | BOTA TIMBERLAND ‖ TIMBERLAND |
| 1892092-2003991 | TEXT_ONLY | GRAY / GRAY_TEXT_IMAGE_PENDING | 0.034 | cortina de baño en tela ‖ Cortina De Baño A-021 |
| 1931826-2085735 | TITLE_EXACT | GRAY / GRAY_TITLE_LOW_VISUAL | 0.033 | YERBA MAGIC X3 ‖ YERBA MAGIC |
| 1939822-1941136 | TITLE_EXACT | GRAY / GRAY_MODEL_CODE | 0.199 | Reloj Naviforce Original Nf5062 An ‖ Reloj Naviforce Original Nf9250 An |
| 1941136-1941466 | TITLE_EXACT | GRAY / GRAY_MODEL_CODE | 0.199 | Reloj Naviforce Original Nf9250 An ‖ Reloj Naviforce Original Nf8070 An |
| 1941136-1941471 | TITLE_EXACT | GRAY / GRAY_MODEL_CODE | 0.199 | Reloj Naviforce Original Nf9250 An ‖ Reloj Naviforce Original Nf8070 An |
| 1941136-1947471 | TITLE_EXACT | GRAY / GRAY_MODEL_CODE | 0.199 | Reloj Naviforce Original Nf9250 An ‖ Reloj Naviforce Original Nf9235 An |
| 1941136-1947477 | TITLE_EXACT | GRAY / GRAY_MODEL_CODE | 0.199 | Reloj Naviforce Original Nf9250 An ‖ Reloj Naviforce Original Nf9235 An |
| 1941136-1948103 | TITLE_EXACT | GRAY / GRAY_MODEL_CODE | 0.199 | Reloj Naviforce Original Nf9250 An ‖ Reloj Naviforce Original Nf8057 An |
| 1941136-1949143 | TITLE_EXACT | GRAY / GRAY_MODEL_CODE | 0.199 | Reloj Naviforce Original Nf9250 An ‖ Reloj Naviforce Original Nf6103 An |
| 1941136-1949148 | TITLE_EXACT | GRAY / GRAY_MODEL_CODE | 0.199 | Reloj Naviforce Original Nf9250 An ‖ Reloj Naviforce Original Nf6103 An |
| 2074309-2126398 | PHASH | ACCEPT / PHASH | 0.338 | OXYLAKY PETS - Regulador Estado de ‖ OXYLAKY PETS - Articulaciones |
| 2078309-2099895 | VISUAL_TITLE | GRAY / GRAY_VISUAL_TITLE | 0.094 | PROYECTOR ASTRONAUTA GALAXIA CON D ‖ Astronauta Nébula Proyector galaxi |

**Positivos GRAY de cv2.3** (54): aceptados 3, rechazados 0, siguen GRAY 51.

| par | etiqueta | cola | banda / motivo propuesta | p ps2 (fuera de fold) | p ps1 | títulos |
|---|---:|---:|---:|---:|---:|---:|
| 1843638-2000988 | SAME | gray | ACCEPT / SCORER_ACCEPT | 0.618 | 0.395 | Patineta 5 En 1 Scooter Niños ‖ Patineta Musical Mariquita Led 5 E |
| 707214-1707784 | SAME | gray | ACCEPT / SCORER_ACCEPT | 0.588 | 0.395 | Maleta Expandible Deportiva ‖ Bolso de viaje expandible |
| 342738-1922742 | VARIANT | gray | ACCEPT / SCORER_ACCEPT | 0.556 | 0.395 | Bleu de Chanel ‖ Perfume Bleu de Chanel EDP |
| 731650-1776953 | SAME | random | GRAY / GRAY_VISUAL | 0.380 | 0.280 | Audífono P9 ‖ Audifonos Inalambricos Bluetooth P |
| 1896562-1959220 | VARIANT | gray | GRAY / GRAY_VISUAL | 0.369 | 0.280 | SILLON INFLABLE DE RELAJACION ‖ Sofá Inflable Reposa Brazo Silla D |
| 2847-488515 | VARIANT | gray | GRAY / GRAY_VISUAL | 0.296 | 0.280 | Pinza Rizadora Encrespador de cabe ‖ Pinza Rizador Encrespador Ondulado |
| 416176-1845588 | SAME | gray | GRAY / GRAY_VISUAL | 0.292 | 0.173 | PAPEL FREIDORA ‖ Papel antiadherente para freidora  |
| 1649375-1740097 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.292 | 0.057 | Set 12 Barras Limpieza Drenaje Tub ‖ Barras de Limpieza para sifones |
| 419391-1888509 | SAME | gray | GRAY / GRAY_VISUAL | 0.229 | 0.064 | Limpiador 7 En 1 Para Audífonos Te ‖ Set Limpiador 7 en 1 |
| 2100866-2141268 | VARIANT | gray | GRAY / GRAY_VISUAL | 0.202 | 0.064 | Portacomidas lonchera Practico y M ‖ DI Set  Lonchera Termica x 4 Tazas |
| 91312-1967997 | VARIANT | gray | GRAY / GRAY_VISUAL | 0.173 | 0.173 | SHORT DAMA AZUL OSCURO S ‖ SHORT DAMA AVENA S |
| 91312-1972486 | VARIANT | gray | GRAY / GRAY_VISUAL | 0.173 | 0.111 | SHORT DAMA AZUL OSCURO S ‖ SHORT DAMA ROSA BARBY XL |
| 1913375-2075149 | SAME | gray | GRAY / GRAY_VISUAL | 0.126 | 0.111 | TAPETE ABSORBENTE DUO cuadrado ‖ COMBO TAPETE DE COCINA X2 |
| 164975-253017 | VARIANT | winner_neighbor | GRAY / GRAY_VISUAL | 0.106 | 0.044 | Borrador De Cristal Depilación ‖ Depiladora de vello |
| 443112-830189 | SAME | gray | GRAY / GRAY_VISUAL | 0.106 | 0.057 | Rodillera ortopédica deportiva ‖ RODILLERA ORTOPEDICA   COMPRESION |
| 648541-2091095 | VARIANT | winner_neighbor | GRAY / GRAY_VISUAL | 0.106 | 0.064 | ACEITE DE JENGIBRE PARA UÑAS ‖ 7 DIAS ANTI HONGO X2 UND |
| 1818126-1820529 | VARIANT | intra | GRAY / GRAY_NO_VISUAL | 0.097 | 0.102 | Reloj Niñas Digital Tapa Infantil  ‖ Reloj Niños Digital Tapa Infantil  |
| 1819428-1820529 | VARIANT | intra | GRAY / GRAY_NO_VISUAL | 0.097 | 0.102 | Reloj Niñas Digital Tapa Infantil  ‖ Reloj Niños Digital Tapa Infantil  |
| 1819457-1820529 | VARIANT | intra | GRAY / GRAY_NO_VISUAL | 0.097 | 0.102 | Reloj Niñas Digital Tapa Infantil  ‖ Reloj Niños Digital Tapa Infantil  |
| 921746-1426569 | SAME | gray | GRAY / GRAY_VISUAL | 0.094 | 0.111 | Organizador Estante  Repisa Inodor ‖ Bandeja organizadora de baño de 2  |
| 156706-2021177 | SAME | gray | GRAY / GRAY_VISUAL | 0.086 | 0.037 | GEEMY 3EN1 ‖ Maquina Afeitar Electrica 3 En 1 G |
| 1894463-2020491 | SAME | gray | GRAY / GRAY_VISUAL | 0.086 | 0.037 | Xtreme 4 jbl grande 32 cmtro con c ‖ PARLANTE JBL XTREME 4 |
| 1686800-1953236 | SAME | gray | GRAY / GRAY_VISUAL | 0.082 | 0.044 | MONTALE STARRY NIGHT  100ML ‖ PERFUME MOTALE STARRY NIGHTS |
| 1654362-2091406 | SAME | gray | GRAY / GRAY_VISUAL | 0.070 | 0.044 | Audífonos inalámbricos 2da generac ‖ AUNDIFONOS PRO 2DA GENERACION CON  |
| 630023-1866957 | VARIANT | winner_neighbor | GRAY / GRAY_VISUAL | 0.068 | 0.044 | CERA EN PERLAS ‖ Cera Española Perlas Depilatorias  |
| 1940371-2145357 | VARIANT | winner_neighbor | GRAY / GRAY_VISUAL | 0.068 | 0.044 | PERFILADOR DE CEJAS INDIVIDUAL BAO ‖ Kit Hojilla Perfilador De Cejas Se |
| 303258-2107172 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.062 | 0.037 | Pegante Trampa Ratones Green Farm/ ‖ TRAMPA PEGA DE RATA |
| 1071119-2080438 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.062 | 0.037 | Labiador escarchador coctelero te- ‖ Michelador 3 Bandejas |
| 1589256-2150765 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.062 | 0.044 | BANDA ANTIFIEBRE ‖ Parche de fiebre gel de enfriamien |
| 1869759-1922584 | SAME | gray | GRAY / GRAY_VISUAL | 0.055 | 0.030 | Phantom (Paco Rabanne) 150 ML 1.1 ‖ Perfume Paco Rabanne Phantom EDT |
| 721661-1444129 | SAME | random | GRAY / GRAY_VISUAL | 0.047 | 0.044 | INTERCOMUNICADOR Casco bt12 ‖ Intercomunicador para casco de mot |
| 256948-725761 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.037 | 0.037 | Guantes De Cocina Asados Protector ‖ Hot Hands |
| 1669222-2071696 | VARIANT | winner_neighbor | GRAY / GRAY_VISUAL | 0.037 | 0.030 | NH ADVANCE X30 ‖ Vitamina C con Zinc 30Und Natural  |
| 207518-2076673 | VARIANT | winner_neighbor | GRAY / GRAY_VISUAL | 0.036 | 0.037 | PROTECTOR DE TECLADO DE 15 PULGADA ‖ Protector para teclado de 14 pulga |
| 1039279-1565889 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.036 | 0.037 | Audifonos manos libres Jack 3.5mm ‖ AUDIFONOS MANOS LIBRES NIA AN-502 |
| 193361-1688324 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.034 | 0.030 | CREMA BEEVENOM ‖ Beevana crema dolores y articulaci |
| 469589-911417 | SAME | gray | GRAY / GRAY_VISUAL | 0.034 | 0.028 | Molde Freidora Aire X6 und ‖ Set x6 Cestas Silicona Air Fryer 6 |
| 1959982-2034686 | VARIANT | winner_neighbor | GRAY / GRAY_VISUAL | 0.034 | 0.009 | MELENA DE LEÓN x 100 caps ‖ Melena De León 100 Cap - Enfoque x |
| 643576-882318 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.033 | 0.017 | Vaper 5000 Puff 5% De Nicotina ‖ Vape Vaporizador hyde 5000 puff |
| 283680-1656804 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.018 | 0.009 | Destapador De Botellas En Acero Au ‖ VA Destapador de botellas gris |
| 371663-1640249 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.018 | 0.004 | Hamaca Arnes Soporte Perros Y Gato ‖ Arnes Tipo Hamaca Malla Aseo Corta |
| 1110825-1804301 | SAME | winner_neighbor | GRAY / GRAY_NO_VISUAL | 0.016 | 0.019 | HORNY GOAT WEED ‖ HORNY GOAT WEED X 100 CAPSULAS |
| 96468-2088319 | SAME | winner_neighbor | GRAY / GRAY_NO_VISUAL | 0.015 | 0.016 | Soplete Gas Flameador Encendedor R ‖ Soplete Encendedor Flameador Recar |
| 1972511-2129909 | SAME | winner_neighbor | GRAY / GRAY_NO_VISUAL | 0.015 | 0.019 | BLOOD SUGAR COMPLEX ‖ BLOOD SUGAR COMPLEX 60 CAPSULAS |
| 1772579-2139639 | VARIANT | winner_neighbor | GRAY / GRAY_VISUAL | 0.014 | 0.017 | TRULY COCO CLOUD 30 ml serum ‖ Aceite After Shave Oil 60ml Envase |
| 164975-1943484 | VARIANT | winner_neighbor | GRAY / GRAY_VISUAL | 0.012 | 0.010 | Borrador De Cristal Depilación ‖ Piedra Depiladora Afeitadora Corpo |
| 1583360-2057318 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.012 | 0.004 | MARY RUTH´S LIQUID MORNING ‖ MARY RUTH FRESA |
| 164975-259898 | VARIANT | winner_neighbor | GRAY / GRAY_VISUAL | 0.011 | 0.004 | Borrador De Cristal Depilación ‖ Depilador corporal de cristal pied |
| 1500659-1620392 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.011 | 0.004 | 15 Day Cleanse X 30 Cap X 1 ‖ 15 DAY UNIDAD |
| 452306-1890359 | VARIANT | random | GRAY / GRAY_NO_VISUAL | 0.011 | 0.006 | Dispensador de agua Automático ‖ Dispensador de agua para botellón |
| 1752413-2151611 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.007 | 0.004 | Exprimidor De Tubos Multiuso ‖ Exprimidor de crema dental |
| 193361-1849807 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.007 | 0.009 | CREMA BEEVENOM ‖ BEEVANA |
| 1992250-2074121 | VARIANT | winner_neighbor | GRAY / GRAY_VISUAL | 0.007 | 0.010 | SACHET BICHOTA X6 UNIDADES ‖ Bichota Sachets |
| 2093931-2152922 | SAME | winner_neighbor | GRAY / GRAY_VISUAL | 0.005 | 0.004 | DROPI CUP,CREMA FORGE ‖ Forge Skin |

## 5. Impacto en la población de pares candidatos (catálogo de hoy)

`candidate_pairs` rv2.1 dentro del catálogo de hoy: 746,806 pares (701,545 entre proveedores).

Cambios de motivo (entre proveedores; solo los que cambian):

| bands-v1 | bands-v2 | pares |
|---|---:|---:|
| `VISUAL_TITLE` | `GRAY_VISUAL_TITLE` | 4,323 |
| `TEXT_ONLY` | `GRAY_TEXT_IMAGE_PENDING` | 1,145 |
| `TITLE_EXACT` | `GRAY_GENERIC_TITLE` | 332 |
| `TITLE_EXACT` | `GRAY_MODEL_CODE` | 285 |
| `TITLE_EXACT` | `GRAY_TITLE_LOW_VISUAL` | 150 |
| `VISUAL_TITLE` | `GRAY_MODEL_CODE` | 134 |
| `VISUAL_TITLE` | `VISUAL_JACCARD` | 128 |
| `TEXT_ONLY` | `GRAY_MODEL_CODE` | 68 |

- `bands-v1`: ACCEPT 11,360 · REJECT 530,474 · GRAY 159,711
- `bands-v2`: ACCEPT 4,923 · REJECT 530,474 · GRAY 166,148

Reglas + scorer sobre todos los pares entre proveedores (sin juez ni etiquetas; `pair_scores` guardado):

| combinación | ACCEPT | … de ellos SCORER_ACCEPT | REJECT | … SCORER_REJECT | GRAY |
|---|---:|---:|---:|---:|---:|
| `bands-v1` + `ps1 · psb-v1` | 11,493 | 133 | 615,373 | 84,899 | 74,679 |
| `bands-v2` + `ps1 · psb-v1` | 5,124 | 201 | 615,908 | 85,434 | 80,513 |
| `bands-v1` + `ps2 · psb-v1` | 11,588 | 228 | 580,998 | 50,524 | 108,959 |
| `bands-v2` + `ps2 · psb-v1` | 5,266 | 343 | 581,133 | 50,659 | 115,146 |
| `bands-v1` + `ps2 · psb-v2` | 12,037 | 677 | 595,059 | 64,585 | 94,449 |
| `bands-v2` + `ps2 · psb-v2` | 5,854 | 931 | 595,300 | 64,826 | 100,391 |
