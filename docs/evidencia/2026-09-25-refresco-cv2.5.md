# Evidencia · Refresco del pipeline sobre el catálogo ampliado (build `cv2.5`) — 2026-09-25

- **Actor:** agente-refresco (IDs H-270…H-279, D-240…D-249). Rama `desarrollo` (checkout principal), BD `mse_dev`
  (docker `market-saturation-engine-db-1`, puerto 5434). Arreglo de código en `fix/refresco-corte-catalogo`
  (`faa163f`), fusionado por el orquestador en `desarrollo` (`360ef61`).
- **Resultado:** `cv2.5` construido y **publicado a las 21:43** (D-244). Es una **foto con corte
  T = 2026-09-25 15:00 (UTC−5)**: 106,964 listados vendibles cargados antes de T, sobre ≈ 239,000 del catálogo de Dropi
  (π ≈ 0.45; `cv2.3` tenía π ≈ 0.11, H-214). **El juez no corrió en vivo** (`--judge-cache-only`, D-243): solo se
  aplicaron 99 veredictos cacheados; la zona gris la decidió el scorer `ps2` y 842,129 pares siguen GRAY.
- Horas locales de `date` (UTC−5; la BD guarda UTC). Tiempos de cada paso: [`refresco/tiempos.txt`](refresco/tiempos.txt)
  (copia de `raw_data/logs/refresco-tiempos.log`); salidas completas en `raw_data/logs/refresco-<paso>-<hora>.log`
  (fuera de git). Consultas SQL por TCP (`docker exec` se colgaba desde las 13:00).

## 0. Resumen por paso

| paso | comando | inicio | fin | duración | cifra clave |
|---|---|---|---|---:|---|
| 0 higiene | `normalize_products --only-missing` | 11:51:22 | 11:51:50 | 28 s | 10,048 filas |
| 0 hashes | `compute_image_hashes --only-missing` / `--retry-errors` | 11:51:24 | 12:04:42 | 557 + 232 s | 12,462 de 12,490; reintento 31 de 1,602 (1,497 `http_403`) |
| 0 conceptos | `canonicalize_concepts` | 11:52:14 | 12:03:07 | 653 s | 10,722 cadenas → 9,175 conceptos |
| 0 propagación | `propagate_concepts` | 12:03:19 | 12:30:21 | 1,622 s | 2,065 de 59,158 asignados (3.5 %) |
| 0 identidad | `build_supplier_groups --version sg-v1 …` | 12:03:25 | 12:03:29 | 4 s | 5,680 cuentas → 5,551 identidades |
| espera | vectorizador en GPU hasta el corte T (§4) | 14:57 | 19:30 | — | pendientes anteriores a T: 41,928 → 1,534 |
| 1 higiene | `normalize_products --only-missing` | 18:15:30 | 18:16:13 | 43 s | 27,163 filas |
| 1 títulos | `embed_titles --only-missing` | 18:16:19 | 18:40:28 | 1,449 s | MiniLM 27,163 (84.5 s, CPU); bge-m3 109,531 filas / 96,074 textos (1,356 s, 70.8 textos/s) |
| 1 hashes | `compute_image_hashes --only-missing` | 18:16:21 | 18:33:22 | 1,021 s | **cae con `rc=139`** tras ≈ 7,000 imágenes (memoria, H-279) |
| 1 hashes (reintento 1) | `compute_image_hashes --only-missing` | 18:40:44 | 18:58:02 | 1,038 s | 23,626 de 23,655 |
| 2 pares | `build_candidate_pairs --rebuild --chunk 1024 --stats-json docs/evidencia/refresco/pairs-stats-cv2.5.json` | 19:31:56 | 19:50:12 | 1,096 s | **8,133,187 pares** (145,456 productos); pico 6.6 GB |
| 2 enriquecer | `enrich_candidate_pairs --visual-max-img --phash` | 19:50:35 | 20:58:59 | 4,104 s | `visual_max_img` 7,468,140 (2,860 s); `phash_min_hamming` 7,220,992 (1,241 s) |
| 3 scorer | `score_candidate_pairs --version ps2 --pairs-build rv2.1 --summary-json docs/evidencia/refresco/score-ps2-cv2.5.json` | 20:59:20 | 21:06:25 | 425 s | 7,587,298 filas `ps2` |
| 4 identidad | `build_supplier_groups --version sg-v1 --report-out … --json-out …` | 21:07:37 | 21:07:47 | 10 s | 7,104 cuentas → 6,972 identidades |
| 4 clústeres | `build_clusters_v2 --build cv2.5 --bands bands-v2vt --scorer-version ps2 --supplier-identity sg-v1 --judge-cache-only --created-before 2026-09-25T15:00:00-05:00 --summary-json docs/evidencia/cluster-v2/summary-cv2.5.json` | 21:07:56 | 21:16:02 | 486 s | 78,619 PRODUCT, 17,658 FAMILY |
| 5 ganadores | `score_winners_v2 --build cv2.5 --pair-scores-version ps2 --ranking ranking-v2 --json-out docs/evidencia/refresco/winners-cv2.5.json` | 21:16:24 | 21:26:41 | 617 s | **51,298 candidatos, 24,791 entregables** |
| 6 informes | `ranking_report.py`, `label_agreement_report.py`, `supplier_identity_report.py` | 21:28:06 | 21:42:08 | 18 + 36 + 788 s | ver §7 |
| 7 exportación | `export_winners_for_tester.py --build cv2.5 --top 100 --deliverable-only --out docs/evidencia/tester/cv2.5/` | 21:28:16 | 21:28:29 | 12 s | 100 filas; 100/100 fotos responden 200 a `HEAD` |
| 8 publicación | `publish_build --build cv2.5 --notes "…"` | 21:43:02 | 21:43:06 | 4 s | `cv2.5` publicado; `cv2.3` despublicado |

Entre las 12:34 y las 15:10 se adelantaron sin GPU higiene, hashes y MiniLM de lo que ya estaba cargado (§3). En total
la cadena desde el fin de la espera (19:30) hasta la publicación tardó **2 h 13 min**; el tramo más largo es
`enrich_candidate_pairs` (68 min).

## 1. Foto de partida (11:50, SQL)

| qué | valor |
|---|---:|
| productos (todos activos) | 73,034 |
| … creados desde las 07:00 de hoy | 47,076 |
| … sin higiene `h1` | 10,048 |
| proveedores (`suppliers`) | 5,602 |
| embeddings visuales (`product_embeddings`) | 19,407 (0 de hoy) |
| productos con foto y sin embedding visual | 52,697 |
| imágenes / filas de `image_hashes` / hashes no OK | 111,024 / 98,534 / 1,574 |
| embeddings de título (MiniLM / bge-m3) | 25,958 / 25,958 |
| `candidate_pairs` | 746,806 (`rv2.1`, 2026-09-25 00:29) |
| `pair_scores` `ps1` / `ps2` | 701,545 / 701,545 (`rv2.1`) |
| fichas de concepto (`product_concepts`) | 16,909 (LLM 15,873, de ellas 9,017 de hoy; PROPAGATED_TITLE 1,036) |

Ritmo del loader (productos por hora de `created_at`): 08 h 9,580 · 09 h 14,177 · 10 h 13,187 · 11 h 10,804. A las
21:44 había 149,672 productos.

## 2. Paso 0 (mientras corría el vectorizador)

| paso | comando | inicio | fin | duración | cifra clave |
|---|---|---|---|---:|---|
| higiene | `py manage.py normalize_products --only-missing` | 11:51:22 | 11:51:50 | 28 s | 10,048 filas (405 filas/s): PRODUCT 10,033, SHIPPING_FEE 8, SERVICE_OR_ADJUSTMENT 4, TEST_OR_PLACEHOLDER 3 |
| hashes nuevos | `py manage.py compute_image_hashes --only-missing` | 11:51:24 | 12:00:41 | 557 s | 12,490 imágenes, 22.5 img/s: ok 12,462, descarga 25 (`http_403` 15, `too_large` 10), decodificación 3; 0 con el dominio de relleno |
| hashes, reintento | `py manage.py compute_image_hashes --retry-errors` | 12:00:50 | 12:04:42 | 232 s | 1,602 imágenes (46 con el dominio de relleno, resuelto al leer): ok 31, `http_403` 1,497, `too_large` 40, decodificación 22, `timeout` 12 |
| conceptos canónicos | `py manage.py canonicalize_concepts` | 11:52:14 | 12:03:07 | 653 s | 10,722 cadenas → 9,175 conceptos (1,164 fusionados, −14.4 %), 5,745 nuevos; 15,853 de 16,909 fichas con concepto; 1,056 sin identificar; 99 llamadas a bge-m3 (119.4 s) |
| propagación | `py manage.py propagate_concepts` | 12:03:19 | 12:30:21 | 1,622 s | 15,853 semillas, 59,158 objetivos: 2,065 asignados (3.5 %); sin asignar 57,093 (sin vecinos 39,220, similitud baja 14,667, desacuerdo 3,016, top-1 discrepa 190); bge-m3: 991 llamadas, 1,536 s |
| identidad de proveedor | `py manage.py build_supplier_groups --version sg-v1 --report-out … --json-out …` | 12:03:25 | 12:03:29 | 4 s | 5,680 cuentas → 5,551 identidades; 110 grupos de ≥ 2 cuentas (239 cuentas, 129 sobrantes) |

El informe de identidades se reescribió a las 21:07 (paso 4): [`refresco/supplier-groups-cv2.5.md`](refresco/supplier-groups-cv2.5.md)
describe el catálogo que usó el build.

## 3. Vectorizador: CPU, relanzamiento en GPU y memoria (H-270, H-274)

**En CPU (12:06–12:31).** El vectorizador lanzado con `py` (Python 3.14.2 global, `torch 2.10.0+cpu`) cargó SigLIP en
`float32` en la CPU: ciclos de 47–49 productos en 154–220 s (≈ 0.23 productos/s). Como `model_version` incluye el tipo de
dato (`…-fp32-v1` frente a `…-fp16-v1`) y la selección de pendientes exige la misma versión, re-vectorizaba también los
19,362 embeddings `fp16` importados (≈ 72,000 productos ⇒ ≈ 87 h). El proceso ocupaba 9.63 GB. El clasificador de permisos
denegó al agente detenerlo; el agente propuso relanzarlo con el venv de DropTools (D-242).

**En GPU (desde las 12:33, orquestador).** Venv de DropTools (`torch 2.12.0.dev+cu128`) con
`VECTORIZER_TEXT_PER_CYCLE=0 VECTORIZER_COMPILE=false … unified_product_winner --stage vectorizer --skip-checks`:
`model_version = siglip-so400m-patch14-384-fp16-v1`, ciclos de 50 productos en 6–15 s. Ritmo medido: ≈ 15,800–18,500
embeddings/h, limitado por la descarga (3–9 img/s), frente a ≈ 9,700–11,700 productos/h del loader.

**Filas `fp32` y vectores degenerados.** A las 12:33 había 289 filas `fp32-v1` en `product_embeddings` y 397 en
`image_embeddings`; el proceso en GPU las sobrescribió (`ON CONFLICT (product_id)` / `(image_id)`): 0 a las 13:01. Justo
antes de los pares (19:31, SQL): `product_embeddings` 136,699 filas, **todas `fp16-v1`**, 0 nulas, 0 de norma 0, 0 con
norma fuera de 1 ± 0.01; `image_embeddings` 162,878 filas, igual. `build_candidate_pairs` lee ambas tablas **sin filtrar
por `model_version`** (`services/retrieval.py`, `load_visual` y `load_image_embeddings`): esta vez no mezcló versiones
porque solo había una. El vectorizador no escribe vectores nulos: un lote que falla en la inferencia se marca con `None`
y sus imágenes se omiten (`workers/vectorizer.py`, el comentario dice «con ceros» pero el código no los escribe). Un
vector nulo tampoco sería vecino: `l2_normalize` lo deja en cero y su coseno (0) queda bajo `--visual-min 0.78`.

**Memoria (H-274, H-279).** Con el vectorizador en marcha la memoria comprometida de Windows se agotó varias veces
(límite 61.3 GB = 15.3 GB de RAM + 46 GB de paginación en su máximo): a las 12:35 `embed_titles --skip-bge` cayó con
`MemoryError` a los 8 s; a las 18:16–18:33 `compute_image_hashes` cayó con `rc=139` (sin traza, tras ≈ 7,000 imágenes;
Git Bash no podía crear procesos: `fork: Resource temporarily unavailable`) mientras corrían `embed_titles`, el
vectorizador (9.0 GB), Docker/WSL (9.4 GB) y, del dueño, un navegador y un juego. El reintento terminó bien.

**Adelantado sin GPU:** higiene (12:34, 13:33, 15:08: 8,129 / 11,675 / 15,488 filas, 21–31 s), hashes (12:34, 13:37,
15:09: 8,175 / 12,396 / 14,830 imágenes, 361–655 s) y MiniLM (13:34: 66,880 títulos en 199 s; 15:09: 15,488 en 84 s).

## 4. Corte del catálogo y espera (D-240, D-243, H-271, H-275)

**Por qué hace falta un corte (H-271).** `build_clusters_v2` toma como universo todos los listados activos al correr; lo
cargado después de los embeddings y los pares entraría como clústeres de un listado, sin visual y sin pares
(`UNVERIFIED`). En `cv2.4-lab` (SQL, 12:10) eso dejó 15,229 candidatos `UNVERIFIED` (2,701 en `cv2.3`). Arreglo:
`build_clusters_v2 --created-before <ISO con zona>` (D-240; `faa163f`, fusionado en `360ef61`).

**Plan del orquestador (D-243).** La línea «No hay pendientes» no iba a llegar hoy (loader ≈ 15,000/h tras reanudar la
pasada a las 13:56). A las 14:57 fijó T = 2026-09-25T15:00:00-05:00 y pidió esperar a que no quedara ningún producto
con `created_at < T`, fila en `product_images` y sin embedding `fp16-v1`, con plazos a las 16:15, luego 18:15 y por
último 19:30; y construir `cv2.5` con `--judge-cache-only` (la GPU seguía con el vectorizador).

**Curva de la espera** ([`refresco/espera-corte.txt`](refresco/espera-corte.txt), una consulta cada 2–5 min; hay líneas
duplicadas de un bucle anterior que siguió vivo hasta su plazo):

| hora | pendientes anteriores a T | productos en la BD |
|---|---:|---:|
| 14:57 | 41,928 | 107,119 |
| 15:30 | 35,860 | 111,298 |
| 16:12 | 27,807 | 118,814 |
| 17:02 | 19,259 | 125,778 |
| 18:15 (plazo 2) | 9,295 | 135,489 |
| 18:56 | 5,936 | 140,682 |
| **19:30 (plazo final)** | **1,534** | 144,769 |

El descenso fue de 65–230 productos/min: el vectorizador toma los pendientes por `product_id` ascendente (el de Dropi,
no el orden de carga) y los productos anteriores y posteriores al corte están entremezclados.

**Cobertura de la foto (SQL, 19:31, justo antes de los pares; H-275).** 107,119 productos con `created_at < T`, 106,964
activos vendibles (`PRODUCT`):

| listados vendibles anteriores a T | n | camino |
|---|---:|---|
| con embedding visual | 99,965 | visual + texto |
| con fotos en `product_images` y sin embedding visual | 1,451 | solo texto (los no vectorizados a tiempo) |
| sin ninguna fila en `product_images` | 5,548 | solo texto (no tienen galería) |
| con embedding bge-m3 de título | 106,964 | todos |

Al construir los clústeres (21:08) ya eran 100,233 con visual: ≈ 270 recibieron embedding después de los pares y cuentan
como «con visual» sin tener pares visuales.

## 5. Pares: primera medición a ≈ 145,000 productos (H-276, D-241, D-245)

`build_candidate_pairs --rebuild --chunk 1024` (el `--chunk` más pequeño, recomendado en el runbook §6 contra la falta
de memoria, no cambia el resultado; D-245). Universo = **todos** los listados activos vendibles a las 19:32, también los
posteriores a T: el corte lo aplica el clusterizador. Estadísticas: [`refresco/pairs-stats-cv2.5.json`](refresco/pairs-stats-cv2.5.json).

| medida | `rv2.1` de la noche (25,958 productos) | refresco (145,456 productos) |
|---|---:|---:|
| con visual / MiniLM / bge-m3 | — | 136,701 / 135,287 / 135,287 |
| pares | 746,806 | **8,133,187** (7,587,298 entre proveedores) |
| carriles: visual kNN / MiniLM / bge-m3 / `title_core` / pHash | — | 2,488,728 / 3,998,875 / 3,537,320 / 101,258 / 53,032 |
| cálculo | 59 s | 951 s (carga 37 s; visual 254 s; MiniLM 177 s; bge 225 s; pHash 185 s; señales 64 s) |
| escritura (`COPY`) | 12.6 s | 141.5 s |
| total | 71.6 s | 1,093 s |
| memoria privada máxima del proceso | — | 6.59 GB (conjunto de trabajo 4.96 GB) |

`enrich_candidate_pairs --visual-max-img --phash`: **4,104 s** (42 s en la noche). `visual_max_img`: 8,133,187 pares
considerados, 161,914 imágenes, 7,468,140 filas actualizadas; carga 39.5 s, cálculo 12.3 s, **total 2,860 s**: el tiempo
es el `UPDATE candidate_pairs … FROM _cp_upd` de 7.5 millones de filas (esperas de E/S en `pg_stat_activity`).
`phash_min_hamming`: 7,220,992 filas en 1,241 s. Memoria máxima 2.89 GB. Tamaño de `candidate_pairs`: 527 MB antes,
2,556 MB tras el `COPY`, 5,321 MB tras el enriquecimiento (versiones muertas del `UPDATE`).

**Nombre del build de pares (D-241, H-272).** `build_candidate_pairs` escribe `build_version = 'rv2.1'` desde la
constante `services/retrieval.BUILD_VERSION`; el refresco lo respeta (lo que el encargo llamaba `rv2.2`).

## 6. `ps2` y su procedencia (paso 3)

`score_candidate_pairs --version ps2 --pairs-build rv2.1`: 7,587,298 pares entre proveedores puntuados (6,941,345 con
visual), `p_same` mediana 0.00065, p99 0.450, p99.9 0.908; bandas nominales `psb-v2` ACCEPT 41,143 / GRAY 624,520 /
REJECT 6,921,635. Borró las 701,545 filas previas de `ps2` y escribió 7,587,298 en 201.5 s; total 425 s, memoria máxima
7.40 GB. Resumen: [`refresco/score-ps2-cv2.5.json`](refresco/score-ps2-cv2.5.json).

**Procedencia (SQL, 21:07).** Como los dos builds de pares se llaman `rv2.1`, se distinguen por hora y conteo:

| tabla | filas | `pairs_build_version` | hora (UTC−5) | `model_sha1` / `features_hash` |
|---|---:|---|---|---|
| `candidate_pairs` | 8,133,187 (7,587,298 entre proveedores) | `rv2.1` | `created_at` 19:47:49 (todas) | — |
| `pair_scores` `ps2` | **7,587,298** = pares entre proveedores | `rv2.1` | `scored_at` **21:02:57** (todas), posterior a los pares | `fccb9d05…25a42f5` (uno); 7,587,298 con `features_hash` |
| `pair_scores` `ps1` | 701,545 | `rv2.1` | `scored_at` 04:09:41 | sin `model_sha1` ni `features_hash` |

Las filas de `ps1` describen los pares de la noche pero llevan el mismo nombre de build, así que el aviso de D-164/D-172
**no salta** si alguien las lee (H-272 se cumple; ver §7, informe de identidades).

## 7. `cv2.5`: clústeres, ganadores y comparación con `cv2.3` (H-277)

### 7.1 Clústeres (`build_clusters_v2`, resumen: [`cluster-v2/summary-cv2.5.json`](cluster-v2/summary-cv2.5.json))

- Universo: 106,964 listados (100,233 con visual), `options.created_before = 2026-09-25T15:00:00-05:00`; de 8,133,187 pares,
  4,898,282 caen dentro (más 171 de etiquetas); 600 etiquetas CLAUDE.
- Identidades `sg-v1`: 6,386 cuentas → 6,256 identidades en el universo; 1,079 clústeres con menos identidades que
  cuentas, 246 de ellos pasan a ≤ 2.
- Bandas iniciales entre proveedores: ACCEPT 159,397 · GRAY 1,251,460 · REJECT 3,165,526. Juez **solo caché**: 791
  veredictos sobre pares del build, **460 obsoletos** (el listado cambió después del juicio) y 99 aplicados
  (`weak_different` 52, `reject` 34, `accept` 8, `unsure` 5). Scorer `ps2`: de 1,251,418 grises, ACCEPT 6,948 y REJECT
  402,341; **siguen GRAY 842,129**. Bandas finales: ACCEPT 166,353 · GRAY 842,129 · REJECT 3,567,901.
- **78,619 clústeres PRODUCT**: 62,292 de un listado (79.2 %), 12,761 con ≥ 2 proveedores (36,232 productos); máximo 50
  listados; pureza (multi) 0.7774; mayor componente conexa de ACCEPT 13,612. **17,658 familias** (concepto 5,469,
  concepto+bge 3,014, bge 9,175). Verificación SQL: 0 discrepancias de `n_suppliers` y `n_accounts`.
- Tiempos: cálculo 299 s (carga de pares 80 s, scorer 90 s, familias 90 s), escritura 180 s (4,898,453 `pair_decisions`),
  total 486 s; memoria máxima 6.49 GB.

### 7.2 Ganadores (`score_winners_v2 … --ranking ranking-v2`, [`refresco/winners-cv2.5.json`](refresco/winners-cv2.5.json))

74,346 clústeres con ≤ 2 identidades, 74,106 elegibles, **51,298 candidatos** (α 0.10, FDR del conjunto 0.027, corte
P(S ≤ 2) ≥ 0.80); 1,411,343 pares de `pair_decisions`, 321 juzgados para `q`; `q` de 1,682,926 pares grises pendientes
desde `ps2`. ranking-v2: **24,791 entregables**; excluidos (una regla puede excluir junto con otras) por margen bajo
11,662, precio bajo 10,350, margen desconocido 4,524, título genérico 3,574, sin foto 1,149, sin stock 8. Tiempo 617 s,
memoria máxima 5.66 GB.

### 7.3 Cifras frente a `cv2.3` (SQL: [`refresco/resumen-sql-cv2.5.txt`](refresco/resumen-sql-cv2.5.txt))

| medida | `cv2.3` | `cv2.5` |
|---|---:|---:|
| listados en el universo | 25,904 | 106,964 |
| clústeres PRODUCT / de 1 listado | 21,436 / 18,293 (85.3 %) | 78,619 / 62,292 (79.2 %) |
| familias | 3,884 | 17,658 |
| clústeres PRODUCT con 1 / 2 / 3 / 4 / 5+ identidades | 18,828 / 1,954 / 452 / 131 / 71 | 65,858 / 8,488 / 2,310 / 907 / 1,056 |
| candidatos | 16,961 | 51,298 |
| … VERIFIED / PENDING / UNVERIFIED | 5,777 / 8,483 / 2,701 | 21,665 / 27,718 / 1,915 |
| entregables (ranking-v2) | 9,182 | 24,791 |
| … VERIFIED / PENDING / UNVERIFIED | 2,839 / 4,923 / 1,420 | 10,109 / 14,011 / 671 |
| candidatos de 1 identidad y 1 listado | 16,029 | 47,478 |
| candidatos de 2 identidades | 437 | 1,156 |

Productos cargados hoy: 81,060 entran en clústeres PRODUCT de `cv2.5`; 13,556 de ellos en 6,985 clústeres **mezclados**
con productos anteriores a hoy; 55,621 clústeres son solo de productos de hoy y 16,013 solo de anteriores.

### 7.4 Top-10 entregables de `cv2.5` (`rank_v2`; [`refresco/comparacion-cv2.3-cv2.5.txt`](refresco/comparacion-cv2.3-cv2.5.txt))

| # | título | venta / sugerido (COP) | margen | identidades / cuentas | listados | P(S ≤ 2) | estado |
|---:|---|---|---:|---|---:|---:|---|
| 1 | lipoblue boost | 65,000 / 150,000 | 0.567 | 1 / 1 | 1 | 0.9994 | VERIFIED |
| 2 | reloj kairos dama pulso en acero | 97,580 / 225,000 | 0.566 | 1 / 1 | 1 | 0.9994 | VERIFIED |
| 3 | reloj joefox bambu cuero estuch | 55,000 / 170,000 | 0.676 | 1 / 1 | 1 | 0.9994 | VERIFIED |
| 4 | reloj reward metal cronografo | 90,000 / 180,000 | 0.500 | 1 / 1 | 1 | 0.9994 | VERIFIED |
| 5 | 1320g reloj joefox ana-dig metalico | 62,000 / 159,900 | 0.612 | 1 / 1 | 1 | 0.9994 | VERIFIED |
| 6 | k5 reloj matrix + linterna y multiherram | 58,000 / 139,900 | 0.585 | 1 / 1 | 1 | 0.9994 | VERIFIED |
| 7 | smarth g force | 190,000 / 280,000 | 0.321 | 1 / 1 | 1 | 0.9994 | VERIFIED |
| 8 | 2 combo reloj + perfume | 105,000 / 230,000 | 0.543 | 1 / 1 | 1 | 0.9994 | VERIFIED |
| 9 | cepillo de dientes eléctrico sónico | 200,000 / 290,000 | 0.310 | 1 / 1 | 1 | 0.9994 | VERIFIED |
| 10 | malumeta hoverboard 8.5 pulgadas | 624,900 / 924,950 | 0.323 | 1 / 1 | 2 | 0.9994 | VERIFIED |

Los 10 están en la banda 5 con 3 señales (`ranking_breakdown`); `margen` = `margin_est` (relativo). Siguen siendo
listados de un proveedor en la foto; con π ≈ 0.45 esto ya no es solo «sin pareja en una muestra del 11 %», pero la
saturación sigue midiéndose dentro de lo scrapeado y el juez no los verificó en vivo (VERIFIED = sin pares grises o
resueltos por el scorer). Varias son réplicas o productos con restricciones de anuncios (relojes de marca, suplementos,
H-264): el tester lo dirá.

### 7.5 Qué pasó con los ganadores de `cv2.3` (por el producto representativo)

| destino en `cv2.5` | candidatos de `cv2.3` | de ellos entregables | con más identidades |
|---|---:|---:|---:|
| sigue candidato | 12,383 | 6,422 | 351 |
| deja de serlo: > 2 identidades | 612 | 379 | 612 |
| deja de serlo: FDR / lfdr (k ≤ 2) | 3,956 | 2,377 | 1,442 |
| deja de serlo: REJECTED | 10 | 4 | 5 |

- **4,578 de 16,961 candidatos de `cv2.3` (27 %) dejan de serlo**, y la causa es el catálogo ampliado: de los 612 que
  pasan a > 2 identidades, 609 tienen en su clúster listados cargados hoy; de los que dejan de serlo por la FDR con el
  mismo k (2,519, incluidos 5 REJECTED), P(S ≤ 2) media baja de 0.934 a 0.512, las unidades pendientes suben de 5.3 a
  17.3 y 2,507 tienen alguna unidad pendiente hacia un listado cargado hoy; los 1,447 que suben de k (1 → 2) bajan de
  0.956 a 0.264 ([comparación](refresco/comparacion-cv2.3-cv2.5.txt)).
- Top-10 v2 de `cv2.3`: 8 siguen entregables en `cv2.5` (puestos 1, 4, 6, 7, 18, 20, 27 y 28); «nike air» y
  «camiseta centen + balón fut premium» tienen ahora 2 identidades y 2–3 listados (otros proveedores del catálogo
  ampliado) y no son candidatos.

### 7.6 Informes

- [`ranking-v2/informe-cv2.5.md`](ranking-v2/informe-cv2.5.md) (18 s): distribución de candidatos, compuerta, sensibilidad,
  top-50 v1 y v2.
- [`etiquetas-claude/acuerdo-cv2.5.md`](etiquetas-claude/acuerdo-cv2.5.md) (36 s): de las 600 etiquetas CLAUDE, 429 tienen
  puntuación `ps2` (171 pares ya no están en los pares del build); con los umbrales que usa el informe (0.9 / 0.00378),
  88/88 de acuerdo en los pares decididos;
  `band_initial` ACCEPT: 33 SAME/VARIANT frente a 6 DIFFERENT (84.6 %). El texto del informe cita los umbrales de
  `SCORER_V1` (0.9 / 0.00378) aunque puntúa `ps2`, cuyos umbrales de build son `psb-v2` (0.50 / 0.005) (H-278).
- [`refresco/identidad-cv2.5.md`](refresco/identidad-cv2.5.md) (788 s): cuentas frente a identidades. **Ojo (H-278):** el
  script puntúa en memoria con la config por defecto, que usa `ps1` (las 701,545 filas de la noche), no `ps2`; por eso sus
  cifras absolutas (45,153 candidatos con identidades) no coinciden con el build escrito (51,298). La diferencia cuentas →
  identidades (+512 candidatos, +254 VERIFIED, 647 clústeres de 2 cuentas que son 1 identidad) sí es informativa.
- Lista para el tester: [`tester/cv2.5/ganadores.md`](tester/cv2.5/ganadores.md), `ganadores.csv` y
  `hoja-de-etiquetado.md` (100 entregables por `rank_v2`); las 100 fotos respondieron 200 a un `HEAD` a las 21:30
  ([lista](refresco/fotos-head-cv2.5.txt)).

## 8. Publicación (D-244)

`py manage.py publish_build --list` (21:42): `cv2.3` publicado; `cv2.5` `ready` con ganadores. Comprobaciones:

- `py -m pytest -q tests/test_api_v2.py`: **64 passed** (15:34 y 21:42).
- `cv2.5` tiene ganadores puntuados (78,619 filas) e `is_deliverable` calculado (24,791 entregables, `ranking_version`
  `ranking-v2`).
- Cifras sin absurdos: 51,298 candidatos (no 0); 79.2 % de clústeres de un listado, por debajo del 85.3 % de `cv2.3`
  (más catálogo ⇒ más parejas), lejos del 95 %; `UNVERIFIED` bajó de 2,701 a 1,915 candidatos pese a cuadruplicar el
  universo; 0 discrepancias en la verificación SQL.

`publish_build --build cv2.5 --notes "agente-refresco: foto con corte 2026-09-25T15:00-05:00 (--created-before), juez
solo cache, bands-v2vt + ps2 + sg-v1 + ranking-v2"` → «publicado cv2.5 (78,619 PRODUCT, 17,658 FAMILY, 51,298
candidatos) a las 2026-09-26T02:43:06+00:00; despublicado: cv2.3». La API no estaba levantada (`curl` a
`127.0.0.1:8011` sin respuesta): no se comprobó la UI.

**Lo que el build no es:** no tiene juez en vivo (842,129 pares GRAY; el orquestador correrá el juez esta noche como build
posterior); no incluye los ≈ 42,500 productos cargados después de T (149,672 − 107,119 a las 21:44); ≈ 6,700 listados
del universo van por el camino solo texto (106,964 − 100,233 con visual, §4); π ≈ 0.45.

## 9. Escalado a ≈ 240,000 productos (extrapolación)

Medido hoy con el universo de pares de 145,456 productos (y 106,964 en el build). Extrapolación honesta: lineal donde el
coste es por fila o por par, cuadrática donde es kNN exacto (bloques n × n); los pares por producto crecieron de 28.8
(26k) a 55.9 (145k), así que 240k puede dar más de 13 millones.

| paso | medido | a 240k (estimación) | nota |
|---|---|---|---|
| `normalize_products` | 405–680 filas/s | ≈ 7–10 min desde cero | lineal |
| `compute_image_hashes` | 22.5–22.9 img/s (red) | 1.26 img/producto ⇒ ≈ 300,000 imágenes ≈ 3.7 h desde cero | lineal; caídas por memoria (H-279) |
| vectorizador GPU | ≈ 15,800–18,500 productos/h (descarga) | ≈ 13–15 h desde cero; faltan ≈ 100,000 (240k − 137,941 con embedding a las 21:44) ≈ 5.5–6.5 h | lineal; H-218 (fuga en daemon) |
| `embed_titles` | MiniLM ≈ 320 títulos/s (CPU); bge-m3 70.8 textos/s | MiniLM ≈ 12 min; bge ≈ 50 min | lineal |
| `build_candidate_pairs` | 1,093 s; 6.6 GB | cálculo ≈ 951 × (240/145)² ≈ 43 min; ≈ 13–15 M pares; escritura ≈ 4 min; ≈ 11 GB | kNN cuadrático; memoria ~ pares |
| `enrich_candidate_pairs` | 4,104 s para 8.1 M pares | ≈ 1.9–2.1 h | `UPDATE` masivo, lineal en pares: **el cuello** |
| `score_candidate_pairs ps2` | 425 s; 7.4 GB | ≈ 12 min; ≈ 12 GB | lineal |
| `build_clusters_v2` (solo caché) | 486 s; 6.5 GB | ≈ 20–25 min + presupuesto del juez | lineal en pares del universo |
| `score_winners_v2` | 617 s | ≈ 25–30 min | lineal en pares de decisión |
| informes | 842 s (788 s el de identidades) | ≈ 35 min | dos puntuaciones en memoria |
| **cadena tras el vectorizador** | **2 h 13 min** (19:30 → 21:43) | **≈ 5–6 h + juez** | — |

Disco y memoria: la BD pasó de 6.5 GB (19:31) a **15 GB** (21:43): `candidate_pairs` 5.3 GB, `pair_decisions` 2.6 GB
(4,898,453 filas de `cv2.5` más los builds anteriores), `pair_scores` 2.3 GB, `winners_v2` 1.0 GB. En C: quedan
**16 GB libres**. A 240k, `candidate_pairs` rondaría 9 GB tras el enriquecimiento y cada build ≈ 4 GB de `pair_decisions`:
no caben dos builds más sin liberar espacio (borrar builds viejos lo decide el dueño). Con el vectorizador y Docker en
marcha, los pasos de ≈ 11–12 GB no caben en la memoria comprometida (H-274): a esa escala deben correr solos.

## 10. Filas para la cronología

Ya escritas en [`cronologia.md`](../bitacora/cronologia.md) por el agente (12:04, 12:25, 12:30, 12:35, 13:38, 19:30,
19:50, 20:59, 21:16, 21:26, 21:43).
