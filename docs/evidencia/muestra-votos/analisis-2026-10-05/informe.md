# Análisis de votos del «Tinder de productos»

- Generado por `scripts/analysis/votos_analisis.py` el 2026-10-05 15:30 (hora local).
- Entradas: `docs/evidencia/muestra-votos/votos-reales`; muestra: `docs/evidencia/muestra-votos/muestra-200.json` (200 productos); ids de la página: `docs/evidencia/muestra-votos/pagina-ids.json` (200).
- Lectura: {'filas': 600, 'votos_validos': 600}. Votantes: 3; productos con al menos un voto: 200.

## 1. Acuerdo entre votantes

| respuestas | productos (≥ 2 votos) | κ Fleiss | IC 95 % (bootstrap) | α Krippendorff | productos con todos los votantes | κ Fleiss (completos) |
|---|---|---|---|---|---|---|
| sí / no / duda | 200 | 0.046 | [-0.017, 0.112] | 0.047 | 200 | 0.046 |
| sí / no (duda = hueco) | 196 | -0.001 | [-0.100, 0.099] | 0.022 | 166 | 0.027 |

Lectura habitual de κ (Landis y Koch): < 0.20 leve, 0.21–0.40 regular, 0.41–0.60 moderado, 0.61–0.80 sustancial, > 0.80 casi perfecto.

### Por pares

| votante A | votante B | n | acuerdo | κ Cohen | n sí/no | acuerdo sí/no | κ sí/no |
|---|---|---|---|---|---|---|---|
| Alexander | Sebas | 200 | 0.720 | 0.216 | 176 | 0.818 | 0.267 |
| Alexander | Sergio | 200 | 0.710 | 0.013 | 167 | 0.826 | -0.085 |
| Sebas | Sergio | 200 | 0.630 | -0.060 | 185 | 0.681 | -0.067 |

## 2. Consenso por producto

| clase | productos |
|---|---|
| todos_si | 0 |
| mayoria_si | 11 |
| dividido | 14 |
| mayoria_no | 64 |
| todos_no | 111 |
| pocos_votos | 0 |

### Todos dicen no (hasta 15)

| id | título | grupo | costo | sí/no/duda |
|---|---|---|---|---|
| v002 | Kit cilindro twister 250 /revo tp origi | estratificado | 193300 | 0/3/0 |
| v004 | Crema Forge | estratificado | 18000 | 0/3/0 |
| v005 | Alas led Alta gama para moto y carro | estratificado | 28500 | 0/3/0 |
| v007 | Olla pitadora de 6 litros | estratificado | 145900 | 0/3/0 |
| v010 | Cyber days enterizo atletic largo 5691 | estratificado | 29900 | 0/3/0 |
| v011 | Cojines navideños x 4 unidades | estratificado | 72000 | 0/3/0 |
| v012 | Caminador Musical Bebe Guia Dino 344B | estratificado | 225000 | 0/3/0 |
| v016 | Abaco Infantil de Madera | estratificado | 19100 | 0/3/0 |
| v017 | Cauchos para peinar X1000 unidades | estratificado | 9900 | 0/3/0 |
| v018 | Bota Rebook Nano X1 Adventure | estratificado | 75000 | 0/3/0 |
| v019 | Repuesto de guadaña profesional | variedades | 349990 | 0/3/0 |
| v021 | Jogger dama vinotinto | estratificado | 15000 | 0/3/0 |
| v022 | exploradora led intermitente roja blanco | estratificado | 85000 | 0/3/0 |
| v023 | Gotas rco kit 3 goteros de 30ml | estratificado | 387000 | 0/3/0 |
| v024 | Botas Cartelo Hombre Cómodas Casuales | estratificado | 45900 | 0/3/0 |

### Los más divididos (hasta 15)

| id | título | grupo | costo | sí/no/duda |
|---|---|---|---|---|
| v033 | Mammoth | dueno_bueno | 29900 | 1/1/1 |
| v058 | Dropi cup Sérum Capilar Be Bodywise | estratificado | 15000 | 1/1/1 |
| v085 | Gel De Aloe Vera Rosado Hidratante Y Ref | estratificado | 15000 | 1/1/1 |
| v087 | CREMA 345 Dr. Althea 30ML | estratificado | 16000 | 1/1/1 |
| v092 | Combo special arabe advance x6+2perfumer | estratificado | 295000 | 1/1/1 |
| v098 | Depiladora Eléctrica Para Dama | estratificado | 347100 | 1/1/1 |
| v107 | Aceite corporal y capilar de chocolate | estratificado | 4900 | 1/1/1 |
| v121 | Shampoo de rizos 500ml | estratificado | 29000 | 1/1/1 |
| v149 | Hair + bigvital x2 | estratificado | 38000 | 1/1/1 |
| v165 | Maleta t99 | estratificado | 39500 | 1/1/1 |
| v001 | umex Bálsamo Reparador | dueno_bueno | 21000 | 2/1/0 |
| v003 | Combo de taladro y pulidora AM dewalt | estratificado | 128000 | 1/2/0 |
| v006 | Magnesio L-threonato - Satoomi | estratificado | 30000 | 1/2/0 |
| v008 | Pets Vision x 10ml LM | estratificado | 35000 | 1/2/0 |
| v013 | Difusor efecto llama piedras arriba | estratificado | 45000 | 1/2/0 |

## 3. Perfil de cada votante frente al consenso de los demás

| votante | rol | exp. | votos | cobertura | % sí | % no | % duda | % ya lo vio anunciado | acuerdo con la mayoría de los demás | κ | sesgo de sí | s entre votos | sí en buenos del dueño | sí en variedades | sí en estratificado | con razón |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Alexander | dropshipper | 2 | 200 | 1.000 | 0.050 | 0.835 | 0.115 | 0.015 | 0.952 | -0.022 | -0.110 | — | 0.238 | 0.000 | 0.036 | 0 |
| Sebas | dueno | 0 | 200 | 1.000 | 0.240 | 0.755 | 0.005 | 0.000 | 0.783 | 0.041 | 0.162 | — | 0.542 | 0.150 | 0.206 | 0 |
| Sergio | comprador | 0 | 200 | 1.000 | 0.100 | 0.830 | 0.070 | 0.000 | 0.788 | -0.062 | -0.065 | — | 0.125 | 0.167 | 0.097 | 0 |

«Sesgo de sí» = su tasa de sí menos la de los demás en los mismos productos (positivo = más permisivo). Un κ cercano a 0 con la mayoría de los demás indica un criterio propio o votos al azar. «s entre votos» solo existe si la entrada trae la hora de cada voto (la página no la exporta).

### 3b. Por rol

| rol | votantes | votos | tasa de sí | κ Fleiss sí/no dentro del rol |
|---|---|---|---|---|
| dropshipper | 1 | 200 | 0.056 | — |
| dueno | 1 | 200 | 0.241 | — |
| comprador | 1 | 200 | 0.108 | — |

Mayoría de un rol frente a la de otro (productos donde las dos mayorías existen, sin empate):

| rol A | rol B | productos | acuerdo | κ sí/no |
|---|---|---|---|---|
| comprador | dropshipper | 167 | 0.826 | -0.085 |
| comprador | dueno | 185 | 0.681 | -0.067 |
| dropshipper | dueno | 176 | 0.818 | 0.267 |

### 3c. «Ya lo vio anunciado»

600 votos traen el dato; 0.005 dicen que ya lo vieron anunciado. Es lo que declara el votante, no una medición.

|  | votos | sí | no | duda | tasa de sí | IC 95 % |
|---|---|---|---|---|---|---|
| ya lo vio anunciado | 3 | 0 | 3 | 0 | 0.000 | [0.00, 0.56] |
| no lo ha visto | 597 | 78 | 481 | 38 | 0.140 | [0.11, 0.17] |

| saturación (build) | productos | fracción media de votantes que lo vieron |
|---|---|---|
| muy_baja | 40 | 0.000 |
| baja | 40 | 0.000 |
| media | 40 | 0.000 |
| alta | 40 | 0.017 |
| descartable | 40 | 0.008 |

ρ de Spearman entre la fracción que lo vio anunciado y `n_proveedores` del build: 0.27 (p = 0.0001); con el puntaje de consenso: 0.05 (p = 0.4807).

## 4. Qué rasgos separan el sí del no

Tasa de sí = sí / (sí + no) de los votos, con IC de Wilson al 95 %. La prueba χ² es a nivel de producto (productos con más sí que no frente a más no que sí), porque los votos de un mismo producto no son independientes. Con ≈ 200 productos, un valor con menos de 15 productos casi no informa.

### grupo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| estratificado | 156 | 51 | 385 | 32 | 0.117 | [0.09, 0.15] | 5 | 142 |
| dueno_bueno | 24 | 21 | 48 | 3 | 0.304 | [0.21, 0.42] | 7 | 16 |
| variedades | 20 | 6 | 51 | 3 | 0.105 | [0.05, 0.21] | 0 | 20 |

χ² = 26.07, p = 0.0000 (Holm sobre los 6 rasgos: 0.0000), V de Cramér = 0.37 (n = 190 productos).

### categoria

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| hogar | 25 | 9 | 61 | 5 | 0.129 | [0.07, 0.23] | 1 | 24 |
| moda | 25 | 3 | 69 | 3 | 0.042 | [0.01, 0.12] | 0 | 25 |
| belleza | 20 | 12 | 38 | 10 | 0.240 | [0.14, 0.37] | 2 | 14 |
| tecnologia | 18 | 7 | 45 | 2 | 0.135 | [0.07, 0.25] | 1 | 16 |
| deportes | 16 | 0 | 41 | 7 | 0.000 | [0.00, 0.09] | 0 | 16 |
| otros | 15 | 8 | 34 | 3 | 0.190 | [0.10, 0.33] | 1 | 12 |
| bienestar | 14 | 14 | 25 | 3 | 0.359 | [0.23, 0.52] | 3 | 9 |
| jugueteria | 14 | 2 | 39 | 1 | 0.049 | [0.01, 0.16] | 0 | 14 |
| vehiculos | 13 | 3 | 35 | 1 | 0.079 | [0.03, 0.21] | 0 | 13 |
| herramientas | 13 | 5 | 33 | 1 | 0.132 | [0.06, 0.27] | 0 | 13 |
| salud | 12 | 10 | 24 | 2 | 0.294 | [0.17, 0.46] | 3 | 8 |
| bebe | 8 | 1 | 23 | 0 | 0.042 | [0.01, 0.20] | 0 | 8 |
| mascotas | 7 | 4 | 17 | 0 | 0.190 | [0.08, 0.40] | 1 | 6 |

χ² = 23.30, p = 0.0253 (Holm sobre los 6 rasgos: 0.0758), V de Cramér = 0.35 (n = 190 productos).

### banda_costo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| baja | 67 | 33 | 152 | 16 | 0.178 | [0.13, 0.24] | 9 | 54 |
| media | 67 | 24 | 166 | 11 | 0.126 | [0.09, 0.18] | 1 | 62 |
| alta | 66 | 21 | 166 | 11 | 0.112 | [0.07, 0.17] | 2 | 62 |

χ² = 10.25, p = 0.0060 (Holm sobre los 6 rasgos: 0.0238), V de Cramér = 0.23 (n = 190 productos).

### tipo

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| hero | 79 | 44 | 175 | 18 | 0.201 | [0.15, 0.26] | 7 | 65 |
| catalog | 51 | 5 | 144 | 4 | 0.034 | [0.01, 0.08] | 0 | 50 |
| sin_medir | 50 | 27 | 109 | 14 | 0.199 | [0.14, 0.27] | 5 | 43 |
| insumo | 20 | 2 | 56 | 2 | 0.034 | [0.01, 0.12] | 0 | 20 |

χ² = 7.50, p = 0.0577 (Holm sobre los 6 rasgos: 0.1154), V de Cramér = 0.20 (n = 190 productos).

### saturacion

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| muy_baja | 40 | 25 | 89 | 6 | 0.219 | [0.15, 0.30] | 7 | 32 |
| descartable | 40 | 15 | 91 | 14 | 0.142 | [0.09, 0.22] | 1 | 34 |
| media | 40 | 7 | 110 | 3 | 0.060 | [0.03, 0.12] | 0 | 40 |
| baja | 40 | 8 | 105 | 7 | 0.071 | [0.04, 0.13] | 0 | 38 |
| alta | 40 | 23 | 89 | 8 | 0.205 | [0.14, 0.29] | 4 | 34 |

χ² = 16.02, p = 0.0030 (Holm sobre los 6 rasgos: 0.0149), V de Cramér = 0.29 (n = 190 productos).

### demanda

| valor | productos | votos sí | votos no | votos duda | tasa de sí | IC 95 % | productos sí > no | productos no > sí |
|---|---|---|---|---|---|---|---|---|
| sin_demanda | 131 | 48 | 319 | 26 | 0.131 | [0.10, 0.17] | 6 | 118 |
| con_demanda | 69 | 30 | 165 | 12 | 0.154 | [0.11, 0.21] | 6 | 60 |

χ² = 0.70, p = 0.4042 (Holm sobre los 6 rasgos: 0.4042), V de Cramér = 0.06 (n = 190 productos).

Costo: mediana 17.250 COP en los productos «sí» frente a 38.000 en los «no» (Mann-Whitney p = 0.0315); ρ de Spearman costo–puntaje = -0.07 (p = 0.3570).
