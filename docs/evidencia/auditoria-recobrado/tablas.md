### Tabla 1 · Ganadores con al menos una copia SAME/VARIANT de otra identidad `sg-v1` no emparejada

| estrato | n | con copia (todo el catálogo) | IC 95 % Wilson | con copia cargada antes del corte T | IC 95 % | + los que solo tienen UNSURE (cota alta) | con ≥ 2 identidades extra (k real ≥ 3) | identidades extra por ganador (media) | por ganador con copia |
|---|---:|---:|---|---:|---|---|---:|---:|---:|
| top20 | 20 | 3 | 15 % [5 %–36 %] | 3 | 15 % [5 %–36 %] | 3 → 15 % [5 %–36 %] | 1 (5 % [1 %–24 %]) | 0.20 | 1.33 |
| 21-2000 | 20 | 1 | 5 % [1 %–24 %] | 1 | 5 % [1 %–24 %] | 4 → 20 % [8 %–42 %] | 0 (0 % [0 %–16 %]) | 0.05 | 1.00 |
| 2001-22710 | 20 | 7 | 35 % [18 %–57 %] | 6 | 30 % [15 %–52 %] | 8 → 40 % [22 %–61 %] | 3 (15 % [5 %–36 %]) | 0.90 | 2.57 |

Estimación estratificada para los 22,710 entregables (pesos 20 / 1,980 / 20,710): con copia **32 %** (IC 95 % normal 13 %–51 %); solo copias cargadas antes del corte 28 % (9 %–46 %).

### Tabla 2 · Pares SAME/VARIANT hallados (sin etiqueta previa, ninguno en el mismo clúster)

| rank_v2 | ganador | copia | identidad copia | etiqueta | cos visual (centroide) | puesto de la copia en el kNN visual del ganador | puesto del ganador en el de la copia | bge | en `candidate_pairs` rv2.2 | banda `cv2.7` (motivo, p_same) | causa |
|---:|---:|---:|---:|---|---:|---:|---:|---:|---|---|---|
| 6 | 651725 | 1012777 | 151329 | SAME alta | 0.7779 | 1 | 60 | 0.6112 | no | — | no_recuperado |
| 6 | 651725 | 1635037 | 13544 | SAME alta | 0.7565 | 2 | 23 | 0.6058 | no | — | no_recuperado |
| 11 | 1653953 | 1654136 | 434757 | VARIANT media | 0.7393 | 1 | 138 | 0.6840 | sí (title_knn_bge) | REJECT (LOW_SIGNAL, 0.005) | banda_REJECT |
| 18 | 1939016 | 2145000 | 13544 | SAME media | 0.6444 | 18327 | 2 | 0.7602 | sí (title_knn_bge) | REJECT (LOW_SIGNAL, 0.001) | banda_REJECT |
| 1471 | 727514 | 723916 | 12108 | VARIANT media | 0.7776 | 1 | 84 | 0.6940 | sí (title_knn_bge,title_knn_minilm) | REJECT (LOW_SIGNAL, 0.008) | banda_REJECT |
| 1471 | 727514 | 723918 | 12108 | VARIANT media | 0.7409 | 6 | 57 | 0.6940 | sí (title_knn_bge,title_knn_minilm) | REJECT (LOW_SIGNAL, 0.006) | banda_REJECT |
| 1471 | 727514 | 723915 | 12108 | VARIANT media | 0.7305 | 11 | 17 | 0.6940 | sí (title_knn_bge,title_knn_minilm) | REJECT (LOW_SIGNAL, 0.004) | banda_REJECT |
| 1471 | 727514 | 723917 | 12108 | VARIANT media | 0.7032 | 26 | 263 | 0.6940 | sí (title_knn_bge,title_knn_minilm) | REJECT (LOW_SIGNAL, 0.002) | banda_REJECT |
| 2820 | 1773658 | 1084095 | 234817 | SAME media | 0.7376 | 3 | 1 | 0.7653 | sí (title_knn_bge,title_knn_minilm) | REJECT (LOW_SIGNAL, 0.030) | banda_REJECT |
| 2954 | 1957313 | 1930726 | 433868 | SAME alta | 0.7454 | 1 | 11 | — | no | — | post_corte |
| 12994 | 369026 | 1969201 | 71123 | VARIANT media | 0.7660 | 1 | 4 | 0.6626 | no | — | no_recuperado |
| 12994 | 369026 | 659248 | 162214 | VARIANT media | 0.6964 | 8 | 1014 | 0.6169 | no | — | no_recuperado |
| 17762 | 2226766 | 1359354 | 42879 | SAME media | 0.7954 | 1 | 16 | 0.8449 | sí (title_knn_bge,visual_knn) | GRAY (GRAY_VISUAL, 0.043) | banda_GRAY |
| 18763 | 2169462 | 1390650 | 36567 | SAME media | — | — | — | 0.6271 | no | — | no_recuperado |
| 20876 | 1916227 | 2093406 | 655110 | SAME alta | 0.8113 | 1 | 16 | 0.5691 | sí (visual_knn) | GRAY (GRAY_VISUAL, 0.030) | banda_GRAY |
| 20876 | 1916227 | 2056928 | 453650 | SAME alta | 0.7767 | 2 | 9 | 0.6158 | no | — | no_recuperado |
| 20876 | 1916227 | 1921993 | 624246 | SAME alta | 0.7466 | 3 | 282 | 0.8233 | sí (title_knn_bge,title_knn_minilm) | — | post_corte |
| 20876 | 1916227 | 2032295 | 13615 | SAME alta | 0.7313 | 4 | 342 | 0.6249 | no | — | no_recuperado |
| 20876 | 1916227 | 2257454 | 948991 | SAME alta | 0.7061 | 7 | 61 | 0.5800 | no | — | no_recuperado |
| 20876 | 1916227 | 1892571 | 335582 | SAME alta | 0.7021 | 8 | 180 | 0.6974 | no | — | no_recuperado |
| 20876 | 1916227 | 2014451 | 215864 | VARIANT media | 0.7109 | 5 | 267 | 0.4486 | no | — | post_corte |
| 20876 | 1916227 | 2014452 | 73779 | VARIANT media | 0.7109 | 6 | 268 | 0.4486 | no | — | no_recuperado |
| 20876 | 1916227 | 2078347 | 85343 | VARIANT media | 0.6720 | 10 | 329 | 0.5620 | no | — | no_recuperado |
| 20876 | 1916227 | 2078494 | 537179 | VARIANT media | 0.6720 | 10 | 330 | 0.5620 | no | — | no_recuperado |
| 21276 | 1840634 | 1006795 | 5381 | SAME alta | 0.8149 | 3 | 1 | — | no | — | post_corte |
| 21276 | 1840634 | 1999773 | 4203 | VARIANT media | 0.6986 | 35 | 2 | 0.7431 | sí (title_knn_bge) | REJECT (LOW_SIGNAL, 0.004) | banda_REJECT |

### Tabla 3 · Causas por par y por ganador

| causa | pares | ganadores (causa de su copia «más cercana a entrar») |
|---|---:|---:|
| banda_GRAY | 2 | 2 |
| banda_REJECT | 8 | 5 |
| no_recuperado | 12 | 3 |
| post_corte | 4 | 1 |
| total | 26 | 11 |

### Tabla 4 · Cuántas copias caen en los primeros puestos de cada carril (60 ganadores, 1,359 candidatos)

| selección | candidatos | SAME/VARIANT | tasa | ganadores con copia | de ellos con copia anterior al corte |
|---|---:|---:|---:|---:|---:|
| foto, puesto 1 | 60 | 9 | 15.0 % | 9 | 7 |
| foto, puestos 1–3 | 179 | 12 | 6.7 % | 9 | 7 |
| foto, puestos 1–10 | 593 | 20 | 3.4 % | 9 | 7 |
| foto, puestos 1–15 | 890 | 22 | 2.5 % | 9 | 7 |
| foto con coseno ≥ 0.78 (umbral de rv2) | 120 | 3 | 2.5 % | 3 | 2 |
| título bge, puestos 1–5 | 305 | 6 | 2.0 % | 6 | 5 |
| foto 1–10 ∪ título 1–5 | 874 | 23 | 2.6 % | 11 | 10 |
| foto 1–3 ∪ título 1–3 | 357 | 14 | 3.9 % | 10 | 9 |
| todos los carriles (incl. palabras clave y búsqueda manual) | 1359 | 26 | 1.9 % | 11 | 10 |

Coseno visual de centroides: copias SAME/VARIANT mediana 0.738 (mín 0.644, máx 0.815, 3/25 ≥ 0.78); vecinos del carril de foto descartados o DIFFERENT mediana 0.725 (14 % ≥ 0.78).
