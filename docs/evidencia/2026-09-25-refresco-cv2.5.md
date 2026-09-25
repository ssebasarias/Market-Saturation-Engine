# Evidencia · Refresco del pipeline sobre el catálogo ampliado (build `cv2.5`) — 2026-09-25

- **Actor:** agente-refresco (IDs H-270…H-279, D-240…D-249). Rama `desarrollo` (checkout principal), BD `mse_dev`
  (docker `market-saturation-engine-db-1`, puerto 5434). Arreglo de código aparte en `fix/refresco-corte-catalogo`
  (worktree `../mse-wt-refresco`, commit `faa163f`, sin fusionar).
- **Estado (12:40): paso 0 completo; vectorizador en GPU desde las 12:33; pasos 1–9 en espera de «No hay pendientes».** Antes, bloqueado en el paso 1 (12:31). El vectorizador visual que debía correr en la GPU corre en la **CPU**
  (H-270): ≈ 0.23 productos/s y re-vectoriza también los 19,362 productos que ya tenían embedding. Sin embeddings visuales
  de los productos nuevos no tiene sentido construir pares, puntuarlos ni armar `cv2.5`. No se ejecutaron los pasos 1–9.
- Horas locales de `date` (UTC−5). Los tiempos de cada paso salen de `raw_data/logs/refresco-tiempos.log` (fuera de git);
  las salidas completas, de `raw_data/logs/refresco-<paso>-<hora>.log`.

## 1. Foto de partida (11:50, SQL)

Consulta: `snapshot.sql` del agente (conteos directos sobre `mse_dev`).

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

Ritmo del loader (productos por hora de `created_at`, hora local): 08 h 9,580 · 09 h 14,177 · 10 h 13,187 · 11 h 10,804.

## 2. Paso 0 (mientras corría el vectorizador)

| paso | comando | inicio | fin | duración | cifra clave |
|---|---|---|---|---:|---|
| higiene | `py manage.py normalize_products --only-missing` | 11:51:22 | 11:51:50 | 28 s | 10,048 filas (405 filas/s): PRODUCT 10,033, SHIPPING_FEE 8, SERVICE_OR_ADJUSTMENT 4, TEST_OR_PLACEHOLDER 3 |
| hashes nuevos | `py manage.py compute_image_hashes --only-missing` | 11:51:24 | 12:00:41 | 557 s | 12,490 imágenes, 22.5 img/s: ok 12,462, descarga 25 (`http_403` 15, `too_large` 10), decodificación 3; 0 con el dominio de relleno |
| hashes, reintento | `py manage.py compute_image_hashes --retry-errors` | 12:00:50 | 12:04:42 | 232 s | 1,602 imágenes (46 con el dominio de relleno, resuelto al leer): ok 31, `http_403` 1,497, `too_large` 40, decodificación 22, `timeout` 12 |
| conceptos canónicos | `py manage.py canonicalize_concepts` | 11:52:14 | 12:03:07 | 653 s | 10,722 cadenas → 9,175 conceptos (1,164 fusionados, −14.4 %), 5,745 nuevos; 15,853 de 16,909 fichas con concepto; 1,056 sin identificar; 99 llamadas a bge-m3 (119.4 s) |
| propagación | `py manage.py propagate_concepts` | 12:03:19 | 12:30:21 | 1,622 s | 15,853 semillas, 59,158 objetivos: 2,065 asignados (3.5 %); sin asignar 57,093 (sin vecinos 39,220, similitud baja 14,667, desacuerdo 3,016, top-1 discrepa 190); bge-m3: 991 llamadas, 1,536 s (con la GPU libre: el vectorizador corre en CPU) |
| identidad de proveedor | `py manage.py build_supplier_groups --version sg-v1 --report-out docs/evidencia/refresco/supplier-groups-cv2.5.md --json-out docs/evidencia/refresco/supplier-groups-cv2.5.json` | 12:03:25 | 12:03:29 | 4 s | 5,680 cuentas → 5,551 identidades; 110 grupos de ≥ 2 cuentas (239 cuentas, 129 sobrantes); filas nuevas 875, cambiadas 2 |

`build_supplier_groups` se debe repetir justo antes de `build_clusters_v2` (el loader crea cuentas; runbook §2.3 nota 5c):
su informe de las 12:03 describe el catálogo de esa hora, no el del build.

## 3. El bloqueo: el vectorizador corre en la CPU (H-270)

El vectorizador lo lanzó el orquestador a las 12:06 con `py manage.py unified_product_winner --stage vectorizer`
(log `raw_data/logs/vectorizer-20260925.log`). Lo que dice su log y lo que se midió:

- `[WARNING] vectorizer: CUDA no disponible — usando CPU. El vectorizer va a ser MUY lento.` y
  `Cargando modelo google/siglip-so400m-patch14-384 (dtype=torch.float32, device=cpu)`.
- `py` (Python 3.14.2 global) tiene `torch 2.10.0+cpu` (`torch.cuda.is_available() = False`).
- Ciclos 2–4: 49 productos en 215.8 s, 48 en 220.4 s, 47 en 153.8 s (0.3 img/s) ⇒ ≈ 0.23 productos/s.
- **Re-vectoriza lo que ya estaba hecho.** `model_version` incluye el tipo de dato (`…-fp32-v1` en CPU, `…-fp16-v1` en
  GPU; `workers/vectorizer_components/model_loader.py`) y la selección de pendientes exige un embedding **de la misma
  versión** (`workers/vectorizer.py`, `_fetch_pending_products`). Los 19,362 embeddings existentes son `fp16`
  (importados de DropTools), así que para el proceso en CPU todos los productos activos con foto están pendientes:
  ≈ 72,000 productos ⇒ ≈ 87 h a este ritmo. A las 12:20 ya había 147 filas `fp32` (unas 45 de ellas sustituyen
  embeddings `fp16`, porque el total `fp16` bajó de 19,407 a 19,362).
- **Memoria.** El proceso ocupa 9.63 GB privados; a las 12:22 la máquina tenía 0.2 GB de RAM física libre y 1.5 GB de
  memoria comprometible libre, y un `import torch` en otro proceso falló con
  `OpenBLAS error: Memory allocation still failed after 10 retries`.

**Qué haría falta (no ejecutado; propuesta D-242).** El entorno de DropTools
(`C:/Users/guerr/Documents/DropTools/venv`, también Python 3.14.2) tiene `torch 2.12.0.dev20260408+cu128`,
`transformers 5.8.1`, Django 5.2, psycopg2 y pgvector; con él, a las 12:23, `django.setup()` del proyecto MSE, la
importación del vectorizador y de su descargador funcionan y `torch.cuda.is_available() = True` (RTX 4060, 7.44 GB
libres). Le faltan `imagehash` (lo importan las comprobaciones de sistema de Django a través de las URL) y
`sentence_transformers` (pase de texto MiniLM del vectorizador, tabla v1 `product_text_embeddings`, que el pipeline v2
no lee). Relanzamiento propuesto, **después de detener el proceso en CPU** (el clasificador de permisos denegó al
agente detener un proceso del orquestador; lo decide el orquestador o el dueño):

```bash
cd C:/Users/guerr/Documents/market-saturation-engine
PYTHONIOENCODING=utf-8 VECTORIZER_TEXT_PER_CYCLE=0 VECTORIZER_COMPILE=false \
  C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner \
  --stage vectorizer --skip-checks >> raw_data/logs/vectorizer-20260925.log 2>&1
```

- `--skip-checks`: evita las comprobaciones de sistema (importan las vistas y `imagehash`); el comando instancia el
  worker directamente.
- `VECTORIZER_TEXT_PER_CYCLE=0`: salta el pase de texto (necesita `sentence_transformers`; tabla v1).
- `VECTORIZER_COMPILE=false`: `torch.compile` con `reduce-overhead` necesita triton, que en Windows suele faltar, y
  falla en la primera pasada, no al compilar (no probado aquí; prudencia).
- Con GPU la versión es `…-fp16-v1`: coincide con los 19,362 existentes, así que solo quedan pendientes los productos
  nuevos y las ≈ 150 filas `fp32` que dejó la corrida en CPU.
- Conviene una prueba con `--one-cycle` antes del daemon. **No medido:** el rendimiento en GPU de este vectorizador (la
  corrida de hoy es la primera; el runbook §3 ya lo decía).

### 3a. Relanzamiento en GPU (orquestador, 12:33)

El orquestador detuvo el proceso en CPU a las 12:31 y relanzó el vectorizador con el Python del venv de DropTools
(D-242): `model_version = siglip-so400m-patch14-384-fp16-v1`, ciclos de 50 productos en 8–11 s (6–9 img/s). Filas
`fp32-v1` que dejó la corrida en CPU (SQL, 12:33): 289 en `product_embeddings` y 397 en `image_embeddings` (no ≈ 150).
El proceso en GPU las sobrescribe: su selección de pendientes exige una fila `fp16` del producto y el escritor hace
`ON CONFLICT (product_id)` / `ON CONFLICT (image_id)`. `build_candidate_pairs` lee `product_embeddings` e
`image_embeddings` **sin filtrar por `model_version`** (`services/retrieval.py`, consultas de `embedding_visual`), así que
si quedaran filas `fp32` mezclaría versiones: se cuentan justo antes del paso 2 (§8).

**Filas `fp32` a las 13:01 (SQL por TCP):** 0 en `product_embeddings` y 0 en `image_embeddings`; `fp16`: 27,987 filas de
producto. El proceso en GPU ya sobrescribió las 289 + 397 filas de la corrida en CPU, así que `build_candidate_pairs` no
mezclará versiones (se vuelve a contar antes del paso 2).

**Ritmo y espera (13:01).** 86,774 productos; 52,593 activos con foto y sin embedding `fp16`. El vectorizador escribió
8,621 embeddings en 28 min (≈ 18,500/h) mientras el loader cargó ≈ 13,700 productos en 70 min (≈ 11,700/h): el atraso
baja ≈ 7,000/h, así que «No hay pendientes» llegaría hacia las 20:30 si ambos ritmos se mantienen (estimación, no
medición). El vectorizador toma los pendientes por `product_id` ascendente y el `product_id` es el de Dropi, no el orden
de carga: cada ciclo toma los 50 pendientes de menor `product_id`, también los recién cargados, así que los productos
anteriores a un corte con `product_id` alto esperan casi tanto como la cola entera. Por eso se espera la línea.

**Ritmo a las 13:33 (SQL).** 92,838 productos; 37,126 embeddings `fp16`; 49,541 pendientes. En 31 min el vectorizador
escribió 9,139 (≈ 17,700/h), el loader cargó 6,064 (≈ 11,700/h) y el atraso bajó 3,052 (≈ 5,900/h): **a este ritmo
«No hay pendientes» llega hacia las 21:30–22:30** (≈ 8.4 h), casi con el fin de la pasada `deep` (≈ 22:00–23:00), y no
en ≈ 2 h. Los ciclos tardan 7–15 s para ≈ 48 imágenes (3–7 img/s), así que el límite parece la descarga, no la GPU.
Opciones que acortarían la espera (las decide el orquestador; el agente no toca procesos ajenos): pausar el loader
hasta que el vectorizador alcance la cola (≈ 2.8 h para 49,541 a 17,700/h; los `jsonl` esperan en `raw_data/`), o
relanzar el vectorizador con más productos por ciclo (`VECTORIZER_PRODUCTS_PER_CYCLE`, defecto 50; no medido).

**Adelantado sin GPU mientras tanto:** `normalize_products --only-missing` (12:34, 8,129 filas, 21 s; 13:34, 11,675
filas, 21 s), `compute_image_hashes --only-missing` (12:34–12:40: 8,175 imágenes, 361 s, 6 `MemoryError` de
decodificación) y la parte MiniLM de `embed_titles` (`--only-missing --skip-bge`, 13:34–13:37: 66,880 títulos,
60,837 textos distintos, 199 s en CPU). La parte bge-m3 (Ollama, GPU) espera al vectorizador.

### 3b. Memoria comprometida agotada (H-274, 12:35)

Con el vectorizador en GPU en marcha, `embed_titles --only-missing --skip-bge` (lanzado para adelantar la parte de CPU)
cayó a los 8 s con `MemoryError` y `compute_image_hashes --only-missing` registró `MemoryError` sueltos. Windows: límite
de memoria comprometida 61.3 GB (15.3 GB de RAM + 46 GB de paginación, en su máximo), 0.1 GB libres; `vmmemWSL` 11.5 GB,
vectorizador 10.6 GB (reserva de CUDA; 0.4 GB en uso real), `dwm` 2.2 GB, `llama-server` 2.1 GB. Los pasos pesados
esperan a que el vectorizador se detenga. Primer intento de `embed_titles` fallido por memoria (queda un reintento).

## 4. Foto del catálogo de un build con el loader en marcha (H-271, D-240)

El loader sigue cargando 10,000–14,000 productos por hora. Un producto que llega **después** del vectorizador, de
`embed_titles` o de `build_candidate_pairs` no tiene embedding visual, embedding de título ni pares, pero
`build_clusters_v2` toma como universo **todos** los listados activos en el momento de correr
(`services/clustering_v2/data.load_catalog`). Esos listados entran como clústeres de un listado, con k = 1, sin pares y
sin visual: `UNVERIFIED`, y la mayoría pasan a candidatos. Ya ocurrió en el build de laboratorio `cv2.4-lab`
(SQL, 12:10): de 35,147 clústeres PRODUCT, 12,421 son solo de productos de hoy (sin pares en `rv2.1`) y hay 15,229
candidatos `UNVERIFIED` (frente a 2,701 en `cv2.3`); 93.3 % de sus clústeres tienen un listado (85.3 % en `cv2.3`).

Arreglo (rama `fix/refresco-corte-catalogo`, commit `faa163f`, **sin fusionar**): `build_clusters_v2 --created-before
<ISO con zona>` limita el universo a `products.created_at <= corte` y lo guarda en `summary.options.created_before`.
Tres tests nuevos (`tests/test_cluster_v2_created_before.py`); con `tests/test_cluster_v2_db.py`: 20 en verde.
El corte natural es la hora de la última línea «No hay pendientes» del vectorizador (todo lo creado antes tiene
embedding visual); antes de `embed_titles` y de los pares hay que repetir `normalize_products --only-missing` y
`compute_image_hashes --only-missing` para cubrir hasta ese corte.

## 5. Nombre del build de pares (D-241)

`build_candidate_pairs` no tiene opción de versión: escribe `build_version = 'rv2.1'` desde la constante
`services/retrieval.BUILD_VERSION`, y `score_candidate_pairs --pairs-build` (defecto `rv2.1`) lee las filas de ese
nombre, así que `--pairs-build rv2.2` fallaría con «candidate_pairs build 'rv2.2' is empty». El refresco respeta el
mecanismo existente: el build nuevo de pares se llama `rv2.1` en la BD (lo que el encargo llama `rv2.2`) y se puntúa con
`--pairs-build rv2.1`. Consecuencia (H-272): la procedencia de `pair_scores` (D-164, D-172) no distingue un rebuild de
otro con el mismo nombre; tras el rebuild, las filas de `ps1` (no re-puntuadas) seguirían pareciendo del build actual.
Para `ps2` la comprobación práctica es que `scored_at` sea posterior al `created_at` de `candidate_pairs` y que el número
de filas coincida con los pares entre proveedores.

## 6. Pasos pendientes (en orden, con las opciones reales)

```bash
# 1 (cuando el vectorizador en GPU diga «No hay pendientes»; anotar esa hora como CORTE)
py manage.py normalize_products --only-missing
py manage.py compute_image_hashes --only-missing
py manage.py embed_titles --only-missing
# 2
py manage.py build_candidate_pairs --rebuild --stats-json docs/evidencia/refresco/pairs-stats.json
py manage.py enrich_candidate_pairs --visual-max-img --phash
# 3
py manage.py score_candidate_pairs --version ps2 --pairs-build rv2.1 --summary-json docs/evidencia/refresco/score-ps2.json
# 4 (con la rama fix/refresco-corte-catalogo fusionada)
py manage.py build_supplier_groups --version sg-v1 --report-out docs/evidencia/refresco/supplier-groups-cv2.5.md --json-out docs/evidencia/refresco/supplier-groups-cv2.5.json
py manage.py build_clusters_v2 --build cv2.5 --bands bands-v2vt --scorer-version ps2 --supplier-identity sg-v1 \
    --judge-budget-minutes 45 --created-before <CORTE con zona, p. ej. 2026-09-25T14:30:00-05:00> \
    --summary-json docs/evidencia/cluster-v2/summary-cv2.5.json
# 5–8: score_winners_v2 --build cv2.5 --pair-scores-version ps2 --ranking ranking-v2; informes; exportación; publicación
```

## 7. Escalado (lo medido hasta ahora)

| paso | medido hoy | a ≈ 240,000 productos (extrapolación lineal) |
|---|---|---|
| `normalize_products` | 405 filas/s | ≈ 10 min para todo el catálogo (solo las filas nuevas con `--only-missing`) |
| `compute_image_hashes` | 22.5 img/s (red y CDN) | ≈ 1.5 imágenes por producto (111,024 / 73,034) ⇒ ≈ 360,000 imágenes ≈ 4.4 h desde cero; lo incremental depende de lo nuevo |
| `canonicalize_concepts` | 653 s con 16,909 fichas | depende de las fichas de concepto, no de los productos |
| vectorizador en CPU | ≈ 0.23 productos/s | ≈ 290 h: inviable |
| vectorizador en GPU | no medido | — |
| pares, `ps2`, clústeres, ganadores | no medidos a esta escala | — |
