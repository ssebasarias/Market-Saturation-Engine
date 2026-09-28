# Explorador por saturación en `cv2.8`

Generado por `scripts/explorer_report.py --build cv2.8 --min-margin 20000 --sample 10` el 2026-09-28T14:09:37-05:00 (solo lectura; `mse_dev`). Versión: `sat-v1` (139,919 clústeres).

## 1. Productos por «≤ m proveedores»

| m | en la vista | entregables | … con ganancia ≥ 20,000 | entregables k=1 | k=2 | k=3 | k=4 | nuevos en m (entregables) | P(S ≤ m) media de la vista |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 54,198 | 30,988 | 15,522 | 30,988 | 0 | 0 | 0 | 30,988 | 0.936 |
| 2 | 65,430 | 38,047 | 19,127 | 37,558 | 489 | 0 | 0 | 7,059 | 0.965 |
| 3 | 72,855 | 42,850 | 21,530 | 41,933 | 917 | 0 | 0 | 4,803 | 0.974 |
| 4 | 78,701 | 46,686 | 23,483 | 45,378 | 1,282 | 26 | 0 | 3,836 | 0.979 |

«Entregable» = pasa la compuerta de valor del build (`gate_passed`); la vista 2 es la lista del tester (candidatos v1). «Nuevos en m» = entran con ≤ m pero no con ≤ m − 1.

## 2. P(S ≤ m) media por k observado (todos los clústeres con explorador)

| k | clústeres | P(S≤1) | P(S≤2) | P(S≤3) | P(S≤4) | con P(S≤4) ≥ 0.8 | en alguna vista | origen de P |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 117,386 | 0.593 | 0.660 | 0.722 | 0.763 | 77,094 | 76,722 | breakdown, reloaded, upper_bound |
| 2 | 16,122 | 0.035 | 0.104 | 0.182 | 0.239 | 1,935 | 1,934 | breakdown, reloaded, upper_bound |
| 3 | 4,604 | 0.000 | 0.002 | 0.023 | 0.049 | 45 | 45 | breakdown, upper_bound |
| 4 | 1,807 | 0.000 | 0.000 | 0.001 | 0.007 | 0 | 0 | breakdown, upper_bound |

Las filas `upper_bound` guardan una cota superior (unidades pendientes truncadas, §14.3): la media de P(S ≤ m) de esas filas está sesgada hacia arriba y no entran en ninguna vista salvo la 2.

## 3. Muestra por m: lo que añade cada chip

Entregables con `sat_view_m = m` y ganancia ≥ 20,000 COP, en el orden de la vista m (puntaje, luego P(S ≤ m), luego `cluster_id`). Para m = 1 es la cabeza de la vista.

### m = 1

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 672503 | 135099 base de maquillaje serum 10 | 1 | 1 | 0.963 | 3.5401 | 15,970 | 49,900 | 33,930 | 68 % | 1 | sí |
| 2 | 653798 | proyector de estrellas astronauta led | 1 | 1 | 0.963 | 3.5301 | 26,500 | 60,000 | 33,500 | 56 % | 1 | sí |
| 3 | 655356 | chaquetas cortavientos | 1 | 1 | 0.963 | 3.5301 | 28,000 | 50,000 | 22,000 | 44 % | 1 | sí |
| 4 | 671374 | tenis mujer plateado vfyn alpargata | 1 | 1 | 0.963 | 3.5301 | 54,900 | 74,900 | 20,000 | 27 % | 0 | sí |
| 5 | 716051 | camiseta infantil vestidora | 1 | 1 | 0.963 | 3.5301 | 15,000 | 35,000 | 20,000 | 57 % | 0 | sí |
| 6 | 634593 | producto nuevo kit de reloj master | 1 | 1 | 0.963 | 3.5301 | 17,500 | 79,900 | 62,400 | 78 % | 0 | sí |
| 7 | 622536 | shampoo bco color osc + rinse keratina 250 | 1 | 1 | 0.963 | 3.5301 | 21,000 | 54,900 | 33,900 | 62 % | 0 | sí |
| 8 | 663783 | cartuchera moshila universitaria estampa | 1 | 1 | 0.963 | 3.5301 | 30,842 | 50,842 | 20,000 | 39 % | 0 | sí |
| 9 | 683108 | sleeping single mascotas m | 1 | 1 | 0.963 | 3.5301 | 23,500 | 55,000 | 31,500 | 57 % | 0 | sí |
| 10 | 610383 | tapete de silicona para repostería 40x50 | 1 | 1 | 0.963 | 3.5301 | 8,600 | 38,000 | 29,400 | 77 % | 0 | sí |

### m = 2

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 637281 | gorra trucker tortugas ninja | 1 | 1–2 | 0.956 | 3.5101 | 16,750 | 37,999 | 21,249 | 56 % | 0 | sí |
| 2 | 666810 | maquina de boxeo musical + guantes | 1 | 1–2 | 0.951 | 3.4301 | 58,500 | 82,500 | 24,000 | 29 % | 2 | sí |
| 3 | 681292 | bolso para termo stanley 40oz | 1 | 1–2 | 0.952 | 3.4301 | 36,000 | 65,000 | 29,000 | 45 % | 0 | sí |
| 4 | 708402 | ginseng duo + roll on set | 1 | 1–2 | 0.956 | 3.4301 | 25,000 | 65,000 | 40,000 | 62 % | 1 | sí |
| 5 | 627168 | reloj joefox metalico hombre dig | 1 | 1–2 | 0.956 | 3.4301 | 62,000 | 159,900 | 97,900 | 61 % | 0 | sí |
| 6 | 627198 | reloj joefox metalico hombre dig | 1 | 1–2 | 0.956 | 3.4301 | 62,000 | 159,900 | 97,900 | 61 % | 0 | sí |
| 7 | 715261 | combo reloj q9 ultra 2 max | 1 | 1–2 | 0.956 | 3.4201 | 46,500 | 87,000 | 40,500 | 47 % | 0 | sí |
| 8 | 648463 | bmw 1 negra | 1 | 1–2 | 0.951 | 3.4201 | 50,000 | 89,000 | 39,000 | 44 % | 0 | sí |
| 9 | 686107 | caneca multifuncional | 1 | 1–2 | 0.953 | 3.4201 | 25,000 | 49,000 | 24,000 | 49 % | 0 | sí |
| 10 | 710366 | porta comida en acero inoxidable | 1 | 1–2 | 0.956 | 3.4101 | 24,000 | 54,000 | 30,000 | 56 % | 0 | sí |

### m = 3

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 653017 | colon detox limpieza y alivio digestivo | 2 | 1–3 | 0.953 | 3.4201 | 20,000 | 47,450 | 27,450 | 54 % | 0 | no |
| 2 | 685192 | reloj casio pareja color | 2 | 1–3 | 0.953 | 3.4201 | 42,500 | 69,000 | 30,000 | 43 % | 0 | no |
| 3 | 692442 | isoflavonas workout | 2 | 2–3 | 0.955 | 3.4101 | 30,000 | 84,500 | 54,500 | 64 % | 0 | no |
| 4 | 746254 | crema depilatoria veet + obs | 2 | 2–3 | 0.955 | 3.4101 | 16,900 | 79,900 | 63,000 | 79 % | 0 | no |
| 5 | 699106 | quiebrabarriga 3x fórmula ayurveda | 2 | 2–3 | 0.955 | 3.3300 | 14,000 | 68,900 | 54,900 | 80 % | 0 | no |
| 6 | 665693 | combo shilajit electric original | 2 | 2–3 | 0.955 | 3.3300 | 40,000 | 120,000 | 80,000 | 67 % | 0 | no |
| 7 | 611803 | serum 10 vitamina c | 2 | 1–3 | 0.953 | 3.3201 | 14,485 | 39,962 | 25,478 | 62 % | 0 | no |
| 8 | 677583 | huevo vibrador monster metalizado | 2 | 1–3 | 0.953 | 3.3201 | 14,500 | 56,450 | 41,950 | 66 % | 0 | no |
| 9 | 626452 | gafas mont blanc v99 | 2 | 1–3 | 0.951 | 3.3200 | 34,000 | 100,000 | 70,000 | 70 % | 0 | no |
| 10 | 638770 | shampoo crecepelo superpilo | 2 | 1–3 | 0.953 | 3.3101 | 23,280 | 62,400 | 39,120 | 63 % | 0 | no |

### m = 4

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 686832 | zapatero cubierta 5 niveles con perchero | 1 | 1–5 | 0.913 | 2.5301 | 29,500 | 49,900 | 20,400 | 41 % | 0 | no |
| 2 | 614687 | perfume lacoste red hombre | 1 | 1–5 | 0.909 | 2.5201 | 25,000 | 64,900 | 39,900 | 61 % | 0 | no |
| 3 | 712158 | conjunto 125 años barcelona | 1 | 1–5 | 0.919 | 2.5201 | 45,000 | 70,000 | 25,000 | 36 % | 0 | no |
| 4 | 669530 | calzado dama tipo vans plataforma snoopy | 1 | 1–5 | 0.908 | 2.5201 | 48,000 | 80,000 | 32,000 | 40 % | 0 | no |
| 5 | 641368 | blusa lucia | 1 | 1–5 | 0.907 | 2.5201 | 19,000 | 40,000 | 21,000 | 52 % | 0 | no |
| 6 | 650331 | tijera con láser | 1 | 1–5 | 0.944 | 2.5201 | 15,000 | 37,000 | 22,000 | 59 % | 0 | no |
| 7 | 650976 | gafa fashion versace | 1 | 1–5 | 0.925 | 2.5201 | 25,000 | 75,999 | 50,999 | 67 % | 0 | no |
| 8 | 709058 | disfraz colegiala falda a cuadros roja | 1 | 1–5 | 0.922 | 2.5101 | 50,000 | 70,000 | 20,000 | 29 % | 0 | no |
| 9 | 710720 | gomitas vinagre manzana | 1 | 1–5 | 0.914 | 2.5101 | 15,000 | 45,000 | 30,000 | 67 % | 0 | no |
| 10 | 665305 | mando encendido apagado domino moto | 1 | 1–5 | 0.921 | 2.5101 | 20,000 | 50,000 | 30,000 | 60 % | 0 | no |

## 4. Entregables con 2, 3 y 4 proveedores vistos (vista 4)

### k = 2

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 725341 | fresh nutrition glutathione | 2 | 1–3 | 0.994 | 5.5201 | 26,000 | 69,900 | 43,900 | 63 % | 0 | sí |
| 2 | 732183 | cajonera organizadora celda multifunció | 2 | 1–3 | 0.994 | 5.5201 | 19,250 | 52,750 | 33,500 | 51 % | 0 | sí |
| 3 | 743747 | e27 collagen liquido | 2 | 1–3 | 0.994 | 5.5201 | 22,750 | 45,700 | 22,950 | 33 % | 1 | sí |
| 4 | 723073 | dr tobias colon 14 days cleanse 28 cap | 2 | 1–3 | 0.994 | 5.5101 | 21,500 | 50,700 | 29,200 | 50 % | 0 | sí |
| 5 | 725336 | essentials creatine hcl | 2 | 1–3 | 0.994 | 5.5101 | 26,000 | 69,900 | 43,900 | 63 % | 0 | sí |
| 6 | 740657 | duramax black night | 2 | 1–3 | 0.994 | 5.5101 | 12,900 | 59,900 | 47,000 | 78 % | 0 | sí |
| 7 | 711890 | colágeno hidrolizado + resveratrol | 2 | 1–3 | 0.994 | 5.5101 | 17,900 | 58,900 | 41,000 | 70 % | 0 | sí |
| 8 | 702215 | maximus gladiator | 2 | 1–3 | 0.994 | 5.5101 | 16,000 | 60,000 | 44,000 | 73 % | 0 | sí |
| 9 | 721649 | microingredients liver + advance | 2 | 1–3 | 0.994 | 5.5101 | 24,000 | 69,900 | 45,900 | 66 % | 0 | sí |
| 10 | 733694 | bulksupplements com l carnitina | 2 | 1–3 | 0.994 | 5.5101 | 26,250 | 69,900 | 43,650 | 62 % | 0 | sí |

### k = 3

| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | margen | dropshippers con inventario | tester |
|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 733814 | kit bom bom bum + 1 producto sorpresa | 3 | 2–5 | 0.910 | 2.4101 | 30,000 | 50,000 | 20,000 | 40 % | 0 | no |
| 2 | 742053 | plato de mickey negro | 3 | 2–5 | 0.910 | 2.3201 | 34,000 | 56,000 | 20,000 | 36 % | 0 | no |
| 3 | 610156 | cera express x 200ml | 3 | 2–5 | 0.910 | 2.3101 | 16,990 | 45,900 | 27,950 | 61 % | 0 | no |
| 4 | 711186 | melena de leon greensofg con invima | 3 | 2–5 | 0.910 | 2.3101 | 30,000 | 80,400 | 50,900 | 63 % | 0 | no |
| 5 | 677480 | celulas madre | 3 | 2–5 | 0.910 | 2.3100 | 19,500 | 60,000 | 40,500 | 68 % | 0 | no |
| 6 | 703360 | 180 jarabe 500ml klg | 3 | 2–5 | 0.897 | 1.5101 | 15,000 | 45,000 | 30,000 | 67 % | 0 | no |
| 7 | 632716 | adidas end | 3 | 2–5 | 0.885 | 1.3301 | 65,000 | 120,000 | 55,000 | 46 % | 0 | no |
| 8 | 742716 | swiyie collagen peptides x120 capsulas | 3 | 2–5 | 0.846 | 1.3101 | 26,000 | 51,495 | 22,500 | 44 % | 0 | no |
| 9 | 696925 | cranberry y licopeno fitovit 60und x2 | 3 | 2–5 | 0.875 | 1.3101 | 48,000 | 110,000 | 61,000 | 55 % | 0 | no |
| 10 | 629851 | destilado capsula importada big chief | 3 | 2–5 | 0.857 | 1.3100 | 50,000 | 80,000 | 30,000 | 38 % | 0 | no |

### k = 4

Ninguno: ningún clúster con k = 4 alcanza P(S ≤ 4) suficiente para la vista 4.

