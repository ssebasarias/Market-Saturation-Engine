# Evidencia · Ingeniería del refresco 2 (pares sin `UPDATE`, informes con el scorer del build, vectorizador) — 2026-09-25

- **Actor:** agente-ingenieria (IDs H-320…H-329, D-290…D-299). Rama `fix/refresco-2` en el worktree `../mse-wt-ing`
  (desde `desarrollo` `263d314`). BD `mse_dev` (docker, puerto 5434) **solo lectura**: las mediciones escriben en
  tablas temporales de la sesión; las pruebas usan su BD propia (`test_mse_<hash>`, D-121). Sin GPU, sin rebuilds.
- Horas locales de `date` (UTC−5): todo ocurrió el **2026-09-25** entre las 21:56 y las 23:45 (el nombre del archivo lo fijó el encargo). La máquina estuvo todo el tiempo al límite de
  memoria (vectorizador ≈ 9–10 GB, Docker/WSL ≈ 12 GB, loader, scraper y otros agentes): varias mediciones cayeron
  con `MemoryError` y se repitieron más pequeñas (H-326). Las cifras de tiempo varían ±30 % entre corridas.
- Tablas generadas por `py scripts/ingenieria_refresco2_report.py --out docs/evidencia/ingenieria-refresco-2/tablas.md`
  a partir de los JSON de [`ingenieria-refresco-2/`](ingenieria-refresco-2/); las que se copian aquí salen de ese archivo.

## 0. Resumen

| tarea | qué cambió | antes → después (medido) | pruebas |
|---|---|---|---|
| 1. D-246 | `build_candidate_pairs` calcula `visual_max_img` y `phash_min_hamming` antes del `COPY`; `--build-version`, `--no-enrich`, `--dry-run`; kNN y pHash por bloques de filas en hilos; `COPY` por bloques; cursor de servidor | muestra de 417,405 pares: 35.9 s → 10.5 s y **0 discrepancias**; kNN visual a 240k 1,227 → 378 s; pHash 52 → 14 s; **estimación a 240k: pares + enriquecimiento 189 → 28 min** | `tests/test_retrieval.py`, `tests/test_retrieval_db.py` (+10) |
| 2. H-278 | `services/build_scorer.py`; `supplier_identity_report.py --pair-scores-version`; `label_agreement_report.py --scorer-version/--scorer-accept/--scorer-reject`; `build_clusters_v2` registra `scorer_config` | `cv2.5`: el informe de acuerdo pasa de `psb-v1` (0.9 / 0.00378) a `psb-v2` (0.5 / 0.005): 144 → 173 pares decididos | `tests/test_build_scorer.py` (7), `tests/test_cluster_v2_db.py` |
| 3. H-218 | un solo event loop por proceso, imágenes cerradas, `gc.collect` + `torch.cuda.empty_cache` por ciclo, memoria en el log, `--max-cycles`, torch/transformers lazy | ver §3 | `tests/test_vectorizer_cycle.py` (10) |
| 4. H-275 | `--prefer-created-before` / `VECTORIZER_PREFER_BEFORE` | selección de pendientes: 16 ms por consulta (dos consultas) frente a 100 ms de un `ORDER BY` por expresión | `tests/test_vectorizer_cycle.py` |
| 5 | runbook §3/§3.1/§6, `retrieval-v2.md` §7, bitácora | — | `py -m pytest -q`: ver §5 |

## 1. Tarea 1: enriquecimiento dentro de la construcción de pares (D-246 → D-290), `--build-version` (D-291), kNN en hilos (D-292)

### 1.1 Qué cambió (`services/retrieval.py`, `build_candidate_pairs`, `enrich_candidate_pairs`)

- `enrich_build_in_memory(res)`: tras los carriles y las señales, `visual_max_img` = máximo coseno entre las imágenes de
  las dos galerías y `phash_min_hamming` de los pares que **no** vinieron del carril pHash = mínimo Hamming entre sus
  hashes no genéricos. Mismas funciones (`group_reduce_pairs`, `load_image_embeddings`, `load_image_hashes`) y misma
  semántica que `enrich_candidate_pairs` (solo rellena lo que el carril dejó vacío; `visual_max_img` pasa por float32
  como la columna `real` de la tabla de paso). El `COPY` escribe ambas columnas. `--no-enrich` deja el
  comportamiento anterior; `enrich_candidate_pairs` sigue igual para builds viejos o para rellenar después.
- `--build-version` (defecto `rv2.1`) va a `candidate_pairs.build_version` y al JSON de estadísticas;
  `score_candidate_pairs` dice qué builds hay si `--pairs-build` no tiene filas.
- `--dry-run`: calcula y enriquece sin escribir ni exigir `--rebuild`.
- kNN (`knn_cosine`): cada bloque de consulta se reparte en trozos de 64 filas (`TOPK_BLOCK_ROWS`) entre
  `MSE_RETRIEVAL_THREADS` hilos (defecto min(8, CPUs)); la máscara de mismo proveedor y el top-k se hacen por trozo.
  pHash (`hash_pairs`): bloques en hilos y el filtro de propietario solo sobre los aciertos. Orden y resultado idénticos.
- `iter_rows` convierte 200,000 filas a la vez (H-322); `fetch_vectors` usa un cursor de servidor (H-323);
  `load_image_embeddings` filtra por producto en SQL cuando el universo tiene ≤ 50,000 productos (muestras y pruebas).

### 1.2 Equivalencia y tiempos sobre una muestra real (H-320)

`py scripts/bench_pairs_enrichment.py --limit N --json-out docs/evidencia/ingenieria-refresco-2/bench-pairs-N.json`
(22:06 y 22:07; con el código de la rama antes de los hilos: el enriquecimiento no cambió después). Construye los pares
de los primeros N productos vendibles en memoria y los escribe dos veces en **tablas temporales** `LIKE candidate_pairs
INCLUDING ALL` (con sus 5 índices y su propia identidad): camino viejo (`COPY` + `enrich_visual_max_img` +
`enrich_phash`, el código de siempre apuntado a la tabla temporal) y camino nuevo (`enrich_build_in_memory` + `COPY`).
Compara con un `FULL JOIN` por `(pid_a, pid_b)`.

| muestra | pares | COPY viejo s | UPDATE visual s | UPDATE pHash s | viejo total s | enriquecer en memoria s | COPY nuevo s | nuevo total s | discrepancias | tabla vieja MB | tabla nueva MB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5,000 productos | 39,548 | 0.67 | 3.22 | 2.01 | 5.90 | 0.48 | 0.67 | 1.15 | 0 | 35.20 | 13.80 |
| 20,000 productos | 417,405 | 6.33 | 17.12 | 12.46 | 35.91 | 3.96 | 6.51 | 10.47 | 0 | 364.10 | 138.00 |

- En la muestra de 20,000: `visual_max_img` en 384,540 pares, `phash_min_hamming` en 371,554 (3,043 del carril pHash y
  368,511 calculados). Memoria privada máxima 2.44 GB (la carga de los embeddings de todo el catálogo).
- Las tablas temporales no escriben WAL: los 71 s por millón de pares del `UPDATE` aquí son una cota inferior; en
  `candidate_pairs` fueron 505 s por millón (4,104 s para 8.1 M, H-276). Las dos columnas de más encarecen el `COPY`
  un 3 % (6.51 frente a 6.33 s).

### 1.3 kNN y pHash por bloques en hilos (H-321)

Sintético, sin BD, versión de `desarrollo` frente a la de la rama en el mismo proceso
(`py scripts/bench_knn_synthetic.py --n N --dim D --chunks 6|8`, `py scripts/bench_phash_synthetic.py --n 100000`;
22:36–22:52, 16 CPU, 8 hilos). El carril completo se extrapola de 6–8 bloques de 1024 filas.

| archivo | n | dim | chunk | hilos | carril viejo s (est.) | carril nuevo s (est.) | × | idéntico |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| bench-knn-145000 | 145,000 | 1,152 | 1,024 | 8 | 276.90 | 129.60 | 2.14 | sí |
| bench-knn-240000 | 240,000 | 1,152 | 1,024 | 8 | 1,226.60 | 378.30 | 3.24 | sí |
| bench-knn-240000-d1024 | 240,000 | 1,024 | 1,024 | 8 | 827.70 | 367.80 | 2.25 | sí |
| bench-knn-240000-d384 | 240,000 | 384 | 1,024 | 8 | 729.00 | 237.20 | 3.07 | sí |

| archivo | hashes | pares | viejo s | nuevo s | × | idéntico |
|---|---:|---:|---:|---:|---:|---:|
| bench-phash-100000 | 100,000 | 199,869 | 52.08 | 13.70 | 3.80 | sí |

- El carril visual real de `cv2.5` (145,456 productos) tardó 254 s: la estimación sintética del código viejo (277 s)
  es coherente.
- Datos reales: `py scripts/bench_retrieval_threads.py --limit 40000` (23:31–23:36) calcula los pares de los primeros 40,000 productos con el `retrieval.py` de `desarrollo` y con el de la rama **dentro de una misma transacción `REPEATABLE READ READ ONLY`** (el loader y el vectorizador escriben embeddings de los `product_id` más bajos mientras tanto: un primer intento sin esa transacción dio diferencias por eso). 1,260,698 pares: pares, carriles, rangos, extras y las 14 señales **idénticos**; carriles 68.7 s → 38.9 s ([`bench-threads-40000.json`](ingenieria-refresco-2/bench-threads-40000.json)). Con 40,000 columnas el `argpartition` pesa menos que a 145k–240k, de ahí la ganancia menor.

### 1.4 Estimación a 240,000 productos (pares + enriquecimiento)

Supuestos: 15 M pares (el refresco estimó 13–15 M; se toma el alto), hashes y embeddings de imagen proporcionales a los
productos de `cv2.5` (173,744 → 286,675 hashes; ≈ 300,000 imágenes), kNN medido sintético a 240k, pHash cuadrático, el
resto lineal. Tabla del script (segundos):

| paso | código anterior | fix/refresco-2 | base |
|---|---:|---:|---:|
| carga, title_core, merge y señales | 195 | 195 | lineal en productos / pares |
| kNN visual + MiniLM + bge | 2,783 | 983 | sintético a 240k (bench-knn-240000*) |
| carril pHash | 505 | 113 | cuadrático en hashes (173,744 → 286,675) |
| enriquecimiento | 7,569 | 106 | viejo: UPDATE de cv2.5 × pares; nuevo: en memoria |
| COPY | 261 | 268 | cv2.5 × pares (+ columnas: muestra de 20k) |
| **total pares + enriquecimiento** | 11,313 | 1,665 | 189 min → 28 min |

El objetivo (≤ ≈ 1 h en pares + enriquecimiento a 240k) se cumple con margen si el supuesto de 15 M pares se sostiene;
con el código anterior eran ≈ 3 h 10 min (kNN y pHash ≈ 55 min, `UPDATE` ≈ 2 h 6 min). No medido a escala completa: un
build completo exigía `--rebuild` sobre la tabla compartida.

### 1.5 Comandos

```bash
py manage.py build_candidate_pairs --rebuild --chunk 1024 --build-version rv2.2 --stats-json docs/evidencia/refresco/pairs-stats.json
py manage.py score_candidate_pairs --version ps2 --pairs-build rv2.2 --summary-json docs/evidencia/refresco/score-ps2.json
py manage.py build_candidate_pairs --dry-run --limit 20000          # medir sin escribir
py manage.py build_candidate_pairs --rebuild --no-enrich            # camino anterior + enrich_candidate_pairs
MSE_RETRIEVAL_THREADS=1 py manage.py build_candidate_pairs ...      # kNN secuencial (mismo resultado)
py scripts/bench_pairs_enrichment.py --limit 20000 --json-out <json> # equivalencia en tablas temporales
py scripts/bench_retrieval_threads.py --limit 40000 --json-out <json>
```

## 2. Tarea 2: informes con el scorer del build (H-278 → D-293)

- `services/build_scorer.resolve(build, prefer=…)`: versión de `build_registry.summary` (`winners.pair_scores.
  model_version` para los ganadores, `clusters.options.scorer_version` para el clusterizador; la otra si falta la
  preferida) y umbrales de `clusters.scorer_config` (lo registra `build_clusters_v2` desde esta rama) o de
  `SCORER_CONFIGS[versión]`; opciones para forzarlos; cada informe escribe de dónde salió.
- `label_agreement_report.py --build cv2.5` (23:07, solo lectura, 76 s; 900 etiquetas CLAUDE a esa hora):

| umbrales | origen | REJECT / GRAY / ACCEPT / sin puntuación | pares decididos | acuerdo binario |
|---|---|---|---:|---:|
| `psb-v2` 0.5 / 0.005 | del build (`build_registry` de `cv2.5`: `ps2`) | 130 / 552 / 47 / 171 | 173 | 167/173 = 96.5 % |
| `psb-v1` 0.9 / 0.00378 | forzados (lo que el informe de `cv2.5` rotulaba) | 103 / 583 / 43 / 171 | 144 | 140/144 = 97.2 % |

  Informes: [`acuerdo-cv2.5-scorer-del-build.md`](ingenieria-refresco-2/acuerdo-cv2.5-scorer-del-build.md) y
  [`acuerdo-cv2.5-umbrales-psb-v1.md`](ingenieria-refresco-2/acuerdo-cv2.5-umbrales-psb-v1.md) (H-327).
- `supplier_identity_report.py --build cv2.5` usaría ahora `ps2` (lo que registró `score_winners_v2`). **No se corrió**
  sobre `mse_dev`: son dos puntuaciones completas del build en memoria (788 s y ≈ 5–6 GB en el refresco) y la memoria
  comprometida de la máquina estaba agotada; la prueba cubre la resolución (`winners_config`).

## 3. Tarea 3: el vectorizador sin fuga (H-218 → H-324, H-328, D-294)

### 3.1 Qué muestra el daemon real (código de `desarrollo`, sin tocarlo)

Una muestra por minuto de la memoria del proceso del vectorizador que el orquestador relanzó a las 22:22 (D-186:
`timeout 5400` en un bucle), con `Get-Process` (solo lectura): [`vectorizer-mem.csv`](ingenieria-refresco-2/vectorizer-mem.csv).

| pid | arranque | primera muestra | MB | última muestra | MB | máx MB | a las | muestras |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 69220 | 22:22:11 | 22:28:41 | 9,313 | 23:36:57 | 10,244 | 10,540 | 23:27:45 | 68 |

- 333 ciclos entre las 22:28 y las 23:37 (log `raw_data/logs/vectorizer-night.log`): ≈ 2.8 MB por ciclo netos, ≈ 0.8 GB/h,
  en dientes de sierra (caídas de hasta 357 MB, p. ej. 23:02 → 23:07, cuando el GC hace una colección completa).
  Handles (430–460) e hilos (65–67) constantes. Descargas fallidas en los últimos 200 ciclos: 224 de 10,084 (2.2 %).
- La base de ≈ 9.1–9.3 GB privados desde el arranque no es fuga: solo importar torch con CUDA en el venv de DropTools son
  2.07 GB privados (prueba de §3.2, antes del primer ciclo) y el resto es la reserva del runtime de CUDA y el modelo
  (H-274 ya vio 10.6 GB privados con 0.4 GB de conjunto de trabajo a los 2 min de arrancar). H-328.

### 3.2 La prueba de memoria sin GPU (H-324)

`scripts/vectorizer_memory_probe.py`: repite el ciclo del daemon (`_run_one_cycle` o `CycleRunner`) con 50 productos de
1–4 imágenes por ciclo contra un servidor **HTTPS** local en otro proceso que sirve JPEG sintéticos de 800–1600 px
(85 %), 404 (5 %), miniaturas de 120 px (4 %), bytes corruptos (3 %) y respuestas más lentas que el timeout (3 %); un
generador falso (redimensiona a 384 px y devuelve vectores aleatorios) y un escritor falso. Censo de objetos vivos por
tipo cada 10 ciclos. Venv de DropTools (Python 3.14.2, aiohttp 3.13.5, el del daemon), torch y transformers importados.

```bash
VPY=C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe
$VPY scripts/vectorizer_memory_probe.py --repo C:/Users/guerr/Documents/market-saturation-engine --import-torch \
    --cycles 30 --census 10 --timeout-s 1 --slow-s 2.5 --json-out docs/evidencia/ingenieria-refresco-2/vec-mem-A-viejo-con-timeouts.json
$VPY scripts/vectorizer_memory_probe.py --import-torch --no-cleanup --cycles 30 --census 10 --timeout-s 1 --slow-s 2.5 \
    --json-out docs/evidencia/ingenieria-refresco-2/vec-mem-B-loop-sin-gc-con-timeouts.json
$VPY scripts/vectorizer_memory_probe.py --import-torch --cycles 30 --census 10 --timeout-s 1 --slow-s 2.5 \
    --json-out docs/evidencia/ingenieria-refresco-2/vec-mem-C-nuevo-con-timeouts.json
# control sin respuestas lentas (timeout 10 s): --timeout-s 10 --slow-s 0.2 --cycles 60 --census 20
```

| variante | ciclos | imágenes | privada ciclo 1 MB | privada final MB | máx MB | MB/ciclo (2.ª mitad) | loops vivos (censos) | SSLProtocol vivos | gc final objetos | gc final MB | gc por ciclo (objetos, media desde el 2.º) | gc por ciclo s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A · código anterior (asyncio.run por ciclo) · con timeouts · 3.14.2 aiohttp 3.13.5 | 30 | 2,627 | 2,090.10 | 2,121.90 | 2,121.90 | 1.17 | 10/20/30 | 23/49/78 | 2,521 | 37.20 | — | — |
| A · código anterior (asyncio.run por ciclo) · sin timeouts · 3.14.2 aiohttp 3.13.5 | 60 | 5,907 | 2,087.00 | 2,083.50 | 2,089.70 | -0.08 | 0/0/0 | 0/0/0 | 0 | 0.00 | — | — |
| B · loop único, sin gc · con timeouts · 3.14.2 aiohttp 3.13.5 | 30 | 2,623 | 1,425.10 | 1,429.40 | 1,431.90 | 0.21 | 1/1/1 | 3/3/2 | 117 | 1.80 | — | — |
| C · loop único + gc/empty_cache · con timeouts · 3.14.2 aiohttp 3.13.5 | 30 | 2,669 | 1,434.20 | 1,436.20 | 1,439.70 | 0.06 | 1/1/1 | 3/3/2 | 0 | 0.00 | 0.00 | 0.14 |

- **La fuga:** con `asyncio.run` por ciclo, cada ciclo deja su event loop cerrado y ≈ 2.6 transportes SSL (los de las
  descargas abortadas por timeout) en ciclos de referencias: 10/20/30 loops y 23/49/78 `SSLProtocol` vivos a los ciclos
  10/20/30, +31.8 MB en 30 ciclos, y un `gc.collect()` final recoge 2,521 objetos y 37 MB que el GC no había recogido
  en 30 ciclos. Cada `SSLProtocol` de asyncio lleva un búfer de lectura de 256 KiB. Sin respuestas lentas (control) el
  código anterior no acumula nada: la basura sale de las conexiones abortadas. Los `MemoryError` del log de la tarde
  (H-218) salen justo de lecturas SSL (`sslproto._do_read`).
- La base distinta (2.09 GB en A frente a 1.43 GB en B y C) es lo que el paquete viejo carga al importarse (las clases
  SigLIP de transformers); lo que se compara es la pendiente y los objetos vivos.
- **Con un solo loop** (`CycleRunner`, B) quedan 1 loop y 2–3 transportes (los del último ciclo, que terminan de cerrarse
  en el siguiente), 0.21 MB/ciclo y un gc final de 117 objetos; **con `gc.collect` + `empty_cache` por ciclo** (C) el GC
  no encuentra nada que recoger después del primer ciclo (0 objetos por ciclo), 0.06 MB/ciclo, y cuesta 0.14 s por ciclo.
- **Lo que la prueba no cubre:** la inferencia en GPU (SigLIP, caching allocator de CUDA, cuDNN). El daemon real crece
  ≈ 2.8 MB por ciclo con solo 2.2 % de descargas fallidas, más que los 1.2 MB de la prueba con 15–20 %: parte de su
  crecimiento no lo explica esta prueba. Por eso, además: `torch.cuda.empty_cache()` por ciclo (efecto no medido), la
  memoria privada en cada línea «Cycle N OK» del log, y `--max-cycles` para relanzarlo desde un bucle externo (D-294).

### 3.3 Cambios (`workers/vectorizer.py`, `vectorizer_components/`)

- `CycleRunner`: un `asyncio.Runner` para todo el proceso; la sesión de aiohttp sigue siendo una por ciclo (mismas
  conexiones y reintentos que antes). Al cerrar, 0.25 s para el cierre ordenado de los transportes SSL.
- `_vectorize_and_persist` cierra las imágenes PIL al terminar (también si la inferencia falla); el descargador cierra
  el original de `Image.open` tras el `convert("RGB")` y las miniaturas descartadas.
- `release_cycle_memory()` cada `VECTORIZER_GC_EVERY` ciclos (1): `gc.collect()` y `torch.cuda.empty_cache()` si CUDA ya
  está inicializado (no lo inicializa).
- `--max-cycles N` / `VECTORIZER_MAX_CYCLES`: sale con código 0 tras N ciclos (con o sin trabajo);
  `unified_product_winner` reenvía `--max-cycles` y `--prefer-created-before`.
- `vectorizer_components` carga `EmbeddingGenerator` y `load_siglip_model` (torch, transformers) de forma perezosa: el
  ciclo se importa y se prueba sin ellos (en el Python global, transformers arrastra pyarrow, que cae).
- Pruebas (`tests/test_vectorizer_cycle.py`, 10): 30 ciclos con una sesión HTTP falsa → ninguna imagen viva entre
  ciclos y **un solo event loop creado** (con `asyncio.run` serían 30); el descargador deja viva solo la copia RGB;
  `--max-cycles` con y sin trabajo; `handle` con módulos de modelo falsos sale normalmente; reenvío de opciones; import
  sin torch; selección con `--prefer-created-before` en la BD de pruebas.

### 3.4 Modo de operación

En el runbook §3.1: Python del venv de DropTools, `VECTORIZER_TEXT_PER_CYCLE=0`, `VECTORIZER_COMPILE=false`,
`--max-cycles 600` en un bucle `while true` (en lugar de `timeout 5400`, que corta a mitad de ciclo) y
`--prefer-created-before T` si hay corte.

## 4. Tarea 4: prioridad del vectorizador (H-275 → H-325, D-295)

`--prefer-created-before <ISO con zona>` (o `VECTORIZER_PREFER_BEFORE`): `_fetch_pending_products` pide primero los
pendientes con `created_at` anterior al corte (`ORDER BY product_id LIMIT n`) y completa el ciclo con los demás en una
segunda consulta que excluye los ya elegidos (bloqueados por la misma transacción: `SKIP LOCKED` no los saltaría).
Sin la opción, la consulta es la de siempre. Sin zona horaria, error (como `build_clusters_v2 --created-before`).

`EXPLAIN (ANALYZE, BUFFERS)` en `mse_dev` (22:47, transacción de solo lectura, sin `FOR UPDATE`; 16,833 pendientes,
1,421 anteriores a T = 2026-09-25T15:00-05:00):

| consulta | tiempo de ejecución |
|---|---:|
| la actual (`ORDER BY product_id LIMIT 50`) | 13.6 ms |
| una sola consulta `ORDER BY (created_at < T) DESC, product_id` | 99.9 ms |
| primera de las dos (`AND created_at < T ORDER BY product_id LIMIT 50`) | 15.9 ms |

Por eso se eligieron dos consultas. Prueba con la BD de pruebas (`test_fetch_pending_prefers_products_created_before_the_cutoff`):
ids intercalados 1…8, los anteriores al corte salen primero (2, 4, 6), luego los demás por `product_id`, respetando
`skip_ids` y excluyendo los ya vectorizados y los sin imágenes.

## 5. Pruebas

`py -m pytest -q` en el worktree (23:38): **1030 passed** (1,000 al empezar, sobre `263d314`). Nuevas o ampliadas:

- `tests/test_retrieval.py`: kNN y pHash con 1 y con 4–6 hilos dan el mismo resultado (bloques de 5 filas, empates exactos); variable `MSE_RETRIEVAL_THREADS`.
- `tests/test_retrieval_db.py`: build enriquecido = build `--no-enrich` + `enrich_candidate_pairs` (con y sin carril pHash); el carril conserva su distancia; `--build-version` y el JSON de estadísticas; `--dry-run` sin escribir; `iter_rows` por bloques idéntico; validación de nombres; `score_candidate_pairs` nombra los builds presentes.
- `tests/test_build_scorer.py`: resolución del scorer del build y los dos informes.
- `tests/test_cluster_v2_db.py`: `build_registry` guarda `scorer_config`.
- `tests/test_vectorizer_cycle.py`: §3.3.

## 6. Lo que no se hizo y por qué

- **Ninguna medición a escala completa** de `build_candidate_pairs`: exigía `--rebuild` sobre la tabla compartida (y
  ≈ 5–6 GB de memoria que la máquina no tenía). La estimación de §1.4 combina las mediciones de `cv2.5` con las de
  muestra.
- **`supplier_identity_report.py` sobre `cv2.5`** (§2): no se corrió por memoria.
- **La parte GPU del vectorizador** (SigLIP en CUDA, el caching allocator, cuDNN) no se pudo probar sin GPU: las pruebas
  de memoria cubren descarga, decodificación, preprocesado y escritura con un generador falso. `empty_cache` por ciclo
  se añadió pero su efecto no se midió.
- **El vectorizador en marcha no se tocó**: el daemon del orquestador sigue con el código de `desarrollo` hasta que se
  fusione la rama (§3 describe cómo relanzarlo).
- `train_pair_scorer --pairs-build` y los scripts de calibración conservan el defecto `rv2.1`.
