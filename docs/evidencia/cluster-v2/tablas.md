# Tablas de clustering v2 — `cv2.1-nj` (sin juez) y `cv2.1` (con juez)

Generado por `py scripts/cluster_v2_report.py` sobre `mse_dev`. No editar a mano.

## 1. Bandas sobre los pares entre proveedores

Pares en `pair_decisions` del build `cv2.1-nj`: 746,806 (701,545 entre proveedores, 45,261 del mismo proveedor → banda `SAME_SUPPLIER`).

| banda | motivo | pares | % entre prov. | fused medio | fused mín | fused máx |
|---|---|---|---|---|---|---|
| ACCEPT | VISUAL_TITLE | 4,585 | 0.65 % | 0.883 | 0.817 | 0.966 |
| ACCEPT | VISUAL_HIGH | 2,791 | 0.40 % | 0.834 | 0.596 | 0.982 |
| ACCEPT | TITLE_EXACT | 1,855 | 0.26 % | 0.919 | 0.314 | 1.000 |
| ACCEPT | TEXT_ONLY | 1,246 | 0.18 % | 0.963 | 0.535 | 0.998 |
| ACCEPT | PHASH | 855 | 0.12 % | 0.815 | 0.550 | 0.999 |
| ACCEPT | VISUAL_JACCARD | 28 | 0.00 % | 0.839 | 0.735 | 0.915 |
| GRAY | GRAY_VISUAL | 138,787 | 19.78 % | 0.688 | 0.423 | 0.918 |
| GRAY | GRAY_NO_VISUAL | 20,924 | 2.98 % | 0.792 | 0.066 | 0.950 |
| REJECT | LOW_SIGNAL | 228,485 | 32.57 % | 0.639 | 0.088 | 0.848 |
| REJECT | NO_VISUAL_LOW_TITLE | 190,609 | 27.17 % | 0.673 | -0.028 | 0.867 |
| REJECT | PRICE_GAP | 111,380 | 15.88 % | 0.660 | -0.062 | 0.996 |

| banda | pares | % |
|---|---|---|
| REJECT | 530,474 | 75.62 % |
| GRAY | 159,711 | 22.77 % |
| ACCEPT | 11,360 | 1.62 % |

| banda \ fused | [0.00,0.50) | [0.50,0.60) | [0.60,0.70) | [0.70,0.80) | [0.80,0.85) | [0.85,0.90) | [0.90,0.95) | [0.95,1.01) |
|---|---|---|---|---|---|---|---|---|
| ACCEPT | 17 | 41 | 314 | 1,129 | 1,831 | 3,125 | 2,430 | 2,473 |
| GRAY | 1,747 | 24,968 | 56,574 | 46,634 | 14,834 | 10,836 | 4,118 | 0 |
| REJECT | 49,327 | 97,643 | 155,484 | 192,373 | 28,847 | 6,077 | 643 | 76 |

Cola gris (clase `a` = toca un clúster con ≤ 2 proveedores tras la pasada solo-ACCEPT):

| clase | sin visual | pares grises | fused ≥ 0.85 | fused ≥ 0.80 |
|---|---|---|---|---|
| a | 0 | 130,134 | 3,640 | 14,829 |
| a | 1 | 19,319 | 9,769 | 11,907 |
| b | 0 | 8,653 | 638 | 1,988 |
| b | 1 | 1,605 | 907 | 1,064 |

Cambios de banda en `cv2.1` (caché del juez + juez en vivo):

| banda inicial | banda final | motivo | pares |
|---|---|---|---|
| GRAY | REJECT | JUDGE_DIFFERENT | 78 |
| GRAY | ACCEPT | JUDGE_SAME | 16 |

## 2. Juez en la zona gris (build `cv2.1`)

| modelo | modo | prompt | caché | relación | banda final | pares | confianza media |
|---|---|---|---|---|---|---|---|
| qwen3:8b | text | pj-v2 | 1 | DIFFERENT | GRAY | 83 | 0.878 |
| qwen3:8b | text | pj-v2 | 1 | DIFFERENT_MODEL | REJECT | 78 | 0.827 |
| qwen3:8b | text | pj-v2 | 1 | DIFFERENT_MODEL | GRAY | 42 | 0.660 |
| qwen3:8b | text | pj-v2 | 1 | UNSURE | GRAY | 21 | 0.457 |
| qwen3:8b | text | pj-v2 | 1 | SAME | ACCEPT | 12 | 0.888 |
| qwen3:8b | text | pj-v2 | 1 | VARIANT | ACCEPT | 4 | 0.875 |

| clase | banda final | pares juzgados |
|---|---|---|
| a | ACCEPT | 16 |
| a | GRAY | 146 |
| a | REJECT | 77 |
| b | REJECT | 1 |

Estadísticas de la corrida (resumen JSON):

```json
{
 "cache_rows": 613,
 "cache_applied": {
  "reject": 3,
  "accept": 1
 },
 "cache_trusted_models": [
  "qwen3:8b"
 ],
 "prompt_version": "pj-v2",
 "listwise_prompt_version": "pjl-v1",
 "listwise": false,
 "text_model": "qwen3:8b",
 "live_changes": {
  "accept": 15,
  "weak_different": 124,
  "reject": 75,
  "unsure": 21
 },
 "live_by_class": {
  "a": {
   "accept": 15,
   "gray": 145,
   "reject": 75
  },
  "b": {}
 }
}
{
 "n_batches": 37,
 "n_text_pairs": 235,
 "n_text_listwise_pairs": 0,
 "n_text_single_pairs": 235,
 "n_cached_hits": 0,
 "n_failures": 0,
 "text_call_s": {
  "n": 235,
  "mean": 11.53,
  "p50": 11.51,
  "p90": 12.67
 },
 "text_s_per_pair": {
  "mean": 11.53,
  "p50": 11.51,
  "p90": 12.67
 },
 "relations_text": {
  "SAME": 12,
  "DIFFERENT_MODEL": 117,
  "DIFFERENT": 82,
  "UNSURE": 21,
  "VARIANT": 3
 },
 "stopped": "budget",
 "elapsed_s": 2708.8,
 "errors": []
}
```

## 3. Clústeres PRODUCT

| métrica | `cv2.1-nj` | `cv2.1` |
|---|---|---|
| clústeres PRODUCT | 21,470 | 21,464 |
| singletons | 18,354 | 18,346 |
| clústeres con ≥ 2 miembros | 3,116 | 3,118 |
| clústeres con ≥ 2 proveedores | 2,581 | 2,583 |
| productos en clústeres con ≥ 2 proveedores | 6,329 | 6,337 |
| clústeres con ≥ 3 proveedores | 646 | 649 |
| tamaño máximo | 13 | 13 |
| p99 del tamaño (≥ 2 miembros) | 6.000 | 6.000 |
| máx. proveedores en un clúster | 9 | 9 |
| pureza (clústeres ≥ 2 miembros sin proveedor repetido) | 0.787 | 0.787 |

Histograma de tamaño (listings por clúster PRODUCT):

| build | 1 | 2 | 3 | 4–5 | 6–10 | 11–20 | 21–50 | 51–200 |
|---|---|---|---|---|---|---|---|---|
| `cv2.1-nj` | 18,354 | 2,262 | 582 | 231 | 38 | 3 | 0 | 0 |
| `cv2.1` | 18,346 | 2,261 | 584 | 232 | 38 | 3 | 0 | 0 |

Proveedores distintos activos por clúster:

| build | 1 | 2 | 3–5 | 6–10 | > 10 |
|---|---|---|---|---|---|
| `cv2.1-nj` | 18,889 | 1,935 | 618 | 28 | 0 |
| `cv2.1` | 18,881 | 1,934 | 621 | 28 | 0 |

Tiers (clústeres / listings):

| build | UNIQUE | LOW | MEDIUM | HIGH | SATURATED |
|---|---|---|---|---|---|
| `cv2.1-nj` | 18,889 / 19,575 | 1,935 / 4,046 | 618 / 2,097 | 28 / 186 | 0 / 0 |
| `cv2.1` | 18,881 / 19,567 | 1,934 / 4,044 | 621 / 2,107 | 28 / 186 | 0 / 0 |

Método de unión de las membresías PRODUCT (`cv2.1`):

| join_method | listings |
|---|---|
| SINGLETON | 18,346 |
| AUTO_ACCEPT | 4,047 |
| TITLE_EXACT | 1,712 |
| SAME_SUPPLIER | 1,312 |
| PHASH | 476 |
| JUDGE_TEXT | 11 |

## 4. Ejemplos de clústeres PRODUCT (`cv2.1`, muestra reproducible por md5)

### 4.1 Quince clústeres con ≥ 3 proveedores

- **#131450 «microfono k9 inalambricos solapa 2 en 1»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.913
  - 1825700 · prov. 93908 · $35,000 · microfono k9 · `AUTO_ACCEPT`
  - 1959310 · prov. 200954 · $27,500 · microfono 2en1 de solapa k9 · `AUTO_ACCEPT`
  - 1340804 · prov. 301051 · $30,000 · microfono k9 inalambricos solapa 2 en 1 · `AUTO_ACCEPT`
- **#137498 «pelador automatico frutas verduras giro»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.895
  - 2021305 · prov. 192984 · $43,900 · pelador automatico frutas verduras giro · `AUTO_ACCEPT`
  - 1882181 · prov. 449814 · $48,000 · pelador automático de frutas · `TITLE_EXACT`
  - 2076739 · prov. 553114 · $30,000 · pelador automatico de frutas · `TITLE_EXACT`
- **#136546 «organizador maquillaje espejo luz led bo»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.815
  - 1848975 · prov. 55394 · $70,000 · organizador maquillaje espejo led · `AUTO_ACCEPT`
  - 2028773 · prov. 192984 · $131,900 · organizador maquillaje espejo luz led bo · `AUTO_ACCEPT`
  - 2106409 · prov. 409447 · $54,999 · cosmetiquera profecional con espejo · `PHASH`
- **#125041 «masajeador de pies zo»** — 5 listings, 5 proveedores, tier MEDIUM, coherencia 0.817
  - 237979 · prov. 3803 · $31,000 · tapete masajeador de pies electroestimul · `AUTO_ACCEPT`
  - 2089259 · prov. 35799 · $8,000 · gimnasia pasiva de pies · `PHASH`
  - 250844 · prov. 39271 · $30,000 · masajeador de pies · `AUTO_ACCEPT`
  - 1906768 · prov. 43728 · $23,000 · alfombra de estimulación eléctrica · `AUTO_ACCEPT`
  - 1862734 · prov. 166172 · $16,000 · masajeador de pies zo · `AUTO_ACCEPT`
- **#132120 «ventilador para carro»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.970
  - 1773091 · prov. 116787 · $30,000 · ventilador para carro · `TITLE_EXACT`
  - 1456398 · prov. 121368 · $33,000 · ventilador portatil para carro · `AUTO_ACCEPT`
  - 1554008 · prov. 214237 · $30,000 · ventilador para carro · `TITLE_EXACT`
- **#127968 «organizador para baño 2 niveles inodoro»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.892
  - 1426569 · prov. 15048 · $32,900 · bandeja organizadora de baño de 2 nivele · `PHASH`
  - 1793901 · prov. 58998 · $26,000 · organizador para baño 2 niveles inodoro · `PHASH`
  - 711742 · prov. 111667 · $28,000 · bandeja organizadora baño 2 niveles · `PHASH`
- **#130750 «humidificador nave espacial astronauta»** — 4 listings, 4 proveedores, tier MEDIUM, coherencia 0.966
  - 1662818 · prov. 34004 · $29,900 · humidificador astronauta · `TITLE_EXACT`
  - 1164084 · prov. 152820 · $33,000 · humidificador astronauta · `TITLE_EXACT`
  - 1714073 · prov. 394103 · $35,000 · humidificador astronauta · `TITLE_EXACT`
  - 1684978 · prov. 478151 · $40,000 · humidificador nave espacial astronauta · `AUTO_ACCEPT`
- **#133987 «organizador de zapatos 6 niveles»** — 5 listings, 5 proveedores, tier MEDIUM, coherencia 0.954
  - 2040045 · prov. 13615 · $34,000 · organizador zapatos 6 niveles · `AUTO_ACCEPT`
  - 2100823 · prov. 197931 · $35,000 · organizador de zapatos 6 niveles · `AUTO_ACCEPT`
  - 1685016 · prov. 478151 · $38,000 · organizador de zapatos 6 niveles · `AUTO_ACCEPT`
  - 2164839 · prov. 556357 · $33,500 · organizador de zapatos 6 niveles · `AUTO_ACCEPT`
  - 1963786 · prov. 671538 · $55,000 · organizador de zapatos zapatera 5 nivele · `AUTO_ACCEPT`
- **#130939 «perfume diesel only the brave tattoo men»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.855
  - 1744019 · prov. 23987 · $46,000 · 1 perfume only the brave tattoo diesel · `AUTO_ACCEPT`
  - 1205243 · prov. 38537 · $70,000 · perfume diesel only the brave tattoo men · `AUTO_ACCEPT`
  - 2095511 · prov. 769255 · $50,000 · diesel only tatto · `AUTO_ACCEPT`
- **#126657 «perfume de paco rabanne phantom-3a»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.960
  - 468042 · prov. 97432 · $49,000 · perfume phantom paco rabanne · `AUTO_ACCEPT`
  - 1074627 · prov. 177132 · $70,000 · perfume de paco rabanne phantom-3a · `AUTO_ACCEPT`
  - 1922584 · prov. 645088 · $68,000 · perfume paco rabanne phantom edt · `AUTO_ACCEPT`
- **#129705 «combo teclado y mouse alambric»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.894
  - 946630 · prov. 95718 · $24,800 · combo teclado y mouse inalambrico · `AUTO_ACCEPT`
  - 1974205 · prov. 192984 · $83,900 · combo set teclado mouse alambrico · `AUTO_ACCEPT`
  - 2159888 · prov. 308761 · $27,000 · combo teclado y mouse alambric · `AUTO_ACCEPT`
- **#131525 «audífonos inalámbricos movisun»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.868
  - 1360381 · prov. 116412 · $69,900 · audífonos inalámbricos movisun · `AUTO_ACCEPT`
  - 1654362 · prov. 187148 · $45,000 · audífonos inalámbricos 2da generación · `AUTO_ACCEPT`
  - 1650843 · prov. 437119 · $52,000 · audífonos inalámbricos · `AUTO_ACCEPT`
- **#129923 «organizador de baño 3 niveles pequeño»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.923
  - 999167 · prov. 113849 · $35,000 · organizador de baño 3 niveles pequeño · `AUTO_ACCEPT`
  - 2131692 · prov. 333643 · $28,000 · organizador de baño 3 niveles · `AUTO_ACCEPT`
  - 1965635 · prov. 671538 · $25,000 · repisa organizador de baño multifunción · `AUTO_ACCEPT`
- **#125067 «lámpara eléctrica mata mosquitos y15»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.949
  - 1102569 · prov. 6606 · $13,790 · lámpara eléctrica mata mosquitos y15 · `AUTO_ACCEPT`
  - 241364 · prov. 32016 · $25,000 · lámpara eléctrica mata zancudos mosquito · `TITLE_EXACT`
  - 1892115 · prov. 147195 · $25,450 · lampara electrica mata zancudos mosquito · `TITLE_EXACT`
- **#124361 «patillera geemy 3 en 1 azul ó dorado»** — 3 listings, 3 proveedores, tier MEDIUM, coherencia 0.904
  - 100177 · prov. 16198 · $32,900 · patillera geemy 3 en 1 azul ó dorado · `PHASH`
  - 156706 · prov. 32477 · $33,000 · geemy 3en1 · `AUTO_ACCEPT`
  - 1923311 · prov. 73779 · $31,200 · geemy 3 en 1 595 · `AUTO_ACCEPT`

### 4.2 Diez clústeres con 2 proveedores

- **#132810 «lámpara solar 3 cabezas 192 leds»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.841
  - 1591089 · prov. 215864 · $55,200 · lámpara solar 3 cabezas 192 leds · `AUTO_ACCEPT`
  - 1607242 · prov. 264884 · $22,000 · lampara solar luz cálida 4 bombillos · `AUTO_ACCEPT`
- **#124028 «limpiador facial 5 en 1 mini spa masajea»** — 3 listings, 2 proveedores, tier LOW, coherencia 0.839
  - 48831 · prov. 917 · $10,300 · limpiador facial 5 en 1 mini spa masajea · `AUTO_ACCEPT`
  - 97218 · prov. 917 · $10,300 · mini masajeador limpiador facial 5 en 1 · `SAME_SUPPLIER`
  - 1723537 · prov. 14644 · $14,500 · spa facialmini masajeador eléctrico 5en1 · `AUTO_ACCEPT`
- **#139613 «burbujero astronauta ventilador portatil»** — 2 listings, 2 proveedores, tier LOW, coherencia 1.000
  - 1949284 · prov. 12108 · $47,900 · burbujero astronauta ventilador portatil · `TITLE_EXACT`
  - 1949292 · prov. 44131 · $47,900 · burbujero astronauta ventilador portatil · `TITLE_EXACT`
- **#124705 «corrector postura chaleco entrelazado»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.912
  - 167785 · prov. 29986 · $80,000 · corrector postura · `AUTO_ACCEPT`
  - 1415567 · prov. 231330 · $24,000 · corrector postura chaleco entrelazado · `AUTO_ACCEPT`
- **#124861 «astronauta proyector de galaxias led»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.954
  - 202468 · prov. 6606 · $33,500 · astronauta proyector de estrellas galaxi · `AUTO_ACCEPT`
  - 928742 · prov. 13790 · $41,900 · astronauta proyector de galaxias led · `AUTO_ACCEPT`
- **#134702 «reloj naviforce casual crono homb»** — 3 listings, 2 proveedores, tier LOW, coherencia 1.000
  - 1732833 · prov. 12108 · $183,900 · reloj naviforce casual crono homb · `TITLE_EXACT`
  - 1733390 · prov. 12108 · $183,900 · reloj naviforce casual crono homb · `TITLE_EXACT`
  - 1743312 · prov. 44131 · $175,900 · reloj naviforce casual crono homb · `TITLE_EXACT`
- **#142102 «pijama niño chimuelo»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.976
  - 2027033 · prov. 73965 · $22,000 · pijama niño · `AUTO_ACCEPT`
  - 2121659 · prov. 277112 · $35,000 · pijama niño chimuelo · `AUTO_ACCEPT`
- **#132203 «astronauta proyector de luces lampara»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.934
  - 1665889 · prov. 13790 · $40,000 · astronauta proyector de luces lampara · `AUTO_ACCEPT`
  - 1474479 · prov. 325736 · $125,150 · astronauta proyector de luces galaxia b · `AUTO_ACCEPT`
- **#136254 «manta termica»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.858
  - 1836966 · prov. 35040 · $70,500 · manta termica · `AUTO_ACCEPT`
  - 2051589 · prov. 106098 · $19,000 · tobillera termica vlz · `AUTO_ACCEPT`
- **#125161 «tapón para puerta antipolvo e insectos»** — 2 listings, 2 proveedores, tier LOW, coherencia 0.925
  - 261270 · prov. 20505 · $20,000 · tapón protector bajo puerta anti insecto · `AUTO_ACCEPT`
  - 1033468 · prov. 33580 · $16,000 · tapón para puerta antipolvo e insectos · `AUTO_ACCEPT`

### 4.3 Los 5 clústeres más grandes

- **#134102 «reloj g-force cronografo funciona»** — 13 listings, 2 proveedores, tier LOW, coherencia 1.000
  - 1689700 · prov. 12108 · $135,900 · reloj g-force cronografo funciona · `TITLE_EXACT`
  - 1708974 · prov. 12108 · $79,900 · reloj g-force cronografo funciona · `TITLE_EXACT`
  - 1709315 · prov. 12108 · $79,900 · reloj g-force cronografo funciona · `TITLE_EXACT`
  - 1710136 · prov. 12108 · $135,900 · reloj g-force cronografo funciona · `TITLE_EXACT`
  - … 9 listings más
- **#124942 «lenceria fina sensual y erotica»** — 12 listings, 1 proveedores, tier UNIQUE, coherencia —
  - 215345 · prov. 39296 · $65,000 · lenceria fina sensual y erotica · `SAME_SUPPLIER`
  - 215352 · prov. 39296 · $65,000 · lenceria fina sensual y erotica · `SAME_SUPPLIER`
  - 215741 · prov. 39296 · $65,000 · lenceria fina sensual y erotica · `SAME_SUPPLIER`
  - 216850 · prov. 39296 · $65,000 · lenceria fina sensual y erotica · `SAME_SUPPLIER`
  - … 8 listings más
- **#130134 «reloj niñas digital tapa infantil luces»** — 11 listings, 2 proveedores, tier LOW, coherencia 0.953
  - 1818026 · prov. 12108 · $15,900 · reloj niños digital tapa infantil luces · `TITLE_EXACT`
  - 1818062 · prov. 12108 · $15,900 · reloj niños digital tapa infantil luces · `TITLE_EXACT`
  - 1818094 · prov. 12108 · $15,900 · reloj niños digital tapa infantil luces · `TITLE_EXACT`
  - 1818126 · prov. 12108 · $15,900 · reloj niñas digital tapa infantil luces · `SAME_SUPPLIER`
  - … 7 listings más
- **#124937 «reloj inteligente t500 smart watch 2 und»** — 9 listings, 9 proveedores, tier HIGH, coherencia 0.929
  - 275556 · prov. 13615 · $26,000 · reloj smartwatch t500 · `TITLE_EXACT`
  - 261119 · prov. 15026 · $45,000 · reloj inteligente smartwatch t500 · `AUTO_ACCEPT`
  - 214296 · prov. 32016 · $22,000 · reloj smart watch t500 contesta llamadas · `AUTO_ACCEPT`
  - 1872576 · prov. 39300 · $40,000 · reloj inteligente t500 smart watch 2 und · `AUTO_ACCEPT`
  - … 5 listings más
- **#125172 «masajeador ems smart mini parche estimul»** — 9 listings, 9 proveedores, tier HIGH, coherencia 0.783
  - 1972664 · prov. 3897 · $20,000 · 2 mini parche masajeador x 2 · `PHASH`
  - 273685 · prov. 13615 · $9,000 · mini parche masajeador electrico · `AUTO_ACCEPT`
  - 1183627 · prov. 32318 · $12,000 · mini masajeador portatil recargable · `PHASH`
  - 399406 · prov. 39512 · $6,900 · mini parche masajeador electrico corpora · `AUTO_ACCEPT`
  - … 5 listings más

## 5. Pares donde el juez cambió el resultado (`cv2.1-nj` → `cv2.1`)

Pares grises decididos: 94 (16 ACCEPT, 78 REJECT); en 24 de ellos cambió el tier de alguno de los dos listings.

- **469768 ↔ 1827528** → ACCEPT (juez SAME 0.950, modo text, caché); fused 0.950, visual —, título 0.950
  - A: «perfume lacoste touch of pink mujer» · prov. 97432 · $49,000 — antes: clúster #102450 (1 prov., UNIQUE) → después: #126669 (2 prov., LOW)
  - B: «perfume touch of pink lacoste» · prov. 395593 · $37,000 — antes: clúster #111748 (1 prov., UNIQUE) → después: #126669 (2 prov., LOW)
- **252777 ↔ 321926** → ACCEPT (juez SAME 0.800, modo text, caché); fused 0.950, visual —, título 0.950
  - A: «cepillo quita pelo motas de mascotas» · prov. 3598 · $15,000 — antes: clúster #100898 (1 prov., UNIQUE) → después: #125118 (3 prov., MEDIUM)
  - B: «cepillo para mascota quita pelusa» · prov. 26666 · $22,000 — antes: clúster #101279 (2 prov., LOW) → después: #125118 (3 prov., MEDIUM)
- **219356 ↔ 283705** → ACCEPT (juez SAME 0.800, modo text, caché); fused 0.950, visual —, título 0.950
  - A: «huevo temporizador medidor para cocción» · prov. 8705 · $13,650 — antes: clúster #100742 (2 prov., LOW) → después: #124962 (3 prov., MEDIUM)
  - B: «huevo medidor temporizador de coccion» · prov. 30954 · $10,000 — antes: clúster #101054 (4 prov., MEDIUM) → después: #124962 (3 prov., MEDIUM)
- **1080521 ↔ 1861066** → ACCEPT (juez SAME 0.950, modo text, caché); fused 0.949, visual —, título 0.949
  - A: «organizador de maquillaje 360» · prov. 69989 · $40,000 — antes: clúster #106201 (3 prov., MEDIUM) → después: #130420 (4 prov., MEDIUM)
  - B: «organizador de maquillaje 360 grados» · prov. 302862 · $28,000 — antes: clúster #112589 (1 prov., UNIQUE) → después: #130420 (4 prov., MEDIUM)
- **219356 ↔ 373206** → ACCEPT (juez SAME 0.900, modo text, caché); fused 0.940, visual —, título 0.940
  - A: «huevo temporizador medidor para cocción» · prov. 8705 · $13,650 — antes: clúster #100742 (2 prov., LOW) → después: #124962 (3 prov., MEDIUM)
  - B: «temporizador de huevos» · prov. 73462 · $9,999 — antes: clúster #101054 (4 prov., MEDIUM) → después: #125882 (4 prov., MEDIUM)
- **219356 ↔ 2131582** → ACCEPT (juez SAME 0.800, modo text, caché); fused 0.925, visual —, título 0.925
  - A: «huevo temporizador medidor para cocción» · prov. 8705 · $13,650 — antes: clúster #100742 (2 prov., LOW) → después: #124962 (3 prov., MEDIUM)
  - B: «temporizador huevos cocina» · prov. 553764 · $13,000 — antes: clúster #120144 (1 prov., UNIQUE) → después: #125882 (4 prov., MEDIUM)
- **1861066 ↔ 2056353** → ACCEPT (juez SAME 0.900, modo text, caché); fused 0.924, visual —, título 0.924
  - A: «organizador de maquillaje 360 grados» · prov. 302862 · $28,000 — antes: clúster #112589 (1 prov., UNIQUE) → después: #130420 (4 prov., MEDIUM)
  - B: «organizador de maquillaje giratorio 360» · prov. 566708 · $38,000 — antes: clúster #106201 (3 prov., MEDIUM) → después: #130420 (4 prov., MEDIUM)
- **1627016 ↔ 1889046** → ACCEPT (juez SAME 1.000, modo text, caché); fused 0.899, visual —, título 0.899
  - A: «nad + resveratrol combo» · prov. 281764 · $60,000 — antes: clúster #108850 (2 prov., LOW) → después: #133069 (3 prov., MEDIUM)
  - B: «nad resveratrol combo» · prov. 353696 · $59,000 — antes: clúster #113502 (1 prov., UNIQUE) → después: #133069 (3 prov., MEDIUM)

## 6. Antes / después del juez (`cv2.1-nj` → `cv2.1`)

| antes \ después | UNIQUE | LOW | MEDIUM | HIGH | SATURATED |
|---|---|---|---|---|---|
| UNIQUE | 19,566 | 4 | 5 | 0 | 0 |
| LOW | 1 | 4,039 | 6 | 0 | 0 |
| MEDIUM | 0 | 1 | 2,096 | 0 | 0 |
| HIGH | 0 | 0 | 0 | 186 | 0 |
| SATURATED | 0 | 0 | 0 | 0 | 0 |

Listings cuyo tier cambió: **17** de 25,904.
Clústeres con ≤ 2 proveedores en `cv2.1-nj`: 20,824; de ellos **8** tienen ahora algún listing en un clúster con ≥ 3 proveedores.

- `cv2.1-nj`: clústeres ≤ 2 proveedores 20,824; con `n_suppliers_verified` 0 (de ellos ≤ 2 proveedores: 0).
- `cv2.1`: clústeres ≤ 2 proveedores 20,815; con `n_suppliers_verified` 1 (de ellos ≤ 2 proveedores: 1).

## 7. Casos H-005 (`cv2.1`)

### Muñeco Baby Yoda peluche — patrón `baby yoda`

3 listings de 3 proveedores en 2 clústeres PRODUCT.

| clúster | listings | proveedores | tier | coinciden | títulos |
|---|---|---|---|---|---|
| #141700 | 2 | 2 | LOW | 2 | muñeco baby yoda peluche star wars 30cm |
| #124412 | 1 | 1 | UNIQUE | 1 | star wars the child baby yoda peluche |

### Proyector astronauta — patrón `proyector astronauta|astronauta proyector`

32 listings de 31 proveedores en 12 clústeres PRODUCT.

| clúster | listings | proveedores | tier | coinciden | títulos |
|---|---|---|---|---|---|
| #126849 | 9 | 9 | HIGH | 9 | astronauta proyector; proyector astronauta; proyector astronauta bt con obsequio |
| #128275 | 5 | 5 | MEDIUM | 3 | astronauta proyector de galaxia; proyector astronauta galaxia; proyector astronauta galaxia con discos |
| #129085 | 4 | 4 | MEDIUM | 4 | astronauta proyector bluetooth; proyector astronauta con bluetooth; proyector astronauta parlante bluetooth |
| #128459 | 3 | 3 | MEDIUM | 3 | astronauta proyector parlante y control; proyector astronauta parlante; speaker y proyector astronauta |
| #130874 | 3 | 3 | MEDIUM | 2 | astronauta proyector de estrellas 663-2; astronauta proyector de estrellas gr |
| #133067 | 3 | 3 | MEDIUM | 2 | astronauta proyector bluetooth control; proyector astronauta led bluetooth contr |
| #124861 | 2 | 2 | LOW | 2 | astronauta proyector de estrellas galaxi; astronauta proyector de galaxias led |
| #132203 | 2 | 2 | LOW | 2 | astronauta proyector de luces galaxia b; astronauta proyector de luces lampara |
| #133627 | 2 | 2 | LOW | 2 | lampara astronauta proyector; lampara astronauta proyector de galaxia |
| #125643 | 1 | 1 | UNIQUE | 1 | peluche astronauta proyector de estrella |

### Cepillo secador one step — patrón `one step|one-step`

18 listings de 18 proveedores en 9 clústeres PRODUCT.

| clúster | listings | proveedores | tier | coinciden | títulos |
|---|---|---|---|---|---|
| #124159 | 6 | 6 | HIGH | 6 | cepillo secador one step; cepillo secador one step pro |
| #124458 | 5 | 5 | MEDIUM | 4 | cepillo one step 110v; cepillo secador voluminizador one step; cepillo secador voluminizador one-step; secador cepillo o |
| #136141 | 2 | 2 | LOW | 2 | cepillo 3 en 1 secador one step; cepillo secador one step 3 en 1 |
| #124604 | 1 | 1 | UNIQUE | 1 | one step + mini plancha |
| #125614 | 1 | 1 | UNIQUE | 1 | cepillo alisador one step 3 en 1 |
| #127697 | 1 | 1 | UNIQUE | 1 | cepillo secador lemman one step |
| #133107 | 1 | 1 | UNIQUE | 1 | cepillo secador one step 2336 |
| #134472 | 1 | 1 | UNIQUE | 1 | combo one step + plancha |
| #135190 | 1 | 1 | UNIQUE | 1 | cepillo secador one step control volumen |

### Cámara espía A9 — patrón `espia.*a9|a9.*espia|camara a9|mini camara a9`

7 listings de 7 proveedores en 4 clústeres PRODUCT.

| clúster | listings | proveedores | tier | coinciden | títulos |
|---|---|---|---|---|---|
| #130897 | 4 | 4 | MEDIUM | 4 | camara espia a9 |
| #142756 | 2 | 2 | LOW | 1 | camara espia a9 magnetica seguridad wifi |
| #129594 | 1 | 1 | UNIQUE | 1 | mini camara espia a9 |
| #130756 | 1 | 1 | UNIQUE | 1 | camara a9 mini vision nocturna |

### Audífonos F9 — patrón `audifonos.*f9|f9.*audifonos|aud.fonos.*f9`

11 listings de 11 proveedores en 7 clústeres PRODUCT.

| clúster | listings | proveedores | tier | coinciden | títulos |
|---|---|---|---|---|---|
| #127702 | 5 | 5 | MEDIUM | 2 | audifonos bluetooth f9-5 powerbank; audífonos inalámbricos bluetooth f9 |
| #126590 | 4 | 4 | MEDIUM | 4 | audifonos f9 |
| #127870 | 2 | 2 | LOW | 1 | audifonos f9 con power bank |
| #124357 | 1 | 1 | UNIQUE | 1 | audífonos inalámbricos recargables f9 |
| #132677 | 1 | 1 | UNIQUE | 1 | audifonos bluetooth f9 |
| #134128 | 1 | 1 | UNIQUE | 1 | audífonos inalambricos deportivos f9 |
| #139752 | 1 | 1 | UNIQUE | 1 | audífonos f9 bluetooth deportivos |

## 8. Nivel FAMILY (`cv2.1`)

2,750 familias con 9,394 listings; 45 con `concept_key` real y 46 con `dominio_uso`; 6,866 de 21,464 clústeres PRODUCT tienen `parent`.

| familia | título | dominio | listings | proveedores | clústeres PRODUCT |
|---|---|---|---|---|---|
| 121,876 | camiseta oversize + sudadera 1329861 | — | 28 | 1 | 20 |
| 122,014 | mini ventilador de aire acondicionado | — | 25 | 20 | 20 |
| 121,881 | promo 25 dama x3 | — | 31 | 1 | 19 |
| 121,883 | promo 09 caballero x3 | — | 23 | 1 | 16 |
| 123,220 | negro calzado siomh | — | 21 | 1 | 14 |
| 123,126 | reloj naviforce casual crono homb | — | 27 | 2 | 13 |
| 122,116 | promo 81 caballero x4 | — | 18 | 1 | 12 |
| 121,882 | promo 36 caballero x3 | — | 19 | 2 | 11 |
| 122,570 | muñeca vestido elegante accesorios cabel | — | 12 | 2 | 11 |
| 123,566 | reloj naviforce original analogo | — | 31 | 2 | 9 |

Clústeres PRODUCT por familia: mediana 2, p90 4, máx 20.

## 9. Diagnóstico: componentes conexas del grafo ACCEPT frente al average-linkage (`cv2.1`)

Con las mismas aristas ACCEPT, las componentes conexas darían 1,478 grupos; los tres mayores tienen 215, 100, 91 listings (el average-linkage acota el mayor clúster a 13).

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
| cepillo secador alisador 5 en 1 | 2 |
| plancha alisadora remington aguacate | 2 |
| cepillo masajeador capilar crecimiento | 2 |
| cepillo de limpieza 9 en 1 | 2 |
| cepillo secador 5 en 1 | 2 |

El average-linkage reparte esa componente en 90 clústeres PRODUCT.

