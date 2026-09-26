# `bands-v3` frente a `bands-v2vt`: etiquetas, revisión de la auditoría y población de `cv2.5`

- Generado por `py scripts/bands_v3_eval_report.py --build cv2.5` el 2026-09-26 01:04 (UTC-0500); BD `mse_dev` en sesión `READ ONLY`; nada se escribió.
- Universo de `cv2.5`: 106,964 listados activos vendibles creados hasta 2026-09-25T15:00:00-05:00; identidades `sg-v1`.
- Fotos principales marcador (`image_duplicates.placeholder_main_images`): **785** listados, por motivo {'hash_compartido': 400, 'hash_conocido': 5, 'hash_plano': 27, 'logo_reutilizado': 74, 'url': 279} (`url` = nombre de archivo; `archivo_pequeno` < 3 KB; `hash_conocido`; `hash_compartido` = pHash exacto en ≥ 6 productos con títulos incoherentes).

## 1. Las 900 etiquetas CLAUDE (medida sin circularidad)

- 1262 pares (212 positivos SAME/VARIANT, 1010 DIFFERENT, 40 UNSURE); lotes {'b04': 362, 'b03': 300, 'b02': 300, 'b01': 300}; en `candidate_pairs` 1091.
- `p_same`: `ps2` fuera de fold (`p_ps2-w1` de `scorer-cv-oof.csv`) para b01–b02 (600 con valor) y `pair_scores` `ps2` para b03 (662 con valor). Umbrales `psb-v2`: ACCEPT p ≥ 0.5, REJECT p < 0.005.
- Sin etiquetas ni juez en la banda (las etiquetas son la verdad, no una entrada). Contexto: universo de `cv2.5` (corte 2026-09-25T15:00:00-05:00) con 785 listados de foto principal marcador.
- Pares etiquetados con foto marcador en algún lado: 7; con señal de paquete: 117; `PRICE_GAP` (bands-v2vt) con visual ≥ 0.93 o pHash ≤ 2: 0.

| combinación | pares | positivos | ACCEPT | correctos | falsos | precisión ACCEPT [Wilson] | recobrado | positivos en REJECT | GRAY | % GRAY |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `bands-v2vt` solo reglas | 1,262 | 212 | 89 | 77 | 10 | 77/87 = 88.5 % [80–94] | 77/212 = 36.3 % | 10 | 641 | 50.8 % |
| `bands-v3` solo reglas | 1,262 | 212 | 88 | 77 | 10 | 77/87 = 88.5 % [80–94] | 77/212 = 36.3 % | 10 | 642 | 50.9 % |
| `bands-v2vt` + `ps2 · psb-v2` | 1,262 | 212 | 93 | 81 | 10 | 81/91 = 89.0 % [81–94] | 81/212 = 38.2 % | 15 | 569 | 45.1 % |
| `bands-v3` + `ps2 · psb-v2` | 1,262 | 212 | 92 | 81 | 10 | 81/91 = 89.0 % [81–94] | 81/212 = 38.2 % | 15 | 570 | 45.2 % |

**Falsos ACCEPT nuevos de `bands-v3` (DIFFERENT aceptado por v3 y no por v2vt): 0** (ACCEPT nuevos: 0; ACCEPT que v3 deja de dar: 1, etiquetas {'UNSURE': 1}).

### 1.1 Por cola (reglas + `ps2 · psb-v2`; `bands-v2vt` → `bands-v3`)

| cola | pares | positivos | ACCEPT correctos/falsos | precisión | recobrado | positivos en REJECT | GRAY |
|---|---:|---:|---:|---:|---:|---:|---:|
| `candidate_pairs:gray` | 400 | 66 | 14/6 → 14/6 | 14/20 = 70.0 % → 14/20 = 70.0 % | 14/66 = 21.2 % → 14/66 = 21.2 % | 5 → 5 | 214 → 214 |
| `candidate_pairs:random` | 100 | 3 | 0/0 → 0/0 | — → — | 0/3 = 0.0 % → 0/3 = 0.0 % | 1 → 1 | 11 → 11 |
| `clusters_v2:intra` | 99 | 71 | 61/3 → 61/3 | 61/64 = 95.3 % → 61/64 = 95.3 % | 61/71 = 85.9 % → 61/71 = 85.9 % | 0 → 0 | 33 → 34 |
| `pair_decisions:winner_neighbor` | 301 | 59 | 5/1 → 5/1 | 5/6 = 83.3 % → 5/6 = 83.3 % | 5/59 = 8.5 % → 5/59 = 8.5 % | 0 → 0 | 266 → 266 |
| `verif:text` | 37 | 3 | 1/0 → 1/0 | 1/1 = 100.0 % → 1/1 = 100.0 % | 1/3 = 33.3 % → 1/3 = 33.3 % | 2 → 2 | 1 → 1 |
| `verif:top` | 325 | 10 | 0/0 → 0/0 | — → — | 0/10 = 0.0 % → 0/10 = 0.0 % | 7 → 7 | 44 → 44 |

### 1.2 Por lote (b03 es la prueba limpia: etiquetado después de `cv2.5`, `ps2` no lo vio)

| lote | bandas (+ ps2 · psb-v2) | ACCEPT correctos | falsos | precisión | recobrado | positivos en REJECT | GRAY |
|---|---:|---:|---:|---:|---:|---:|---:|
| b01 | `bands-v2vt` | 18 | 4 | 18/22 = 81.8 % [61–93] | 18/36 = 50.0 % | 1 | 111 |
| b01 | `bands-v3` | 18 | 4 | 18/22 = 81.8 % [61–93] | 18/36 = 50.0 % | 1 | 112 |
| b02 | `bands-v2vt` | 19 | 2 | 19/21 = 90.5 % [71–97] | 19/59 = 32.2 % | 1 | 193 |
| b02 | `bands-v3` | 19 | 2 | 19/21 = 90.5 % [71–97] | 19/59 = 32.2 % | 1 | 193 |
| b03 | `bands-v2vt` | 43 | 4 | 43/47 = 91.5 % [80–97] | 43/104 = 41.3 % | 4 | 220 |
| b03 | `bands-v3` | 43 | 4 | 43/47 = 91.5 % [80–97] | 43/104 = 41.3 % | 4 | 220 |
| b04 | `bands-v2vt` | 1 | 0 | 1/1 = 100.0 % [21–100] | 1/13 = 7.7 % | 9 | 45 |
| b04 | `bands-v3` | 1 | 0 | 1/1 = 100.0 % [21–100] | 1/13 = 7.7 % | 9 | 45 |

### 1.3 Pares etiquetados cuya banda cambia (1)

| par | etiqueta | cola | lote | bands-v2vt final | bands-v3 final | visual | pHash | p ps2 | títulos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1650613-1875200 | UNSURE | intra | b01 | ACCEPT / PHASH | GRAY / GRAY_PLACEHOLDER_PHOTO | 0.994 | 0.000 | 0.556 | PRIV Multishop ‖ SuperMagnesio x 2 |

## 2. Revisión visual de la auditoría 2 (veredictos a mano, `revision-visual-ejemplos.csv`)

`p_same` = el guardado en `cv2.5` (`pair_decisions.p_same`, `ps2`; pares sin etiqueta: no hay circularidad). Veredicto: SAME/VARIANT = mismo producto (paquete de consumible = VARIANT, D-215).

| rank_v2 | par | veredicto | visual | pHash | cociente precio | paquete | marcador | bands-v2vt final | bands-v3 reglas | bands-v3 final | p ps2 | títulos |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 123 | 2010343-2014051 | SAME | 0.980 | 10.000 | 10.400 |  |  | REJECT / PRICE_GAP | GRAY / GRAY_PACK_PRICE | GRAY / GRAY_PACK_PRICE | 0.310 | Aspiradora Quita Piojos y Li ‖ ASPIRADORA MATA PIOJOS |
| 463 | 1335084-1710049 | SAME | 0.992 | 0.000 | 10.000 |  |  | REJECT / PRICE_GAP | GRAY / GRAY_PACK_PRICE | GRAY / GRAY_PACK_PRICE | 0.908 | HUMIFICADOR FLORAL A2406-448 ‖ HUMIFICADOR FLORES |
| 478 | 1763284-2100194 | DIFFERENT | 0.970 | 28.000 | 56.211 |  |  | REJECT / PRICE_GAP | REJECT / PRICE_GAP | REJECT / PRICE_GAP | 0.064 | combo primer dia mosquetero  ‖ Tapete De Agua Para Bebés |
| 500 | 1876572-2217080 | UNSURE | 0.987 | 16.000 | 5.333 |  |  | REJECT / PRICE_GAP | REJECT / PRICE_GAP | REJECT / PRICE_GAP | 0.443 | Jo Milano Game Royale X 100  ‖ GAME OF SPADES ROYALE |
| 674 | 2250355-2250472 | VARIANT | 0.939 | 34.000 | 8.400 | sí |  | REJECT / PRICE_GAP | GRAY / GRAY_PACK_PRICE | GRAY / GRAY_PACK_PRICE | 0.064 | CAMISETA PLAYER BARCELONA LO ‖ Barca local 1.1 por docena |
| 843 | 1310076-2187253 | UNSURE | 0.958 | 30.000 | 8.077 |  |  | REJECT / PRICE_GAP | GRAY / GRAY_PACK_PRICE | GRAY / GRAY_PACK_PRICE | 0.310 | Giorgio Armani Gio Profondo  ‖ ACQUA DI GIO PROFONDO 100 ML |
| 1,141 | 847167-2001553 | DIFFERENT | 0.903 | 40.000 | 1.277 | sí |  | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | 0.043 | REFERENCIA SELECCIONADA 20 ‖ Lienzo 5 Piezas El Arbol de  |
| 1,516 | 221638-683447 | DIFFERENT | 0.903 | 28.000 | 3.957 | sí |  | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | 0.033 | BROCAS DIAMANTADAS EN JUEGO  ‖ Juego Brocas corte Cerámica  |
| 1,638 | 2095310-2125578 | SAME | 0.911 | 6.000 | 1.293 |  |  | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | 0.071 | Varysbiotic Circulation Supp ‖ VIL VarYs Biotic - Tratamien |
| 1,785 | 409784-2077947 | VARIANT | 0.912 | — | 353.800 |  |  | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | 0.071 | Lámina para documentos ‖ Bolsa Laminacion Oficio Prot |
| 1,792 | 260977-1862698 | VARIANT | 0.965 | 16.000 | 5.567 | sí |  | REJECT / PRICE_GAP | GRAY / GRAY_PACK_PRICE | GRAY / GRAY_PACK_PRICE | 0.310 | Sirena Alarma Estroboscópica ‖ xMayor x5u Sirena Alarma Est |
| 2,067 | 1860345-2109201 | DIFFERENT | 0.916 | 26.000 | 1.143 |  |  | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | 0.064 | Kit De Cocina Para Camping O ‖ PORTA SET OLLAS CAMPING MENA |
| 2,350 | 1763028-1914424 | UNSURE | 0.969 | 12.000 | 16.480 | sí | sí | REJECT / PRICE_GAP | REJECT / PRICE_GAP | REJECT / PRICE_GAP | 0.205 | Gafas Corato ‖ RESTAURADOR MARMOL y GRANITO |
| 2,840 | 2207940-2214884 | VARIANT | 0.900 | 30.000 | 3.000 | sí |  | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | 0.071 | ASHWAN- D LIFE CON INVIMA ‖ ASHWAN K5M GREENSOFG x 3 |
| 3,379 | 1763028-1875112 | UNSURE | 0.969 | 12.000 | 9.400 |  | sí | REJECT / PRICE_GAP | REJECT / PRICE_GAP | REJECT / PRICE_GAP | 0.205 | Gafas Corato ‖ 1 CORATO (imper) + Brocha 1- |
| 3,559 | 318916-1170261 | VARIANT | 0.931 | 26.000 | 10.769 | sí |  | REJECT / PRICE_GAP | GRAY / GRAY_PACK_PRICE | GRAY / GRAY_PACK_PRICE | 0.071 | Copitos De Bambú x200und PAQ ‖ Hisopos de algodon y bambu x |
| 4,175 | 1763028-2147293 | UNSURE | 0.969 | 12.000 | 7.982 | sí | sí | REJECT / PRICE_GAP | REJECT / PRICE_GAP | REJECT / PRICE_GAP | 0.205 | Gafas Corato ‖ X2 CORATO 250ML (CON APLICAD |
| 4,244 | 2172627-2237771 | DIFFERENT | 0.967 | 10.000 | 17.541 |  |  | REJECT / PRICE_GAP | REJECT / PRICE_GAP | REJECT / PRICE_GAP | 0.310 | CABLE DE IMPRESORA ‖ Cable USB para Impresora 30  |
| 4,283 | 1361200-1630818 | DIFFERENT | 0.965 | 22.000 | 6.875 |  |  | REJECT / PRICE_GAP | REJECT / PRICE_GAP | REJECT / PRICE_GAP | 0.245 | Corona Diadema Con Aureola D ‖ combo/angel alas- corona |
| 5,089 | 1642792-2088224 | VARIANT | 0.960 | 10.000 | 6.000 | sí |  | REJECT / PRICE_GAP | GRAY / GRAY_PACK_PRICE | GRAY / GRAY_PACK_PRICE | 0.205 | Creatina Protein Sachet ‖ X1 SACHET VEGAN PROTEIN |
| 5,090 | 1642798-2088231 | VARIANT | 0.957 | 8.000 | 6.000 | sí |  | REJECT / PRICE_GAP | GRAY / GRAY_PACK_PRICE | GRAY / GRAY_PACK_PRICE | 0.310 | Vegan Protein Sachet ‖ X1 SACHET VEGAN PROTEIN |
| 5,233 | 47684-2135549 | SAME | 0.910 | 38.000 | 3.990 |  |  | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | GRAY / GRAY_VISUAL | 0.064 | Astro Lamp Esfera ‖ LAMPARA PARA HOGAR DECORACIO |
| 5,339 | 1676264-2008280 | DIFFERENT | 0.944 | 14.000 | 4.117 |  |  | REJECT / PRICE_GAP | REJECT / PRICE_GAP | REJECT / PRICE_GAP | 0.118 | MASCARILLA BOMBA RITUAL BOTA ‖ Kit Crecimiento Acelerado y  |
| 6,391 | 349150-2105764 | VARIANT | 0.944 | 28.000 | 14.450 | sí |  | REJECT / PRICE_GAP | GRAY / GRAY_PACK_PRICE | GRAY / GRAY_PACK_PRICE | 0.151 | BOLSA TORNASOL DORADO 38CM ‖ Bolsa Regalo Hologramada Tal |
| 10,757 | 567825-2086759 | UNSURE | 0.939 | 26.000 | 12.727 |  | sí | REJECT / PRICE_GAP | REJECT / PRICE_GAP | REJECT / PRICE_GAP | 0.030 | Estante espacio Verde ‖ Cinturones de cuero. |
| 14,409 | 594601-1310046 | UNSURE | 0.981 | 28.000 | 12.450 |  |  | REJECT / PRICE_GAP | REJECT / PRICE_GAP | REJECT / PRICE_GAP | 0.450 | Acqua di Gio ‖ Giorgio Armani Acqua Di Gio  |
| 14,427 | 1322879-1890642 | DIFFERENT | 0.953 | 26.000 | 7.460 |  |  | REJECT / PRICE_GAP | REJECT / PRICE_GAP | REJECT / PRICE_GAP | 0.174 | Unidad mancuerna 5kg hexagon ‖ Mancuerna Hexagonal 20 Kg En |
| 16,009 | 1817367-2093755 | UNSURE | 1.000 | 0.000 | 2.459 |  | sí | ACCEPT / PHASH | GRAY / GRAY_PLACEHOLDER_PHOTO | GRAY / GRAY_PLACEHOLDER_PHOTO | 0.450 | Deportivo  SL -R117 ‖ DriveSafe Pro™ |
| 16,791 | 2255697-2256797 | VARIANT | 0.979 | 20.000 | 1.000 |  |  | ACCEPT / VISUAL_HIGH | ACCEPT / VISUAL_HIGH | ACCEPT / VISUAL_HIGH | 0.908 | PRO. Base Matte MARRON CLARO ‖ PRO. Base Matte |
| 16,844 | 1716412-1889022 | VARIANT | 0.887 | 26.000 | 3.208 | sí |  | ACCEPT / VISUAL_TITLE | ACCEPT / VISUAL_TITLE | ACCEPT / VISUAL_TITLE | 0.205 | BISGLINATO DE MAGNESIO X 300 ‖ Bisglinato De Magnesio X 300 |
| 17,422 | 1864543-2137607 | DIFFERENT | 0.874 | 22.000 | 1.643 |  |  | ACCEPT / VISUAL_TITLE | ACCEPT / VISUAL_TITLE | ACCEPT / VISUAL_TITLE | 0.064 | Vaso De Licuadora Oster Reve ‖ vaso de licuadora oster  exp |

- **Pares de paquete (`PRICE_GAP` con veredicto SAME/VARIANT) rescatados a GRAY: 8/8** (100 %; criterio ≥ 30 %). Tras el scorer: {'GRAY': 8}.
- `PRICE_GAP` DIFFERENT rescatados: 0/5; UNSURE rescatados: 1 (de 7). Falsos ACCEPT nuevos: 0.
- `PHASH` con foto marcador: 1 → bands-v3 {'GRAY_PLACEHOLDER_PHOTO': 1}.

## 3. Población de `cv2.5`

### 3.1 `PRICE_GAP` → GRAY (`GRAY_PACK_PRICE`)

- `PRICE_GAP` en `cv2.5`: **632,851** pares. Con la misma foto (visual ≥ 0.93 o pHash ≤ 2): 2,930 (control: bands-v2vt los recalcula como `PRICE_GAP` 2,930).
- **Pasan a GRAY con bands-v3: 601** (0.09 % de los `PRICE_GAP`): por palabra de paquete 325, por cociente en [8, 12] 211, por ambas 65. No se rescatan por foto marcador: 383.

| banda de la foto | `PRICE_GAP` con misma foto | → GRAY (reglas v3) | p ≥ 0.5 (el scorer los aceptaría) | final ACCEPT | final REJECT (p < 0.005) | final GRAY |
|---|---:|---:|---:|---:|---:|---:|
| visual ≥ 0.953 | 985 | 217 | 20 | 0 | 0 | 217 |
| visual 0.93–0.953 | 1,810 | 346 | 0 | 0 | 0 | 346 |
| solo pHash ≤ 2 | 135 | 38 | 0 | 0 | 30 | 8 |
| total | 2,930 | 601 | 20 | 0 | 30 | 571 |

- Veredictos del juez en caché para los rescatados (cualquier modelo): 0 pares (el build solo usa `qwen3:8b` · `pj-v2`).

Los 20 rescatados con más `p_same` (los 20 primeros tienen p ≥ 0.5: `pack_price_blocks_scorer` los deja GRAY; títulos y precio de hoy):

| par | visual | pHash | cociente | paquete | p ps2 | final v3 | títulos (precio) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1860058-1860082 | 1.000 | 0.000 | 5.000 | sí | 0.908 | GRAY | Rollo de Etiqueta 32x25cm Unid (15,000) ‖ Rollo de Etiqueta 32x25cm x 5  (75,000) |
| 2183723-2183731 | 1.000 | 0.000 | 10.000 |  | 0.908 | GRAY | Polvo Ashwagandha Natural 100G (100,000) ‖ Ashwagandha Polvo 100GR Planta (10,000) |
| 362286-1913742 | 0.998 | 0.000 | 8.998 |  | 0.908 | GRAY | ARIANA GRANDE CLOUD (449,900) ‖ CLOUD ARIANA GRANDE (50,000) |
| 1117023-2248336 | 1.000 | 0.000 | 10.000 |  | 0.908 | GRAY | DISPENSADOR BOTELLON DE AGUA T (37,000) ‖ DISPENSADOR TACTIL DE AGUA BOT (370,000) |
| 2183723-2183757 | 1.000 | 0.000 | 10.000 |  | 0.908 | GRAY | Polvo Ashwagandha Natural 100G (100,000) ‖ Planta Ashwagandha Polvo Natur (10,000) |
| 1335084-1710049 | 0.992 | 0.000 | 10.000 |  | 0.908 | GRAY | HUMIFICADOR FLORAL A2406-448 (24,000) ‖ HUMIFICADOR FLORES (240,000) |
| 797967-905860 | 1.000 | 0.000 | 11.400 |  | 0.726 | GRAY | Gorro de Satin doble faz (28,500) ‖ gorro de satin cremas y soluci (2,500) |
| 1596596-2010343 | 0.973 | 2.000 | 8.125 |  | 0.726 | GRAY | Aspiradora Quita Piojos Liendr (32,000) ‖ Aspiradora Quita Piojos y Lien (26,000) |
| 362286-1324653 | 0.998 | 0.000 | 9.373 |  | 0.726 | GRAY | ARIANA GRANDE CLOUD (449,900) ‖ PERFUME CLOUD ARIANA GRANDE 10 (48,000) |
| 2135433-2260668 | 0.975 | 16.000 | 8.103 |  | 0.726 | GRAY | Lampara solar para exterior tr (38,000) ‖ Lampara Solar Led Exterior 3 C (307,900) |
| 693051-1895779 | 0.973 | 0.000 | 7.000 | sí | 0.726 | GRAY | libro magico para niños pack x (21,000) ‖ Libro Magico Para Colorear (3,000) |
| 1940008-2118074 | 0.983 | 16.000 | 4.076 | sí | 0.726 | GRAY | Almohada Fibra Siliconada 50*7 (52,990) ‖ ALMOHADA FIBRA CILICONADA (13,000) |
| 556329-906356 | 0.983 | 0.000 | 5.000 | sí | 0.726 | GRAY | SET DE ARTE 208 PIEZAS X3 UNID (150,000) ‖ SET ARTE GLOBO (30,000) |
| 362286-2209696 | 0.983 | 0.000 | 8.652 |  | 0.726 | GRAY | ARIANA GRANDE CLOUD (449,900) ‖ Ariana Grande Cloud Eau de Par (52,000) |
| 2044382-2101280 | 0.973 | 0.000 | 5.429 | sí | 0.726 | GRAY | Polo Ralph Drop (35,000) ‖ PACK POR 6 POLOS RALPH (190,000) |
| 658295-680823 | 0.989 | 6.000 | 10.345 |  | 0.726 | GRAY | Morral/Mochila antirrobo imper (55,000) ‖ MALETA ANTIROBO USB CANDADO IM (569,000) |
| 1649584-1674205 | 0.975 | 6.000 | 8.320 |  | 0.726 | GRAY | ORGANIZADOR  6 NIVELES (25,000) ‖ ZAPATERO 6 NIVELES (208,000) |
| 556329-1950992 | 0.992 | 0.000 | 4.286 | sí | 0.726 | GRAY | SET DE ARTE 208 PIEZAS X3 UNID (150,000) ‖ Kit de arte (35,000) |
| 1726261-2123355 | 0.981 | 0.000 | 12.000 |  | 0.726 | GRAY | Camiseta Seleccion Colombia Ce (10,000) ‖ CAMISETA  COLOMBIA 100 AÑOS TA (120,000) |
| 556329-2268367 | 0.979 | 12.000 | 5.682 | sí | 0.620 | GRAY | SET DE ARTE 208 PIEZAS X3 UNID (150,000) ‖ SET DE ARTE PLASTICO 208 PCS C (26,400) |


Candidatos y entregables de `cv2.5` que tocan los pares rescatados (el otro listado está en otro clúster y es de otra identidad). Conteo de contacto, no un rebuild: un par GRAY entra como duplicado pendiente con q = `p_same` y baja P(S ≤ 2); un ACCEPT fusiona los clústeres.

| efecto | candidatos | entregables | del top-100 |
|---|---:|---:|---:|
| par rescatado que acaba ACCEPT | 0 | 0 | 0 |
| par rescatado que acaba GRAY | 66 | 19 | 0 |
| … ACCEPT que llevaría el clúster a ≥ 3 identidades (dejaría de ser candidato) | 0 | 0 | 0 |


### 3.2 Guarda de foto marcador sobre las aristas ACCEPT

| motivo del ACCEPT en cv2.5 | aristas ACCEPT entre proveedores | con foto marcador | bands-v3 lo detiene |
|---|---:|---:|---:|
| `PHASH` | 8,124 | 323 | sí |
| `SCORER_ACCEPT` | 6,948 | 2 | sí (scorer) |
| `TEXT_ONLY` | 547 | 5 | no |
| `TITLE_EXACT` | 11,431 | 31 | no |
| `VISUAL_HIGH` | 37,527 | 1,727 | sí |
| `VISUAL_TITLE` | 101,069 | 110 | no |

- Aristas que bands-v3 deja de aceptar: **2,052** (`PHASH`/`VISUAL_HIGH` de reglas 2,050 → `GRAY_PLACEHOLDER_PHOTO`; `SCORER_ACCEPT` 2 → GRAY). Tras el scorer (no puede aceptarlas): {'GRAY': 2048, 'REJECT': 4}.
- Clústeres de `cv2.5` que contienen una de esas aristas (podrían partirse): 54; de ellos candidatos 14, entregables 8 y con ≥ 3 identidades 10 (si se parten pueden aparecer candidatos nuevos: cota, sin rebuild).

## 4. Compuerta `sin_foto` de `ranking-v2m` sobre los entregables de `cv2.5`

- Entregables de `cv2.5` (`ranking-v2`): 24,791; con algún listado de foto principal marcador: 211; con el listado representativo marcador: 208 (la auditoría contó 240 con la regla H-152 sobre el representativo).
- **Dejarían de ser entregables con `ranking-v2m` (todas sus fotos son marcador): 204**, 0 de ellos en el top-100. (Con los listados de hoy, 8 entregables ya fallarían otra regla de la compuerta por cambios de precio/stock desde la escritura: no se cuentan.)

| rank_v2 | cluster | título | listados | con marcador | foto principal (final de la URL) |
|---|---:|---:|---:|---:|---:|
| 242 | 369,797 | lataffa amethyst | 1 | 1 | 70146/1698616104WhatsApp Image 2023-10-05 at 1.18.45 AM.jpeg |
| 515 | 406,227 | pulsera ref vancleef eslabones | 2 | 2 | colombia/products/1925084/1757807234LOGO FREYJA NEGATIVO.jpg |
| 654 | 432,328 | batería portátil de alta capacidad | 1 | 1 | a/products/2215726/718a6b9c-dd35-4480-9cc5-9a70344bb17e.webp |
| 749 | 407,255 | hair growth x4 + mary ruth x2 | 1 | 1 | net/colombia/products/1935761/1758665615Producto Privado.png |
| 822 | 369,796 | lataffa oud for glory | 1 | 1 | 70145/1698615981WhatsApp Image 2023-10-05 at 1.18.45 AM.jpeg |
| 823 | 421,280 | bellcoltips x2c | 1 | 1 | bia/products/2108232/17736806461756136552PRIVADO (2) (1).png |
| 951 | 406,231 | pulsera frejya personalizada para niñ s | 1 | 1 | colombia/products/1925093/1757808041LOGO FREYJA NEGATIVO.jpg |
| 1,291 | 408,205 | on2 clou priv | 1 | 1 | a/products/1944500/6b7a5c60-d228-46d3-90b1-5db34c7732a0.jpeg |
| 1,408 | 390,201 | gafas + estuche sku 90 | 1 | 1 | front.net/colombia/products/1636475/1785283221logoLG2025.png |
| 1,462 | 376,484 | ultima cena 11 | 1 | 1 | net/colombia/products/845997/1776980273MEDIDAD 5 PIEZAS.jpeg |
| 1,465 | 377,027 | animales de la finca 03 | 1 | 1 | net/colombia/products/848438/1777494624MEDIDAD 5 PIEZAS.jpeg |
| 1,466 | 377,048 | infantil religioso 18 | 2 | 2 | t/colombia/products/848520/1777413352FOTO CAJA 5 PIEZAS.jpeg |
| 2,111 | 395,843 | kit antipelos | 1 | 1 | .cloudfront.net/colombia/products/1756602/1761326420LOGO.jpg |
| 2,281 | 419,235 | kit aceite + filtros hibari crypton 115 | 1 | 1 | hs2.cloudfront.net/colombia/products/2087842/17714395138.jpg |
| 2,350 | 405,232 | restaurador marmol y granito x2 corato | 1 | 1 | lombia/products/1914424/1756841433Diseño sin título (18).png |
| 2,704 | 369,935 | ariana grande cloud | 1 | 1 | 78412/1698872306WhatsApp Image 2023-10-05 at 1.18.45 AM.jpeg |
| 2,739 | 369,936 | ariana grandre thank u next | 1 | 1 | 78422/1698872446WhatsApp Image 2023-10-05 at 1.18.45 AM.jpeg |
| 2,879 | 369,245 | christian dior miss dior | 1 | 1 | 44525/1697566027WhatsApp Image 2023-10-05 at 1.18.45 AM.jpeg |
| 2,880 | 369,257 | carolina herrera 212 heroes men | 1 | 1 | 44839/1697569365WhatsApp Image 2023-10-05 at 1.18.45 AM.jpeg |
| 2,881 | 369,790 | louis viutton california dream | 1 | 1 | 70065/1698612468WhatsApp Image 2023-10-05 at 1.18.45 AM.jpeg |

_Tiempo: 67 s._
