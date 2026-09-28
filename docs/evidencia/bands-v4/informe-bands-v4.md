# Informe `bands-v4` frente a `bands-v3` (agente-bandas-3)

- Generado: 2026-09-27 22:57 · fuente `docs/evidencia/bands-v4/etiquetas-senales.csv` (2,600 pares con etiqueta CLAUDE: b01 300, b02 300, b03 300, b04 362, b05 292, b06 300, b07 100, b08 646) · comando `py scripts/analysis/bands_v4_eval.py --reps 200 --price-gap-same-photo 5084`
- `p_eval` = `p_same` de `ps2`: fuera de fold (`calibracion/scorer-cv-oof.csv`) en b01–b02, guardado en b03–b08 (`ps2` no las vio: se entrenó el 2026-09-25 08:59). Fuente: {'guardado': 1987, 'oof': 600, 'sin_p': 13}.
- Bandas: `bands-v3` y `bands-v4` de `saturation_engine/services/clustering_v2/config.py`; scorer `psb-v2` (ACCEPT p ≥ 0.5, REJECT p < 0.005).

## 1. `VISUAL_TITLE`

Pares cuya regla, recalculada con `bands-v3` sobre las señales de `candidate_pairs` (sin etiquetas), es `VISUAL_TITLE` (visual ≥ 0.783, MiniLM ≥ 0.867, sin conflicto de códigos): **130**. Solo el estrato `rule:visual_title` de `b06` es una muestra al azar de la población de la regla en `cv2.7` (236,237 pares).

| pares | n | SAME | VARIANT | DIFFERENT | UNSURE | precisión del ACCEPT de `bands-v3` |
|---|---:|---:|---:|---:|---:|---:|
| todas | 130 | 47 | 18 | 63 | 2 | 65/128 = 50.8 % [42–59] |
| `rule:visual_title` (b06, muestra al azar) | 100 | 31 | 12 | 56 | 1 | 43/99 = 43.4 % [34–53] |
| resto (colas sesgadas) | 30 | 16 | 6 | 7 | 1 | 22/29 = 75.9 % [58–88] |

Con `bands-v4` esos pares dejan de ser ACCEPT por `VISUAL_TITLE`; las reglas que quedan les dan:

| motivo `bands-v4` | banda | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión / positivos |
|---|---:|---:|---:|---:|---:|---:|---:|
| `GRAY_GENERIC_TITLE` | GRAY | 7 | 2 | 1 | 4 | 0 | 3 positivos |
| `GRAY_TITLE_LOW_VISUAL` | GRAY | 1 | 1 | 0 | 0 | 0 | 1 positivos |
| `GRAY_VISUAL_TITLE` | GRAY | 119 | 43 | 17 | 57 | 2 | 60 positivos |
| `VISUAL_JACCARD` | ACCEPT | 3 | 1 | 0 | 2 | 0 | 1/3 = 33.3 % [6–79] |

### 1.1 Qué separa los positivos de los DIFFERENT (media y AUC de cada señal)

| señal | media SAME/VARIANT | media DIFFERENT | AUC | sin dato |
|---|---:|---:|---:|---:|
| p_same `ps2` (fuera de fold en b01–b02) | 0.215 | 0.085 | 0.729 | 0 |
| visual (SigLIP, centroide) | 0.881 | 0.844 | 0.709 | 0 |
| visual máx. por imagen | 0.881 | 0.843 | 0.722 | 0 |
| título bge-m3 | 0.867 | 0.799 | 0.714 | 0 |
| título MiniLM | 0.921 | 0.912 | 0.582 | 0 |
| Jaccard de tokens | 0.561 | 0.513 | 0.571 | 0 |
| solape de categorías del marketplace | 0.487 | 0.296 | 0.627 | 0 |
| razón de precios | 0.731 | 0.685 | 0.559 | 0 |
| pHash (Hamming, menor = más parecido) | 27.062 | 28.254 | 0.542 | 1 |
| vecinos visuales mutuos | 0.723 | 0.286 | 0.719 | 0 |
| rango visual (menor = mejor) | 11.414 | 16.500 | 0.765 | 36 |
| carriles que lo propusieron | 2.831 | 2.254 | 0.708 | 0 |
| frecuencia del title_core | 5.631 | 7.429 | 0.478 | 0 |

### 1.2 `ps2` solo sobre esos pares (lo que decide en `bands-v4` si el juez no llega)

| pares | ACCEPT / REJECT | ACCEPT | precisión ACCEPT | REJECT | positivos en REJECT | GRAY | positivos GRAY | DIFFERENT GRAY | recobrado |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| todas (decididas) | 0.5 / 0.005 | 7 | 6/7 = 85.7 % [49–97] | 2 | 0 | 119 | 59 | 60 | 6/65 |
| todas (decididas) | 0.3 / 0.005 | 25 | 19/25 = 76.0 % [57–89] | 2 | 0 | 101 | 46 | 55 | 19/65 |
| todas (decididas) | 0.2 / 0.005 | 35 | 28/35 = 80.0 % [64–90] | 2 | 0 | 91 | 37 | 54 | 28/65 |
| b06 `rule:visual_title` (decididas) | 0.5 / 0.005 | 3 | 3/3 = 100.0 % [44–100] | 2 | 0 | 94 | 40 | 54 | 3/43 |
| b06 `rule:visual_title` (decididas) | 0.3 / 0.005 | 15 | 11/15 = 73.3 % [48–89] | 2 | 0 | 82 | 32 | 50 | 11/43 |
| b06 `rule:visual_title` (decididas) | 0.2 / 0.005 | 24 | 20/24 = 83.3 % [64–93] | 2 | 0 | 73 | 23 | 50 | 20/43 |

### 1.3 ¿Hay una sub-regla con precisión ≥ 90 %? (validación cruzada, 200 × 2 mitades)

Espacio: conjunciones de umbrales sobre `visual_cos` [0.0, 0.83, 0.86, 0.88, 0.9, 0.92, 0.94], `title_cos_bge` [0.0, 0.8, 0.85, 0.88, 0.9, 0.92], `mutual_visual` [False, True], `cat_overlap` [0.0, 0.34, 0.5], `price_ratio` [0.0, 0.5], `token_jaccard` [0.0, 0.5] (1,008 reglas; la rejilla es la del agente-bandas-2, fijada antes de esta validación). En cada mitad de entrenamiento se elige la regla de mayor soporte con precisión ≥ 0.90 y soporte ≥ 8; se mide en la otra mitad. Mitades estratificadas por etiqueta; 128 pares decididos (65 positivos).

- Particiones con alguna regla elegible: 348 de 400.
- **Precisión en la mitad de prueba (sumando todas las particiones): 4260/5651 = 75.4 % [74–76]**; mediana por partición 76.5% (p10 68.0%, p90 83.3%); cobertura media de la regla elegida: 25.4% de los pares de prueba.
- Reglas elegidas con más frecuencia:

| regla | veces |
|---|---:|
| title_cos_bge ≥ 0.8 y mutuo visual y price_ratio ≥ 0.5 | 32 |
| title_cos_bge ≥ 0.8 y mutuo visual | 26 |
| visual_cos ≥ 0.83 y title_cos_bge ≥ 0.8 y mutuo visual | 21 |
| visual_cos ≥ 0.83 y cat_overlap ≥ 0.34 y price_ratio ≥ 0.5 | 18 |
| mutuo visual y cat_overlap ≥ 0.34 y price_ratio ≥ 0.5 | 17 |
| visual_cos ≥ 0.83 y cat_overlap ≥ 0.34 | 13 |
| title_cos_bge ≥ 0.85 y mutuo visual | 12 |
| mutuo visual y cat_overlap ≥ 0.34 | 12 |

Las 10 mejores sub-reglas **dentro de la muestra** (optimistas: elegidas mirando todas las etiquetas), por el límite inferior de Wilson; última columna = fracción del estrato al azar que cubrirían:

| sub-regla | pares | precisión (en la muestra) | cubre del estrato al azar |
|---|---:|---:|---:|
| visual_cos ≥ 0.83 y title_cos_bge ≥ 0.8 y mutuo visual y price_ratio ≥ 0.5 | 36 | 31/36 = 86.1 % [71–94] | 24% |
| visual_cos ≥ 0.86 y title_cos_bge ≥ 0.8 y mutuo visual y price_ratio ≥ 0.5 | 31 | 27/31 = 87.1 % [71–95] | 20% |
| title_cos_bge ≥ 0.8 y mutuo visual y price_ratio ≥ 0.5 | 40 | 34/40 = 85.0 % [71–93] | 26% |
| visual_cos ≥ 0.83 y title_cos_bge ≥ 0.85 y mutuo visual | 35 | 30/35 = 85.7 % [71–94] | 21% |
| visual_cos ≥ 0.83 y title_cos_bge ≥ 0.85 y mutuo visual y price_ratio ≥ 0.5 | 30 | 26/30 = 86.7 % [70–95] | 19% |
| visual_cos ≥ 0.92 y title_cos_bge ≥ 0.8 y price_ratio ≥ 0.5 | 15 | 14/15 = 93.3 % [70–99] | 11% |
| visual_cos ≥ 0.83 y title_cos_bge ≥ 0.8 y mutuo visual | 43 | 36/43 = 83.7 % [70–92] | 27% |
| visual_cos ≥ 0.86 y title_cos_bge ≥ 0.8 y mutuo visual | 38 | 32/38 = 84.2 % [70–93] | 23% |
| title_cos_bge ≥ 0.85 y mutuo visual y price_ratio ≥ 0.5 | 33 | 28/33 = 84.8 % [69–93] | 20% |
| title_cos_bge ≥ 0.8 y mutuo visual y cat_overlap ≥ 0.5 | 24 | 21/24 = 87.5 % [69–96] | 14% |

## 2. `PRICE_GAP` con la misma foto

Estrato al azar `rule:price_gap` de `b06` (100 pares de los ≈ 5,084 de `cv2.7` con cociente < 0.25, `title_core` distinto y visual ≥ 0.93 o pHash ≤ 2): SAME 24, VARIANT 6, DIFFERENT 53, UNSURE 17; con foto marcador (algún lado): 24. Fuera del estrato, pares etiquetados de `PRICE_GAP` con la misma foto: 0 (colas sesgadas y `b08`).

Señales (`bands.combo_signal`, `bands.replica_signal`), definidas con el protocolo de etiquetado: combo/kit/promo o «+» entre dos palabras (combo frente a artículo suelto = DIFFERENT); original/originales/1.1/réplica (D-370). Un paquete del mismo artículo (x3, docena, unidades) es VARIANT por protocolo y ya lo rescata `bands-v3` (`GRAY_PACK_PRICE`), por eso no son señal de combo (la alternativa (a) del agente-bandas-2 sí los contaba). **Dentro de muestra:** el estrato ya se había mirado al fijar las palabras (el «+» salió de sus títulos, H-401) y no hay pares etiquetados de este tipo fuera de él; se da también la variante sin «+».

### 2.1 estrato b06 (83 decididos: 30 positivos, 53 DIFFERENT)

| alternativa | REJECT | precisión REJECT | DIFFERENT cubiertos | positivos rechazados | GRAY | positivos GRAY | scorer ACCEPT (p ≥ 0.5) | scorer REJECT (p < 0.005) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `bands-v3`: todo REJECT | 83 | 53/83 = 63.9 % [53–73] | 53/53 | 30 | 0 | 0 | bloqueado | 0 (0 pos.) |
| **`bands-v4`**: marcador, combo o réplica → REJECT; resto GRAY (scorer solo rechaza) | 31 | 30/31 = 96.8 % [84–99] | 30/53 | 1 | 52 | 29 | bloqueado | 2 (0 pos.) |
| `bands-v4` pero el scorer puede aceptar | 31 | 30/31 = 96.8 % [84–99] | 30/53 | 1 | 52 | 29 | 3 (2 pos.) | 2 (0 pos.) |
| `bands-v4` sin «+» como combo | 25 | 24/25 = 96.0 % [80–99] | 24/53 | 1 | 58 | 29 | bloqueado | 2 (0 pos.) |
| solo marcador → REJECT | 8 | 8/8 = 100.0 % [68–100] | 8/53 | 0 | 75 | 30 | bloqueado | 2 (0 pos.) |
| marcador o réplica | 13 | 12/13 = 92.3 % [67–99] | 12/53 | 1 | 70 | 29 | bloqueado | 2 (0 pos.) |
| marcador o combo | 26 | 26/26 = 100.0 % [87–100] | 26/53 | 0 | 57 | 30 | bloqueado | 2 (0 pos.) |
| alternativa (a) del agente-bandas-2 (con pack/set/docena/xN, AAA) | 32 | 30/32 = 93.8 % [80–98] | 30/53 | 2 | 51 | 28 | bloqueado | 2 (0 pos.) |
| solo cociente inverso ≥ 8 (y marcador) | 16 | 11/16 = 68.8 % [44–86] | 11/53 | 5 | 67 | 25 | bloqueado | 2 (0 pos.) |
| solo cociente inverso ≥ 15 (y marcador) | 13 | 11/13 = 84.6 % [58–96] | 11/53 | 2 | 70 | 28 | bloqueado | 2 (0 pos.) |

Errores de `bands-v4` en el estrato (positivos que sigue rechazando y DIFFERENT que pasan a GRAY):

| etiqueta | banda v4 | título A | título B | combo | réplica | 1/cociente | p_same |
|---|---:|---:|---:|---:|---:|---:|---:|
| DIFFERENT | GRAY | Lampara proyectora de astronauta con par | Proyector Astronauta Sentado |  |  | 5.5 | 0.205 |
| DIFFERENT | GRAY | CORRECTOR POSTURA | CINTUTON CORRECTOR DE POSTURA |  |  | 5.0 | 0.043 |
| DIFFERENT | GRAY | 212 VIP CAROLINA HERRERA DAMA | Perfume 212 VIP EDT |  |  | 7.3 | 0.205 |
| DIFFERENT | GRAY | RELOJ SMARTWATCH T800 ULTRA | Reloj Inteligente Serie 9 Ultra Smart Nj |  |  | 4.2 | 0.174 |
| DIFFERENT | GRAY | Corrector de postura entrelazado | CORRECTOR DE POSTURA |  |  | 6.5 | 0.064 |
| DIFFERENT | GRAY | Cinturón Masajeador Con Calor Para Cólic | Cinturon para colicos calambres resfriad |  |  | 4.9 | 0.205 |
| DIFFERENT | GRAY | PERFUME 212 VIP MEN | Carolina Herrera 212 Vip HM x 100 ML ORI |  |  | 5.4 | 0.205 |
| DIFFERENT | GRAY | LAMPARA SOLAR Información de lampara • P | lampara de panel solar para exteriores |  |  | 4.9 | 0.205 |
| DIFFERENT | GRAY | CASCO PARA BEBE ANTIGOLPES | Casco de Seguridad Antigolpes Bebe Niños |  |  | 4.2 | 0.205 |
| DIFFERENT | GRAY | ZAPATOS LD | Geemy 8036 -b |  |  | 16.0 | 0.030 |
| DIFFERENT | GRAY | Jean Paul Gaultier L Beau Male Le Parfum | Jean Paul Gaultier Le Beau Le Parfum EDP |  |  | 4.9 | 0.726 |
| DIFFERENT | GRAY | Bomba Valvula Dispensador Botellón Agua | Dispensador Agua Metalico Electrico Bote |  |  | 6.2 | 0.030 |
| DIFFERENT | GRAY | Giorgio Armani Acqua Di Gio x 100 ml | Perfume Giorgio Armani Acqua Di Gio EDT |  |  | 5.0 | 0.310 |
| DIFFERENT | GRAY | Cámara De Seguridad Ip Solar 4g Alexa I | A251 Cámara Guerrera Solar Wifi |  |  | 4.2 | 0.071 |
| DIFFERENT | GRAY | Cámara De Seguridad Ip Solar 4g Alexa I | CAMARA PANEL SOLAR DOBLE LENTE Y 2 VIAS |  |  | 5.1 | 0.151 |
| DIFFERENT | GRAY | Parche 3 en 1 | GIMNACIA ABDOMEN |  |  | 4.8 | 0.043 |
| DIFFERENT | GRAY | ARES 600 FRIA | LUMINARIA SOLAR 90W LUZ BLANCA |  |  | 4.5 | 0.118 |
| DIFFERENT | GRAY | Perfume Carolina Herrera Boy Cobalt EDT | Carolina Herrera Bad Boy x 100 ml |  |  | 4.6 | 0.174 |
| DIFFERENT | GRAY | LOCION TEXTURIZANTE CABELLO SANO PLACENT | Lapiz de Acupuntura Bateria 912 |  |  | 4.3 | 0.000 |
| DIFFERENT | GRAY | FILTRO AHORRADOR | moi-toush-candy-yara R-212vipmen |  |  | 46.3 | 0.071 |
| DIFFERENT | GRAY | Aro de luz Blanca 26 | ARO DE LUZ 55 CM SIN TRIPODE |  |  | 4.3 | 0.151 |
| DIFFERENT | GRAY | Rodillera Larga con banda | Rodillera Deportiva Completa |  |  | 6.0 | 0.071 |
| DIFFERENT | GRAY | AIRPODS SERIE 3 Dropi Cup | Dr. Melaxin Peel Shot DROPICUP |  |  | 4.7 | 0.001 |
| SAME | REJECT | Plancha Keratina | Plancha Remington Keratina original |  | sí | 4.4 | 0.064 |

## 3. `bands-v3` frente a `bands-v4` en todas las etiquetas (reglas y después `ps2 · psb-v2`)

Pares etiquetados en `candidate_pairs` entre proveedores: 2,398 (b01 181, b02 230, b03 290, b04 359, b05 292, b06 300, b07 100, b08 646). Reglas sobre las señales, sin etiquetas ni juez; sobre lo que sigue GRAY, el scorer con `p_same` fuera de fold en b01–b02. Las colas `rule:*` son muestras al azar de cada regla en `cv2.7`; `verif:*` (b04, b05, b08) son los vecinos de los primeros candidatos; el resto está sesgado hacia pares difíciles. Precisión de REJECT = DIFFERENT / decididos.

| bandas | etapa | ACCEPT | correctos | falsos | precisión ACCEPT | recobrado | REJECT | positivos en REJECT | precisión REJECT | GRAY | positivos GRAY | DIFFERENT GRAY |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| bands-v3 | reglas | 288 | 208 | 75 | 208/283 = 73.5 % [68–78] | 55.2% | 1,391 | 44 | 1289/1333 = 96.7 % [96–98] | 719 | 125 | 564 |
| bands-v3 | reglas + scorer | 292 | 212 | 75 | 212/287 = 73.9 % [68–79] | 56.2% | 1,515 | 49 | 1406/1455 = 96.6 % [96–97] | 591 | 116 | 447 |
| bands-v4 | reglas | 161 | 144 | 14 | 144/158 = 91.1 % [86–95] | 38.2% | 1,338 | 15 | 1266/1281 = 98.8 % [98–99] | 899 | 218 | 648 |
| bands-v4 | reglas + scorer | 172 | 154 | 15 | 154/169 = 91.1 % [86–95] | 40.8% | 1,466 | 20 | 1387/1407 = 98.6 % [98–99] | 760 | 203 | 526 |
| bands-v4 (scorer acepta GRAY_SAME_PHOTO_PRICE) | reglas | 161 | 144 | 14 | 144/158 = 91.1 % [86–95] | 38.2% | 1,338 | 15 | 1266/1281 = 98.8 % [98–99] | 899 | 218 | 648 |
| bands-v4 (scorer acepta GRAY_SAME_PHOTO_PRICE) | reglas + scorer | 175 | 156 | 16 | 156/172 = 90.7 % [85–94] | 41.4% | 1,466 | 20 | 1387/1407 = 98.6 % [98–99] | 757 | 201 | 525 |

### 3.1 Precisión por regla (motivo de las reglas, sin scorer), `bands-v3` frente a `bands-v4`

Precisión de ACCEPT = (SAME + VARIANT) / decididos; de REJECT = DIFFERENT / decididos; en GRAY, positivos. Todas las colas juntas (las `rule:*` al azar y las sesgadas); la última columna dice si la regla cambia.

| regla | banda | `bands-v3`: pares | `bands-v3`: precisión | `bands-v4`: pares | `bands-v4`: precisión |  |
|---|---:|---:|---:|---:|---:|---:|
| `GRAY_GENERIC_TITLE` | GRAY | 11 (1 UNSURE) | 7/10 positivos | 18 (1 UNSURE) | 10/17 positivos | cambia |
| `GRAY_MODEL_CODE` | GRAY | 8 (0 UNSURE) | 0/8 positivos | 8 (0 UNSURE) | 0/8 positivos | igual |
| `GRAY_NO_VISUAL` | GRAY | 117 (17 UNSURE) | 11/100 positivos | 117 (17 UNSURE) | 11/100 positivos | igual |
| `GRAY_PLACEHOLDER_PHOTO` | GRAY | 1 (1 UNSURE) | 0/0 positivos | 1 (1 UNSURE) | 0/0 positivos | igual |
| `GRAY_SAME_PHOTO_PRICE` | GRAY | — | — | 53 (1 UNSURE) | 29/52 positivos | cambia |
| `GRAY_TEXT_IMAGE_PENDING` | GRAY | 2 (0 UNSURE) | 0/2 positivos | 2 (0 UNSURE) | 0/2 positivos | igual |
| `GRAY_TITLE_LOW_VISUAL` | GRAY | 1 (0 UNSURE) | 1/1 positivos | 2 (0 UNSURE) | 2/2 positivos | cambia |
| `GRAY_VISUAL` | GRAY | 579 (11 UNSURE) | 106/568 positivos | 579 (11 UNSURE) | 106/568 positivos | igual |
| `GRAY_VISUAL_TITLE` | GRAY | — | — | 119 (2 UNSURE) | 60/117 positivos | cambia |
| `LOW_SIGNAL` | REJECT | 911 (39 UNSURE) | 860/872 = 98.6 % [98–99] | 911 (39 UNSURE) | 860/872 = 98.6 % [98–99] | igual |
| `NO_VISUAL_LOW_TITLE` | REJECT | 20 (0 UNSURE) | 20/20 = 100.0 % [84–100] | 20 (0 UNSURE) | 20/20 = 100.0 % [84–100] | igual |
| `PHASH` | ACCEPT | 21 (0 UNSURE) | 19/21 = 90.5 % [71–97] | 21 (0 UNSURE) | 19/21 = 90.5 % [71–97] | igual |
| `PRICE_GAP` | REJECT | 460 (19 UNSURE) | 409/441 = 92.7 % [90–95] | 407 (18 UNSURE) | 386/389 = 99.2 % [98–100] | cambia |
| `TEXT_ONLY` | ACCEPT | 1 (0 UNSURE) | 1/1 = 100.0 % [21–100] | 1 (0 UNSURE) | 1/1 = 100.0 % [21–100] | igual |
| `TITLE_EXACT` | ACCEPT | 34 (0 UNSURE) | 34/34 = 100.0 % [90–100] | 34 (0 UNSURE) | 34/34 = 100.0 % [90–100] | igual |
| `VISUAL_HIGH` | ACCEPT | 102 (3 UNSURE) | 89/99 = 89.9 % [82–94] | 102 (3 UNSURE) | 89/99 = 89.9 % [82–94] | igual |
| `VISUAL_JACCARD` | ACCEPT | — | — | 3 (0 UNSURE) | 1/3 = 33.3 % [6–79] | cambia |
| `VISUAL_TITLE` | ACCEPT | 130 (2 UNSURE) | 65/128 = 50.8 % [42–59] | — | — | cambia |

### 3.2 Por motivo final (reglas + scorer), solo los motivos que cambian entre versiones

| bandas | motivo | banda | pares | SAME | VARIANT | DIFFERENT | UNSURE | precisión |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bands-v3 | `GRAY_GENERIC_TITLE` | GRAY | 11 | 0 | 7 | 3 | 1 | 7 positivos |
| bands-v3 | `GRAY_TITLE_LOW_VISUAL` | GRAY | 1 | 0 | 1 | 0 | 0 | 1 positivos |
| bands-v3 | `PRICE_GAP` | REJECT | 460 | 24 | 8 | 409 | 19 | 409/441 = 92.7 % [90–95] |
| bands-v3 | `SCORER_ACCEPT` | ACCEPT | 4 | 3 | 1 | 0 | 0 | 4/4 = 100.0 % [51–100] |
| bands-v3 | `SCORER_REJECT` | REJECT | 124 | 3 | 2 | 117 | 2 | 117/122 = 95.9 % [91–98] |
| bands-v3 | `VISUAL_TITLE` | ACCEPT | 130 | 47 | 18 | 63 | 2 | 65/128 = 50.8 % [42–59] |
| bands-v4 | `GRAY_GENERIC_TITLE` | GRAY | 18 | 2 | 8 | 7 | 1 | 10 positivos |
| bands-v4 | `GRAY_SAME_PHOTO_PRICE` | GRAY | 51 | 23 | 6 | 21 | 1 | 29 positivos |
| bands-v4 | `GRAY_TITLE_LOW_VISUAL` | GRAY | 2 | 1 | 1 | 0 | 0 | 2 positivos |
| bands-v4 | `GRAY_VISUAL_TITLE` | GRAY | 110 | 39 | 15 | 54 | 2 | 54 positivos |
| bands-v4 | `PRICE_GAP` | REJECT | 407 | 1 | 2 | 386 | 18 | 386/389 = 99.2 % [98–100] |
| bands-v4 | `SCORER_ACCEPT` | ACCEPT | 11 | 7 | 3 | 1 | 0 | 10/11 = 90.9 % [62–98] |
| bands-v4 | `SCORER_REJECT` | REJECT | 128 | 3 | 2 | 121 | 2 | 121/126 = 96.0 % [91–98] |
| bands-v4 | `VISUAL_JACCARD` | ACCEPT | 3 | 1 | 0 | 2 | 0 | 1/3 = 33.3 % [6–79] |

### 3.3 Por estrato: los `rule:*` son muestras al azar de cada regla de `cv2.7`; `b08` es la verificación del top-300

| estrato | bandas | ACCEPT | precisión ACCEPT | REJECT | precisión REJECT | GRAY | positivos GRAY | DIFFERENT GRAY |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule:low_signal | bands-v3 | 0 | — | 100 | 94/98 = 95.9 % [90–98] | 0 | 0 | 0 |
| rule:low_signal | bands-v4 | 0 | — | 100 | 94/98 = 95.9 % [90–98] | 0 | 0 | 0 |
| rule:price_gap | bands-v3 | 0 | — | 100 | 53/83 = 63.9 % [53–73] | 0 | 0 | 0 |
| rule:price_gap | bands-v4 | 0 | — | 49 | 32/33 = 97.0 % [85–99] | 51 | 29 | 21 |
| rule:visual_high | bands-v3 | 100 | 87/97 = 89.7 % [82–94] | 0 | — | 0 | 0 | 0 |
| rule:visual_high | bands-v4 | 100 | 87/97 = 89.7 % [82–94] | 0 | — | 0 | 0 | 0 |
| rule:visual_title | bands-v3 | 100 | 43/99 = 43.4 % [34–53] | 0 | — | 0 | 0 | 0 |
| rule:visual_title | bands-v4 | 5 | 4/5 = 80.0 % [38–96] | 2 | 2/2 = 100.0 % [34–100] | 93 | 39 | 53 |
| b08 (verif top-300 de cv2.7) | bands-v3 | 0 | — | 615 | 598/600 = 99.7 % [99–100] | 31 | 2 | 24 |
| b08 (verif top-300 de cv2.7) | bands-v4 | 0 | — | 615 | 598/600 = 99.7 % [99–100] | 31 | 2 | 24 |
| verif:* (b04, b05, b08) | bands-v3 | 2 | 2/2 = 100.0 % [34–100] | 1,207 | 1156/1167 = 99.1 % [98–99] | 88 | 5 | 73 |
| verif:* (b04, b05, b08) | bands-v4 | 1 | 1/1 = 100.0 % [21–100] | 1,207 | 1156/1167 = 99.1 % [98–99] | 89 | 6 | 73 |

## 4. Estimación en la población de `cv2.7` (estratos al azar × tamaño de la población)

Cada estrato `rule:*` es una muestra al azar de su regla en `cv2.7`; la proporción de la muestra (Wilson) × el tamaño de la población estima cuántos pares de cada clase hay. Banda final = reglas + `ps2 · psb-v2` (sin juez ni etiquetas).

| estrato | población | bandas | decididos | ACCEPT falsos | ACCEPT correctos | REJECT de positivos | positivos GRAY | DIFFERENT GRAY |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| rule:visual_title | 236,237 | bands-v3 | 99 | 56 → 133,629 [110,411–155,689] | 43 → 102,608 [80,548–125,826] | 0 → 0 [0–8,825] | 0 → 0 [0–8,825] | 0 → 0 [0–8,825] |
| rule:visual_title | 236,237 | bands-v4 | 99 | 1 → 2,386 [422–12,997] | 4 → 9,545 [3,738–23,463] | 0 → 0 [0–8,825] | 39 → 93,063 [71,670–116,328] | 53 → 126,470 [103,384–148,932] |
| rule:visual_high | 83,952 | bands-v3 | 97 | 10 → 8,655 [4,782–15,066] | 87 → 75,297 [68,886–79,170] | 0 → 0 [0–3,198] | 0 → 0 [0–3,198] | 0 → 0 [0–3,198] |
| rule:visual_high | 83,952 | bands-v4 | 97 | 10 → 8,655 [4,782–15,066] | 87 → 75,297 [68,886–79,170] | 0 → 0 [0–3,198] | 0 → 0 [0–3,198] | 0 → 0 [0–3,198] |
| rule:low_signal | 4,252,727 | bands-v3 | 98 | 0 → 0 [0–160,418] | 0 → 0 [0–160,418] | 4 → 173,581 [67,980–426,505] | 0 → 0 [0–160,418] | 0 → 0 [0–160,418] |
| rule:low_signal | 4,252,727 | bands-v4 | 98 | 0 → 0 [0–160,418] | 0 → 0 [0–160,418] | 4 → 173,581 [67,980–426,505] | 0 → 0 [0–160,418] | 0 → 0 [0–160,418] |
| rule:price_gap | 5,084 | bands-v3 | 83 | 0 → 0 [0–225] | 0 → 0 [0–225] | 30 → 1,838 [1,354–2,383] | 0 → 0 [0–225] | 0 → 0 [0–225] |
| rule:price_gap | 5,084 | bands-v4 | 83 | 0 → 0 [0–225] | 0 → 0 [0–225] | 1 → 61 [11–331] | 29 → 1,776 [1,299–2,321] | 21 → 1,286 [874–1,810] |

