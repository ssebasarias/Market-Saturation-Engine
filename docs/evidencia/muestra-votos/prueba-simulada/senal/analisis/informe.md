# Análisis de votos del «Tinder de productos»

- Generado por `scripts/analysis/votos_analisis.py` el 2026-09-30 16:59 (hora local).
- Entradas: `docs/evidencia/muestra-votos/prueba-simulada/senal/entrada/individuales`, `docs/evidencia/muestra-votos/prueba-simulada/senal/entrada/votos-todos.csv`, `docs/evidencia/muestra-votos/prueba-simulada/senal/entrada/codigos.txt`, `docs/evidencia/muestra-votos/prueba-simulada/senal/entrada/votos-coleccion.json`; muestra: `docs/evidencia/muestra-votos/muestra-200.json` (200 productos); ids de la página: `docs/evidencia/muestra-votos/pagina-ids.json` (200).
- Lectura: {'filas': 4384, 'sobrescritos': 3288, 'votos_validos': 1096}. Votantes: 6; productos con al menos un voto: 200.

## 1. Acuerdo entre votantes

| respuestas | productos (≥ 2 votos) | κ Fleiss | IC 95 % (bootstrap) | α Krippendorff | productos con todos los votantes | κ Fleiss (completos) |
|---|---|---|---|---|---|---|
| sí / no / duda | 200 | 0.223 | [0.177, 0.270] | 0.222 | 117 | 0.222 |
| sí / no (duda = hueco) | 195 | 0.413 | [0.331, 0.499] | 0.451 | 25 | 0.610 |

Lectura habitual de κ (Landis y Koch): < 0.20 leve, 0.21–0.40 regular, 0.41–0.60 moderado, 0.61–0.80 sustancial, > 0.80 casi perfecto.

### Por pares

| votante A | votante B | n | acuerdo | κ Cohen | n sí/no | acuerdo sí/no | κ sí/no |
|---|---|---|---|---|---|---|---|
| Andrés | Azar | 175 | 0.326 | -0.015 | 88 | 0.455 | -0.094 |
| Andrés | Caro, dropshipper de Cali | 167 | 0.587 | 0.382 | 88 | 0.909 | 0.817 |
| Andrés | Compradora | 168 | 0.548 | 0.320 | 97 | 0.825 | 0.630 |
| Andrés | Lu Medellín | 181 | 0.602 | 0.401 | 97 | 0.897 | 0.792 |
| Andrés | Sebas | 176 | 0.562 | 0.328 | 93 | 0.903 | 0.765 |
| Azar | Caro, dropshipper de Cali | 158 | 0.373 | 0.072 | 83 | 0.470 | 0.003 |
| Azar | Compradora | 159 | 0.333 | -0.017 | 90 | 0.500 | 0.022 |
| Azar | Lu Medellín | 172 | 0.337 | 0.005 | 84 | 0.476 | -0.047 |
| Azar | Sebas | 167 | 0.341 | -0.002 | 85 | 0.459 | -0.125 |
| Caro, dropshipper de Cali | Compradora | 155 | 0.645 | 0.409 | 90 | 0.967 | 0.905 |
| Caro, dropshipper de Cali | Lu Medellín | 164 | 0.604 | 0.403 | 84 | 0.940 | 0.875 |
| Caro, dropshipper de Cali | Sebas | 160 | 0.444 | 0.214 | 77 | 0.805 | 0.618 |
| Compradora | Lu Medellín | 166 | 0.590 | 0.375 | 93 | 0.914 | 0.808 |
| Compradora | Sebas | 159 | 0.358 | 0.129 | 79 | 0.696 | 0.443 |
| Lu Medellín | Sebas | 176 | 0.597 | 0.389 | 92 | 0.924 | 0.823 |

## 2. Consenso por producto

| clase | productos |
|---|---|
| todos_si | 12 |
| mayoria_si | 42 |
| dividido | 102 |
| mayoria_no | 31 |
| todos_no | 13 |
| pocos_votos | 0 |

### Todos dicen sí (hasta 15)

| id | título | grupo | costo | sí/no/duda |
|---|---|---|---|---|
| v001 | umex Bálsamo Reparador | dueno_bueno | 21000 | 6/0/0 |
| v028 | Lector de Código de Barras Bluetooth | dueno_bueno | 70000 | 6/0/0 |
| v192 | Kit de abolladura ah-088 | estratificado | 30000 | 6/0/0 |
| v034 | Gummies soursop | dueno_bueno | 20000 | 5/0/0 |
| v037 | Reloj Hombre Qyq Qa42j004y Dorado + Estu | estratificado | 90900 | 5/0/0 |
| v109 | Muñeco abraza bebe recargable usb | estratificado | 65000 | 5/0/0 |
| v149 | Hair + bigvital x2 | estratificado | 38000 | 5/0/0 |
| v179 | Arepera 6 puestos | dueno_bueno | 35500 | 5/0/0 |
| v197 | Mascarilla labial glizen x 1 | dueno_bueno | 16000 | 5/0/0 |
| v029 | Eliminador Olor baño Peti Poop-Unidad | dueno_bueno | 15000 | 4/0/0 |
| v108 | Gorra de mujer travel hair | dueno_bueno | 9900 | 4/0/0 |
| v190 | Sachet 7 dias capsulas ke-ma | dueno_bueno | 13500 | 4/0/0 |

### Todos dicen no (hasta 15)

| id | título | grupo | costo | sí/no/duda |
|---|---|---|---|---|
| v019 | Repuesto de guadaña profesional | variedades | 349990 | 0/6/0 |
| v031 | repuesto | variedades | 280000 | 0/6/0 |
| v055 | Set Carros Chocones Speed Racing Control | estratificado | 82000 | 0/6/0 |
| v069 | Cable USB Apple | variedades | 140000 | 0/6/0 |
| v116 | Radio Retro NNS Ns-6618Bt Am Fm Sw Mp3 B | estratificado | 79000 | 0/6/0 |
| v139 | Tijeras marca truper | estratificado | 30000 | 0/6/0 |
| v140 | Cuaderno magico | variedades | 12000 | 0/6/0 |
| v145 | Módulo usb carplay android inalam | estratificado | 90000 | 0/6/0 |
| v059 | Balde para hielo acero inoxidable | variedades | 40000 | 0/5/0 |
| v061 | Nova 600w | estratificado | 340000 | 0/5/0 |
| v097 | Pulsar canotillo vrg guadalpe | estratificado | 138000 | 0/5/0 |
| v042 | Control Remoto Universal L501 TV LED LCD | variedades | 11500 | 0/4/0 |
| v082 | Audífonos Traductor 140 idiomas | estratificado | 60000 | 0/4/0 |

### Los más divididos (hasta 15)

| id | título | grupo | costo | sí/no/duda |
|---|---|---|---|---|
| v063 | conjuntos de minnie largos | estratificado | 68000 | 2/2/2 |
| v191 | Caja milpro cat 16mg (x4 tabletas) | estratificado | 61000 | 2/2/2 |
| v096 | Diadema kubite gamer t-591 | estratificado | 31100 | 2/2/2 |
| v089 | Sonic combinado azul/negro | estratificado | 55000 | 2/2/2 |
| v189 | Cat dielectrico | estratificado | 77000 | 2/2/2 |
| v083 | Super combo camiseta bubucela y copa | estratificado | 50000 | 2/2/2 |
| v196 | Cuaderno Cosido Cuadriculado X 10 Niño | variedades | 70900 | 1/1/4 |
| v076 | Mini Lampara Secador De Uñas | estratificado | 19000 | 2/2/2 |
| v026 | CALZADO INFALTIN tenis infantil unisex | estratificado | 60000 | 2/2/2 |
| v174 | Piedra Volcánica Para Asar Cortes | estratificado | 80000 | 1/1/4 |
| v060 | Chanel N5 | estratificado | 40000 | 2/2/2 |
| v078 | Celular multiactividades | estratificado | 18900 | 1/1/4 |
| v073 | Espejo Joyero Con Luz LED | dueno_bueno | 15000 | 2/2/2 |
| v123 | Parlante Koleer S819 10W LED Metálico | estratificado | 52000 | 1/1/3 |
| v048 | Disco de lana para pulidora CL R | estratificado | 23100 | 2/2/1 |

## 3. Perfil de cada votante frente al consenso de los demás

| votante | rol | exp. | votos | cobertura | % sí | % no | % duda | % ya lo vio anunciado | acuerdo con la mayoría de los demás | κ | sesgo de sí | s entre votos | sí en buenos del dueño | sí en variedades | sí en estratificado | con razón |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Andrés | dropshipper | 3 | 191 | 0.955 | 0.346 | 0.372 | 0.283 | 0.545 | 0.847 | 0.694 | -0.016 | — | 1.000 | 0.000 | 0.457 | 0 |
| Azar | dropshipper | 0 | 183 | 0.915 | 0.339 | 0.355 | 0.306 | 0.322 | 0.448 | -0.099 | -0.054 | — | 0.444 | 0.273 | 0.520 | 0 |
| Caro, dropshipper de Cali | dropshipper | 2 | 174 | 0.870 | 0.477 | 0.230 | 0.293 | 0.454 | 0.893 | 0.773 | 0.115 | — | 1.000 | 0.143 | 0.685 | 0 |
| Compradora | comprador | 0 | 175 | 0.875 | 0.611 | 0.166 | 0.223 | 0.366 | 0.805 | 0.574 | 0.218 | — | 1.000 | 0.222 | 0.790 | 0 |
| Lu Medellín | dropshipper | 1 | 189 | 0.945 | 0.339 | 0.360 | 0.302 | 0.402 | 0.902 | 0.805 | -0.029 | — | 1.000 | 0.000 | 0.474 | 0 |
| Sebas | dueno | 3 | 184 | 0.920 | 0.163 | 0.560 | 0.277 | 0.576 | 0.767 | 0.525 | -0.234 | — | 0.938 | 0.000 | 0.153 | 0 |

«Sesgo de sí» = su tasa de sí menos la de los demás en los mismos productos (positivo = más permisivo). Un κ cercano a 0 con la mayoría de los demás indica un criterio propio o votos al azar. «s entre votos» solo existe si la entrada trae la hora de cada voto (la página no la exporta).

### 3b. Por rol

| rol | votantes | votos | tasa de sí | κ Fleiss sí/no dentro del rol |
|---|---|---|---|---|
| dropshipper | 4 | 737 | 0.530 | 0.335 |
| comprador | 1 | 175 | 0.787 | — |
| dueno | 1 | 184 | 0.226 | — |

Mayoría de un rol frente a la de otro (productos donde las dos mayorías existen, sin empate):

| rol A | rol B | productos | acuerdo | κ sí/no |
|---|---|---|---|---|
| comprador | dropshipper | 116 | 0.897 | 0.754 |
| comprador | dueno | 79 | 0.696 | 0.443 |
| dropshipper | dueno | 110 | 0.855 | 0.682 |

### 3c. «Ya lo vio anunciado»

1096 votos traen el dato; 0.445 dicen que ya lo vieron anunciado. Es lo que declara el votante, no una medición.

|  | votos | sí | no | duda | tasa de sí | IC 95 % |
|---|---|---|---|---|---|---|
| ya lo vio anunciado | 488 | 161 | 184 | 143 | 0.467 | [0.41, 0.52] |
| no lo ha visto | 608 | 251 | 192 | 165 | 0.567 | [0.52, 0.61] |

| saturación (build) | productos | fracción media de votantes que lo vieron |
|---|---|---|
| muy_baja | 40 | 0.269 |
| baja | 40 | 0.269 |
| media | 40 | 0.353 |
| alta | 40 | 0.685 |
| descartable | 40 | 0.636 |

ρ de Spearman entre la fracción que lo vio anunciado y `n_proveedores` del build: 0.26 (p = 0.0002); con el puntaje de consenso: -0.13 (p = 0.0640).

## 4. Qué rasgos separan el sí del no

Tasa de sí = sí / (sí + no) de los votos, con IC de Wilson al 95 %. La prueba χ² es a nivel de producto (productos con más sí que no frente a más no que sí), porque los votos de un mismo producto no son independientes. Con ≈ 200 productos, un valor con menos de 15 productos casi no informa.

### grupo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| estratificado | 156 | 304 | 288 | 266 | 0.514 | [0.47, 0.55] | 73 | 62 |
| dueno_bueno | 24 | 101 | 11 | 16 | 0.902 | [0.83, 0.94] | 23 | 0 |
| variedades | 20 | 7 | 77 | 26 | 0.083 | [0.04, 0.16] | 1 | 18 |

χ² = 37.82, p = 0.0000 (Holm sobre los 6 rasgos: 0.0000), V de Cramér = 0.46 (n = 177 productos).

### categoria

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| hogar | 25 | 53 | 43 | 42 | 0.552 | [0.45, 0.65] | 11 | 7 |
| moda | 25 | 46 | 55 | 36 | 0.455 | [0.36, 0.55] | 10 | 12 |
| belleza | 20 | 53 | 30 | 31 | 0.639 | [0.53, 0.73] | 10 | 6 |
| tecnologia | 18 | 27 | 48 | 25 | 0.360 | [0.26, 0.47] | 5 | 10 |
| deportes | 16 | 19 | 37 | 28 | 0.339 | [0.23, 0.47] | 5 | 10 |
| otros | 15 | 34 | 29 | 19 | 0.540 | [0.42, 0.66] | 8 | 6 |
| bienestar | 14 | 45 | 11 | 24 | 0.804 | [0.68, 0.89] | 11 | 1 |
| jugueteria | 14 | 20 | 32 | 24 | 0.385 | [0.26, 0.52] | 4 | 10 |
| vehiculos | 13 | 23 | 23 | 22 | 0.500 | [0.36, 0.64] | 8 | 5 |
| herramientas | 13 | 22 | 36 | 14 | 0.379 | [0.27, 0.51] | 4 | 7 |
| salud | 12 | 43 | 8 | 16 | 0.843 | [0.72, 0.92] | 11 | 1 |
| bebe | 8 | 14 | 15 | 14 | 0.483 | [0.31, 0.66] | 5 | 3 |
| mascotas | 7 | 13 | 9 | 13 | 0.591 | [0.39, 0.77] | 5 | 2 |

χ² = 26.84, p = 0.0082 (Holm sobre los 6 rasgos: 0.0082), V de Cramér = 0.39 (n = 177 productos).

### banda_costo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| baja | 67 | 172 | 105 | 96 | 0.621 | [0.56, 0.68] | 38 | 22 |
| media | 67 | 145 | 104 | 109 | 0.582 | [0.52, 0.64] | 38 | 21 |
| alta | 66 | 95 | 167 | 103 | 0.363 | [0.31, 0.42] | 21 | 37 |

χ² = 12.06, p = 0.0024 (Holm sobre los 6 rasgos: 0.0048), V de Cramér = 0.26 (n = 177 productos).

### tipo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| hero | 79 | 232 | 94 | 105 | 0.712 | [0.66, 0.76] | 56 | 16 |
| catalog | 51 | 80 | 103 | 98 | 0.437 | [0.37, 0.51] | 18 | 25 |
| sin_medir | 50 | 73 | 116 | 83 | 0.386 | [0.32, 0.46] | 17 | 27 |
| insumo | 20 | 27 | 63 | 22 | 0.300 | [0.22, 0.40] | 6 | 12 |

χ² = 26.24, p = 0.0000 (Holm sobre los 6 rasgos: 0.0000), V de Cramér = 0.39 (n = 177 productos).

### saturacion

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| muy_baja | 40 | 134 | 36 | 53 | 0.788 | [0.72, 0.84] | 33 | 4 |
| descartable | 40 | 47 | 119 | 51 | 0.283 | [0.22, 0.36] | 8 | 27 |
| media | 40 | 67 | 84 | 68 | 0.444 | [0.37, 0.52] | 15 | 20 |
| baja | 40 | 93 | 59 | 66 | 0.612 | [0.53, 0.69] | 22 | 11 |
| alta | 40 | 71 | 78 | 70 | 0.477 | [0.40, 0.56] | 19 | 18 |

χ² = 36.15, p = 0.0000 (Holm sobre los 6 rasgos: 0.0000), V de Cramér = 0.45 (n = 177 productos).

### demanda

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| sin_demanda | 131 | 216 | 296 | 198 | 0.422 | [0.38, 0.47] | 50 | 63 |
| con_demanda | 69 | 196 | 80 | 110 | 0.710 | [0.65, 0.76] | 47 | 17 |

χ² = 12.90, p = 0.0003 (Holm sobre los 6 rasgos: 0.0010), V de Cramér = 0.27 (n = 177 productos).

Costo: mediana 29.900 COP en los productos «sí» frente a 45.450 en los «no» (Mann-Whitney p = 0.0022); ρ de Spearman costo–puntaje = -0.29 (p = 0.0000).

## 5. Primer modelo (regresión logística, validación cruzada)

Etiqueta: 1 si el producto tiene más sí que no, 0 si tiene más no que sí (empates fuera): 177 productos, 97 positivos. Embedding de título: bge-m3. Sin embedding: {'imagen': 0, 'titulo': 0}.

| rasgos | dim. | AUC media | ± sd (repeticiones) | AUC p5–p95 | sd entre pliegues | exactitud balanceada | Brier | Brier base |
|---|---|---|---|---|---|---|---|---|
| estratos | 28 | 0.798 | 0.013 | 0.781–0.816 | 0.053 | 0.697 | 0.200 | 0.248 |
| imagen | 1152 | 0.701 | 0.018 | 0.675–0.728 | 0.066 | 0.624 | 0.238 | 0.248 |
| titulo | 1024 | 0.609 | 0.021 | 0.575–0.638 | 0.080 | 0.579 | 0.252 | 0.248 |
| imagen+titulo | 2176 | 0.698 | 0.020 | 0.664–0.720 | 0.063 | 0.645 | 0.232 | 0.248 |
| todo | 2204 | 0.803 | 0.017 | 0.776–0.821 | 0.052 | 0.716 | 0.193 | 0.248 |

Validación: 5 pliegues estratificados × 10 repeticiones; C de la regresión L2 elegido por validación interna (AUC) dentro de cada pliegue; en las combinaciones cada bloque pesa 1/√dim. La clase mayoritaria da AUC 0.5 y el «Brier base». «sd entre pliegues» es la incertidumbre de una sola partición (≈ 36 productos por pliegue).

Prueba de permutación del mejor conjunto («todo», AUC 0.803): 100 barajados de etiquetas, en cada uno la AUC máxima de los 5 conjuntos; AUC nula media 0.548, p95 0.618; p = 0.0099.
