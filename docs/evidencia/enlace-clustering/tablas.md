# Tablas del enlace (generadas por `scripts/t1_tablas.py`)

## 1. Diagnóstico (`diagnostico.json`, `r0_diagnostico.py`)

- Re-simulación de `cv2.8`: 142,465 clústeres (publicado 142,465); partición idéntica: False (166 listados en 29 clústeres difieren, ver evidencia).
- Pares ACCEPT: 653,555; entre clústeres distintos: 486,248.
- Pares de clústeres con ≥ 1 ACCEPT entre ellos: 102,340; por causa: {'enlace<corte': 102187, 'veto': 153}; aristas ACCEPT por causa: {'enlace<corte': 482550, 'veto': 3698}.

| lado menor | pares de clústeres | aristas ACCEPT | enlace mediano | aristas / \|A\|·\|B\| | REJECT | GRAY | ausentes | enlace observado ≥ 0.85 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1-1 | 25,101 | 43,245 | 0.377 | 44% | 15% | 32% | 9% | 1,935 |
| 2-2 | 41,813 | 113,358 | 0.22 | 36% | 13% | 35% | 16% | 1,276 |
| 3-5 | 31,270 | 207,348 | 0.183 | 28% | 11% | 37% | 23% | 509 |
| 6-20 | 3,974 | 112,972 | 0.161 | 28% | 7% | 33% | 32% | 82 |
| 21-200 | 29 | 5,627 | 0.167 | 26% | 1% | 18% | 55% | 3 |

Media ponderada por aristas ACCEPT: aristas 48%, REJECT 8%, GRAY 29%, ausentes 14%. `LOW_SIGNAL` = 64% de los REJECT. Etiquetas SAME sin unir: {'enlace<corte': 210, 'veto': 1}; juez SAME: {'enlace<corte': 65, 'veto': 22}.

## 2. Variantes (`variantes.json`, `r1_variantes.py`)

Etiquetas = validación cruzada de 4 pliegues sobre las 2,551 etiquetas CLAUDE de `cv2.8` (407 SAME/VARIANT): el pliegue medido vuelve a su banda sin etiqueta. Muestra = 1,420 pares del agente-fusion (nunca usados por `cv2.8`); «nuevos» = co-agrupados por la variante y no por `cv2.8`; «arreglados» = clústeres S1–S4 partidos con ≥ 1 copia unida. Cadenas = clústeres nuevos ≥ 10 listados con ≥ 25 % de pares REJECT dentro o sin palabra común en ≥ 50 % de los títulos.

| variante | clústeres | máx. | ≥ 51 | etiquetas P | etiquetas R | nuevos bien/mal (etiquetas) | muestra nuevos +/− | arreglados | cadenas | entregables → ≥ 3 | s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| cv2.8 (base de los pliegues) | | | | 0.8969 | 0.2138 | | | | | | |
| cv2.8 re-simulado (bands-v4pg, cluster-v1) | 142,465 | 90 | 1 | — | — | — | 0 / 0 | 0/51 | 0/0 | 0 | 10.6 |
| bands-v5 (unión de 1–2 listados, D-511) | 132,724 | 92 | 8 | 0.896 | 0.2752 | 25 / 3 | 22 / 7 | 11/51 | 23/1237 | 0 | 9.9 |
| A1 · v5 + uniones obligatorias después del enlace (**cluster-v2**) | 132,570 | 120 | 18 | 0.9041 | 0.3243 | 45 / 4 | 22 / 7 | 11/51 | 27/1238 | 2 | 9.6 |
| A2 · v5 + uniones obligatorias como grupos iniciales | 132,708 | 92 | 9 | 0.8986 | 0.3047 | 38 / 4 | 22 / 8 | 11/51 | 25/1247 | 2 | 13.4 |
| B1 · v5 + promedio sobre pares observados (REJECT y GRAY = 0) | 131,388 | 107 | 11 | 0.9106 | 0.2752 | 27 / 3 | 20 / 9 | 10/51 | 43/1347 | 1 | 53.5 |
| B2 · v5 + promedio observado, GRAY desconocido | 124,480 | 200 | 122 | 0.823 | 0.4226 | 93 / 28 | 40 / 23 | 15/51 | 83/2151 | 6 | 53.1 |
| B3 · B2 con cobertura ≥ 50 % | 128,802 | 115 | 37 | 0.8249 | 0.3587 | 61 / 21 | 34 / 15 | 16/51 | 35/1557 | 0 | 34.7 |
| B4 · B2 con cobertura ≥ 75 % | 131,222 | 92 | 23 | 0.8767 | 0.3145 | 41 / 10 | 28 / 9 | 11/51 | 27/1576 | 0 | 30.4 |
| A1 + B1 | 131,244 | 147 | 19 | 0.9143 | 0.3145 | 43 / 4 | 20 / 9 | 10/51 | 46/1339 | 3 | 38.1 |
| A1 + B3 | 128,697 | 143 | 46 | 0.8325 | 0.4152 | 84 / 24 | 34 / 15 | 16/51 | 38/1542 | 2 | 32.2 |
| A1 sin bands-v5 | 142,233 | 110 | 5 | 0.9153 | 0.2654 | 21 / 0 | 2 / 0 | 0/51 | 4/99 | 2 | 10.4 |
| B3 sin bands-v5 | 134,562 | 110 | 24 | 0.8269 | 0.317 | 46 / 17 | 26 / 10 | 13/51 | 17/1156 | 0 | 39.6 |
| B0 · enlace simple con vetos (media de aristas) | 115,573 | 200 | 396 | 0.6954 | 0.5553 | 139 / 90 | 72 / 62 | 20/51 | 610/1855 | 15 | 20.6 |
| C1 · unión de v5 para fuentes de hasta 5 | 131,033 | 92 | 40 | 0.8405 | 0.3366 | 50 / 16 | 34 / 6 | 12/51 | 42/1695 | 1 | 10.6 |
| C2 · unión de v5 para fuentes de cualquier tamaño | 131,375 | 153 | 97 | 0.8442 | 0.4128 | 81 / 21 | 42 / 7 | 12/51 | 43/1454 | 1 | 9.9 |
| A1 + C1 | 130,907 | 146 | 53 | 0.8449 | 0.3882 | 71 / 19 | 34 / 6 | 12/51 | 46/1686 | 3 | 9.5 |
| A3 · v5 + uniones obligatorias fuera del enlace | 132,517 | 120 | 19 | 0.9007 | 0.3342 | 49 / 5 | 23 / 7 | 11/51 | 30/1253 | 2 | 13.5 |
| A3 sin bands-v5 | 142,098 | 110 | 6 | 0.9174 | 0.2727 | 24 / 0 | 3 / 0 | 1/51 | 5/129 | 2 | 10.9 |
| A3 + C1 | 130,830 | 146 | 52 | 0.8482 | 0.398 | 75 / 19 | 37 / 6 | 12/51 | 52/1702 | 3 | 14.7 |

## 3. Revisión ciega de fusiones nuevas (`revision-resultados.json`, `a2_revision.py`)

Un par al azar de listados de identidades distintas por fusión nueva (fusiones elegidas al azar; en A1/A3 nunca el par etiquetado o juzgado). Anotadores Opus ciegos (sin señales ni variante).

| estrato | fusiones en la población | SAME | VARIANT | DIFFERENT | UNSURE | mismo artículo | IC 95 % |
|---|---:|---:|---:|---:|---:|---:|---|
| A1>v5 | 134 | 23 | 7 | 8 | 2 | 30/38 = 79% | [0.637, 0.889] |
| A3>v5 | 160 | 14 | 4 | 12 | 0 | 18/30 = 60% | [0.423, 0.754] |
| B3>v5 | 7,361 | 10 | 5 | 14 | 1 | 15/29 = 52% | [0.344, 0.686] |
| B4>v5 | 2,772 | 13 | 2 | 15 | 0 | 15/30 = 50% | [0.332, 0.668] |
| C1>v5 | 1,420 | 23 | 4 | 13 | 0 | 27/40 = 68% | [0.52, 0.799] |
| C2>C1 | 420 | 14 | 4 | 7 | 0 | 18/25 = 72% | [0.524, 0.857] |
| ceelike | — | 7 | 3 | 0 | 0 | 10/10 = 100% | [0.722, 1.0] |
| intra_cv2.8 | 25,077 | 20 | 4 | 16 | 0 | 24/40 = 60% | [0.446, 0.737] |
| v5>cv2.8 | 5,632 | 11 | 5 | 13 | 1 | 16/29 = 55% | [0.375, 0.716] |

## 4. Proyección de `cv2.9` (`proyeccion-cv2.9.json`, `p1_proyeccion.py`; usa todas las etiquetas: no es una medida de precisión)

Etiquetas de hoy 2,932 (sin UNSURE) + 10 propuestas de Ceelike; {'ya_en_cv28': 2551, 'nuevas_filas': 279, 'actualizadas': 102}.

| | clústeres | singletons | máx. | 1 identidad | ≤ 2 identidades | ≥ 3 identidades |
|---|---:|---:|---:|---:|---:|---:|
| `cv2.8` (re-simulado) | 142,465 | 105,895 | 90 | 117,388 | 133,505 | 8,960 |
| bands-v5 + etiquetas de hoy | 132,669 | 101,213 | 92 | 111,717 | 122,669 | 10,000 |
| **bands-v5 + cluster-v2 + etiquetas de hoy** | 132,465 | 101,192 | 120 | 111,667 | 122,596 | 9,869 |

| | «únicos» de cv2.8 que dejan de serlo | ≤ 2 → ≥ 3 | entregables → ≥ 3 | entregables únicos que ganan un competidor | entregables que comparten grupo con otro | candidatos → ≥ 3 |
|---|---:|---:|---:|---:|---:|---:|
| cv29_sin_enlace | 5,236 | 9,835 | 6 (top-100 0) | 62 | 300 | 15 |
| cv29 | 5,265 | 9,900 | 14 (top-100 0) | 57 | 321 | 26 |

Ceelike (grupos de sus 6 listados): {'antes_cv28': [3, 1, 1, 1], 'cv29_sin_enlace': [6], 'cv29': [6]}.

