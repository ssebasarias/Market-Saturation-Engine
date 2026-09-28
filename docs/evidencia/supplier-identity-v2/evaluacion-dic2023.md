# Validación de `sg-v2` frente a `sg-v1`

- Generado: 2026-09-27 23:56 (hora local) · BD `mse_dev` (solo lectura) · 7,759 cuentas · 26,520 pares de productos con foto o archivo en común (lectura 6.5 s)
- Comando: `py scripts/analysis/supplier_identity_v2_eval.py --labels docs/evidencia/supplier-identity-v2/validacion-parejas.csv --build cv2.7 --out docs/evidencia/supplier-identity-v2/evaluacion-dic2023.md`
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
| 84 | 53 | 31 | 0 | 0 | 0.63 | 1.00 |

| enlace | SAME | UNSURE | DIFF | sin etiqueta |
|---|---:|---:|---:|---:|
| `co_upload` | 32 | 27 | 0 | 0 |
| `name_catalog` | 23 | 4 | 0 | 0 |

Un par con los dos enlaces cuenta en las dos filas.

## 3. Variantes

| variante | identidades | enlaces nuevos | SAME | UNSURE | DIFF | sin etiqueta | b08 unidas | pos. mención unidas | neg. al azar unidas |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| sg-v2 | 7,556 | 84 | 53 | 31 | 0 | 0 | 12/14 | 6/10 | 0/60 |
| sg-v2 K=2 | 7,542 | 99 | 58 | 41 | 0 | 0 | 12/14 | 9/10 | 0/60 |
| sg-v2 K=4 | 7,561 | 78 | 51 | 27 | 0 | 0 | 12/14 | 6/10 | 0/60 |
| sg-v2 K=5 | 7,565 | 73 | 48 | 25 | 0 | 0 | 12/14 | 5/10 | 0/60 |
| sg-v2 ventana 5 min | 7,561 | 78 | 53 | 25 | 0 | 0 | 12/14 | 6/10 | 0/60 |
| sg-v2 ventana 30 min | 7,550 | 92 | 55 | 36 | 0 | 1 | 12/14 | 7/10 | 0/60 |
| solo co_upload | 7,579 | 59 | 32 | 27 | 0 | 0 | 10/14 | 5/10 | 0/60 |
| solo name_catalog | 7,600 | 27 | 23 | 4 | 0 | 0 | 4/14 | 1/10 | 0/60 |
| sin el ajuste de la migración (sg-v2 del 27) | 7,554 | 87 | 54 | 33 | 0 | 0 | 12/14 | 6/10 | 0/60 |

`sg-v1`: 7,626 identidades. K = mínimo de co-subidas; la ventana es la diferencia máxima entre las primeras subidas de las dos galerías.

## 3b. Perfil de las co-subidas (parejas con ≥ 3)

| parejas | n | pasan el criterio estricto de la revisión | mediana de la mediana Δt (s) | mediana de % idénticas | mediana de co-subidas |
|---|---:|---:|---:|---:|---:|
| ya unidas por sg-v1 (teléfono, URL o nombre) | 28 | 7 | 181 | 0.50 | 14 |
| nuevas SAME con otra evidencia (b08, mención, nombre) | 17 | 11 | 77 | 0.84 | 45 |
| nuevas SAME por catálogo | 15 | 15 | 9 | 0.83 | 13 |
| nuevas UNSURE por catálogo | 27 | 2 | 222 | 0.60 | 5 |

Criterio estricto (el que la revisión usó para marcar SAME solo por catálogo): ≥ 10 co-subidas con mediana ≤ 120 s o ≥ 80 % con el mismo precio y título, o co-subidas en el mismo instante (mediana ≤ 10 s e IDs a ≤ 10). Las parejas que `sg-v1` ya une por teléfono, URL o nombre son el mismo negocio por otra vía: si la mayoría no pasa el criterio, el criterio es conservador y las nuevas UNSURE se parecen a negocios confirmados.

## 5. `sg-v2` con el ajuste de la migración (D-434) frente al `sg-v2` del 27

|  | identidades | enlaces por catálogo | enlaces nuevos frente a sg-v1 |
|---|---:|---:|---:|
| `sg-v2` del 27 (sin ajuste) | 7,554 | 142 | 87 |
| `sg-v2` (con ajuste) | 7,556 | 139 | 84 |

| enlace que cae | etiqueta (revisión del autor) | ¿siguen en el mismo grupo? |
|---|---:|---:|
| 10156 / 12067 | UNSURE | no |
| 24933 / 32477 | SAME | sí |
| 65024 / 65102 | UNSURE | no |

Enlaces que aparecen: 0. Grupos de `sg-v2` del 27 que se deshacen (quedan cuentas sueltas): [10156, 12067]; [65024, 65102]. Grupos que se parten en dos o más grupos: ninguno.

| `cv2.7` frente a `sg-v1` | clústeres que bajan de k | llegan a k = 1 | de k > 2 a ≤ 2 |
|---|---:|---:|---:|
| `sg-v2` del 27 (sin ajuste) | 4,068 | 2,131 | 946 |
| `sg-v2` (con ajuste) | 4,059 | 2,126 | 946 |

Clústeres cuyo k sube en 1 frente al `sg-v2` del 27 (uniones de la migración que se deshacen): 10.

## 4. `cv2.7`: clústeres que bajan de k, por la etiqueta de la unión que los baja

| peor etiqueta de la unión | clústeres que bajan de k | llegan a k = 1 | 2→1 | 3→1 | 3→2 | 4→1 | 4→2 | 4→3 | 5→2 | 5→3 | 5→4 | 6→3 | 6→4 | 6→5 | > 6→3 | > 6→4 | > 6→5 | > 6→6 | > 6→> 6 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| SAME | 3,046 | 1,600 | 1,456 | 108 | 504 | 36 | 68 | 259 | 13 | 36 | 167 | 5 | 21 | 106 | 1 | 4 | 13 | 67 | 182 |
| UNSURE | 1,013 | 526 | 493 | 26 | 167 | 7 | 15 | 87 | 2 | 12 | 47 | 1 | 7 | 38 | 0 | 1 | 4 | 19 | 87 |

Grupo de `sg-v2` que une identidades de `sg-v1` = su peor enlace nuevo directo (DIFF > UNSURE > sin etiqueta > SAME). Un clúster cuenta con la peor de las uniones que lo bajan.
