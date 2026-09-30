# Rotación de stock entre pasadas

Observaciones: 611,592; productos: 233,045

## 1. Observaciones por pasada

| pasada | observaciones | productos | desde (UTC) | hasta (UTC) |
|---|---|---|---|---|
| junio | 717 | 717 | 05-17 15:06 | 06-01 23:35 |
| p1 | 190,203 | 154,102 | 09-25 12:35 | 09-26 04:05 |
| p2 | 208,816 | 154,509 | 09-26 04:07 | 09-28 12:49 |
| p3 | 211,856 | 154,651 | 09-28 12:50 | 09-30 20:20 |

## 2. Cobertura: observaciones por producto

| productos | n | % de los observados |
|---|---|---|
| ≥ 1 pasadas | 233,045 | 100.0 % |
| ≥ 2 pasadas | 169,283 | 72.6 % |
| ≥ 3 pasadas | 61,506 | 26.4 % |
| ≥ 4 pasadas | 145 | 0.1 % |
| ≥ 2 observaciones (cualquier pasada) | 187,274 | 80.4 % |

Combinaciones de pasadas más comunes:

| pasadas | productos |
|---|---|
| p1+p2+p3 | 61,136 |
| p2+p3 | 36,041 |
| p1+p2 | 36,030 |
| p1+p3 | 35,548 |
| p3 | 21,573 |
| p1 | 21,040 |
| p2 | 20,960 |
| junio | 189 |
| junio+p1+p2+p3 | 145 |
| junio+p1+p3 | 79 |

## 3. Calidad del dato de stock (última observación de cada producto)

| condición | productos | % |
|---|---|---|
| sin stock (nulo) | 7 | 0.0 % |
| stock 0 | 1 | 0.0 % |
| relleno (≥ 10,000 o 999/1000/9999) | 13,639 | 5.9 % |
|   de ellos exactamente 1000 | 7,895 | 3.4 % |
|   de ellos ≥ 10,000 | 4,569 | 2.0 % |
| redondo (múltiplo de 100, ≥ 500) | 20,724 | 8.9 % |
| VARIABLE con stock idéntico en todas las variaciones | 12,875 | 5.5 % |
| SIMPLE con ≥ 2 bodegas | 5,403 | 2.3 % |

Stock total (última obs.): p10 20, p25 98, p50 134, p75 418, p90 1000, p99 37265

Valores de stock más repetidos: 100 (39,245), 200 (11,308), 1000 (7,895), 99 (7,024), 500 (5,229), 300 (4,770), 1 (4,197), 98 (3,558), 50 (3,534), 10 (2,985), 150 (2,784), 400 (2,496)

## 4. Deltas de stock entre observaciones separadas ≥ 6 h

Pares consecutivos del mismo producto: 378,547; con ≥ 6 h y stock en ambos: 316,178; separación mediana 42.5 h (p10 7.7, p90 66.7).

| pares | n | % |
|---|---|---|
| pares con relleno en alguno de los dos lados | 18,730 | 5.9 % |
| pares válidos | 297,448 | 94.1 % |
|   igual | 287,452 | 96.6 % |
|   baja (vendió o corrigió) | 8,494 | 2.9 % |
|     baja de 1–9 u | 6,305 | 2.1 % |
|     baja de 10–49 u | 1,636 | 0.6 % |
|     baja ≥ 50 u | 553 | 0.2 % |
|     caída a 0 desde > 20 (retirada/pausa) | 0 | 0.0 % |
|   sube (reposición o corrección) | 1,502 | 0.5 % |

Tamaño de las bajas (sin caídas a 0): p25 1, p50 3, p75 10, p90 33, p99 200
Tamaño de las subidas: p25 1, p50 2, p75 13, p90 157
Subidas a un valor redondo (múltiplo de 100): 71 de 1,502

## 5. Rotación por producto (productos con ≥ 1 par válido: 169,361)

| productos | n | % |
|---|---|---|
| sin movimiento (todos los pares iguales) | 161,709 | 95.5 % |
| con ≥ 1 baja | 6,634 | 3.9 % |
|   bajas totales ≥ 10 u | 1,975 | 1.2 % |
|   bajas totales ≥ 50 u | 581 | 0.3 % |
| con ≥ 1 subida (reposición) | 1,424 | 0.8 % |
| con bajas y subidas | 406 | 0.2 % |
| con caída a 0 desde > 20 | 0 | 0.0 % |

Unidades/día entre los que bajan: p25 0.39, p50 1.32, p75 5.03, p90 15.34, p99 86.6

## 6. Validación con casos


### Por inventario privado (última observación)

| grupo | productos | con alguna baja | bajas ≥ 10 u | u/día p50 (si baja) |
|---|---|---|---|---|
| 0 sin inventario privado | 165,227 | 3.6 % | 1.0 % | 1.17 |
| 1 con inv. privado, rotación 0 | 1,297 | 5.1 % | 1.5 % | 1.27 |
| 2 rotación privada 1–49 | 1,575 | 15.4 % | 5.0 % | 1.99 |
| 3 rotación privada ≥ 50 | 1,262 | 31.3 % | 18.9 % | 6.55 |

### Por proveedores del clúster en cv2.8 (k)

| grupo | productos | con alguna baja | bajas ≥ 10 u | u/día p50 (si baja) |
|---|---|---|---|---|
| k=1 | 99,908 | 3.8 % | 1.1 % | 1.29 |
| k=2 | 27,960 | 4.3 % | 1.3 % | 1.18 |
| k=3–4 | 17,994 | 4.2 % | 1.3 % | 1.37 |
| k=5–10 | 11,955 | 4.2 % | 1.3 % | 1.29 |
| k>10 | 4,972 | 3.0 % | 0.8 % | 1.18 |

### Entregable de cv2.8

| grupo | productos | con alguna baja | bajas ≥ 10 u | u/día p50 (si baja) |
|---|---|---|---|---|
| False | 130,551 | 4.0 % | 1.2 % | 1.26 |
| True | 32,238 | 3.7 % | 1.1 % | 1.32 |

### Tipo (tipo-v2) de los entregables

| grupo | productos | con alguna baja | bajas ≥ 10 u | u/día p50 (si baja) |
|---|---|---|---|---|
| catalog | 14,469 | 3.2 % | 0.9 % | 1.12 |
| hero | 16,903 | 4.3 % | 1.4 % | 1.53 |
| insumo | 866 | 2.9 % | 0.1 % | 0.40 |

### Por categoría del clúster (≥ 1,500 productos con pares)

| grupo | productos | con alguna baja | bajas ≥ 10 u | u/día p50 (si baja) |
|---|---|---|---|---|
| Aseo | 1,641 | 3.8 % | 1.6 % | 2.75 |
| Bebé | 3,446 | 5.6 % | 1.7 % | 1.53 |
| Belleza | 19,267 | 3.6 % | 1.1 % | 1.27 |
| Bienestar | 9,627 | 6.2 % | 2.0 % | 1.48 |
| Bisutería | 6,386 | 5.0 % | 1.3 % | 1.08 |
| Cocina | 11,117 | 3.5 % | 0.9 % | 1.26 |
| Deportes | 5,459 | 3.7 % | 1.0 % | 0.97 |
| Herramientas | 6,807 | 6.6 % | 2.2 % | 1.52 |
| Hogar | 15,043 | 4.2 % | 1.4 % | 1.74 |
| Jugueteria | 7,923 | 1.8 % | 0.5 % | 1.05 |
| Mascotas | 2,632 | 3.8 % | 1.0 % | 1.03 |
| Moda | 17,951 | 4.2 % | 1.1 % | 1.03 |
| Otro | 7,110 | 2.6 % | 0.6 % | 1.11 |
| Ropa Deportiva | 5,093 | 4.3 % | 0.9 % | 0.87 |
| Salud | 6,580 | 5.7 % | 2.1 % | 1.96 |
| Sex Shop | 3,434 | 1.7 % | 0.2 % | 0.67 |
| Tecnologia | 15,884 | 3.0 % | 0.9 % | 1.11 |
| Vehículos | 7,030 | 3.1 % | 0.9 % | 1.10 |

## 7. Stock del inventario privado entre observaciones (≥ 6 h)

| pares | n |
|---|---|
| pares con inventario privado en algún lado | 7,756 |
|   stock privado baja | 543 |
|   igual | 7,123 |
|   sube (nueva separación) | 90 |
|   entradas nuevas (ppi_n sube) | 27 |

CSV por producto: C:/Users/guerr/AppData/Local/Temp/claude/c--Users-guerr-Documents-market-saturation-engine/c5d27778-b551-4d7a-a1e7-9675d46f9ad2/scratchpad/rot_por_producto.csv (169,361 filas)
