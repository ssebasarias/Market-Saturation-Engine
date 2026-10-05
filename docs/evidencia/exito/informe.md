# Orden «éxito» `exito-v0`: validación con los votos del dueño

- Generado por `scripts/analysis/exito_modelo.py` el 2026-10-05 07:26 (hora local); build de rasgos `cv2.9`.
- Etiqueta: voto del dueño, sí = 1 y no = 0 (duda fuera): **199 productos, 48 sí** (24.1%).
- Votos leídos: {"('comprador', 'D')": 14, "('comprador', 'N')": 166, "('comprador', 'S')": 20, "('dueno', 'D')": 1, "('dueno', 'N')": 151, "('dueno', 'S')": 48}.

## 1. Validación cruzada (5 pliegues estratificados × 20 repeticiones)

| conjunto | dim. | AUC media | sd | p5 | p95 | Brier | Brier base | AUC frente al comprador |
|---|---|---|---|---|---|---|---|---|
| categoria | 13 | 0.741 | 0.024 | 0.716 | 0.777 | 0.1691 | 0.1830 | 0.466 |
| vendibilidad | 5 | 0.647 | 0.021 | 0.617 | 0.680 | 0.1882 | 0.1830 | 0.409 |
| cat+vend+tipo | 22 | 0.757 | 0.026 | 0.717 | 0.795 | 0.1711 | 0.1830 | 0.499 |
| todo | 37 | 0.756 | 0.028 | 0.706 | 0.797 | 0.1732 | 0.1830 | 0.486 |
| reglas | 3 | 0.763 | 0.013 | 0.742 | 0.780 | 0.1499 | 0.1830 | 0.531 |

Regresión logística L2 estandarizada, C ∈ [0.01, 0.03, 0.1, 0.3, 1.0] elegido por validación interna (3 pliegues) dentro de cada pliegue. «reglas» = tasa de sí por categoría suavizada (m = 10) × razón de odds por tercil de vendibilidad × razón de odds por `type_kind`, ajustadas dentro de cada pliegue. AUC por repetición con las predicciones fuera de pliegue juntas.

### Sensibilidad: sin los 24 «buenos del dueño»

| conjunto | AUC media | sd | p5 |
|---|---|---|---|
| categoria | 0.690 | 0.034 | 0.636 |
| vendibilidad | 0.588 | 0.023 | 0.557 |
| cat+vend+tipo | 0.703 | 0.033 | 0.665 |
| todo | 0.696 | 0.037 | 0.648 |
| reglas | 0.726 | 0.027 | 0.686 |

## 2. Prueba de permutación

200 barajados de la etiqueta; en cada uno T = la AUC media (3 repeticiones) **máxima** entre los 5 conjuntos. T observado 0.777; nula media 0.534, p95 0.611; **p = 0.0050**.

## 3. Decisión (umbral D-617: AUC p5 ≥ 0.65 y permutación p < 0.05)

Conjuntos que pasan (p5 ≥ 0.65 y permutación p < 0.05): ['categoria', 'cat+vend+tipo', 'todo', 'reglas']. Elegido: **reglas** (reglas transparentes: la mayor AUC media entre los que pasan).

## 4. Comprador (señal secundaria, no entra en el ajuste)

185 productos con voto sí/no de los dos; acuerdo simple 68.1%; tasa de sí del comprador 10.8%. La AUC de las predicciones del dueño frente a sus votos está en la tabla §1.

## 5. Tasas de sí del dueño

### Por categoría (todos)

| valor | productos | sí | tasa de sí | IC 95 % (Wilson) |
|---|---|---|---|---|
| bienestar | 14 | 11 | 0.79 | [0.52, 0.92] |
| salud | 11 | 6 | 0.55 | [0.28, 0.79] |
| belleza | 20 | 10 | 0.50 | [0.30, 0.70] |
| mascotas | 7 | 3 | 0.43 | [0.16, 0.75] |
| otros | 15 | 6 | 0.40 | [0.20, 0.64] |
| hogar | 24 | 4 | 0.17 | [0.07, 0.36] |
| jugueteria | 14 | 2 | 0.14 | [0.04, 0.40] |
| tecnologia | 18 | 2 | 0.11 | [0.03, 0.33] |
| herramientas | 13 | 1 | 0.08 | [0.01, 0.33] |
| vehiculos | 13 | 1 | 0.08 | [0.01, 0.33] |
| moda | 27 | 2 | 0.07 | [0.02, 0.23] |
| bebe | 8 | 0 | 0.00 | [0.00, 0.32] |
| deportes | 15 | 0 | 0.00 | [0.00, 0.20] |

### Por categoría, sin los «buenos del dueño»

| valor | productos | sí | tasa de sí | IC 95 % (Wilson) |
|---|---|---|---|---|
| bienestar | 9 | 6 | 0.67 | [0.35, 0.88] |
| salud | 5 | 3 | 0.60 | [0.23, 0.88] |
| belleza | 17 | 8 | 0.47 | [0.26, 0.69] |
| otros | 14 | 5 | 0.36 | [0.16, 0.61] |
| mascotas | 6 | 2 | 0.33 | [0.10, 0.70] |
| hogar | 22 | 4 | 0.18 | [0.07, 0.39] |
| tecnologia | 17 | 2 | 0.12 | [0.03, 0.34] |
| herramientas | 12 | 1 | 0.08 | [0.01, 0.35] |
| moda | 25 | 2 | 0.08 | [0.02, 0.25] |
| jugueteria | 13 | 1 | 0.08 | [0.01, 0.33] |
| vehiculos | 13 | 1 | 0.08 | [0.01, 0.33] |
| bebe | 8 | 0 | 0.00 | [0.00, 0.32] |
| deportes | 14 | 0 | 0.00 | [0.00, 0.22] |

### Por categoría, votos del comprador

| valor | productos | sí | tasa de sí | IC 95 % (Wilson) |
|---|---|---|---|---|
| herramientas | 13 | 4 | 0.31 | [0.13, 0.58] |
| tecnologia | 17 | 5 | 0.29 | [0.13, 0.53] |
| vehiculos | 12 | 2 | 0.17 | [0.05, 0.45] |
| otros | 14 | 2 | 0.14 | [0.04, 0.40] |
| hogar | 21 | 3 | 0.14 | [0.05, 0.35] |
| salud | 11 | 1 | 0.09 | [0.02, 0.38] |
| moda | 25 | 2 | 0.08 | [0.02, 0.25] |
| belleza | 17 | 1 | 0.06 | [0.01, 0.27] |
| bienestar | 13 | 0 | 0.00 | [0.00, 0.23] |
| jugueteria | 14 | 0 | 0.00 | [0.00, 0.22] |
| mascotas | 7 | 0 | 0.00 | [0.00, 0.35] |
| bebe | 8 | 0 | 0.00 | [0.00, 0.32] |
| deportes | 13 | 0 | 0.00 | [0.00, 0.23] |

### Por banda de vendibilidad (terciles de la muestra)

| valor | productos | sí | tasa de sí | IC 95 % (Wilson) |
|---|---|---|---|---|
| ≥ 51.8 | 67 | 22 | 0.33 | [0.23, 0.45] |
| 29.7–51.8 | 68 | 15 | 0.22 | [0.14, 0.33] |
| < 29.7 | 64 | 11 | 0.17 | [0.10, 0.28] |

### Por `type_kind`

| valor | productos | sí | tasa de sí | IC 95 % (Wilson) |
|---|---|---|---|---|
| hero | 71 | 27 | 0.38 | [0.28, 0.50] |
| sin_medir | 58 | 15 | 0.26 | [0.16, 0.38] |
| catalog | 51 | 5 | 0.10 | [0.04, 0.21] |
| insumo | 19 | 1 | 0.05 | [0.01, 0.25] |

### Por nivel de saturación

| valor | productos | sí | tasa de sí | IC 95 % (Wilson) |
|---|---|---|---|---|
| muy_baja | 41 | 15 | 0.37 | [0.24, 0.52] |
| descartable | 44 | 12 | 0.27 | [0.16, 0.42] |
| alta | 47 | 12 | 0.26 | [0.15, 0.40] |
| baja | 25 | 5 | 0.20 | [0.09, 0.39] |
| media | 42 | 4 | 0.10 | [0.04, 0.22] |

### Por banda de costo

| valor | productos | sí | tasa de sí | IC 95 % (Wilson) |
|---|---|---|---|---|
| baja | 67 | 22 | 0.33 | [0.23, 0.45] |
| media | 68 | 18 | 0.26 | [0.17, 0.38] |
| alta | 64 | 8 | 0.12 | [0.06, 0.23] |

### Por nivel de concepto

| valor | productos | sí | tasa de sí | IC 95 % (Wilson) |
|---|---|---|---|---|
| low | 23 | 8 | 0.35 | [0.19, 0.55] |
| saturated | 69 | 19 | 0.28 | [0.18, 0.39] |
| sin_determinar | 58 | 14 | 0.24 | [0.15, 0.37] |
| high | 25 | 4 | 0.16 | [0.06, 0.35] |
| mid | 24 | 3 | 0.12 | [0.04, 0.31] |

Tiempo: 218 s.
