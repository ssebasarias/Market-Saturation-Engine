# Análisis de votos del «Tinder de productos»

- Generado por `scripts/analysis/votos_analisis.py` el 2026-09-30 17:58 (hora local).
- Entradas: `docs/evidencia/muestra-votos/votos-reales/codigos-2026-09-30.txt`; muestra: `docs/evidencia/muestra-votos/muestra-200.json` (200 productos); ids de la página: `docs/evidencia/muestra-votos/pagina-ids.json` (200).
- Lectura: {'filas': 400, 'votos_validos': 400}. Votantes: 2; productos con al menos un voto: 200.

## 1. Acuerdo entre votantes

| respuestas | productos (≥ 2 votos) | κ Fleiss | IC 95 % (bootstrap) | α Krippendorff | productos con todos los votantes | κ Fleiss (completos) |
|---|---|---|---|---|---|---|
| sí / no / duda | 200 | -0.083 | [-0.177, 0.018] | -0.080 | 200 | -0.083 |
| sí / no (duda = hueco) | 185 | -0.101 | [-0.205, 0.013] | -0.098 | 185 | -0.101 |

Lectura habitual de κ (Landis y Koch): < 0.20 leve, 0.21–0.40 regular, 0.41–0.60 moderado, 0.61–0.80 sustancial, > 0.80 casi perfecto.

### Por pares

| votante A | votante B | n | acuerdo | κ Cohen | n sí/no | acuerdo sí/no | κ sí/no |
|---|---|---|---|---|---|---|---|
| Sebas | Sergio | 200 | 0.630 | -0.060 | 185 | 0.681 | -0.067 |

## 2. Consenso por producto

| clase | productos |
|---|---|
| todos_si | 3 |
| mayoria_si | 0 |
| dividido | 74 |
| mayoria_no | 0 |
| todos_no | 123 |
| pocos_votos | 0 |

### Todos dicen sí (hasta 15)

| id | título | grupo | costo | sí/no/duda |
|---|---|---|---|---|
| v029 | Eliminador Olor baño Peti Poop-Unidad | dueno_bueno | 15000 | 2/0/0 |
| v113 | Proyector Hy300 110v/220v SMART | estratificado | 98000 | 2/0/0 |
| v124 | DermaMag Magnesium Spray | dueno_bueno | 11900 | 2/0/0 |

### Todos dicen no (hasta 15)

| id | título | grupo | costo | sí/no/duda |
|---|---|---|---|---|
| v002 | Kit cilindro twister 250 /revo tp origi | estratificado | 193300 | 0/2/0 |
| v004 | Crema Forge | estratificado | 18000 | 0/2/0 |
| v005 | Alas led Alta gama para moto y carro | estratificado | 28500 | 0/2/0 |
| v006 | Magnesio L-threonato - Satoomi | estratificado | 30000 | 0/2/0 |
| v007 | Olla pitadora de 6 litros | estratificado | 145900 | 0/2/0 |
| v010 | Cyber days enterizo atletic largo 5691 | estratificado | 29900 | 0/2/0 |
| v011 | Cojines navideños x 4 unidades | estratificado | 72000 | 0/2/0 |
| v012 | Caminador Musical Bebe Guia Dino 344B | estratificado | 225000 | 0/2/0 |
| v014 | Conjunto biker y top nike | estratificado | 29000 | 0/2/0 |
| v016 | Abaco Infantil de Madera | estratificado | 19100 | 0/2/0 |
| v017 | Cauchos para peinar X1000 unidades | estratificado | 9900 | 0/2/0 |
| v018 | Bota Rebook Nano X1 Adventure | estratificado | 75000 | 0/2/0 |
| v019 | Repuesto de guadaña profesional | variedades | 349990 | 0/2/0 |
| v021 | Jogger dama vinotinto | estratificado | 15000 | 0/2/0 |
| v022 | exploradora led intermitente roja blanco | estratificado | 85000 | 0/2/0 |

## 3. Perfil de cada votante frente al consenso de los demás

| votante | rol | exp. | votos | cobertura | % sí | % no | % duda | % ya lo vio anunciado | acuerdo con la mayoría de los demás | κ | sesgo de sí | s entre votos | sí en buenos del dueño | sí en variedades | sí en estratificado | con razón |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Sebas | dueno | 0 | 200 | 1.000 | 0.240 | 0.755 | 0.005 | 0.000 | 0.681 | -0.067 | 0.135 | — | 0.542 | 0.150 | 0.206 | 0 |
| Sergio | comprador | 0 | 200 | 1.000 | 0.100 | 0.830 | 0.070 | 0.000 | 0.681 | -0.067 | -0.135 | — | 0.125 | 0.167 | 0.097 | 0 |

«Sesgo de sí» = su tasa de sí menos la de los demás en los mismos productos (positivo = más permisivo). Un κ cercano a 0 con la mayoría de los demás indica un criterio propio o votos al azar. «s entre votos» solo existe si la entrada trae la hora de cada voto (la página no la exporta).

### 3b. Por rol

| rol | votantes | votos | tasa de sí | κ Fleiss sí/no dentro del rol |
|---|---|---|---|---|
| dueno | 1 | 200 | 0.241 | — |
| comprador | 1 | 200 | 0.108 | — |

Mayoría de un rol frente a la de otro (productos donde las dos mayorías existen, sin empate):

| rol A | rol B | productos | acuerdo | κ sí/no |
|---|---|---|---|---|
| comprador | dueno | 185 | 0.681 | -0.067 |

### 3c. «Ya lo vio anunciado»

400 votos traen el dato; 0.000 dicen que ya lo vieron anunciado. Es lo que declara el votante, no una medición.

|  | votos | sí | no | duda | tasa de sí | IC 95 % |
|---|---|---|---|---|---|---|
| ya lo vio anunciado | 0 | 0 | 0 | 0 | — | [—, —] |
| no lo ha visto | 400 | 68 | 317 | 15 | 0.177 | [0.14, 0.22] |

| saturación (build) | productos | fracción media de votantes que lo vieron |
|---|---|---|
| muy_baja | 40 | 0.000 |
| baja | 40 | 0.000 |
| media | 40 | 0.000 |
| alta | 40 | 0.000 |
| descartable | 40 | 0.000 |

ρ de Spearman entre la fracción que lo vio anunciado y `n_proveedores` del build: — (p = —); con el puntaje de consenso: — (p = —).

## 4. Qué rasgos separan el sí del no

Tasa de sí = sí / (sí + no) de los votos, con IC de Wilson al 95 %. La prueba χ² es a nivel de producto (productos con más sí que no frente a más no que sí), porque los votos de un mismo producto no son independientes. Con ≈ 200 productos, un valor con menos de 15 productos casi no informa.

### grupo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| estratificado | 156 | 46 | 253 | 13 | 0.154 | [0.12, 0.20] | 4 | 111 |
| dueno_bueno | 24 | 16 | 32 | 0 | 0.333 | [0.22, 0.47] | 2 | 10 |
| variedades | 20 | 6 | 32 | 2 | 0.158 | [0.07, 0.30] | 0 | 14 |

χ² = 5.33, p = 0.0696 (Holm sobre los 6 rasgos: 0.3481), V de Cramér = 0.19 (n = 141 productos).

### categoria

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| hogar | 25 | 8 | 39 | 3 | 0.170 | [0.09, 0.30] | 0 | 17 |
| moda | 25 | 3 | 45 | 2 | 0.062 | [0.02, 0.17] | 0 | 22 |
| belleza | 20 | 11 | 25 | 4 | 0.306 | [0.18, 0.47] | 2 | 9 |
| tecnologia | 18 | 7 | 28 | 1 | 0.200 | [0.10, 0.36] | 1 | 12 |
| deportes | 16 | 0 | 30 | 2 | 0.000 | [-0.00, 0.11] | 0 | 16 |
| otros | 15 | 8 | 21 | 1 | 0.276 | [0.15, 0.46] | 2 | 8 |
| bienestar | 14 | 10 | 17 | 1 | 0.370 | [0.22, 0.56] | 0 | 4 |
| jugueteria | 14 | 2 | 26 | 0 | 0.071 | [0.02, 0.23] | 0 | 12 |
| vehiculos | 13 | 3 | 22 | 1 | 0.120 | [0.04, 0.30] | 0 | 10 |
| herramientas | 13 | 5 | 21 | 0 | 0.192 | [0.09, 0.38] | 0 | 8 |
| salud | 12 | 8 | 16 | 0 | 0.333 | [0.18, 0.53] | 1 | 5 |
| bebe | 8 | 0 | 16 | 0 | 0.000 | [0.00, 0.19] | 0 | 8 |
| mascotas | 7 | 3 | 11 | 0 | 0.214 | [0.08, 0.48] | 0 | 4 |

χ² = 18.46, p = 0.1026 (Holm sobre los 6 rasgos: 0.4102), V de Cramér = 0.36 (n = 141 productos).

### banda_costo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| baja | 67 | 26 | 104 | 4 | 0.200 | [0.14, 0.28] | 2 | 43 |
| media | 67 | 21 | 108 | 5 | 0.163 | [0.11, 0.24] | 1 | 46 |
| alta | 66 | 21 | 105 | 6 | 0.167 | [0.11, 0.24] | 3 | 46 |

χ² = 0.95, p = 0.6233 (Holm sobre los 6 rasgos: 1.0000), V de Cramér = 0.08 (n = 141 productos).

### tipo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| hero | 79 | 38 | 116 | 4 | 0.247 | [0.19, 0.32] | 2 | 43 |
| catalog | 51 | 4 | 98 | 0 | 0.039 | [0.02, 0.10] | 0 | 47 |
| sin_medir | 50 | 24 | 67 | 9 | 0.264 | [0.18, 0.36] | 4 | 27 |
| insumo | 20 | 2 | 36 | 2 | 0.053 | [0.01, 0.17] | 0 | 18 |

χ² = 8.58, p = 0.0354 (Holm sobre los 6 rasgos: 0.2123), V de Cramér = 0.25 (n = 141 productos).

### saturacion

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| muy_baja | 40 | 20 | 59 | 1 | 0.253 | [0.17, 0.36] | 2 | 22 |
| descartable | 40 | 15 | 57 | 8 | 0.208 | [0.13, 0.32] | 3 | 25 |
| media | 40 | 6 | 73 | 1 | 0.076 | [0.04, 0.16] | 0 | 34 |
| baja | 40 | 7 | 71 | 2 | 0.090 | [0.04, 0.17] | 0 | 33 |
| alta | 40 | 20 | 57 | 3 | 0.260 | [0.17, 0.37] | 1 | 21 |

χ² = 6.83, p = 0.1452 (Holm sobre los 6 rasgos: 0.4356), V de Cramér = 0.22 (n = 141 productos).

### demanda

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| sin_demanda | 131 | 43 | 207 | 12 | 0.172 | [0.13, 0.22] | 4 | 90 |
| con_demanda | 69 | 25 | 110 | 3 | 0.185 | [0.13, 0.26] | 2 | 45 |

χ² = 0.00, p = 1.0000 (Holm sobre los 6 rasgos: 1.0000), V de Cramér = 0.00 (n = 141 productos).

Costo: mediana 68.750 COP en los productos «sí» frente a 34.000 en los «no» (Mann-Whitney p = 0.4841); ρ de Spearman costo–puntaje = -0.00 (p = 0.9476).

## 5. Primer modelo (regresión logística, validación cruzada)

Etiqueta: 1 si el producto tiene más sí que no, 0 si tiene más no que sí (empates fuera): 141 productos, 6 positivos. Embedding de título: bge-m3. Sin embedding: {'imagen': 0, 'titulo': 0}.

| rasgos | dim. | AUC media | ± sd (repeticiones) | AUC p5–p95 | sd entre pliegues | exactitud balanceada | Brier | Brier base |
|---|---|---|---|---|---|---|---|---|
| estratos | 28 | 0.733 | 0.062 | 0.676–0.834 | 0.236 | 0.681 | 0.042 | 0.041 |
| imagen | 1152 | 0.770 | 0.024 | 0.740–0.809 | 0.190 | 0.556 | 0.041 | 0.041 |
| titulo | 1024 | 0.641 | 0.039 | 0.582–0.692 | 0.136 | 0.525 | 0.041 | 0.041 |
| imagen+titulo | 2176 | 0.759 | 0.042 | 0.713–0.824 | 0.177 | 0.615 | 0.041 | 0.041 |
| todo | 2204 | 0.745 | 0.057 | 0.681–0.841 | 0.236 | 0.633 | 0.040 | 0.041 |

Validación: 5 pliegues estratificados × 10 repeticiones; C de la regresión L2 elegido por validación interna (AUC) dentro de cada pliegue; en las combinaciones cada bloque pesa 1/√dim. La clase mayoritaria da AUC 0.5 y el «Brier base». «sd entre pliegues» es la incertidumbre de una sola partición (≈ 36 productos por pliegue).

Prueba de permutación del mejor conjunto («imagen», AUC 0.770): 100 barajados de etiquetas, en cada uno la AUC máxima de los 5 conjuntos; AUC nula media 0.664, p95 0.843; p = 0.2178.
