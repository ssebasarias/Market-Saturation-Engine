## 1. Entregables de los candidatos

| versión | entregables | de los candidatos |
|---|---|---|
| `ranking-v2m` (persistido en `cv2.7`) | 22,710 | 45.6 % |
| `ranking-v3` (simulado, D-393) | 20,457 | 41.1 % |
| `ranking-v4` primer diseño (`tipo_baratija` por la mediana del tipo; descartado) | 35,105 | 70.5 % |
| `ranking-v4` (reglas finales de esta rama) | 29,032 | 58.3 % |

Candidatos: 49,802. Con posición conocida (≥ 5 parecidos): 46,919; comparables (además costo ≥ 0.5 × mediana): 37,497; mediana de parecidos 67.

Primer diseño, top-20 (por qué se descartó): costo mediano 8,160 COP; 8 de 20 cuestan < 5,000 COP y 17 de 20 cuestan menos de la mitad que sus parecidos.

| v3 → v4 | clústeres |
|---|---|
| siguen (entregables en ambas) | 14,458 |
| salen (solo v3) | 5,999 |
| entran (solo v4) | 14,574 |

## 2. Motivos de exclusión de `ranking-v4` (candidatos)

| motivo | excluye (con otros) | solo este motivo |
|---|---|---|
| baratija | 14,761 | 7,083 |
| caro_para_su_tipo | 8,553 | 1,203 |
| titulo_generico | 3,781 | 2,442 |
| costo_alto | 3,581 | 523 |
| sin_foto | 1,802 | 958 |
| sin_stock | 4 | 2 |

Candidatos que pasan solo gracias a la dispensa de demanda (rotación ≥ 50) de `baratija`: 80.

Por qué salen los que v3 entregaba (motivo de v4, puede haber varios):

| motivo v4 | de los que salen |
|---|---|
| baratija | 4,932 |
| caro_para_su_tipo | 4,275 |
| costo_alto | 1,270 |

Por qué v3 excluía a los que entran (motivo de v3, puede haber varios):

| motivo v3 | de los que entran |
|---|---|
| margen_absoluto_bajo | 11,214 |
| margen_bajo | 5,207 |
| margen_desconocido | 3,201 |

## 3. Muestra de los que entran (20 al azar, semilla 20260928; «nc» = parecidos no comparables)

| clúster | título | costo | sugerido prov. | mediana parecidos (n) | posición | P(S≤2) | rotación | motivo v3 | motivo v4 |
|---|---|---|---|---|---|---|---|---|---|
| 470915 | case ferxxo pare fumese uno | 22,000 | 35,000 | 30,000 (52) | 0.33 | 0.909 | 0 | margen_absoluto_bajo | pasa |
| 470921 | bull max 500 ml | 19,000 | 33,000 | 22,000 (55) | 0.25 | 0.928 | 0 | margen_absoluto_bajo | pasa |
| 479269 | camiseta dama arete | 35,000 | 45,000 | 34,540 (119) | 0.51 | 0.962 | 0 | margen_absoluto_bajo | pasa |
| 498134 | juguete de pajaro interactivo musical mo | 63,900 | 79,900 | 34,000 (119) | 0.91 | 0.948 | 0 | margen_absoluto_bajo | pasa |
| 500789 | soldaforte paternit 1/16 | 21,500 | 23,650 | 84,000 (30) | 0.00 nc | 0.978 | 0 | margen_bajo, margen_absoluto_bajo | pasa |
| 514137 | ichigo 4 spc | 22,000 | 40,000 | 99,700 (2) | — nc | 0.978 | 0 | margen_absoluto_bajo | pasa |
| 523956 | carro de compras expandible con ruedas m | 50,000 | 65,000 | 57,500 (72) | 0.48 | 0.805 | 0 | margen_absoluto_bajo | pasa |
| 526193 | niveladores tipo cuña x 100und 2.0mm | 17,000 | 25,000 | 44,900 (57) | 0.21 nc | 0.978 | 0 | margen_absoluto_bajo | pasa |
| 537603 | libro dios usa lapiz labial karen berg | 16,900 | 25,900 | 20,750 (6) | 0.33 | 0.978 | 0 | margen_absoluto_bajo | pasa |
| 545496 | leggins y top azul bebe talla m | 33,000 | 40,000 | 29,000 (202) | 0.55 | 0.978 | 0 | margen_bajo, margen_absoluto_bajo | pasa |
| 549603 | duo asad elixir y bharara king estuche | 107,000 | 107,000 | 80,000 (41) | 0.76 | 0.902 | 0 | margen_bajo, margen_absoluto_bajo | pasa |
| 556391 | muñeca tienda de unicornio | 32,000 | 35,000 | 33,600 (139) | 0.48 | 0.978 | 0 | margen_bajo, margen_absoluto_bajo | pasa |
| 562600 | canilaner fluralaner | 67,250 | — | 34,250 (50) | 0.80 | 0.978 | 0 | margen_desconocido | pasa |
| 562767 | max calm + vitamina c + obsequio | 35,000 | 50,000 | 25,000 (130) | 0.75 | 0.906 | 0 | margen_absoluto_bajo | pasa |
| 564829 | monokini costillero | 45,000 | — | 47,250 (10) | 0.40 | 0.872 | 0 | margen_desconocido | pasa |
| 568800 | camiseta algodón diseños playeros blan | 18,000 | — | 32,500 (56) | 0.21 | 0.978 | 0 | margen_desconocido | pasa |
| 571145 | enterizo falda formal deisy | 69,000 | — | 56,000 (64) | 0.62 | 0.909 | 0 | margen_desconocido | pasa |
| 571235 | estuche relojero twin door premium | 19,900 | 29,900 | 35,000 (51) | 0.29 | 0.978 | 0 | margen_absoluto_bajo | pasa |
| 573997 | reproductor mp3 bt-66 | 21,000 | 23,000 | 43,050 (30) | 0.20 nc | 0.877 | 0 | margen_bajo, margen_absoluto_bajo | pasa |
| 575431 | melatonina x 100 capsulas gel liq | 29,900 | 29,900 | 30,750 (94) | 0.32 | 0.978 | 0 | margen_bajo, margen_absoluto_bajo | pasa |

## 4. Muestra de los que salen (20 al azar, semilla 20260928)

| clúster | título | costo | sugerido prov. | mediana parecidos (n) | posición | P(S≤2) | rotación | motivo v3 | motivo v4 |
|---|---|---|---|---|---|---|---|---|---|
| 467200 | crema contorno de ojos phoera | 20,450 | 45,900 | 14,000 (108) | 0.70 | 0.978 | 0 | pasa | baratija |
| 467781 | depiladora profesional 2 en 1 lizbella | 66,900 | 93,900 | 28,000 (52) | 0.94 | 0.978 | 0 | pasa | baratija, caro_para_su_tipo |
| 474084 | collar monarca dorado | 89,000 | 150,000 | 22,000 (83) | 0.90 | 0.964 | 0 | pasa | baratija, caro_para_su_tipo |
| 481884 | maletin lv nego odiseño | 170,000 | 230,000 | 46,900 (61) | 1.00 | 0.954 | 0 | pasa | costo_alto, baratija, caro_para_su_tipo |
| 492641 | espectacular crop top perlas | 65,000 | 95,000 | 18,000 (60) | 0.93 | 0.978 | 0 | pasa | baratija, caro_para_su_tipo |
| 499628 | tamagotchi mascota virtual | 89,900 | 119,900 | 19,900 (30) | 1.00 | 0.978 | 0 | pasa | baratija, caro_para_su_tipo |
| 504079 | camiseta advengers navideño | 13,000 | 36,000 | 30,000 (109) | 0.05 nc | 0.978 | 0 | pasa | baratija |
| 505315 | pelador afilador cuchillos multiusos rs | 11,900 | 41,900 | 13,050 (111) | 0.39 | 0.809 | 0 | pasa | baratija |
| 524228 | cinturon levantamiento pesas peso muerto | 88,900 | 118,900 | 33,900 (53) | 0.85 | 0.832 | 0 | pasa | baratija, caro_para_su_tipo |
| 531950 | consola renault captur + canbus negro | 162,000 | 227,000 | 66,000 (55) | 0.82 | 0.978 | 0 | pasa | costo_alto, caro_para_su_tipo |
| 533873 | handpand healthy instrument | 699,000 | 1,000,000 | 29,000 (13) | 1.00 | 0.978 | 0 | pasa | costo_alto, baratija, caro_para_su_tipo |
| 541490 | sérum hidratante | 36,000 | 60,000 | 19,645 (144) | 0.83 | 0.906 | 0 | pasa | baratija |
| 545809 | lapiz grafito no 2 escritura escolar x12 | 9,900 | 39,900 | 15,500 (4) | — nc | 0.964 | 0 | pasa | baratija |
| 549942 | dólar peaky | 70,000 | 179,000 | 21,500 (6) | 0.92 | 0.978 | 0 | pasa | baratija |
| 552469 | 20 semillas de uva isabella | 7,500 | 30,000 | 25,000 (45) | 0.02 nc | 0.978 | 0 | pasa | baratija |
| 560421 | cortadora de baldosa | 110,000 | 160,000 | 39,000 (175) | 0.85 | 0.897 | 0 | pasa | baratija, caro_para_su_tipo |
| 564209 | vamos voyage elixir camara parfums | 159,900 | 290,000 | 55,495 (70) | 0.99 | 0.978 | 0 | pasa | costo_alto, baratija, caro_para_su_tipo |
| 568003 | mug snoopy | 8,000 | 28,000 | 25,000 (59) | 0.02 nc | 0.978 | 0 | pasa | baratija |
| 570387 | par exploradora ultraslim 3 lupas matrix | 150,000 | 195,000 | 65,000 (51) | 0.87 | 0.978 | 0 | pasa | caro_para_su_tipo |
| 571641 | antipinchazos aerosol x 2 und | 39,900 | 89,900 | 19,800 (82) | 0.82 | 0.978 | 0 | pasa | baratija, caro_para_su_tipo |

## 5. Clústeres de alta rotación (H-415: k = 1, rotación ≥ 50) que son candidatos

| versión | entregables |
|---|---|
| v2m | 118 |
| v3 | 130 |
| v4 primer diseño | 315 |
| v4 | 328 |

Candidatos del conjunto: 418.

| motivo v4 (de los excluidos) | clústeres |
|---|---|
| titulo_generico | 40 |
| sin_foto | 40 |
| caro_para_su_tipo | 24 |
| costo_alto | 4 |

Frente a v3: ganan 207, pierden 9.

| clúster | título | costo | mediana parecidos (n) | rotación | motivo v4 |
|---|---|---|---|---|---|
| 566103 | combo neo vital + obsequio | 51,000 | 21,450 (72) | 967 | caro_para_su_tipo |
| 489670 | sec nova plancha rizador dropi cup | 89,000 | 21,000 (150) | 419 | caro_para_su_tipo |
| 521125 | kit moldeador chaleco-aceite-papel osmot | 78,800 | 30,000 (63) | 393 | caro_para_su_tipo |
| 536773 | esterilizador termico alta temperatura | 95,000 | 29,450 (84) | 200 | caro_para_su_tipo |
| 561518 | lencceria lastress | 73,677 | 35,000 (79) | 110 | caro_para_su_tipo |
| 577234 | afilador de motosierra marítimo x2,000 | 45,000 | 13,525 (52) | 55 | caro_para_su_tipo |
| 574853 | spray kiss artifact mint flavor | 25,000 | 12,000 (41) | 54 | caro_para_su_tipo |
| 493444 | láser verde táctico recargable oferta | 70,000 | 23,250 (86) | 50 | caro_para_su_tipo |
| 519094 | capa denim cuero sintético 5403 | 110,000 | 29,720 (52) | 50 | caro_para_su_tipo |

## 6. Sensibilidad (un parámetro a la vez; el resto como en `ranking-v4`)

| umbral | entregables | de alta rotación | con costo < 5,000 |
|---|---|---|---|
| `max_markup` = None | 36,115 | 328 | 1539 |
| `max_markup` = 2.5 | 22,576 | 328 | 12 |
| `max_markup` = 3.2 ← v4 | 29,032 | 328 | 12 |
| `max_markup` = 4 | 31,253 | 328 | 13 |
| `max_markup` = 5 | 33,104 | 328 | 16 |
| `cod_cost_cop` = 15000 | 33,465 | 328 | 17 |
| `cod_cost_cop` = 30500 ← v4 | 29,032 | 328 | 12 |
| `cod_cost_cop` = 65800 | 16,229 | 328 | 12 |
| `comparable_min_ratio` = 0 | 34,457 | 328 | 1436 |
| `comparable_min_ratio` = 0.33 | 30,778 | 328 | 27 |
| `comparable_min_ratio` = 0.5 ← v4 | 29,032 | 328 | 12 |
| `demand_exempt_rotation` = None | 28,952 | 248 | 0 |
| `demand_exempt_rotation` = 50 ← v4 | 29,032 | 328 | 12 |
| `overpriced_ratio` = None | 30,235 | 340 | 12 |
| `overpriced_ratio` = 1.5 | 25,522 | 312 | 12 |
| `overpriced_ratio` = 2 ← v4 | 29,032 | 328 | 12 |
| `overpriced_ratio` = 3 | 30,230 | 335 | 12 |
| `max_cop` = None | 29,555 | 329 | 12 |
| `max_cop` = 90000 | 27,405 | 323 | 12 |
| `max_cop` = 150000 ← v4 | 29,032 | 328 | 12 |
| `max_cop` = 200000 | 29,263 | 328 | 12 |

## 7. Perfil de los entregables

| versión | entregables | costo p10 | costo p50 | costo p90 | sugerido/costo p50 | sugerido > 3.2× | sugerido ≥ 5× | costo < 5,000 | posición comparable < 0.4 | rotación ≥ 1 |
|---|---|---|---|---|---|---|---|---|---|---|
| v3 | 20,457 | 16,000 | 42,800 | 129,000 | 1.87 | 10.5 % | 2.2 % | 0.3 % | 19.3 % | 1.6 % |
| v4 primer diseño | 35,105 | 9,000 | 28,000 | 72,720 | 1.67 | 7.3 % | 1.8 % | 4.0 % | 24.7 % | 2.0 % |
| v4 | 29,032 | 15,000 | 32,000 | 76,500 | 1.65 | 5.4 % | 0.6 % | 0.0 % | 30.1 % | 2.2 % |

Cubeta de posición (1.er decimal del puntaje) de los entregables v4 (3 = neutra: sin parecidos comparables):

| cubeta | entregables |
|---|---|
| 5 | 2,093 |
| 4 | 6,653 |
| 3 | 11,991 |
| 2 | 5,683 |
| 1 | 2,612 |

## 8. Top-20 de `ranking-v4` (orden simulado; desempate como rank_build salvo `product_id` → `cluster_id`)

| # | clúster | título | costo | mediana parecidos (n) | posición | sugerido prov. | P(S≤2) | rotación | puntaje |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 552245 | muñeco volador labubu 619 | 14,000 | 25,000 (58) | 0.12 | 20,000 | 0.9523 | 0 | 3.5401 |
| 2 | 485843 | 938g reloj pulso bestwin metalico hombre | 40,000 | 70,000 (97) | 0.18 | — | 0.9782 | 0 | 3.5401 |
| 3 | 555874 | bolso mano libre multifuncional | 25,000 | 36,000 (115) | 0.18 | — | 0.9782 | 0 | 3.5401 |
| 4 | 472049 | jabón de glicerina natural carbón activo | 8,000 | 15,800 (9) | 0.00 | 45,000 | 0.9617 | 0 | 3.5301 |
| 5 | 525984 | faja para piernas hinchadas vitality | 9,500 | 18,500 (54) | 0.02 | 12,000 | 0.9782 | 285 | 3.5301 |
| 6 | 546920 | brahma urban | 55,000 | 70,000 (31) | 0.03 | — | 0.9782 | 25 | 3.5301 |
| 7 | 532635 | parasol para auto universal anti calor | 12,900 | 25,000 (77) | 0.05 | 25,000 | 0.9782 | 60 | 3.5301 |
| 8 | 526721 | collar flor tulipan colores + cajaregalo | 10,780 | 16,700 (132) | 0.06 | 15,400 | 0.9782 | 0 | 3.5301 |
| 9 | 499068 | proyector de estrellas astronauta led | 26,500 | 42,000 (97) | 0.06 | 60,000 | 0.9572 | 41 | 3.5301 |
| 10 | 575914 | tenis para mujer casual comfort | 48,900 | 65,000 (105) | 0.07 | — | 0.9670 | 0 | 3.5301 |
| 11 | 486036 | protector manija drops | 9,900 | 13,500 (13) | 0.08 | 60,000 | 0.9525 | 0 | 3.5301 |
| 12 | 513517 | tenis mujer plateado vfyn alpargata | 54,900 | 64,900 (110) | 0.08 | 74,900 | 0.9782 | 0 | 3.5301 |
| 13 | 550429 | camiseta infantil vestidora | 15,000 | 30,000 (131) | 0.09 | 35,000 | 0.9782 | 0 | 3.5301 |
| 14 | 483314 | producto nuevo kit de reloj master | 17,500 | 32,900 (102) | 0.09 | 79,900 | 0.9782 | 0 | 3.5301 |
| 15 | 565169 | lokal big jeans | 54,000 | 65,000 (181) | 0.10 | — | 0.9640 | 529 | 3.5301 |
| 16 | 473631 | shampoo bco color osc + rinse keratina 250 | 21,000 | 34,600 (65) | 0.10 | 54,900 | 0.9782 | 0 | 3.5301 |
| 17 | 507267 | cartuchera moshila universitaria estampa | 30,842 | 32,000 (9) | 0.11 | 50,842 | 0.9782 | 0 | 3.5301 |
| 18 | 569884 | biblia letra 11 juda compacta | 50,000 | 84,000 (105) | 0.11 | — | 0.9782 | 5 | 3.5301 |
| 19 | 523213 | sleeping single mascotas m | 23,500 | 39,000 (26) | 0.12 | 55,000 | 0.9782 | 0 | 3.5301 |
| 20 | 567698 | boyol pap d-sport | 35,000 | 65,000 (51) | 0.12 | — | 0.9782 | 0 | 3.5301 |

