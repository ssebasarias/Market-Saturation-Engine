# Tablas de clustering v2 — `cv2.1` (juez desde caché, sin scorer) y `cv2.2` (juez desde caché + scorer ps1)

Generado por `py scripts/cluster_v2_report.py` sobre `mse_dev`. No editar a mano.

## 1. Bandas sobre los pares entre proveedores

Pares en `pair_decisions` del build `cv2.1`: 746,806 (701,545 entre proveedores, 45,261 del mismo proveedor → banda `SAME_SUPPLIER`).

| banda | motivo | pares | % entre prov. | fused medio | fused mín | fused máx |
|---|---|---|---|---|---|---|
| ACCEPT | VISUAL_TITLE | 4,585 | 0.65 % | 0.883 | 0.817 | 0.966 |
| ACCEPT | VISUAL_HIGH | 2,791 | 0.40 % | 0.834 | 0.596 | 0.982 |
| ACCEPT | TITLE_EXACT | 1,855 | 0.26 % | 0.919 | 0.314 | 1.000 |
| ACCEPT | TEXT_ONLY | 1,246 | 0.18 % | 0.963 | 0.535 | 0.998 |
| ACCEPT | PHASH | 855 | 0.12 % | 0.815 | 0.550 | 0.999 |
| ACCEPT | VISUAL_JACCARD | 28 | 0.00 % | 0.839 | 0.735 | 0.915 |
| ACCEPT | JUDGE_SAME | 16 | 0.00 % | 0.914 | 0.793 | 0.950 |
| GRAY | GRAY_VISUAL | 138,739 | 19.78 % | 0.688 | 0.423 | 0.918 |
| GRAY | GRAY_NO_VISUAL | 20,732 | 2.96 % | 0.790 | 0.066 | 0.950 |
| GRAY | JUDGE_WEAK_DIFFERENT | 125 | 0.02 % | 0.890 | 0.615 | 0.950 |
| GRAY | JUDGE_UNSURE | 21 | 0.00 % | 0.901 | 0.735 | 0.950 |
| REJECT | LOW_SIGNAL | 228,485 | 32.57 % | 0.639 | 0.088 | 0.848 |
| REJECT | NO_VISUAL_LOW_TITLE | 190,609 | 27.17 % | 0.673 | -0.028 | 0.867 |
| REJECT | PRICE_GAP | 111,380 | 15.88 % | 0.660 | -0.062 | 0.996 |
| REJECT | JUDGE_DIFFERENT | 78 | 0.01 % | 0.895 | 0.726 | 0.950 |

| banda | pares | % |
|---|---|---|
| REJECT | 530,552 | 75.63 % |
| GRAY | 159,617 | 22.75 % |
| ACCEPT | 11,376 | 1.62 % |

| banda \ fused | [0.00,0.50) | [0.50,0.60) | [0.60,0.70) | [0.70,0.80) | [0.80,0.85) | [0.85,0.90) | [0.90,0.95) | [0.95,1.01) |
|---|---|---|---|---|---|---|---|---|
| ACCEPT | 17 | 41 | 314 | 1,130 | 1,831 | 3,130 | 2,440 | 2,473 |
| GRAY | 1,747 | 24,968 | 56,574 | 46,627 | 14,827 | 10,806 | 4,068 | 0 |
| REJECT | 49,327 | 97,643 | 155,484 | 192,379 | 28,854 | 6,102 | 683 | 76 |

Cola gris (clase `a` = toca un clúster con ≤ 2 proveedores tras la pasada solo-ACCEPT):

| clase | sin visual | pares grises | fused ≥ 0.85 | fused ≥ 0.80 |
|---|---|---|---|---|
| a | 0 | 130,114 | 3,634 | 14,816 |
| a | 1 | 19,246 | 9,696 | 11,834 |
| b | 0 | 8,652 | 637 | 1,987 |
| b | 1 | 1,605 | 907 | 1,064 |

Cambios de banda en `cv2.2` (caché del juez, juez en vivo y scorer calibrado `SCORER_*`):

| banda inicial | banda final | motivo | pares |
|---|---|---|---|
| GRAY | REJECT | SCORER_REJECT | 84,882 |
| GRAY | ACCEPT | SCORER_ACCEPT | 133 |
| GRAY | REJECT | JUDGE_DIFFERENT | 78 |
| GRAY | ACCEPT | JUDGE_SAME | 16 |

## 2. Juez en la zona gris (build `cv2.2`)

| modelo | modo | prompt | caché | relación | banda final | pares | confianza media |
|---|---|---|---|---|---|---|---|
| qwen3:8b | text | pj-v2 | 1 | DIFFERENT_MODEL | REJECT | 87 | 0.809 |
| qwen3:8b | text | pj-v2 | 1 | DIFFERENT | GRAY | 46 | 0.847 |
| qwen3:8b | text | pj-v2 | 1 | DIFFERENT | REJECT | 37 | 0.918 |
| qwen3:8b | text | pj-v2 | 1 | DIFFERENT_MODEL | GRAY | 33 | 0.661 |
| qwen3:8b | text | pj-v2 | 1 | UNSURE | GRAY | 18 | 0.456 |
| qwen3:8b | text | pj-v2 | 1 | SAME | ACCEPT | 12 | 0.888 |
| qwen3:8b | text | pj-v2 | 1 | VARIANT | ACCEPT | 4 | 0.875 |
| qwen3:8b | text | pj-v2 | 1 | UNSURE | REJECT | 3 | 0.467 |

| clase | banda final | pares juzgados |
|---|---|---|
| a | ACCEPT | 16 |
| a | GRAY | 97 |
| a | REJECT | 126 |
| b | REJECT | 1 |

Estadísticas de la corrida (resumen JSON):

```json
{
 "cache_rows": 848,
 "cache_applied": {
  "weak_different": 125,
  "reject": 78,
  "accept": 16,
  "unsure": 21
 },
 "cache_trusted_models": [
  "qwen3:8b"
 ],
 "prompt_version": null,
 "listwise_prompt_version": null,
 "listwise": null,
 "text_model": null,
 "live_changes": null,
 "live_by_class": null
}
{
 "n_batches": null,
 "n_text_pairs": null,
 "n_text_listwise_pairs": null,
 "n_text_single_pairs": null,
 "n_cached_hits": null,
 "n_failures": null,
 "text_call_s": null,
 "text_s_per_pair": null,
 "relations_text": null,
 "stopped": null,
 "elapsed_s": null,
 "errors": null
}
```

## 3. Clústeres PRODUCT

| métrica | `cv2.1` | `cv2.2` |
|---|---|---|
| clústeres PRODUCT | 21,464 | 21,436 |
| singletons | 18,346 | 18,293 |
| clústeres con ≥ 2 miembros | 3,118 | 3,143 |
| clústeres con ≥ 2 proveedores | 2,583 | 2,608 |
| productos en clústeres con ≥ 2 proveedores | 6,337 | 6,390 |
| clústeres con ≥ 3 proveedores | 649 | 654 |
| tamaño máximo | 13 | 13 |
| p99 del tamaño (≥ 2 miembros) | 6.000 | 6.000 |
| máx. proveedores en un clúster | 9 | 9 |
| pureza (clústeres ≥ 2 miembros sin proveedor repetido) | 0.787 | 0.789 |

Histograma de tamaño (listings por clúster PRODUCT):

| build | 1 | 2 | 3 | 4–5 | 6–10 | 11–20 | 21–50 | 51–200 |
|---|---|---|---|---|---|---|---|---|
| `cv2.1` | 18,346 | 2,261 | 584 | 232 | 38 | 3 | 0 | 0 |
| `cv2.2` | 18,293 | 2,281 | 590 | 231 | 38 | 3 | 0 | 0 |

Proveedores distintos activos por clúster:

| build | 1 | 2 | 3–5 | 6–10 | > 10 |
|---|---|---|---|---|---|
| `cv2.1` | 18,881 | 1,934 | 621 | 28 | 0 |
| `cv2.2` | 18,828 | 1,954 | 626 | 28 | 0 |

Tiers (clústeres / listings):

| build | UNIQUE | LOW | MEDIUM | HIGH | SATURATED |
|---|---|---|---|---|---|
| `cv2.1` | 18,881 / 19,567 | 1,934 / 4,044 | 621 / 2,107 | 28 / 186 | 0 / 0 |
| `cv2.2` | 18,828 / 19,514 | 1,954 / 4,084 | 626 / 2,120 | 28 / 186 | 0 / 0 |

Método de unión de las membresías PRODUCT (`cv2.2`):

| join_method | listings |
|---|---|
| SINGLETON | 18,293 |
| AUTO_ACCEPT | 4,040 |
| TITLE_EXACT | 1,709 |
| SAME_SUPPLIER | 1,311 |
| PHASH | 479 |
| SCORER | 61 |
| JUDGE_TEXT | 11 |

## 4. Ejemplos de clústeres PRODUCT (`cv2.2`, muestra reproducible por md5)

### 4.1 Quince clústeres con ≥ 3 proveedores

- **#154196 «kit de bandas elasticas de tela px 3 uni»** — 4 listings, 4 proveedores, tier MEDIUM, coherencia 0.871
  - 888718 · prov. 75 · $22,000 · kit bandas de resistencia en tela x 3und · `AUTO_ACCEPT`
  - 1863720 · prov. 43728 · $11,000 · set bandas elasticas · `AUTO_ACCEPT`
  - 1340050 · prov. 174332 · $22,000 · kit bandas de resistencia telas x3 · `AUTO_ACCEPT`
  - 1100760 · prov. 232067 · $13,900 · kit de bandas elasticas de tela px 3 uni · `AUTO_ACCEPT`
- **#151260 «multitoma torre vertical»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.887
  - 1345721 · prov. 45331 · $59,000 · multi toma corriente torre vertical · `AUTO_ACCEPT`
  - 408590 · prov. 76490 · $60,000 · multitoma torre vertical · `AUTO_ACCEPT`
  - 1293994 · prov. 325736 · $105,820 · multitoma corriente torre vertical 8 to · `AUTO_ACCEPT`
- **#152518 «bebedero de mascotas»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.950
  - 1846118 · prov. 21047 · $25,000 · bebedero de mascotas · `AUTO_ACCEPT`
  - 2101481 · prov. 73779 · $21,600 · bebedero de mascota · `TITLE_EXACT`
  - 627364 · prov. 100837 · $8,000 · bebedero de mascota · `TITLE_EXACT`
- **#154177 «kit de pasteleria y decoracion 66 piezas»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.922
  - 886142 · prov. 12510 · $46,000 · kit de pasteleria y decoracion 66 piezas · `AUTO_ACCEPT`
  - 1429677 · prov. 33672 · $40,000 · set de pastelería kit decoración 65 piez · `AUTO_ACCEPT`
  - 1706176 · prov. 373492 · $54,900 · kit de decoración pasteles de 66 piezas · `AUTO_ACCEPT`
- **#166042 «combo belleza con bolso stich sorpresa»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.955
  - 1999503 · prov. 35040 · $69,500 · combo belleza con bolso stich sorpresa · `AUTO_ACCEPT`
  - 1991584 · prov. 215864 · $67,200 · combo belleza con bolso stich · `AUTO_ACCEPT`
  - 1999502 · prov. 298547 · $69,500 · combo belleza con bolso stich sorpresa · `AUTO_ACCEPT`
- **#152880 «rodillera deportiva correas ajustable x1»** — 5 listings, 5 proveedores, tier MEDIUM, coherencia 0.913
  - 681936 · prov. 75 · $13,000 · rodillera ajustable deportiva elastica · `TITLE_EXACT`
  - 1248045 · prov. 22343 · $17,600 · rodilleras elasticas de compresion x2 · `AUTO_ACCEPT`
  - 1608578 · prov. 174332 · $13,000 · rodillera elastica ajustable · `PHASH`
  - 1736280 · prov. 301051 · $10,000 · rodillera deportiva correas ajustable x1 · `PHASH`
  - 1366036 · prov. 322280 · $13,000 · rodillera ajustable deportiva elástica · `TITLE_EXACT`
- **#150244 «espejo maquillaje auto táctil luces led»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.889
  - 1303387 · prov. 917 · $33,000 · espejo maquillaje auto táctil luces led · `AUTO_ACCEPT`
  - 263522 · prov. 30954 · $29,900 · espejo de maquillaje led portátil con ro · `AUTO_ACCEPT`
  - 1577981 · prov. 317816 · $22,000 · espejo de maquillaje con luz led · `AUTO_ACCEPT`
- **#154432 «sandalia agata»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.844
  - 1344076 · prov. 111692 · $58,000 · sandalia agata · `AUTO_ACCEPT`
  - 914650 · prov. 213775 · $67,000 · sandalia tere · `AUTO_ACCEPT`
  - 2089670 · prov. 449035 · $48,000 · sandalia lulu · `AUTO_ACCEPT`
- **#151338 «silla expandible portátil taburet»** — 4 listings, 4 proveedores, tier MEDIUM, coherencia 0.933
  - 414960 · prov. 100349 · $39,000 · silla butaco plegable retractil portatil · `AUTO_ACCEPT`
  - 1835025 · prov. 144205 · $25,000 · silla expandible portátil taburet · `AUTO_ACCEPT`
  - 906278 · prov. 236497 · $37,000 · silla plaglable · `AUTO_ACCEPT`
  - 1221037 · prov. 271415 · $62,000 · silla plegable portatil varios niveles · `AUTO_ACCEPT`
- **#150364 «mesa plegable portavaso»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.880
  - 534983 · prov. 17792 · $45,000 · mesa plegable portavaso · `AUTO_ACCEPT`
  - 288572 · prov. 36054 · $55,000 · mesa laptop portatil computador tablet · `AUTO_ACCEPT`
  - 1425316 · prov. 149203 · $39,500 · mesa plegable portatil · `AUTO_ACCEPT`
- **#152191 «lampara efecto atardecer»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.960
  - 573441 · prov. 276 · $30,000 · lámpara efecto atardecer · `TITLE_EXACT`
  - 1896230 · prov. 317816 · $20,000 · lampara efecto atardecer · `TITLE_EXACT`
  - 2118036 · prov. 365543 · $26,000 · lámpara de atardecer · `AUTO_ACCEPT`
- **#152401 «airpods pro 2»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.978
  - 606960 · prov. 148529 · $62,000 · airpods pro 2 · `TITLE_EXACT`
  - 1009328 · prov. 273492 · $40,500 · airpods pro 2 · `TITLE_EXACT`
  - 1997361 · prov. 501369 · $50,000 · airpods pro 2 · `TITLE_EXACT`
- **#149751 «mini licuadora portatil recargable»** — 5 listings, 5 proveedores, tier MEDIUM, coherencia 0.936
  - 1904751 · prov. 8705 · $30,000 · licuadora portátil recargable usb · `TITLE_EXACT`
  - 163367 · prov. 25608 · $24,000 · licuadora portatil recargable · `TITLE_EXACT`
  - 802284 · prov. 55384 · $19,900 · mini licuadora portatil recargable · `AUTO_ACCEPT`
  - 1744876 · prov. 192984 · $37,900 · licuadora portatil recargable usb · `AUTO_ACCEPT`
  - 1934697 · prov. 624246 · $20,000 · licuadora portatil recargable · `TITLE_EXACT`
- **#158769 «babucha velez»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.768
  - 1922169 · prov. 13691 · $65,000 · mocasine casual urbano · `PHASH`
  - 1735624 · prov. 17099 · $70,000 · velez babucha · `PHASH`
  - 1668303 · prov. 463095 · $68,000 · babucha velez · `PHASH`
- **#152210 «termometro de cocina digital para alimen»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.957
  - 578082 · prov. 39095 · $13,000 · termómetro digital para alimentos cocina · `AUTO_ACCEPT`
  - 602288 · prov. 49927 · $12,000 · termometro de cocina digital para alimen · `AUTO_ACCEPT`
  - 2155425 · prov. 600636 · $12,000 · termómetro digital de cocina · `AUTO_ACCEPT`

### 4.2 Diez clústeres con 2 proveedores

- **#154596 «máquina de algodón de azúcar»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.906
  - 924621 · prov. 172923 · $64,000 · máquina de algodón de azúcar · `TITLE_EXACT`
  - 971592 · prov. 240494 · $55,000 · maquina de algodon de azucar · `TITLE_EXACT`
- **#150242 «perfume 1.1 ch 212 héroes 90 ml»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.921
  - 263121 · prov. 37673 · $50,000 · perfume 1.1 ch 212 héroes 90 ml · `AUTO_ACCEPT`
  - 844583 · prov. 94839 · $52,000 · perfume 212 heroes dama 100 ml 1.1 · `AUTO_ACCEPT`
- **#156679 «juego de 6 brocas escalonada de acero»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.870
  - 1933679 · prov. 2426 · $28,900 · juego de 6 brocas · `AUTO_ACCEPT`
  - 1384039 · prov. 35271 · $35,000 · juego de 6 brocas escalonada de acero · `AUTO_ACCEPT`
- **#163961 «dermaroller 8 en 1 ice rodillo»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.955
  - 1928780 · prov. 36223 · $26,000 · dermaroller 6 en 1 ice rodillo · `AUTO_ACCEPT`
  - 1965630 · prov. 551207 · $47,900 · dermaroller 8 en 1 ice rodillo · `AUTO_ACCEPT`
- **#154036 «intercomunicador bluetooth para casco»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.977
  - 1906721 · prov. 144205 · $45,000 · intercomunicacion bluetooth casco · `AUTO_ACCEPT`
  - 862864 · prov. 169984 · $91,000 · intercomunicador bluetooth para casco · `AUTO_ACCEPT`
- **#149601 «papel antiadherente olla freidora x100u»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.981
  - 217243 · prov. 16198 · $18,000 · papel antiadherente olla freidora x100 · `TITLE_EXACT`
  - 125186 · prov. 24219 · $11,000 · papel antiadherente olla freidora x100u · `TITLE_EXACT`
- **#158442 «shilajit + sachet choco + gummies viking»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.909
  - 1678386 · prov. 322336 · $35,000 · shilajit + sachet choco + gummies viking · `TITLE_EXACT`
  - 1642678 · prov. 434757 · $35,000 · shilajit + sachet choco + gummies viking · `TITLE_EXACT`
- **#153273 «parlante bluetooth azul militar»** — 2 listings, 2 proveedores, tier LOW, coherencia 1.000
  - 748766 · prov. 95718 · $22,000 · parlante bluetooth azul militar · `TITLE_EXACT`
  - 748818 · prov. 178340 · $22,000 · parlante bluetooth azul militar · `TITLE_EXACT`
- **#159170 «reloj g-force cronografo funciona»** — 2 listings, 2 proveedores, tier LOW, coherencia 1.000
  - 1689735 · prov. 12108 · $159,900 · reloj g-force cronografo funciona · `TITLE_EXACT`
  - 1710644 · prov. 44131 · $135,900 · reloj g-force cronografo funciona · `TITLE_EXACT`
- **#169449 «calcitrin gold dropicup»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.837
  - 2133223 · prov. 107843 · $19,500 · calcitrin gold · `AUTO_ACCEPT`
  - 2164883 · prov. 197958 · $15,900 · calcitrin gold dropicup · `AUTO_ACCEPT`

### 4.3 Los 5 clústeres más grandes

- **#159168 «reloj g-force cronografo funciona»** — 13 listings, 2 proveedores, tier LOW, coherencia 1.000
  - 1689700 · prov. 12108 · $135,900 · reloj g-force cronografo funciona · `TITLE_EXACT`
  - 1708974 · prov. 12108 · $79,900 · reloj g-force cronografo funciona · `TITLE_EXACT`
  - 1709315 · prov. 12108 · $79,900 · reloj g-force cronografo funciona · `TITLE_EXACT`
  - 1710136 · prov. 12108 · $135,900 · reloj g-force cronografo funciona · `TITLE_EXACT`
  - … 9 listings más
- **#150016 «lenceria fina sensual y erotica»** — 12 listings, 1 proveedores, tier UNIQUE, coherencia —
  - 215345 · prov. 39296 · $65,000 · lenceria fina sensual y erotica · `SAME_SUPPLIER`
  - 215352 · prov. 39296 · $65,000 · lenceria fina sensual y erotica · `SAME_SUPPLIER`
  - 215741 · prov. 39296 · $65,000 · lenceria fina sensual y erotica · `SAME_SUPPLIER`
  - 216850 · prov. 39296 · $65,000 · lenceria fina sensual y erotica · `SAME_SUPPLIER`
  - … 8 listings más
- **#155205 «reloj niñas digital tapa infantil luces»** — 11 listings, 2 proveedores, tier LOW, coherencia 0.953
  - 1818026 · prov. 12108 · $15,900 · reloj niños digital tapa infantil luces · `TITLE_EXACT`
  - 1818062 · prov. 12108 · $15,900 · reloj niños digital tapa infantil luces · `TITLE_EXACT`
  - 1818094 · prov. 12108 · $15,900 · reloj niños digital tapa infantil luces · `TITLE_EXACT`
  - 1818126 · prov. 12108 · $15,900 · reloj niñas digital tapa infantil luces · `SAME_SUPPLIER`
  - … 7 listings más
- **#150011 «reloj inteligente t500 smart watch 2 und»** — 9 listings, 9 proveedores, tier HIGH, coherencia 0.929
  - 275556 · prov. 13615 · $26,000 · reloj smartwatch t500 · `TITLE_EXACT`
  - 261119 · prov. 15026 · $45,000 · reloj inteligente smartwatch t500 · `AUTO_ACCEPT`
  - 214296 · prov. 32016 · $22,000 · reloj smart watch t500 contesta llamadas · `AUTO_ACCEPT`
  - 1872576 · prov. 39300 · $40,000 · reloj inteligente t500 smart watch 2 und · `AUTO_ACCEPT`
  - … 5 listings más
- **#150246 «masajeador ems smart mini parche estimul»** — 9 listings, 9 proveedores, tier HIGH, coherencia 0.783
  - 1972664 · prov. 3897 · $20,000 · 2 mini parche masajeador x 2 · `PHASH`
  - 273685 · prov. 13615 · $9,000 · mini parche masajeador electrico · `AUTO_ACCEPT`
  - 1183627 · prov. 32318 · $12,000 · mini masajeador portatil recargable · `PHASH`
  - 399406 · prov. 39512 · $6,900 · mini parche masajeador electrico corpora · `AUTO_ACCEPT`
  - … 5 listings más

## 5. Pares donde el juez o el scorer cambió el resultado (`cv2.1` → `cv2.2`)

Pares grises decididos: 85109 (149 ACCEPT, 84960 REJECT); en 1496 de ellos cambió el tier de alguno de los dos listings.

- **681936 ↔ 1736280** → ACCEPT (scorer ps1 p_same 0.9220); fused 0.916, visual 0.950, título 0.866
  - A: «rodillera ajustable deportiva elastica» · prov. 75 · $13,000 — antes: clúster #127808 (4 prov., MEDIUM) → después: #152880 (5 prov., MEDIUM)
  - B: «rodillera deportiva correas ajustable x1» · prov. 301051 · $10,000 — antes: clúster #134792 (1 prov., UNIQUE) → después: #152880 (5 prov., MEDIUM)
- **1493003 ↔ 2010574** → ACCEPT (scorer ps1 p_same 0.9220); fused 0.915, visual 0.949, título 0.864
  - A: «carro loco control remoto giros 360» · prov. 122459 · $38,000 — antes: clúster #132318 (1 prov., UNIQUE) → después: #157388 (2 prov., LOW)
  - B: «carro loco a control remoto» · prov. 478151 · $42,000 — antes: clúster #126884 (2 prov., LOW) → después: #157388 (2 prov., LOW)
- **225892 ↔ 461084** → ACCEPT (scorer ps1 p_same 0.9220); fused 0.913, visual 0.948, título 0.860
  - A: «kit de marcadores de 48 rotuladores» · prov. 13704 · $24,900 — antes: clúster #124998 (2 prov., LOW) → después: #150072 (2 prov., LOW)
  - B: «kit de marcadores doble punta set de 48u» · prov. 4173 · $40,000 — antes: clúster #126621 (1 prov., UNIQUE) → después: #150072 (2 prov., LOW)
- **1868916 ↔ 2111877** → ACCEPT (scorer ps1 p_same 0.9220); fused 0.912, visual 0.950, título 0.855
  - A: «triturador de sal y pimienta x2» · prov. 17053 · $49,000 — antes: clúster #132324 (4 prov., MEDIUM) → después: #162115 (2 prov., LOW)
  - B: «molino eléctrico de sal y pimienta x2» · prov. 74080 · $41,900 — antes: clúster #143851 (1 prov., UNIQUE) → después: #162115 (2 prov., LOW)
- **1759464 ↔ 1907355** → ACCEPT (scorer ps1 p_same 0.9220); fused 0.910, visual 0.946, título 0.855
  - A: «condimentero x4 puestos» · prov. 520562 · $59,500 — antes: clúster #135210 (1 prov., UNIQUE) → después: #160275 (2 prov., LOW)
  - B: «condimentero x4 puestos organizador» · prov. 192984 · $54,900 — antes: clúster #138247 (1 prov., UNIQUE) → después: #160275 (2 prov., LOW)
- **1544359 ↔ 1739300** → ACCEPT (scorer ps1 p_same 0.9220); fused 0.910, visual 0.941, título 0.863
  - A: «creatine iron smart nutrition 100 serv» · prov. 359984 · $100,000 — antes: clúster #132511 (1 prov., UNIQUE) → después: #157580 (2 prov., LOW)
  - B: «ultra pure 100% creatine iron nutrition» · prov. 406837 · $95,000 — antes: clúster #134847 (1 prov., UNIQUE) → después: #157580 (2 prov., LOW)
- **1475399 ↔ 1817327** → ACCEPT (scorer ps1 p_same 0.9220); fused 0.903, visual 0.943, título 0.843
  - A: «cámara seguridad bombillo doble lente e» · prov. 325736 · $99,580 — antes: clúster #132225 (1 prov., UNIQUE) → después: #157296 (2 prov., LOW)
  - B: «camara bombillo tipo foco 1 lente» · prov. 49923 · $40,300 — antes: clúster #127024 (5 prov., MEDIUM) → después: #157296 (2 prov., LOW)
- **2012442 ↔ 2090370** → ACCEPT (scorer ps1 p_same 0.9220); fused 0.901, visual 0.941, título 0.840
  - A: «le beau jean paul gaultier 1.1» · prov. 637846 · $63,000 — antes: clúster #141613 (1 prov., UNIQUE) → después: #166671 (2 prov., LOW)
  - B: «jean paul le beau» · prov. 747646 · $55,000 — antes: clúster #143247 (1 prov., UNIQUE) → después: #166671 (2 prov., LOW)

## 6. Antes / después (`cv2.1` → `cv2.2`)

| antes \ después | UNIQUE | LOW | MEDIUM | HIGH | SATURATED |
|---|---|---|---|---|---|
| UNIQUE | 19,510 | 51 | 6 | 0 | 0 |
| LOW | 4 | 4,029 | 11 | 0 | 0 |
| MEDIUM | 0 | 4 | 2,103 | 0 | 0 |
| HIGH | 0 | 0 | 0 | 186 | 0 |
| SATURATED | 0 | 0 | 0 | 0 | 0 |

Listings cuyo tier cambió: **76** de 25,904.
Clústeres con ≤ 2 proveedores en `cv2.1`: 20,815; de ellos **12** tienen ahora algún listing en un clúster con ≥ 3 proveedores.

- `cv2.1`: clústeres ≤ 2 proveedores 20,815; con `n_suppliers_verified` 1 (de ellos ≤ 2 proveedores: 1).
- `cv2.2`: clústeres ≤ 2 proveedores 20,782; con `n_suppliers_verified` 9 (de ellos ≤ 2 proveedores: 9).

## 7. Casos H-005 (`cv2.2`)

### Muñeco Baby Yoda peluche — patrón `baby yoda`

3 listings de 3 proveedores en 2 clústeres PRODUCT.

| clúster | listings | proveedores | tier | coinciden | títulos |
|---|---|---|---|---|---|
| #166758 | 2 | 2 | LOW | 2 | muñeco baby yoda peluche star wars 30cm |
| #149486 | 1 | 1 | UNIQUE | 1 | star wars the child baby yoda peluche |

### Proyector astronauta — patrón `proyector astronauta|astronauta proyector`

32 listings de 31 proveedores en 12 clústeres PRODUCT.

| clúster | listings | proveedores | tier | coinciden | títulos |
|---|---|---|---|---|---|
| #151922 | 9 | 9 | HIGH | 9 | astronauta proyector; proyector astronauta; proyector astronauta bt con obsequio |
| #153347 | 5 | 5 | MEDIUM | 3 | astronauta proyector de galaxia; proyector astronauta galaxia; proyector astronauta galaxia con discos |
| #154156 | 4 | 4 | MEDIUM | 4 | astronauta proyector bluetooth; proyector astronauta con bluetooth; proyector astronauta parlante bluetooth |
| #153530 | 3 | 3 | MEDIUM | 3 | astronauta proyector parlante y control; proyector astronauta parlante; speaker y proyector astronauta |
| #155945 | 3 | 3 | MEDIUM | 2 | astronauta proyector de estrellas 663-2; astronauta proyector de estrellas gr |
| #158134 | 3 | 3 | MEDIUM | 2 | astronauta proyector bluetooth control; proyector astronauta led bluetooth contr |
| #149935 | 2 | 2 | LOW | 2 | astronauta proyector de estrellas galaxi; astronauta proyector de galaxias led |
| #157274 | 2 | 2 | LOW | 2 | astronauta proyector de luces galaxia b; astronauta proyector de luces lampara |
| #158693 | 2 | 2 | LOW | 2 | lampara astronauta proyector; lampara astronauta proyector de galaxia |
| #150717 | 1 | 1 | UNIQUE | 1 | peluche astronauta proyector de estrella |

### Cepillo secador one step — patrón `one step|one-step`

18 listings de 18 proveedores en 9 clústeres PRODUCT.

| clúster | listings | proveedores | tier | coinciden | títulos |
|---|---|---|---|---|---|
| #149233 | 6 | 6 | HIGH | 6 | cepillo secador one step; cepillo secador one step pro |
| #149532 | 5 | 5 | MEDIUM | 4 | cepillo one step 110v; cepillo secador voluminizador one step; cepillo secador voluminizador one-step; secador cepillo o |
| #161202 | 2 | 2 | LOW | 2 | cepillo 3 en 1 secador one step; cepillo secador one step 3 en 1 |
| #149678 | 1 | 1 | UNIQUE | 1 | one step + mini plancha |
| #150688 | 1 | 1 | UNIQUE | 1 | cepillo alisador one step 3 en 1 |
| #152769 | 1 | 1 | UNIQUE | 1 | cepillo secador lemman one step |
| #158174 | 1 | 1 | UNIQUE | 1 | cepillo secador one step 2336 |
| #159540 | 1 | 1 | UNIQUE | 1 | combo one step + plancha |
| #160255 | 1 | 1 | UNIQUE | 1 | cepillo secador one step control volumen |

### Cámara espía A9 — patrón `espia.*a9|a9.*espia|camara a9|mini camara a9`

7 listings de 7 proveedores en 4 clústeres PRODUCT.

| clúster | listings | proveedores | tier | coinciden | títulos |
|---|---|---|---|---|---|
| #155968 | 4 | 4 | MEDIUM | 4 | camara espia a9 |
| #167811 | 2 | 2 | LOW | 1 | camara espia a9 magnetica seguridad wifi |
| #154665 | 1 | 1 | UNIQUE | 1 | mini camara espia a9 |
| #155827 | 1 | 1 | UNIQUE | 1 | camara a9 mini vision nocturna |

### Audífonos F9 — patrón `audifonos.*f9|f9.*audifonos|aud.fonos.*f9`

11 listings de 11 proveedores en 7 clústeres PRODUCT.

| clúster | listings | proveedores | tier | coinciden | títulos |
|---|---|---|---|---|---|
| #152774 | 5 | 5 | MEDIUM | 2 | audifonos bluetooth f9-5 powerbank; audífonos inalámbricos bluetooth f9 |
| #151664 | 4 | 4 | MEDIUM | 4 | audifonos f9 |
| #152942 | 2 | 2 | LOW | 1 | audifonos f9 con power bank |
| #149431 | 1 | 1 | UNIQUE | 1 | audífonos inalámbricos recargables f9 |
| #157746 | 1 | 1 | UNIQUE | 1 | audifonos bluetooth f9 |
| #159194 | 1 | 1 | UNIQUE | 1 | audífonos inalambricos deportivos f9 |
| #164811 | 1 | 1 | UNIQUE | 1 | audífonos f9 bluetooth deportivos |

## 8. Nivel FAMILY (`cv2.2`)

3,610 familias con 11,429 listings; 39 con `concept_key` real y 1702 con `dominio_uso`; 7,682 de 21,436 clústeres PRODUCT tienen `parent`.

| familia | título | dominio | listings | proveedores | clústeres PRODUCT |
|---|---|---|---|---|---|
| 145,595 | perfume para hombre | belleza_cuidado_personal | 63 | 29 | 23 |
| 146,347 | camiseta oversize + sudadera 1329861 | — | 28 | 1 | 20 |
| 145,511 | audífonos inalámbricos | audio_video | 49 | 45 | 19 |
| 146,354 | promo 25 dama x3 | — | 31 | 1 | 19 |
| 145,594 | perfume para mujer | belleza_cuidado_personal | 39 | 24 | 16 |
| 146,357 | promo 09 caballero x3 | — | 23 | 1 | 16 |
| 148,105 | reloj casual | joyeria_relojes | 32 | 2 | 15 |
| 148,215 | negro calzado siomh | — | 21 | 1 | 14 |
| 146,675 | promo 81 caballero x4 | — | 18 | 1 | 12 |
| 146,355 | promo 36 caballero x3 | — | 19 | 2 | 11 |

Clústeres PRODUCT por familia: mediana 2, p90 3, máx 23.

## 9. Diagnóstico: componentes conexas del grafo ACCEPT frente al average-linkage (`cv2.2`)

Con las mismas aristas ACCEPT, las componentes conexas darían 1,473 grupos; los tres mayores tienen 229, 100, 91 listings (el average-linkage acota el mayor clúster a 13).

Títulos más frecuentes de la componente mayor (lo que las componentes conexas habrían fusionado):

| título | listings |
|---|---|
| cepillo alisador | 7 |
| cepillo secador one step | 5 |
| encrespador pestañas eléctrico | 3 |
| pinza rizador encrespador ondulador curl | 3 |
| cepillo secador aguacate | 3 |
| plancha a vapor para cabello | 2 |
| cepillo secador keratina | 2 |
| secador de cabello nova violeta | 2 |
| plancha alisadora remington aguacate | 2 |
| cepillo masajeador capilar crecimiento | 2 |
| cepillo de limpieza 9 en 1 | 2 |
| cepillo secador 5 en 1 | 2 |

El average-linkage reparte esa componente en 98 clústeres PRODUCT.

