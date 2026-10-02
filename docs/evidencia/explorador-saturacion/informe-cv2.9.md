# Explorador por saturación en `cv2.9`

Generado por `scripts/explorer_report.py --build cv2.9 --min-margin 20000 --sample 10` el 2026-10-02T14:58:51-05:00 (solo lectura; `mse_dev`). Versión: `sat-v1` (140,279 clústeres).

## 1. Productos por «≤ m proveedores»

| m | en la vista | entregables | … con ganancia ≥ 20,000 | entregables k=1 | k=2 | k=3 | k=4 | nuevos en m (entregables) | P(S ≤ m) media de la vista |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 60,350 | 34,524 | 17,303 | 34,524 | 0 | 0 | 0 | 34,524 | 0.956 |
| 2 | 69,948 | 40,441 | 20,294 | 39,923 | 518 | 0 | 0 | 5,917 | 0.972 |
| 3 | 76,793 | 44,854 | 22,452 | 44,014 | 840 | 0 | 0 | 4,413 | 0.977 |
| 4 | 82,125 | 48,410 | 24,218 | 47,169 | 1,186 | 55 | 0 | 3,556 | 0.980 |

«Entregable» = pasa la compuerta de valor del build (`gate_passed`); la vista 2 es la lista del tester (candidatos v1). «Nuevos en m» = entran con ≤ m pero no con ≤ m − 1.

## 2. P(S ≤ m) media por k observado (todos los clústeres con explorador)

| k | clústeres | P(S≤1) | P(S≤2) | P(S≤3) | P(S≤4) | con P(S≤4) ≥ 0.8 | en alguna vista | origen de P |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 121,895 | 0.614 | 0.666 | 0.707 | 0.738 | 80,562 | 80,158 | posterior |
| 2 | 11,857 | 0.059 | 0.138 | 0.194 | 0.238 | 1,882 | 1,880 | posterior |
| 3 | 4,455 | 0.001 | 0.003 | 0.025 | 0.046 | 87 | 87 | posterior |
| 4 | 2,072 | 0.000 | 0.000 | 0.001 | 0.010 | 0 | 0 | posterior |

Las filas `upper_bound` guardan una cota superior (unidades pendientes truncadas, §14.3): la media de P(S ≤ m) de esas filas está sesgada hacia arriba y no entran en ninguna vista salvo la 2.

## 3. Muestra por m: lo que añade cada chip

Entregables con `sat_view_m = m` y ganancia ≥ 20,000 COP, en el orden de la vista m (puntaje, luego P(S ≤ m), luego `cluster_id`). Para m = 1 es la cabeza de la vista.

### m = 1

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 846153 | 135099 base de maquillaje serum 10 | 1 | 1 | 0.986 | 4.5401 | 15,970 | 49,900 | 33,930 | 68 % | 1 | sí |
| 2 | 845033 | tenis mujer plateado vfyn alpargata | 1 | 1 | 0.986 | 4.5301 | 54,900 | 74,900 | 20,000 | 27 % | 0 | sí |
| 3 | 890076 | camiseta infantil vestidora | 1 | 1 | 0.986 | 4.5301 | 15,000 | 35,000 | 20,000 | 57 % | 0 | sí |
| 4 | 802078 | clip magnetico | 1 | 1 | 0.986 | 4.5301 | 9,800 | 45,000 | 35,200 | 78 % | 0 | sí |
| 5 | 795770 | shampoo bco color osc + rinse keratina 250 | 1 | 1 | 0.986 | 4.5301 | 21,000 | 54,900 | 33,900 | 62 % | 0 | sí |
| 6 | 851444 | reloj scottie 2050 sumergible silicona | 1 | 1 | 0.986 | 4.5301 | 32,800 | 102,000 | 69,200 | 68 % | 0 | sí |
| 7 | 869805 | fort plus 1000ml | 1 | 1 | 0.986 | 4.5301 | 23,500 | 50,250 | 26,750 | 53 % | 0 | sí |
| 8 | 856768 | sleeping single mascotas m | 1 | 1 | 0.986 | 4.5301 | 23,500 | 55,000 | 31,500 | 57 % | 0 | sí |
| 9 | 783327 | tapete de silicona para repostería 40x50 | 1 | 1 | 0.986 | 4.5301 | 8,600 | 38,000 | 29,400 | 77 % | 0 | sí |
| 10 | 819914 | gorra de mujer travel hair | 1 | 1 | 0.986 | 4.5301 | 9,900 | 77,700 | 67,800 | 87 % | 0 | sí |

### m = 2

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 906581 | nerve support plus 120 caps herbgreat | 1 | 1–2 | 0.958 | 3.5301 | 18,000 | 60,000 | 42,000 | 70 % | 2 | sí |
| 2 | 809054 | nuevos tenis cartelo caballero | 1 | 1–2 | 0.967 | 3.5201 | 55,900 | 124,900 | 69,000 | 55 % | 0 | sí |
| 3 | 889244 | balaca inalámbrica p9 max | 1 | 1–2 | 0.956 | 3.5201 | 23,900 | 47,000 | 23,100 | 49 % | 0 | sí |
| 4 | 816636 | soplete encendedor flameador giratorio r | 1 | 1–2 | 0.967 | 3.5201 | 11,000 | 42,000 | 31,000 | 74 % | 0 | sí |
| 5 | 872299 | aclarante de kojic serum 10 | 1 | 1–2 | 0.953 | 3.5201 | 13,470 | 33,675 | 20,205 | 60 % | 0 | sí |
| 6 | 816475 | bolso manos libres | 1 | 1–2 | 0.967 | 3.5201 | 15,300 | 42,900 | 27,600 | 64 % | 0 | sí |
| 7 | 810796 | gorra trucker superman | 1 | 1–2 | 0.963 | 3.5101 | 16,750 | 37,999 | 21,249 | 56 % | 0 | sí |
| 8 | 862614 | shilajit goma con sachet fresa | 1 | 1–2 | 0.955 | 3.5101 | 15,000 | 85,000 | 70,000 | 82 % | 2 | sí |
| 9 | 902081 | soporte plama izquierda | 1 | 1–2 | 0.967 | 3.5101 | 12,000 | 35,000 | 23,000 | 66 % | 0 | sí |
| 10 | 857923 | truly aceite real | 1 | 1–2 | 0.967 | 3.5101 | 15,000 | 59,900 | 44,900 | 75 % | 0 | sí |

### m = 3

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 876045 | bichota jarabe | 2 | 1–3 | 0.952 | 3.4101 | 20,000 | 50,000 | 30,000 | 60 % | 0 | no |
| 2 | 877193 | uniforme de futbol borussia dortmund | 1 | 1–3 | 0.951 | 3.3201 | 35,000 | 58,000 | 23,000 | 40 % | 0 | no |
| 3 | 922168 | uro vital world con invima | 1 | 1–3 | 0.951 | 3.3100 | 33,900 | 58,000 | 24,100 | 42 % | 0 | no |
| 4 | 869640 | disfraz enfermera sex tipo body | 1 | 1–3 | 0.952 | 3.3001 | 50,000 | 85,000 | 35,000 | 41 % | 0 | no |
| 5 | 862259 | body halloween paquete x 3 | 2 | 1–4 | 0.945 | 2.5401 | 15,000 | 79,990 | 34,990 | 44 % | 0 | no |
| 6 | 805538 | sueco tejido deysy carriazo | 1 | 1–4 | 0.924 | 2.5301 | 55,400 | 89,900 | 34,500 | 38 % | 0 | no |
| 7 | 870376 | melena de leon 1000ml | 1 | 1–4 | 0.932 | 2.5301 | 23,500 | 55,000 | 31,500 | 57 % | 0 | no |
| 8 | 817935 | botas cartelo hombre cómodas casuales | 1 | 1–4 | 0.903 | 2.5301 | 45,900 | 124,900 | 79,000 | 63 % | 0 | no |
| 9 | 884677 | serenia bebida funcional 600ml | 2 | 1–4 | 0.931 | 2.5301 | 17,900 | 59,400 | 41,500 | 70 % | 0 | no |
| 10 | 814518 | reloj oulm 1167 malla | 1 | 1–4 | 0.910 | 2.5301 | 63,900 | 125,000 | 61,100 | 49 % | 0 | no |

### m = 4

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 851101 | kit x3 crema retardante tiger woods | 2 | 1–4 | 0.950 | 3.5201 | 10,500 | 54,900 | 39,900 | 61 % | 0 | no |
| 2 | 914609 | jarabe potenciador erogan | 2 | 1–4 | 0.950 | 3.4101 | 15,000 | 60,000 | 45,000 | 75 % | 0 | no |
| 3 | 922053 | factor de tranferencia premium 700 gr | 1 | 1–4 | 0.951 | 3.4101 | 34,350 | 89,900 | 55,550 | 62 % | 0 | no |
| 4 | 827429 | dexe champú tinte negro en 5 minutos | 2 | 1–4 | 0.953 | 3.4101 | 15,000 | 45,000 | 30,000 | 67 % | 0 | no |
| 5 | 852416 | diabemac plus diasulin diaform | 1 | 1–4 | 0.953 | 3.4001 | 26,000 | 59,000 | 33,000 | 56 % | 0 | no |
| 6 | 908173 | limador eléctrico | 1 | 1–4 | 0.950 | 3.3200 | 35,000 | 55,000 | 20,000 | 36 % | 0 | no |
| 7 | 841764 | peluche gato lucifer | 1 | 1–4 | 0.956 | 3.3200 | 37,000 | 59,500 | 22,500 | 38 % | 0 | no |
| 8 | 849701 | mujeres que aman demaciado | 1 | 1–4 | 0.950 | 3.3101 | 26,000 | 62,000 | 36,000 | 58 % | 0 | no |
| 9 | 793484 | kit desmanchador de vidrios | 2 | 1–4 | 0.950 | 3.3101 | 19,500 | 66,450 | 46,950 | 71 % | 0 | no |
| 10 | 871140 | castañin x100und plast | 1 | 1–4 | 0.954 | 3.3100 | 27,000 | 89,900 | 62,900 | 70 % | 0 | no |

## 4. Entregables con 2, 3 y 4 proveedores vistos (vista 4)

### k = 2

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 812136 | gfouk limpiador nasal | 2 | 1–3 | 0.998 | 5.5201 | 8,000 | 29,900 | 21,900 | 60 % | 0 | sí |
| 2 | 906405 | cajonera organizadora celda multifunció | 2 | 1–3 | 0.998 | 5.5201 | 19,250 | 52,750 | 33,500 | 51 % | 0 | sí |
| 3 | 885860 | colágeno hidrolizado + resveratrol | 2 | 1–3 | 0.998 | 5.5101 | 17,900 | 58,900 | 41,000 | 70 % | 0 | sí |
| 4 | 927062 | creatina neocell con invima 280gr d p | 2 | 1–3 | 0.998 | 5.5101 | 27,500 | 69,000 | 41,500 | 60 % | 0 | sí |
| 5 | 846922 | biblia de promesas para niños | 2 | 1–3 | 0.998 | 5.5101 | 53,732 | 112,500 | 58,768 | 47 % | 0 | sí |
| 6 | 916423 | 21 vitamins minerals | 2 | 1–3 | 0.998 | 5.5101 | 22,250 | 51,000 | 28,750 | 40 % | 0 | sí |
| 7 | 885851 | resveragreen clorofila + resveratrol | 2 | 1–3 | 0.998 | 5.5101 | 17,900 | 58,900 | 41,000 | 70 % | 0 | sí |
| 8 | 843888 | proteina hipercalorica megamass 1500 gra | 2 | 1–3 | 0.998 | 5.5101 | 35,800 | 67,500 | 31,700 | 47 % | 0 | sí |
| 9 | 885855 | te max te matcha | 2 | 1–3 | 0.998 | 5.5101 | 17,900 | 58,900 | 41,000 | 70 % | 0 | sí |
| 10 | 876049 | jarabe potenciador hammer of thor | 2 | 1–3 | 0.998 | 5.5101 | 16,000 | 60,000 | 44,000 | 73 % | 0 | sí |

### k = 3

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 877168 | klg 180 500ml | 3 | 2–5 | 0.932 | 2.5101 | 15,000 | 45,000 | 30,000 | 67 % | 0 | no |
| 2 | 794987 | impermeable niños metalizados premium | 3 | 2–5 | 0.945 | 2.4201 | 20,000 | 49,000 | 28,900 | 58 % | 0 | no |
| 3 | 825536 | libro encuentra tu persona vitamina | 3 | 2–5 | 0.945 | 2.4101 | 24,900 | 49,900 | 25,000 | 50 % | 0 | no |
| 4 | 908064 | kit bom bom bum + 1 producto sorpresa | 3 | 2–5 | 0.945 | 2.4101 | 30,000 | 50,000 | 20,000 | 40 % | 0 | no |
| 5 | 783090 | cera express x 200ml | 3 | 2–5 | 0.945 | 2.4101 | 16,990 | 45,900 | 27,950 | 61 % | 0 | no |
| 6 | 806220 | adidas end | 3 | 2–5 | 0.921 | 2.3301 | 65,000 | 120,000 | 55,000 | 46 % | 0 | no |
| 7 | 916633 | plato de mickey negro | 3 | 2–5 | 0.945 | 2.3201 | 34,000 | 56,000 | 20,000 | 36 % | 0 | no |
| 8 | 808216 | figura shenlong dragon ball z | 3 | 2–5 | 0.921 | 2.3200 | 44,900 | 80,000 | 25,000 | 31 % | 0 | no |
| 9 | 803935 | air 39 audifonos | 3 | 2–5 | 0.945 | 2.3200 | 35,000 | 75,000 | 40,000 | 53 % | 0 | no |
| 10 | 785310 | spray depilatorio x 60g | 3 | 2–5 | 0.945 | 2.3200 | 18,600 | 49,900 | 35,650 | 69 % | 0 | no |

### k = 4

Ninguno: ningún clúster con k = 4 alcanza P(S ≤ 4) suficiente para la vista 4.

