# Explorador por saturación en `cv2.7`

Generado por `scripts/explorer_report.py --build cv2.7 --min-margin 20000 --sample 10` el 2026-09-27T23:23:48-05:00 (solo lectura; `mse_dev`). Versión: `sat-v1` (114,302 clústeres).

## 1. Productos por «≤ m proveedores»

| m | en la vista | entregables | … con ganancia ≥ 20,000 | entregables k=1 | k=2 | k=3 | k=4 | nuevos en m (entregables) | P(S ≤ m) media de la vista |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 34,144 | 15,730 | 12,614 | 15,730 | 0 | 0 | 0 | 15,730 | 0.900 |
| 2 | 49,802 | 22,710 | 18,194 | 22,710 | 0 | 0 | 0 | 6,980 | 0.945 |
| 3 | 56,567 | 26,166 | 20,896 | 25,497 | 669 | 0 | 0 | 3,456 | 0.961 |
| 4 | 61,303 | 28,510 | 22,745 | 27,551 | 959 | 0 | 0 | 2,344 | 0.970 |

«Entregable» = pasa la compuerta de valor del build (`gate_passed`); la vista 2 es la lista del tester (candidatos v1). «Nuevos en m» = entran con ≤ m pero no con ≤ m − 1.

## 2. P(S ≤ m) media por k observado (todos los clústeres con explorador)

| k | clústeres | P(S≤1) | P(S≤2) | P(S≤3) | P(S≤4) | con P(S≤4) ≥ 0.8 | en alguna vista | origen de P |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 95,281 | 0.570 | 0.647 | 0.710 | 0.751 | 60,039 | 59,729 | breakdown, reloaded, upper_bound |
| 2 | 13,632 | 0.041 | 0.107 | 0.189 | 0.248 | 1,576 | 1,574 | breakdown, reloaded, upper_bound |
| 3 | 3,838 | 0.001 | 0.002 | 0.022 | 0.049 | 0 | 0 | breakdown, upper_bound |
| 4 | 1,551 | 0.000 | 0.000 | 0.001 | 0.008 | 0 | 0 | breakdown, upper_bound |

Las filas `upper_bound` guardan una cota superior (unidades pendientes truncadas, §14.3): la media de P(S ≤ m) de esas filas está sesgada hacia arriba y no entran en ninguna vista salvo la 2.

## 3. Muestra por m: lo que añade cada chip

Entregables con `sat_view_m = m` y ganancia ≥ 20,000 COP, en el orden de la vista m (puntaje, luego P(S ≤ m), luego `cluster_id`). Para m = 1 es la cabeza de la vista.

### m = 1

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 473323 | reloj kairos dama pulso en acero | 1 | 1–2 | 0.908 | 2.5301 | 97,580 | 225,000 | 127,420 | 57 % | 0 | sí |
| 2 | 476360 | reloj reward metal cronografo | 1 | 1–2 | 0.908 | 2.5301 | 90,000 | 180,000 | 90,000 | 50 % | 0 | sí |
| 3 | 477334 | dispensador papel dropi cup | 1 | 1–2 | 0.908 | 2.5301 | 40,000 | 200,000 | 160,000 | 80 % | 0 | sí |
| 4 | 479058 | k5 reloj matrix + linterna y multiherram | 1 | 1–2 | 0.908 | 2.5301 | 58,000 | 139,900 | 81,900 | 59 % | 0 | sí |
| 5 | 479296 | smarth g force | 1 | 1–2 | 0.908 | 2.5301 | 190,000 | 280,000 | 90,000 | 32 % | 0 | sí |
| 6 | 482409 | bolso waterproof niños | 1 | 1–2 | 0.908 | 2.5301 | 60,000 | 210,000 | 150,000 | 71 % | 1 | sí |
| 7 | 488816 | bolso para dama 20241 | 1 | 1–2 | 0.908 | 2.5301 | 67,000 | 150,000 | 83,000 | 55 % | 0 | sí |
| 8 | 490238 | 2 combo reloj + perfume | 1 | 1–2 | 0.908 | 2.5301 | 105,000 | 230,000 | 125,000 | 54 % | 0 | sí |
| 9 | 501494 | camilla masaje profesional plegable | 1 | 1–2 | 0.908 | 2.5301 | 359,900 | 600,000 | 240,100 | 40 % | 0 | sí |
| 10 | 506135 | sabana bambú 400 hilos gris oscuro | 1 | 1–2 | 0.908 | 2.5301 | 175,430 | 303,900 | 128,470 | 38 % | 0 | sí |

### m = 2

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 475806 | reloj joefox rin giratorio | 1 | 1–3 | 0.935 | 2.5301 | 75,000 | 159,900 | 84,900 | 53 % | 0 | sí |
| 2 | 532868 | billetera cuero castell trama | 1 | 1–3 | 0.935 | 2.5301 | 38,000 | 135,600 | 97,600 | 72 % | 0 | sí |
| 3 | 537980 | calzado mocasín confort titanium slip-on | 1 | 1–3 | 0.934 | 2.5301 | 65,000 | 150,000 | 85,000 | 57 % | 0 | sí |
| 4 | 484078 | reloj g force automatic new model style | 1 | 1–3 | 0.933 | 2.5301 | 170,000 | 250,000 | 80,000 | 32 % | 0 | sí |
| 5 | 512015 | chaqueta beisbolera california | 1 | 1–3 | 0.933 | 2.5301 | 95,500 | 180,000 | 84,500 | 47 % | 0 | sí |
| 6 | 475822 | reloj joefox bambu cuero estuch | 1 | 1–3 | 0.930 | 2.5301 | 55,000 | 170,000 | 115,000 | 68 % | 0 | sí |
| 7 | 491062 | calzado zapato ortopédico versalles | 1 | 1–3 | 0.927 | 2.5301 | 64,900 | 640,900 | 576,000 | 90 % | 0 | sí |
| 8 | 532890 | silla de comedor gongga tapizada | 1 | 1–3 | 0.916 | 2.5301 | 90,000 | 180,000 | 90,000 | 50 % | 0 | sí |
| 9 | 467117 | carpa doble armable piscina niñas | 1 | 1–3 | 0.909 | 2.5301 | 125,000 | 341,800 | 216,800 | 63 % | 0 | sí |
| 10 | 495670 | cepillo de dientes eléctrico sónico | 1 | 1–3 | 0.909 | 2.5301 | 200,000 | 290,000 | 90,000 | 31 % | 0 | sí |

### m = 3

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 474976 | asador tipo barril pequeño en acero inox | 1 | 1–4 | 0.908 | 2.5301 | 500,000 | 625,000 | 125,000 | 20 % | 0 | no |
| 2 | 526143 | reloj y air pods d21 | 1 | 1–4 | 0.922 | 2.5201 | 97,500 | 195,000 | 97,500 | 50 % | 0 | no |
| 3 | 534691 | soldado cascanueces inflable navideño | 1 | 1–4 | 0.913 | 2.5201 | 165,000 | 280,000 | 115,000 | 41 % | 0 | no |
| 4 | 491759 | tp-link router gigabit wifi 6 dual | 1 | 1–4 | 0.906 | 2.5201 | 400,000 | 800,000 | 400,000 | 50 % | 0 | no |
| 5 | 524877 | bolsa 01 gummies vi king potencializador | 1 | 1–4 | 0.922 | 2.5101 | 80,000 | 160,000 | 80,000 | 50 % | 0 | no |
| 6 | 547320 | soplador de espalda a gasolina globalmeq | 1 | 1–4 | 0.913 | 2.5101 | 650,000 | 866,000 | 216,000 | 25 % | 0 | no |
| 7 | 483295 | peluche de panda | 1 | 1–4 | 0.907 | 2.5101 | 295,000 | 375,000 | 80,000 | 21 % | 0 | no |
| 8 | 549959 | dólar azul-morado | 1 | 1–4 | 0.907 | 2.5101 | 70,000 | 179,000 | 109,000 | 61 % | 0 | no |
| 9 | 559671 | berberine s x1 + obsequio sobre colageno | 1 | 1–4 | 0.905 | 2.5101 | 63,500 | 149,900 | 86,400 | 58 % | 1 | no |
| 10 | 569077 | parlante original nia 8 micrófono | 1 | 1–4 | 0.904 | 2.5101 | 190,000 | 280,000 | 90,000 | 32 % | 0 | no |

### m = 4

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 538403 | sandalia belevita | 2 | 1–5 | 0.903 | 2.5301 | 54,000 | 139,900 | 84,900 | 61 % | 1 | no |
| 2 | 535541 | creatine for men old school x3 und | 1 | 1–5 | 0.901 | 2.5101 | 84,000 | 200,000 | 116,000 | 58 % | 0 | no |
| 3 | 526303 | buzo moto ktm estampado | 2 | 1–5 | 0.905 | 2.4401 | 70,000 | 115,000 | 45,000 | 39 % | 0 | no |
| 4 | 466770 | lipoblue boost | 2 | 2–5 | 0.903 | 2.4301 | 62,500 | 139,950 | 77,450 | 55 % | 0 | no |
| 5 | 526285 | buzo cuello alto moto ktm estampado | 2 | 1–5 | 0.906 | 2.4301 | 75,000 | 125,000 | 50,000 | 40 % | 0 | no |
| 6 | 474323 | elefante blanco x 7 decoración galata | 2 | 1–5 | 0.902 | 2.4301 | 137,450 | 181,200 | 43,750 | 27 % | 0 | no |
| 7 | 473434 | aquabus portátil | 2 | 2–5 | 0.909 | 2.4301 | 26,450 | 85,900 | 59,450 | 70 % | 1 | no |
| 8 | 483958 | cojín de lactancia | 2 | 1–5 | 0.913 | 2.4201 | 80,000 | 149,500 | 69,500 | 45 % | 0 | no |
| 9 | 516301 | modelo anatómico | 2 | 1–5 | 0.912 | 2.4201 | 29,000 | 84,450 | 55,450 | 66 % | 0 | no |
| 10 | 505665 | vestido de baño dos piezas | 2 | 1–5 | 0.906 | 2.4201 | 29,500 | 80,900 | 51,400 | 64 % | 0 | no |

## 4. Entregables con 2, 3 y 4 proveedores vistos (vista 4)

### k = 2

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 527482 | chaqueta beisbolera ocklajoma | 2 | 1–4 | 0.955 | 3.5301 | 90,750 | 175,000 | 84,250 | 48 % | 0 | no |
| 2 | 506726 | gummies vi king gomas vigorizantes | 2 | 1–4 | 0.955 | 3.5201 | 77,500 | 270,000 | 192,500 | 70 % | 0 | no |
| 3 | 481001 | combo bateria brass y destilado nacional | 2 | 1–4 | 0.955 | 3.5101 | 57,500 | 534,500 | 477,000 | 58 % | 0 | no |
| 4 | 549848 | dólar dorado monopoly | 2 | 1–4 | 0.955 | 3.5101 | 70,000 | 179,000 | 109,000 | 61 % | 0 | no |
| 5 | 549849 | dólar carol g | 2 | 1–4 | 0.955 | 3.5101 | 70,000 | 179,000 | 109,000 | 61 % | 0 | no |
| 6 | 549852 | dólar negro verde 1 | 2 | 1–4 | 0.955 | 3.5101 | 70,000 | 179,000 | 109,000 | 61 % | 0 | no |
| 7 | 474462 | alfombra tipo persa nueva coleccion | 2 | 1–4 | 0.955 | 3.4401 | 77,400 | 144,900 | 67,500 | 46 % | 0 | no |
| 8 | 527766 | bolso coquette tahima | 2 | 1–4 | 0.955 | 3.4401 | 62,000 | 120,000 | 58,000 | 48 % | 0 | no |
| 9 | 539667 | buzo cuello alto camiones caterpillar bo | 2 | 1–4 | 0.955 | 3.4401 | 78,000 | 130,000 | 52,000 | 40 % | 0 | no |
| 10 | 526495 | buzo cuello alto moto dominar estampado | 2 | 1–4 | 0.955 | 3.4401 | 75,000 | 125,000 | 50,000 | 40 % | 0 | no |

### k = 3

Ninguno: ningún clúster con k = 3 alcanza P(S ≤ 4) suficiente para la vista 4.

### k = 4

Ninguno: ningún clúster con k = 4 alcanza P(S ≤ 4) suficiente para la vista 4.

