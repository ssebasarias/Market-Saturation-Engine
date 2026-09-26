# Auditoría 2 · vecino visual frente a mismo producto (etiquetas CLAUDE b01–b03)

- Generado por `py scripts/analysis/auditoria2_vecinos.py` el 2026-09-25 22:42 (hora local, UTC-0500).
- BD `mse_dev` (solo lectura: sesión `READ ONLY`), build de clústeres `cv2.5` (foto con corte `2026-09-25T15:00:00-05:00`), identidad `sg-v1`.
- Tablas generadas por script; nada se copió a mano.

## 1. Etiqueta por banda de coseno visual (centroide SigLIP, calculado en la BD)

Positivo = SAME o VARIANT; UNSURE fuera del denominador. Intervalo de Wilson al 95 %.

### 1.1 Todas las colas (sesgadas: `winners` e `intra` buscan pares difíciles)

| visual | pares | SAME | VARIANT | DIFFERENT | UNSURE | P(mismo producto) |
|---|---:|---:|---:|---:|---:|---:|
| < 0.78 | 60 | 1 | 2 | 56 | 1 | 3/59 = 5.1 % [2–14] |
| 0.78–0.85 | 426 | 27 | 11 | 380 | 8 | 38/418 = 9.1 % [7–12] |
| 0.85–0.90 | 171 | 36 | 12 | 117 | 6 | 48/165 = 29.1 % [23–36] |
| 0.90–0.93 | 73 | 25 | 13 | 33 | 2 | 38/71 = 53.5 % [42–65] |
| 0.93–0.953 | 23 | 14 | 4 | 4 | 1 | 18/22 = 81.8 % [61–93] |
| ≥ 0.953 | 30 | 28 | 0 | 1 | 1 | 28/29 = 96.6 % [83–99] |
| sin visual | 117 | 11 | 15 | 85 | 6 | 26/111 = 23.4 % [17–32] |

### 1.2 Cola `gray` (muestra uniforme de los pares candidatos con visual en [0.80, 0.95): b01–b02 sobre los pares de la noche, 26k productos; b03 sobre los pares de `cv2.5`, 145k): estimación sin sesgo por banda

| visual | pares | SAME+VARIANT | DIFFERENT | UNSURE | P(mismo producto) |
|---|---:|---:|---:|---:|---:|
| 0.78–0.85 | 226 | 10 | 213 | 3 | 10/223 = 4.5 % [2–8] |
| 0.85–0.90 | 113 | 25 | 84 | 4 | 25/109 = 22.9 % [16–32] |
| 0.90–0.93 | 46 | 20 | 24 | 2 | 20/44 = 45.5 % [32–60] |
| 0.93–0.953 | 15 | 11 | 3 | 1 | 11/14 = 78.6 % [52–92] |
| **total** | 400 | 66 | 324 | 10 | 66/390 = 16.9 % [14–21] |

### 1.2a Cola `gray`, solo b01–b02 (pares de la noche)

| visual | pares | SAME+VARIANT | DIFFERENT | UNSURE | P(mismo producto) |
|---|---:|---:|---:|---:|---:|
| 0.78–0.85 | 156 | 2 | 152 | 2 | 2/154 = 1.3 % [0–5] |
| 0.85–0.90 | 60 | 9 | 50 | 1 | 9/59 = 15.3 % [8–27] |
| 0.90–0.93 | 22 | 9 | 12 | 1 | 9/21 = 42.9 % [24–63] |
| 0.93–0.953 | 12 | 8 | 3 | 1 | 8/11 = 72.7 % [43–90] |
| **total** | 250 | 28 | 217 | 5 | 28/245 = 11.4 % [8–16] |

### 1.2b Cola `gray`, solo b03 (pares actuales, 145k productos)

| visual | pares | SAME+VARIANT | DIFFERENT | UNSURE | P(mismo producto) |
|---|---:|---:|---:|---:|---:|
| 0.78–0.85 | 70 | 8 | 61 | 1 | 8/69 = 11.6 % [6–21] |
| 0.85–0.90 | 53 | 16 | 34 | 3 | 16/50 = 32.0 % [21–46] |
| 0.90–0.93 | 24 | 11 | 12 | 1 | 11/23 = 47.8 % [29–67] |
| 0.93–0.953 | 3 | 3 | 0 | 0 | 3/3 = 100.0 % [44–100] |
| **total** | 150 | 38 | 107 | 5 | 38/145 = 26.2 % [20–34] |

### 1.3a Cola `winners`: vecinos pendientes (GRAY/ACCEPT) de los candidatos de `cv2.3` (b01–b02)

| visual | pares | SAME+VARIANT | DIFFERENT | UNSURE | P(mismo producto) |
|---|---:|---:|---:|---:|---:|
| < 0.78 | 21 | 1 | 20 | 0 | 1/21 = 4.8 % [1–23] |
| 0.78–0.85 | 97 | 9 | 85 | 3 | 9/94 = 9.6 % [5–17] |
| 0.85–0.90 | 33 | 11 | 21 | 1 | 11/32 = 34.4 % [20–52] |
| 0.90–0.93 | 7 | 5 | 2 | 0 | 5/7 = 71.4 % [36–92] |
| 0.93–0.953 | 1 | 1 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| sin visual | 29 | 2 | 23 | 4 | 2/25 = 8.0 % [2–25] |
| **total** | 188 | 29 | 151 | 8 | 29/180 = 16.1 % [11–22] |

### 1.3b Cola `winners`: vecinos pendientes (GRAY/ACCEPT) de los candidatos de `cv2.5` (b03)

| visual | pares | SAME+VARIANT | DIFFERENT | UNSURE | P(mismo producto) |
|---|---:|---:|---:|---:|---:|
| < 0.78 | 2 | 2 | 0 | 0 | 2/2 = 100.0 % [34–100] |
| 0.78–0.85 | 75 | 13 | 62 | 0 | 13/75 = 17.3 % [10–27] |
| 0.85–0.90 | 11 | 4 | 7 | 0 | 4/11 = 36.4 % [15–65] |
| 0.90–0.93 | 8 | 3 | 5 | 0 | 3/8 = 37.5 % [14–69] |
| 0.93–0.953 | 1 | 1 | 0 | 0 | 1/1 = 100.0 % [21–100] |
| ≥ 0.953 | 3 | 3 | 0 | 0 | 3/3 = 100.0 % [44–100] |
| sin visual | 13 | 4 | 8 | 1 | 4/12 = 33.3 % [14–61] |
| **total** | 113 | 30 | 82 | 1 | 30/112 = 26.8 % [19–36] |

### 1.4 Cola `random` (uniforme en todos los pares candidatos de la noche)

| visual | pares | SAME+VARIANT | DIFFERENT | UNSURE | P(mismo producto) |
|---|---:|---:|---:|---:|---:|
| < 0.78 | 37 | 0 | 36 | 1 | 0/36 = 0.0 % [0–10] |
| 0.78–0.85 | 20 | 0 | 19 | 1 | 0/19 = 0.0 % [0–17] |
| 0.85–0.90 | 6 | 1 | 5 | 0 | 1/6 = 16.7 % [3–56] |
| 0.90–0.93 | 2 | 1 | 1 | 0 | 1/2 = 50.0 % [9–91] |
| 0.93–0.953 | 1 | 0 | 1 | 0 | 0/1 = 0.0 % [0–79] |
| sin visual | 34 | 1 | 32 | 1 | 1/33 = 3.0 % [1–15] |
| **total** | 100 | 3 | 94 | 3 | 3/97 = 3.1 % [1–9] |

## 2. ¿El concepto separa «parecido» de «igual»?

`concept_key` = concepto canónico (`dominio|slug`); «tipo» = `tipo_objeto` normalizado. Solo pares decididos (sin UNSURE).

| relación de concepto | visual < 0.85 | 0.85–0.90 | ≥ 0.90 | sin visual | total P(mismo) |
|---|---:|---:|---:|---:|---:|
| mismo concept_key | 4/18 | 4/11 | 17/18 | 16/23 | 41/70 = 58.6 % [47–69] |
| mismo dominio y tipo, otra clave | 4/19 | 3/11 | 2/3 | 0/20 | 9/53 = 17.0 % [9–29] |
| mismo dominio, otro tipo | 3/71 | 3/27 | 6/14 | 1/9 | 13/121 = 10.7 % [6–18] |
| dominio distinto | 0/41 | 3/11 | 2/6 | 1/12 | 6/70 = 8.6 % [4–17] |
| sin concepto en algún lado | 30/328 | 35/105 | 57/81 | 8/47 | 130/561 = 23.2 % [20–27] |

- De los 69 positivos con concepto en los dos lados, **41** comparten `concept_key` (59 %) y **6** tienen dominios distintos: como filtro duro (bloqueo), el concepto perdería esos pares.
- Con visual ≥ 0.90: mismo `concept_key` 17/18 = 94.4 % [74–99]; el resto (otra clave o sin concepto) 67/104 = 64.4 % [55–73].

Solo la cola `gray` (visual [0.80, 0.95), muestra de probabilidad):

| relación de concepto | pares | P(mismo producto) |
|---|---:|---:|
| mismo concept_key | 19 | 5/19 = 26.3 % [12–49] |
| mismo dominio y tipo, otra clave | 19 | 4/19 = 21.1 % [9–43] |
| mismo dominio, otro tipo | 74 | 7/74 = 9.5 % [5–18] |
| dominio distinto | 25 | 3/25 = 12.0 % [4–30] |
| sin concepto en algún lado | 253 | 47/253 = 18.6 % [14–24] |

## 3. Señales de vecindario: ¿sobresale b del fondo de parecidos de a?

AUC (SAME/VARIANT frente a DIFFERENT; 0.5 = azar). `mrank` y `n85_max` se invierten (menor = más parecido). La zona difícil es visual ≥ 0.78 con los dos embeddings; «ambigua» = visual en [0.85, 0.953), donde las reglas no deciden solas.

| señal | difícil (visual ≥ 0.78) | ambigua (0.85 ≤ visual < 0.953) | cola gray (probabilística) |
|---|---:|---:|---:|
| coseno visual (lo que usan las bandas) | 0.813 (n=705, +170) | 0.720 (n=258, +104) | 0.828 (n=390, +66) |
| coseno de título bge-m3 | 0.778 (n=693, +167) | 0.718 (n=251, +102) | 0.760 (n=378, +63) |
| `p_same` de `ps2` (pares con puntuación) | 0.862 (n=580, +169) | 0.806 (n=241, +104) | 0.838 (n=282, +65) |
| CSLS = 2·cos − r10_a − r10_b | 0.791 (n=705, +170) | 0.718 (n=258, +104) | 0.783 (n=390, +66) |
| gap = cos − max(r10_a, r10_b) | 0.782 (n=705, +170) | 0.694 (n=258, +104) | 0.744 (n=390, +66) |
| rango mutuo (−max(rango a→b, b→a)) | 0.780 (n=705, +170) | 0.727 (n=258, +104) | 0.772 (n=390, +66) |
| vecinos compartidos (Jaccard top-50) | 0.740 (n=705, +170) | 0.667 (n=258, +104) | 0.829 (n=390, +66) |
| −(vecinos ≥ 0.85 del lado más denso) | 0.647 (n=705, +170) | 0.687 (n=258, +104) | 0.568 (n=390, +66) |
| mismo `concept_key` (0/1) | 0.555 (n=705, +170) | 0.546 (n=258, +104) | 0.516 (n=390, +66) |
| visual + 0.05·mismo concepto | 0.821 (n=705, +170) | 0.718 (n=258, +104) | 0.823 (n=390, +66) |
| CSLS + 0.10·mismo concepto | 0.795 (n=705, +170) | 0.712 (n=258, +104) | 0.777 (n=390, +66) |

### 3.1 Rango mutuo con visual ≥ 0.85 (¿b es de los primeros vecinos de a **y** a de los de b?)

| rango mutuo (peor de los dos lados) | pares | P(mismo producto) |
|---|---:|---:|
| 1 (mutuo 1.º) | 37 | 31/37 = 83.8 % [69–92] |
| 2–3 | 36 | 23/36 = 63.9 % [48–78] |
| 4–10 | 46 | 28/46 = 60.9 % [46–74] |
| 11–50 | 79 | 35/79 = 44.3 % [34–55] |
| > 50 / fuera | 89 | 15/89 = 16.9 % [10–26] |

### 3.2 Densidad de parecidos (lado más denso) con visual ≥ 0.85

| vecinos de otros proveedores ≥ 0.85 | pares | P(mismo producto) |
|---|---:|---:|
| 0–2 vecinos ≥ 0.85 | 42 | 31/42 = 73.8 % [59–85] |
| 3–10 | 56 | 36/56 = 64.3 % [51–76] |
| 11–30 | 31 | 18/31 = 58.1 % [41–74] |
| > 30 | 158 | 47/158 = 29.7 % [23–37] |

### 3.2b Uno-a-uno por proveedor (propuesta g), visual ≥ 0.85: listados del proveedor de b que están entre los vecinos ≥ 0.85 de a (máximo de los dos lados)

| listados del otro proveedor cerca | pares | P(mismo producto) |
|---|---:|---:|
| 0–1 (el vecino es el único de su proveedor) | 129 | 70/129 = 54.3 % [46–63] |
| 2–3 | 101 | 37/101 = 36.6 % [28–46] |
| ≥ 4 | 57 | 25/57 = 43.9 % [32–57] |

### 3.3 Regla «sobresale del fondo»: visual ≥ 0.85 y gap ≥ t

| regla | pares aceptados | precisión | recobrado (positivos con visual ≥ 0.85) |
|---|---:|---:|---:|
| gap ≥ 0.00 | 94 | 69/94 = 73.4 % [64–81] | 69/132 |
| gap ≥ 0.03 | 79 | 60/79 = 75.9 % [65–84] | 60/132 |
| gap ≥ 0.05 | 70 | 56/70 = 80.0 % [69–88] | 56/132 |
| gap ≥ 0.08 | 54 | 46/54 = 85.2 % [73–92] | 46/132 |
| gap ≥ 0.10 | 48 | 41/48 = 85.4 % [73–93] | 41/132 |
| gap ≥ 0.15 | 33 | 31/33 = 93.9 % [80–98] | 31/132 |

### 3.4 Modelo combinado (regresión logística, 5 × 5 folds estratificados, fuera de fold), visual ≥ 0.78

n = 705 pares decididos, 170 positivos. Mide si el vecindario y el concepto **añaden** información al coseno visual (no es un modelo para producción).

| variables | AUC fuera de fold |
|---|---:|
| visual | 0.810 |
| visual + título | 0.853 |
| visual + vecindario (rango mutuo, densidad, SNN, gap) | 0.877 |
| visual + título + vecindario | 0.894 |
| visual + título + vecindario + concepto | 0.893 |

## 4. Densidad de parecidos en el universo de `cv2.5`

| medida (listados del universo de `cv2.5`, vecinos visuales de OTRO proveedor en `candidate_pairs`) | valor |
|---|---:|
| listados | 106,964 |
| con ≥ 1 vecino ≥ 0.85 | 61,305 (57.3 %) |
| con ≥ 3 vecinos ≥ 0.85 («2 de 3 vecinos se parecen») | 48,495 (45.3 %) |
| con ≥ 1 vecino ≥ 0.90 | 44,624 (41.7 %) |
| con ≥ 1 vecino ≥ 0.93 | 33,077 (30.9 %) |
| con ≥ 1 vecino ≥ 0.953 | 23,244 (21.7 %) |
| vecinos ≥ 0.85 por listado: mediana / p90 / media | 1 / 56 / 15.57 |
| media por listado en [0.85, 0.90) / [0.90, 0.93) / [0.93, 0.953) / ≥ 0.953 | 8.79 / 3.64 / 1.94 / 1.20 |

- Con las tasas de la cola `gray` b03 (pares actuales) (0.85–0.90: 32.0%; 0.90–0.93: 47.8%; 0.93–0.953: 100.0%), un listado medio tiene 14.37 vecinos de otro proveedor en [0.85, 0.953), de los que **6.50** serían el mismo producto (45 %).
- Con las tasas de la cola `gray` b01–b03 juntas (0.85–0.90: 22.9%; 0.90–0.93: 45.5%; 0.93–0.953: 78.6%), un listado medio tiene 14.37 vecinos de otro proveedor en [0.85, 0.953), de los que **5.20** serían el mismo producto (36 %).
- La media está dominada por los listados de categorías densas (p90 = 56 vecinos ≥ 0.85; mediana 1): el número de «vecinos parecidos» crece con la categoría, no con la competencia por el mismo artículo.

## 5. Recuperación: pares etiquetados que el rebuild de pares (145k productos) ya no contiene

- Positivos (SAME/VARIANT) aún en `candidate_pairs`: 197/199; DIFFERENT: 510/676. El top-50 por producto expulsa sobre todo negativos al crecer el catálogo.
  - positivo fuera: 452306–1890359 visual nan, rango 999/999, vecinos ≥ 0.85 del lado más denso 79 («Dispensador de agua Automático» / «Dispensador de agua para botellón»)
  - positivo fuera: 1007893–1092719 visual 0.813, rango 66/99, vecinos ≥ 0.85 del lado más denso 71 («Cepillo keratina» / «Cepillo Secador Y Moldeador De Aguacate»)

_Tiempo de generación: 65 s._
