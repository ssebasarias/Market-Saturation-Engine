# Análisis de votos del «Tinder de productos»

- Generado por `scripts/analysis/votos_analisis.py` el 2026-09-30 17:03 (hora local).
- Entradas: `docs/evidencia/muestra-votos/prueba-simulada/nula/entrada/individuales`, `docs/evidencia/muestra-votos/prueba-simulada/nula/entrada/votos-todos.csv`, `docs/evidencia/muestra-votos/prueba-simulada/nula/entrada/codigos.txt`, `docs/evidencia/muestra-votos/prueba-simulada/nula/entrada/votos-coleccion.json`; muestra: `docs/evidencia/muestra-votos/muestra-200.json` (200 productos); ids de la página: `docs/evidencia/muestra-votos/pagina-ids.json` (200).
- Lectura: {'filas': 4540, 'sobrescritos': 3405, 'votos_validos': 1135}. Votantes: 6; productos con al menos un voto: 200.

## 1. Acuerdo entre votantes

| respuestas | productos (≥ 2 votos) | κ Fleiss | IC 95 % (bootstrap) | α Krippendorff | productos con todos los votantes | κ Fleiss (completos) |
|---|---|---|---|---|---|---|
| sí / no / duda | 200 | 0.031 | [-0.003, 0.064] | 0.031 | 141 | 0.019 |
| sí / no (duda = hueco) | 183 | 0.084 | [-0.024, 0.189] | 0.125 | 5 | 0.280 |

Lectura habitual de κ (Landis y Koch): < 0.20 leve, 0.21–0.40 regular, 0.41–0.60 moderado, 0.61–0.80 sustancial, > 0.80 casi perfecto.

### Por pares

| votante A | votante B | n | acuerdo | κ Cohen | n sí/no | acuerdo sí/no | κ sí/no |
|---|---|---|---|---|---|---|---|
| Andrés | Azar | 168 | 0.292 | -0.050 | 54 | 0.426 | -0.086 |
| Andrés | Caro, dropshipper de Cali | 185 | 0.422 | 0.058 | 47 | 0.702 | 0.261 |
| Andrés | Compradora | 172 | 0.407 | 0.080 | 61 | 0.639 | 0.115 |
| Andrés | Lu Medellín | 173 | 0.434 | 0.133 | 58 | 0.586 | 0.181 |
| Andrés | Sebas | 180 | 0.433 | 0.057 | 36 | 0.722 | 0.430 |
| Azar | Caro, dropshipper de Cali | 183 | 0.317 | 0.005 | 60 | 0.467 | 0.066 |
| Azar | Compradora | 168 | 0.280 | -0.015 | 72 | 0.431 | -0.060 |
| Azar | Lu Medellín | 170 | 0.347 | 0.008 | 66 | 0.561 | 0.084 |
| Azar | Sebas | 179 | 0.358 | 0.042 | 52 | 0.481 | -0.020 |
| Caro, dropshipper de Cali | Compradora | 185 | 0.465 | 0.071 | 65 | 0.892 | 0.318 |
| Caro, dropshipper de Cali | Lu Medellín | 187 | 0.380 | 0.065 | 54 | 0.611 | 0.239 |
| Caro, dropshipper de Cali | Sebas | 195 | 0.436 | 0.054 | 38 | 0.789 | 0.519 |
| Compradora | Lu Medellín | 173 | 0.324 | 0.022 | 67 | 0.493 | 0.068 |
| Compradora | Sebas | 180 | 0.367 | 0.023 | 45 | 0.778 | 0.279 |
| Lu Medellín | Sebas | 183 | 0.404 | 0.064 | 44 | 0.659 | 0.324 |

## 2. Consenso por producto

| clase | productos |
|---|---|
| todos_si | 0 |
| mayoria_si | 6 |
| dividido | 168 |
| mayoria_no | 24 |
| todos_no | 2 |
| pocos_votos | 0 |

### Todos dicen no (hasta 15)

| id | título | grupo | costo | sí/no/duda |
|---|---|---|---|---|
| v179 | Arepera 6 puestos | dueno_bueno | 35500 | 0/6/0 |
| v029 | Eliminador Olor baño Peti Poop-Unidad | dueno_bueno | 15000 | 0/5/0 |

### Los más divididos (hasta 15)

| id | título | grupo | costo | sí/no/duda |
|---|---|---|---|---|
| v192 | Kit de abolladura ah-088 | estratificado | 30000 | 2/2/2 |
| v142 | Gatillos Para Celular Ak66 + 1 par dedal | estratificado | 17900 | 2/2/2 |
| v061 | Nova 600w | estratificado | 340000 | 3/3/0 |
| v133 | Spray de Algas | dueno_bueno | 15000 | 1/1/4 |
| v067 | Juguete forma escorpión para perro | estratificado | 2200 | 1/1/4 |
| v080 | Extensión Multicarg Enrollable | dueno_bueno | 30500 | 1/1/4 |
| v037 | Reloj Hombre Qyq Qa42j004y Dorado + Estu | estratificado | 90900 | 2/2/2 |
| v167 | Contorno ojos acido hialuronico bioaqua | estratificado | 8600 | 1/1/4 |
| v052 | Jg btr gll men | estratificado | 27700 | 1/1/4 |
| v103 | Audífonos Inalámbricos X62pro Sleep Head | estratificado | 42000 | 1/1/4 |
| v155 | Cama Mascota (Perro/Gato) | estratificado | 72000 | 1/1/4 |
| v054 | Isseymen+tommymen+goodgirl+leparfumlt+pe | estratificado | 168000 | 1/1/4 |
| v004 | Crema Forge | estratificado | 18000 | 1/1/4 |
| v110 | Kit hombre g | estratificado | 120000 | 2/2/2 |
| v038 | Filtro Eléctrico Silencioso para Acuario | dueno_bueno | 38500 | 1/1/4 |

## 3. Perfil de cada votante frente al consenso de los demás

| votante | rol | exp. | votos | cobertura | % sí | % no | % duda | % ya lo vio anunciado | acuerdo con la mayoría de los demás | κ | sesgo de sí | s entre votos | sí en buenos del dueño | sí en variedades | sí en estratificado | con razón |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Andrés | dropshipper | 3 | 185 | 0.925 | 0.205 | 0.297 | 0.497 | 0.595 | 0.676 | 0.277 | 0.029 | — | 0.357 | 0.364 | 0.426 | 0 |
| Azar | dropshipper | 0 | 183 | 0.915 | 0.404 | 0.262 | 0.333 | 0.366 | 0.453 | 0.011 | 0.269 | — | 0.333 | 0.857 | 0.604 | 0 |
| Caro, dropshipper de Cali | dropshipper | 2 | 200 | 1.000 | 0.105 | 0.405 | 0.490 | 0.495 | 0.765 | 0.436 | -0.186 | — | 0.154 | 0.000 | 0.247 | 0 |
| Compradora | comprador | 0 | 185 | 0.925 | 0.043 | 0.627 | 0.330 | 0.346 | 0.646 | 0.079 | -0.353 | — | 0.059 | 0.000 | 0.074 | 0 |
| Lu Medellín | dropshipper | 1 | 187 | 0.935 | 0.348 | 0.235 | 0.417 | 0.396 | 0.557 | 0.165 | 0.230 | — | 0.615 | 0.500 | 0.602 | 0 |
| Sebas | dueno | 3 | 195 | 0.975 | 0.174 | 0.231 | 0.595 | 0.579 | 0.716 | 0.415 | 0.023 | — | 0.273 | 0.375 | 0.467 | 0 |

«Sesgo de sí» = su tasa de sí menos la de los demás en los mismos productos (positivo = más permisivo). Un κ cercano a 0 con la mayoría de los demás indica un criterio propio o votos al azar. «s entre votos» solo existe si la entrada trae la hora de cada voto (la página no la exporta).

### 3b. Por rol

| rol | votantes | votos | tasa de sí | κ Fleiss sí/no dentro del rol |
|---|---|---|---|---|
| dropshipper | 4 | 755 | 0.465 | 0.144 |
| comprador | 1 | 185 | 0.065 | — |
| dueno | 1 | 195 | 0.430 | — |

Mayoría de un rol frente a la de otro (productos donde las dos mayorías existen, sin empate):

| rol A | rol B | productos | acuerdo | κ sí/no |
|---|---|---|---|---|
| comprador | dropshipper | 96 | 0.635 | 0.088 |
| comprador | dueno | 45 | 0.778 | 0.279 |
| dropshipper | dueno | 63 | 0.698 | 0.391 |

### 3c. «Ya lo vio anunciado»

1135 votos traen el dato; 0.464 dicen que ya lo vieron anunciado. Es lo que declara el votante, no una medición.

|  | votos | sí | no | duda | tasa de sí | IC 95 % |
|---|---|---|---|---|---|---|
| ya lo vio anunciado | 527 | 116 | 177 | 234 | 0.396 | [0.34, 0.45] |
| no lo ha visto | 608 | 124 | 212 | 272 | 0.369 | [0.32, 0.42] |

| saturación (build) | productos | fracción media de votantes que lo vieron |
|---|---|---|
| muy_baja | 40 | 0.362 |
| baja | 40 | 0.306 |
| media | 40 | 0.321 |
| alta | 40 | 0.681 |
| descartable | 40 | 0.643 |

ρ de Spearman entre la fracción que lo vio anunciado y `n_proveedores` del build: 0.23 (p = 0.0013); con el puntaje de consenso: -0.01 (p = 0.9375).

## 4. Qué rasgos separan el sí del no

Tasa de sí = sí / (sí + no) de los votos, con IC de Wilson al 95 %. La prueba χ² es a nivel de producto (productos con más sí que no frente a más no que sí), porque los votos de un mismo producto no son independientes. Con ≈ 200 productos, un valor con menos de 15 productos casi no informa.

### grupo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| estratificado | 156 | 194 | 289 | 405 | 0.402 | [0.36, 0.45] | 43 | 80 |
| dueno_bueno | 24 | 23 | 57 | 55 | 0.287 | [0.20, 0.39] | 4 | 15 |
| variedades | 20 | 23 | 43 | 46 | 0.348 | [0.24, 0.47] | 4 | 14 |

χ² = 2.34, p = 0.3110 (Holm sobre los 6 rasgos: 1.0000), V de Cramér = 0.12 (n = 160 productos).

### categoria

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| hogar | 25 | 29 | 48 | 64 | 0.377 | [0.28, 0.49] | 8 | 13 |
| moda | 25 | 39 | 51 | 53 | 0.433 | [0.34, 0.54] | 9 | 11 |
| belleza | 20 | 32 | 31 | 54 | 0.508 | [0.39, 0.63] | 7 | 7 |
| tecnologia | 18 | 21 | 36 | 48 | 0.368 | [0.26, 0.50] | 3 | 11 |
| deportes | 16 | 14 | 31 | 46 | 0.311 | [0.20, 0.46] | 4 | 10 |
| otros | 15 | 15 | 31 | 39 | 0.326 | [0.21, 0.47] | 2 | 10 |
| bienestar | 14 | 17 | 28 | 35 | 0.378 | [0.25, 0.52] | 4 | 7 |
| jugueteria | 14 | 14 | 28 | 33 | 0.333 | [0.21, 0.48] | 4 | 9 |
| vehiculos | 13 | 23 | 19 | 31 | 0.548 | [0.40, 0.69] | 6 | 5 |
| herramientas | 13 | 14 | 30 | 29 | 0.318 | [0.20, 0.47] | 1 | 8 |
| salud | 12 | 10 | 28 | 30 | 0.263 | [0.15, 0.42] | 1 | 8 |
| bebe | 8 | 4 | 18 | 20 | 0.182 | [0.07, 0.39] | 1 | 7 |
| mascotas | 7 | 8 | 10 | 24 | 0.444 | [0.25, 0.66] | 1 | 3 |

χ² = 13.89, p = 0.3079 (Holm sobre los 6 rasgos: 1.0000), V de Cramér = 0.29 (n = 160 productos).

### banda_costo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| baja | 67 | 77 | 141 | 158 | 0.353 | [0.29, 0.42] | 16 | 37 |
| media | 67 | 77 | 127 | 176 | 0.377 | [0.31, 0.45] | 17 | 37 |
| alta | 66 | 86 | 121 | 172 | 0.415 | [0.35, 0.48] | 18 | 35 |

χ² = 0.18, p = 0.9141 (Holm sobre los 6 rasgos: 1.0000), V de Cramér = 0.03 (n = 160 productos).

### tipo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| hero | 79 | 87 | 172 | 194 | 0.336 | [0.28, 0.40] | 16 | 47 |
| catalog | 51 | 55 | 89 | 144 | 0.382 | [0.31, 0.46] | 14 | 28 |
| sin_medir | 50 | 68 | 92 | 126 | 0.425 | [0.35, 0.50] | 16 | 26 |
| insumo | 20 | 30 | 36 | 42 | 0.455 | [0.34, 0.57] | 5 | 8 |

χ² = 2.27, p = 0.5189 (Holm sobre los 6 rasgos: 1.0000), V de Cramér = 0.12 (n = 160 productos).

### saturacion

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| muy_baja | 40 | 46 | 85 | 94 | 0.351 | [0.27, 0.44] | 8 | 23 |
| descartable | 40 | 54 | 81 | 95 | 0.400 | [0.32, 0.48] | 10 | 20 |
| media | 40 | 47 | 63 | 113 | 0.427 | [0.34, 0.52] | 10 | 17 |
| baja | 40 | 47 | 73 | 109 | 0.392 | [0.31, 0.48] | 12 | 23 |
| alta | 40 | 46 | 87 | 95 | 0.346 | [0.27, 0.43] | 11 | 26 |

χ² = 1.06, p = 0.9008 (Holm sobre los 6 rasgos: 1.0000), V de Cramér = 0.08 (n = 160 productos).

### demanda

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| sin_demanda | 131 | 147 | 259 | 332 | 0.362 | [0.32, 0.41] | 32 | 75 |
| con_demanda | 69 | 93 | 130 | 174 | 0.417 | [0.35, 0.48] | 19 | 34 |

χ² = 0.34, p = 0.5626 (Holm sobre los 6 rasgos: 1.0000), V de Cramér = 0.05 (n = 160 productos).

Costo: mediana 38.000 COP en los productos «sí» frente a 34.000 en los «no» (Mann-Whitney p = 0.9985); ρ de Spearman costo–puntaje = 0.05 (p = 0.4868).

## 5. Primer modelo (regresión logística, validación cruzada)

Etiqueta: 1 si el producto tiene más sí que no, 0 si tiene más no que sí (empates fuera): 160 productos, 51 positivos. Embedding de título: bge-m3. Sin embedding: {'imagen': 0, 'titulo': 0}.

| rasgos | dim. | AUC media | ± sd (repeticiones) | AUC p5–p95 | sd entre pliegues | exactitud balanceada | Brier | Brier base |
|---|---|---|---|---|---|---|---|---|
| estratos | 28 | 0.502 | 0.028 | 0.464–0.539 | 0.101 | 0.525 | 0.244 | 0.217 |
| imagen | 1152 | 0.513 | 0.023 | 0.476–0.543 | 0.103 | 0.523 | 0.218 | 0.217 |
| titulo | 1024 | 0.564 | 0.034 | 0.507–0.610 | 0.083 | 0.538 | 0.217 | 0.217 |
| imagen+titulo | 2176 | 0.553 | 0.034 | 0.508–0.602 | 0.096 | 0.527 | 0.219 | 0.217 |
| todo | 2204 | 0.490 | 0.018 | 0.464–0.513 | 0.098 | 0.510 | 0.242 | 0.217 |

Validación: 5 pliegues estratificados × 10 repeticiones; C de la regresión L2 elegido por validación interna (AUC) dentro de cada pliegue; en las combinaciones cada bloque pesa 1/√dim. La clase mayoritaria da AUC 0.5 y el «Brier base». «sd entre pliegues» es la incertidumbre de una sola partición (≈ 36 productos por pliegue).

Prueba de permutación del mejor conjunto («titulo», AUC 0.564): 100 barajados de etiquetas, en cada uno la AUC máxima de los 5 conjuntos; AUC nula media 0.563, p95 0.664; p = 0.4950.
