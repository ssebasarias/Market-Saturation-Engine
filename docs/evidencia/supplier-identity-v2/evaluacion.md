# Validación de `sg-v2` frente a `sg-v1`

- Generado: 2026-09-27 23:08 (hora local) · BD `mse_dev` (solo lectura) · 7,733 cuentas · 26,382 pares de productos con foto o archivo en común (lectura 44.1 s)
- Comando: `py scripts/analysis/supplier_identity_v2_eval.py --labels docs/evidencia/supplier-identity-v2/validacion-parejas.csv --build cv2.7 --out docs/evidencia/supplier-identity-v2/evaluacion.md`
- Etiquetas: `docs/evidencia/supplier-identity-v2/validacion-parejas.csv` (188 filas, escritas a mano tras revisar títulos, precios, fechas, nombres, ciudades y textos; criterios en la evidencia).

## 1. Recobrado y uniones falsas (sg-v1 / sg-v2)

| conjunto | parejas | unidas por sg-v1 | unidas por sg-v2 |
|---|---:|---:|---:|
| positivas del lote b08 (14 parejas; el trío del reloj cuenta 3) | 14 | 2 | 12 |
| b08 sin Discomercial / TIENDAS TOP (el lote la marca débil) | 13 | 2 | 11 |
| positivas por mención del nombre o el teléfono de la otra cuenta, o por las ciudades (evidencia que ninguna regla usa) | 10 | 0 | 6 |
| positivas por el nombre (sg-v2 usa el nombre: no es independiente) | 22 | 0 | 21 |
| negativas: 60 parejas al azar que comparten una foto con otro precio o título | 60 | 0 | 0 |
| difíciles: muchos listados idénticos sin co-subidas (sin decidir, UNSURE) | 20 | 0 | 0 |

## 2. Precisión de los enlaces nuevos de sg-v2 (los que sg-v1 no tenía)

| enlaces nuevos directos | SAME | UNSURE | DIFF | sin etiqueta | precisión estricta (SAME / todos) | precisión decidida (SAME / (SAME + DIFF)) |
|---:|---:|---:|---:|---:|---:|---:|
| 86 | 54 | 32 | 0 | 0 | 0.63 | 1.00 |

| enlace | SAME | UNSURE | DIFF | sin etiqueta |
|---|---:|---:|---:|---:|
| `co_upload` | 33 | 28 | 0 | 0 |
| `name_catalog` | 23 | 4 | 0 | 0 |

Un par con los dos enlaces cuenta en las dos filas.

## 3. Variantes

| variante | identidades | enlaces nuevos | SAME | UNSURE | DIFF | sin etiqueta | b08 unidas | pos. mención unidas | neg. al azar unidas |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| sg-v2 | 7,529 | 86 | 54 | 32 | 0 | 0 | 12/14 | 6/10 | 0/60 |
| sg-v2 K=2 | 7,514 | 103 | 59 | 44 | 0 | 0 | 12/14 | 9/10 | 0/60 |
| sg-v2 K=4 | 7,535 | 78 | 51 | 27 | 0 | 0 | 12/14 | 6/10 | 0/60 |
| sg-v2 K=5 | 7,538 | 74 | 49 | 25 | 0 | 0 | 12/14 | 5/10 | 0/60 |
| sg-v2 ventana 5 min | 7,533 | 81 | 54 | 27 | 0 | 0 | 12/14 | 6/10 | 0/60 |
| sg-v2 ventana 30 min | 7,523 | 94 | 56 | 37 | 0 | 1 | 12/14 | 7/10 | 0/60 |
| solo co_upload | 7,552 | 61 | 33 | 28 | 0 | 0 | 10/14 | 5/10 | 0/60 |
| solo name_catalog | 7,574 | 27 | 23 | 4 | 0 | 0 | 4/14 | 1/10 | 0/60 |

`sg-v1`: 7,600 identidades. K = mínimo de co-subidas; la ventana es la diferencia máxima entre las primeras subidas de las dos galerías.

## 3b. Perfil de las co-subidas (parejas con ≥ 3)

| parejas | n | pasan el criterio estricto de la revisión | mediana de la mediana Δt (s) | mediana de % idénticas | mediana de co-subidas |
|---|---:|---:|---:|---:|---:|
| ya unidas por sg-v1 (teléfono, URL o nombre) | 28 | 7 | 174 | 0.50 | 14 |
| nuevas SAME con otra evidencia (b08, mención, nombre) | 17 | 11 | 77 | 0.85 | 43 |
| nuevas SAME por catálogo | 16 | 14 | 8 | 0.61 | 12 |
| nuevas UNSURE por catálogo | 28 | 2 | 189 | 0.60 | 6 |

Criterio estricto (el que la revisión usó para marcar SAME solo por catálogo): ≥ 10 co-subidas con mediana ≤ 120 s o ≥ 80 % con el mismo precio y título, o co-subidas en el mismo instante (mediana ≤ 10 s e IDs a ≤ 10). Las parejas que `sg-v1` ya une por teléfono, URL o nombre son el mismo negocio por otra vía: si la mayoría no pasa el criterio, el criterio es conservador y las nuevas UNSURE se parecen a negocios confirmados.

## 4. `cv2.7`: clústeres que bajan de k, por la etiqueta de la unión que los baja

| peor etiqueta de la unión | clústeres que bajan de k | llegan a k = 1 | 2→1 | 3→1 | 3→2 | 4→1 | 4→2 | 4→3 | 5→2 | 5→3 | 5→4 | 6→3 | 6→4 | 6→5 | > 6→3 | > 6→4 | > 6→5 | > 6→6 | > 6→> 6 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SAME | 3,048 | 1,600 | 1,456 | 108 | 504 | 36 | 68 | 259 | 13 | 36 | 167 | 5 | 21 | 106 | 1 | 4 | 13 | 66 | 185 |
| UNSURE | 1,014 | 529 | 496 | 26 | 165 | 7 | 15 | 89 | 2 | 12 | 48 | 1 | 7 | 36 | 0 | 1 | 5 | 20 | 84 |

Grupo de `sg-v2` que une identidades de `sg-v1` = su peor enlace nuevo directo (DIFF > UNSURE > sin etiqueta > SAME). Un clúster cuenta con la peor de las uniones que lo bajan.
