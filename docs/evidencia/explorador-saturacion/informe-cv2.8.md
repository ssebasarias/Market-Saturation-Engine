# Explorador por saturación en `cv2.8`

Generado por `scripts/explorer_report.py --build cv2.8 --min-margin 20000 --sample 10` el 2026-09-28T10:31:26-05:00 (solo lectura; `mse_dev`). Versión: `sat-v1` (139,919 clústeres).

## 1. Productos por «≤ m proveedores»

| m | en la vista | entregables | … con ganancia ≥ 20,000 | entregables k=1 | k=2 | k=3 | k=4 | nuevos en m (entregables) | P(S ≤ m) media de la vista |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 54,198 | 22,050 | 22,050 | 22,050 | 0 | 0 | 0 | 22,050 | 0.936 |
| 2 | 65,430 | 26,890 | 26,890 | 26,483 | 407 | 0 | 0 | 4,840 | 0.965 |
| 3 | 72,851 | 30,138 | 30,138 | 29,392 | 746 | 0 | 0 | 3,248 | 0.974 |
| 4 | 78,700 | 32,716 | 32,716 | 31,688 | 1,001 | 27 | 0 | 2,578 | 0.979 |

«Entregable» = pasa la compuerta de valor del build (`gate_passed`); la vista 2 es la lista del tester (candidatos v1). «Nuevos en m» = entran con ≤ m pero no con ≤ m − 1.

## 2. P(S ≤ m) media por k observado (todos los clústeres con explorador)

| k | clústeres | P(S≤1) | P(S≤2) | P(S≤3) | P(S≤4) | con P(S≤4) ≥ 0.8 | en alguna vista | origen de P |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 117,386 | 0.578 | 0.649 | 0.696 | 0.731 | 77,086 | 76,721 | posterior |
| 2 | 16,122 | 0.030 | 0.101 | 0.148 | 0.186 | 1,935 | 1,934 | posterior |
| 3 | 4,604 | 0.000 | 0.002 | 0.016 | 0.033 | 45 | 45 | posterior |
| 4 | 1,807 | 0.000 | 0.000 | 0.000 | 0.004 | 0 | 0 | posterior |

Las filas `upper_bound` guardan una cota superior (unidades pendientes truncadas, §14.3): la media de P(S ≤ m) de esas filas está sesgada hacia arriba y no entran en ninguna vista salvo la 2.

## 3. Muestra por m: lo que añade cada chip

Entregables con `sat_view_m = m` y ganancia ≥ 20,000 COP, en el orden de la vista m (puntaje, luego P(S ≤ m), luego `cluster_id`). Para m = 1 es la cabeza de la vista.

### m = 1

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 622147 | reloj kairos dama pulso en acero | 1 | 1 | 0.963 | 3.5301 | 97,580 | 225,000 | 127,420 | 57 % | 0 | sí |
| 2 | 625955 | reloj reward metal cronografo | 1 | 1 | 0.963 | 3.5301 | 90,000 | 180,000 | 90,000 | 50 % | 0 | sí |
| 3 | 627163 | dispensador papel dropi cup | 1 | 1 | 0.963 | 3.5301 | 40,000 | 200,000 | 160,000 | 80 % | 0 | sí |
| 4 | 629302 | k5 reloj matrix + linterna y multiherram | 1 | 1 | 0.963 | 3.5301 | 58,000 | 139,900 | 81,900 | 59 % | 0 | sí |
| 5 | 629603 | smarth g force | 1 | 1 | 0.963 | 3.5301 | 190,000 | 280,000 | 90,000 | 32 % | 0 | sí |
| 6 | 633008 | chaqueta italiana importada | 1 | 1 | 0.963 | 3.5301 | 100,500 | 190,000 | 89,500 | 47 % | 0 | sí |
| 7 | 643093 | 2 combo reloj + perfume | 1 | 1 | 0.963 | 3.5301 | 105,000 | 230,000 | 125,000 | 54 % | 0 | sí |
| 8 | 656761 | camilla masaje profesional plegable | 1 | 1 | 0.963 | 3.5301 | 359,900 | 600,000 | 240,100 | 40 % | 0 | sí |
| 9 | 666892 | semi gaban formal grecia | 1 | 1 | 0.963 | 3.5301 | 103,000 | 185,000 | 82,000 | 44 % | 0 | sí |
| 10 | 669551 | chaqueta beisbolera california | 1 | 1 | 0.963 | 3.5301 | 95,500 | 180,000 | 84,500 | 47 % | 0 | sí |

### m = 2

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 627168 | reloj joefox metalico hombre dig | 1 | 1–2 | 0.956 | 3.5301 | 62,000 | 159,900 | 97,900 | 61 % | 0 | sí |
| 2 | 627198 | reloj joefox metalico hombre dig | 1 | 1–2 | 0.956 | 3.5301 | 62,000 | 159,900 | 97,900 | 61 % | 0 | sí |
| 3 | 647749 | combo cloudy x2 | 1 | 1–2 | 0.956 | 3.5101 | 46,000 | 150,000 | 104,000 | 69 % | 0 | sí |
| 4 | 658365 | set de baño de lujo dorado | 1 | 1–2 | 0.951 | 3.5001 | 763,333 | 962,000 | 198,667 | 21 % | 0 | sí |
| 5 | 702812 | piano con microfono y conexión mp3 | 1 | 1–2 | 0.950 | 3.5001 | 320,000 | 430,000 | 110,000 | 26 % | 0 | sí |
| 6 | 637411 | reloj joefox tablero magico mall | 1 | 1–2 | 0.951 | 3.4301 | 46,500 | 110,000 | 72,000 | 65 % | 0 | sí |
| 7 | 687138 | colección combo vélez dama | 1 | 1–2 | 0.954 | 3.4301 | 119,000 | 190,000 | 71,000 | 37 % | 0 | sí |
| 8 | 637589 | mini motosierra de mano portátil | 1 | 1–2 | 0.956 | 3.4201 | 80,000 | 130,000 | 50,000 | 38 % | 0 | sí |
| 9 | 715261 | combo reloj q9 ultra 2 max | 1 | 1–2 | 0.956 | 3.4201 | 46,500 | 87,000 | 40,500 | 47 % | 0 | sí |
| 10 | 708402 | ginseng duo + roll on set | 1 | 1–2 | 0.956 | 3.4200 | 25,000 | 65,000 | 40,000 | 62 % | 1 | sí |

### m = 3

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 665693 | combo shilajit electric original | 2 | 2–3 | 0.955 | 3.5301 | 40,000 | 120,000 | 80,000 | 67 % | 0 | no |
| 2 | 693917 | chocolatera portátil 4 en 1 eléctrica | 2 | 2–3 | 0.955 | 3.5301 | 165,950 | 259,950 | 94,000 | 34 % | 0 | no |
| 3 | 636276 | piscina de pelotas grande | 2 | 2–3 | 0.955 | 3.5101 | 764,900 | 979,900 | 250,000 | 29 % | 0 | no |
| 4 | 721567 | tablet inteligente para niños | 2 | 1–3 | 0.953 | 3.5101 | 185,724 | 290,800 | 105,076 | 31 % | 0 | no |
| 5 | 689068 | buzo cuello alto carro ferrari bordado | 2 | 1–3 | 0.953 | 3.4301 | 78,000 | 130,000 | 52,000 | 40 % | 0 | no |
| 6 | 686318 | buzo cuello alto moto honda estampado | 2 | 1–3 | 0.953 | 3.4301 | 75,000 | 125,000 | 50,000 | 40 % | 0 | no |
| 7 | 732558 | falda short gris clasica rigida | 2 | 1–3 | 0.953 | 3.4201 | 65,000 | 135,000 | 70,000 | 52 % | 0 | no |
| 8 | 626452 | gafas mont blanc v99 | 2 | 1–3 | 0.951 | 3.4201 | 34,000 | 100,000 | 70,000 | 70 % | 0 | no |
| 9 | 653451 | rlx submariner dorado + aviator negra | 2 | 1–3 | 0.953 | 3.4101 | 82,500 | 142,500 | 60,000 | 42 % | 0 | no |
| 10 | 660577 | guantes de boxeo everlast originales | 2 | 1–3 | 0.953 | 3.4101 | 169,500 | 229,475 | 59,975 | 26 % | 0 | no |

### m = 4

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 674772 | parasol doble tela varilla metalica 2,6 | 1 | 1–5 | 0.910 | 2.5301 | 149,900 | 246,900 | 97,000 | 39 % | 0 | no |
| 2 | 652179 | reloj diesel 4 hours | 1 | 1–5 | 0.923 | 2.5201 | 65,000 | 150,000 | 85,000 | 57 % | 0 | no |
| 3 | 673106 | barra led rgb | 2 | 1–5 | 0.916 | 2.5201 | 85,500 | 171,000 | 85,500 | 50 % | 0 | no |
| 4 | 708597 | x3und fenogreco x60und fitovit | 1 | 2–5 | 0.915 | 2.5201 | 60,500 | 149,900 | 89,400 | 60 % | 0 | no |
| 5 | 644504 | chaqueta urbana | 1 | 1–5 | 0.906 | 2.5201 | 105,000 | 189,000 | 84,000 | 44 % | 0 | no |
| 6 | 687496 | cadena clip oro laminado 18k | 1 | 1–5 | 0.904 | 2.5201 | 96,000 | 180,000 | 84,000 | 47 % | 0 | no |
| 7 | 717597 | enterizo 2 piezas con accesorio | 1 | 1–5 | 0.901 | 2.5201 | 90,000 | 170,000 | 80,000 | 47 % | 0 | no |
| 8 | 663099 | dolce gabbana | 1 | 1–5 | 0.900 | 2.5201 | 100,000 | 180,000 | 80,000 | 44 % | 0 | no |
| 9 | 665711 | shilajit gold panty comestible donas | 2 | 1–5 | 0.934 | 2.5101 | 65,000 | 190,000 | 125,000 | 66 % | 0 | no |
| 10 | 702060 | cabina de sonido sonivox 8 2 | 1 | 1–5 | 0.929 | 2.5101 | 380,000 | 500,000 | 120,000 | 24 % | 0 | no |

## 4. Entregables con 2, 3 y 4 proveedores vistos (vista 4)

### k = 2

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 665693 | combo shilajit electric original | 2 | 2–3 | 0.992 | 5.5301 | 40,000 | 120,000 | 80,000 | 67 % | 0 | no |
| 2 | 693917 | chocolatera portátil 4 en 1 eléctrica | 2 | 2–3 | 0.992 | 5.5301 | 165,950 | 259,950 | 94,000 | 34 % | 0 | no |
| 3 | 663148 | gummies vi king gomas vigorizantes | 2 | 1–3 | 0.994 | 5.5201 | 77,500 | 270,000 | 192,500 | 70 % | 0 | sí |
| 4 | 751211 | peluches con cobijas | 2 | 1–3 | 0.991 | 5.5201 | 65,000 | 140,000 | 80,000 | 57 % | 0 | sí |
| 5 | 631043 | proteina isolate 100% pri-up | 2 | 1–3 | 0.994 | 5.5101 | 119,100 | 208,000 | 88,900 | 43 % | 1 | sí |
| 6 | 631435 | maleta rígida luces led moteros | 2 | 1–3 | 0.994 | 5.5101 | 560,000 | 760,000 | 200,000 | 25 % | 0 | sí |
| 7 | 654660 | hiper strong x 3 lb | 2 | 1–3 | 0.994 | 5.5101 | 61,500 | 150,000 | 88,500 | 59 % | 0 | sí |
| 8 | 661892 | burner stack x360 gr nutraamerica nutr | 2 | 1–3 | 0.994 | 5.5101 | 127,500 | 220,000 | 92,500 | 38 % | 0 | sí |
| 9 | 663809 | oscal 700 gr con invima x2 | 2 | 1–3 | 0.994 | 5.5101 | 60,000 | 150,000 | 90,000 | 60 % | 0 | sí |
| 10 | 715319 | dólar gucci monopoly | 2 | 1–3 | 0.994 | 5.5101 | 70,000 | 179,000 | 109,000 | 61 % | 0 | sí |

### k = 3

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 681779 | nike air max portal racer azul | 3 | 2–5 | 0.910 | 2.4201 | 165,000 | 210,000 | 45,000 | 21 % | 0 | no |
| 2 | 648526 | combo bbl y probioticos | 3 | 2–5 | 0.910 | 2.4101 | 65,000 | 130,000 | 65,000 | 50 % | 0 | no |
| 3 | 711186 | melena de leon greensofg con invima | 3 | 2–5 | 0.910 | 2.4101 | 30,000 | 80,400 | 50,900 | 63 % | 0 | no |
| 4 | 677480 | celulas madre | 3 | 2–5 | 0.910 | 2.4101 | 19,500 | 60,000 | 40,500 | 68 % | 0 | no |
| 5 | 661493 | guantes de boxeo fed 8 y 10oz | 3 | 2–5 | 0.910 | 2.3200 | 115,000 | 140,700 | 30,000 | 24 % | 0 | no |
| 6 | 742053 | plato de mickey negro | 3 | 2–5 | 0.910 | 2.3200 | 34,000 | 56,000 | 20,000 | 36 % | 0 | no |
| 7 | 624431 | libro 50 capsulas de amor propio sara | 3 | 2–5 | 0.910 | 2.3100 | 25,000 | 58,000 | 30,000 | 52 % | 0 | no |
| 8 | 610156 | cera express x 200ml | 3 | 2–5 | 0.910 | 2.3100 | 16,990 | 45,900 | 27,950 | 61 % | 0 | no |
| 9 | 661264 | nitro shock aminoácidos bcaa nit | 3 | 2–5 | 0.910 | 2.3100 | 72,000 | 94,900 | 23,000 | 24 % | 0 | no |
| 10 | 728111 | crema nutritiva colageno ross | 3 | 2–5 | 0.910 | 2.3100 | 10,000 | 69,900 | 59,900 | 78 % | 0 | no |

### k = 4

Ninguno: ningún clúster con k = 4 alcanza P(S ≤ 4) suficiente para la vista 4.

