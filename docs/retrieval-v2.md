# Recuperación v2 — generación de pares candidatos (`build_version = rv2.1`; siguiente `rv2.2`)

> **Refresco 2 (rama `fix/refresco-2`, 2026-09-25):** `build_candidate_pairs` calcula `visual_max_img` y
> `phash_min_hamming` antes del `COPY`, acepta `--build-version`, y el kNN y el pHash corren por bloques de filas
> en hilos. Ver §7.

Fase 2 del plan v2 (`docs/bitacora/plan-v2.md`): para cada listing activo y vendible,
recuperar los listings que **podrían** ser el mismo producto físico vendido por otro
proveedor, desde varios carriles independientes, y guardar cada par candidato con
**todas** sus señales crudas en `candidate_pairs`. La fase 3 (puntuación, juez,
clustering) lee esa tabla y no recalcula ninguna similitud.

- Código: `saturation_engine/services/retrieval.py`, `saturation_engine/services/title_embeddings.py`.
- Comandos: `embed_titles`, `build_candidate_pairs`, `enrich_candidate_pairs`.
- Modelos / migración: `saturation_engine/models/retrieval.py`, `0008_retrieval_v2` (depende solo de `0003_hygiene_fields`).
- Evidencia con todas las cifras de la corrida: [`docs/evidencia/2026-09-25-retrieval-v2.md`](evidencia/2026-09-25-retrieval-v2.md)
  (tablas generadas por `scripts/retrieval_report.py`).
- Decisiones D-100…D-109 y hallazgos H-100…H-109 en `docs/bitacora/`.

## Principios

1. **Recall primero** (H-018): un ganador falso nace de un duplicado no encontrado. Esta etapa
   no decide nada; solo garantiza que el par correcto esté en la lista con sus señales.
2. **Unión de carriles** al estilo del 1.er puesto de Shopee (`docs/research/01` §3): lo que
   la imagen sugiere con fuerza, lo que el título sugiere con fuerza, lo que coincide
   exactamente y lo que comparte foto. Cada carril tiene su umbral.
3. **kNN exacto en memoria** (numpy por bloques), no HNSW: con 26k ítems cuesta segundos y
   evita la pérdida de recall del índice aproximado (`docs/research/02` §4).
4. **Los pares del mismo proveedor se guardan, marcados** (`same_supplier = true`): son
   variantes y negativos de calibración. Nunca cuentan como coincidencia entre competidores.
5. **`NULL` = sin evidencia**, nunca «igual» (lección de `_ratio_min_max`, auditoría).

## 1. Embeddings de título limpios (`product_title_embeddings`)

`product_text_embeddings` embebe `title | HTML`: el 64 % de sus entradas contiene HTML
(H-032). Se reemplaza, **para emparejar**, por una tabla nueva:

| columna | contenido |
|---|---|
| `product_id` | PK, 1-a-1 con `products` |
| `emb_minilm` vector(384) | `paraphrase-multilingual-MiniLM-L12-v2` (sentence-transformers) sobre `title_clean`, L2-normalizado |
| `emb_bge` vector(1024), nullable | `bge-m3` vía Ollama `/api/embed` sobre `title_clean`, L2-normalizado; `NULL` si Ollama no estuvo disponible |
| `text_used` / `text_used_bge` | texto exacto que se embebió (permite detectar filas obsoletas si cambia la higiene) |
| `model_versions` jsonb | `{"minilm": {model, input, device}, "bge": {model, input, digest, endpoint}}` |
| `computed_at` | última escritura |

**Por qué `title_clean` y no `title_core`** (D-042 / D-014, ajuste del orquestador tras el
estudio de similitud): `title_clean` conserva los códigos de modelo (F9, W26, Nf5062); quitarlos
no mejora el AUC (0.929 vs 0.925) y fusiona modelos distintos (relojes Naviforce Nf5062 y
Nf9258). `title_core` se usa solo en el carril `title_core_exact` y en `token_jaccard`.

```bash
py manage.py embed_titles                     # MiniLM (CPU/GPU) + bge-m3 (Ollama) para todos
py manage.py embed_titles --skip-bge          # solo MiniLM
py manage.py embed_titles --only-missing      # filas sin vector o con texto distinto al actual
#   --batch 256 (MiniLM) --bge-batch 64 --keep-alive 5m --bge-timeout 180 --bge-retries 5
```

- MiniLM usa la GPU solo si hay un build CUDA de torch y ≥ 1 GB libre (la GPU es compartida);
  en esta máquina torch es CPU → CPU.
- bge-m3: lotes de 64 textos, `keep_alive`, reintentos con backoff exponencial
  (2, 4, 8, 16, 32 s). Si Ollama sigue fallando, la parte MiniLM ya quedó escrita y el resto
  de bge se completa luego con `--only-missing` (así ocurrió en esta corrida, ver evidencia §0).
- Cada texto distinto se embebe una vez.

## 2. Carriles

Universo por defecto: `products.is_active AND listing_kind = 'PRODUCT'` (`--all-listings` lo quita).

| carril | fuente | regla por defecto |
|---|---|---|
| `visual_knn` | centroide SigLIP (`product_embeddings`) | top-50 de **otros** proveedores con coseno ≥ 0.78 + top-10 del **mismo** proveedor con coseno ≥ 0.78 |
| `title_knn_minilm` | `emb_minilm` | top-50 otros proveedores + top-10 mismo proveedor, coseno ≥ 0.70 |
| `title_knn_bge` | `emb_bge` | igual, coseno ≥ 0.65 (`--title-min-bge`; la escala de bge-m3 es más baja que la de MiniLM, D-103) |
| `title_core_exact` | `products.title_core` | todos los pares dentro de un grupo de `title_core` idéntico (grupos > 200 listings se omiten) |
| `phash` | `image_hashes` (opcional) | pares con alguna pareja de imágenes a Hamming ≤ 6, sin imágenes genéricas (ver abajo) ni «hubs» que coinciden con > 50 productos |

**Dos listas por producto.** Cada carril kNN calcula el top-k **excluyendo al propio
proveedor** y, aparte, el top-`k_same` **dentro** del proveedor. Un catálogo grande de
variantes casi idénticas (p. ej. 1,392 listings del proveedor 192984) no puede así expulsar
de la lista a los competidores reales, que es exactamente el error caro (H-018).

**Umbrales.** `visual_min = 0.78` deja dentro toda la zona gris visual del estudio de
similitud ([0.783, 0.953), D-041); `title_min = 0.70` es el mínimo indicado por el
orquestador para MiniLM. bge-m3 usa 0.65 porque su escala de coseno es más baja (vecino nº 1
mediano 0.776 frente a 0.844) y a 0.65 recupera más positivos con menos pares que MiniLM a
0.70 (evidencia §9, D-103). Son mínimos de *recuperación*, no de aceptación.

**Imágenes genéricas** (`generic_hash_mask`, D-104): se descartan del carril pHash y de
`phash_min_hamming` los hashes degenerados (≤ 2 o ≥ 62 bits: imágenes planas como
`0x8000000000000000`), los archivos < 3 kB (placeholders de 240 B–2 kB) y los hashes exactos
compartidos por > 50 productos (marcos y plantillas de un proveedor). Sin este filtro el 41 %
de los pares pHash ≤ 4 entre proveedores los contradecía el visual (evidencia §10).

**`image_hashes`** lo llena otra rama (`feat/image-hashes`); aquí se lee por SQL crudo
protegido con `to_regclass('image_hashes')`. Si falta la tabla, el carril se omite; si está a
medias, el carril es parcial y `enrich_candidate_pairs --phash --all` se puede repetir.

## 3. Señales por par (`candidate_pairs`)

Una fila por par no ordenado, `pid_a < pid_b` (restricción `CHECK` + `UNIQUE (pid_a, pid_b)`,
índices en cada columna).

| columna | significado | `NULL` cuando |
|---|---|---|
| `supplier_a`, `supplier_b`, `same_supplier` | proveedores; `same_supplier` = mismo `supplier_id` | — |
| `visual_cos` | coseno de centroides SigLIP | alguno sin embedding visual |
| `visual_max_img` | máximo coseno sobre todas las parejas de imágenes (`image_embeddings`); lo calcula el build (§7) | alguno sin embeddings por imagen (o build con `--no-enrich` sin enriquecer) |
| `title_cos_minilm`, `title_cos_bge` | coseno de títulos (`title_clean`) | falta el vector |
| `title_core_equal` | `title_core` idéntico y no vacío | — |
| `token_jaccard` | Jaccard de tokens de `title_core` | algún `title_core` vacío |
| `price_ratio` | `min/max` de `sale_price` | precio ausente o ≤ 0 |
| `phash_min_hamming` | mínimo Hamming de pHash sobre parejas de imágenes (el del carril pHash si el par vino de él) | sin hashes no genéricos en alguno (o build con `--no-enrich` sin enriquecer) |
| `lanes` | lista ordenada de carriles que produjeron el par | — |
| `mutual_visual` | cada uno está en el top-k visual del otro | — (false) |
| `mutual_title` | mutuo en MiniLM **o** en bge | — (false) |
| `rank_visual` | puesto (1 = el más parecido) de b en la lista de a, mínimo de ambas direcciones | el par no vino de `visual_knn` |
| `rank_title` | ídem, mínimo sobre los dos carriles de título | no vino de un carril de título |
| `lane_ranks` | `{carril: [rango de b en a, rango de a en b]}` por carril kNN (`null` = ausente) | — |
| `build_version`, `created_at` | nombre del build (`--build-version`, defecto `rv2.1`; D-241) | — |

Los rangos se cuentan dentro de la lista donde se encontró el par: la de otros proveedores
para pares entre proveedores y la del propio proveedor para `same_supplier`.

## 4. Cómo re-ejecutar

```bash
py manage.py migrate saturation_engine              # 0008_retrieval_v2
py manage.py embed_titles                           # MiniLM 77 s (CPU) + bge-m3 828 s (30 textos/s, GPU compartida)
py manage.py build_candidate_pairs --rebuild        # 72 s (59 s cálculo + 13 s COPY en una transacción)
py manage.py enrich_candidate_pairs --visual-max-img --phash   # 42 s
py scripts/retrieval_report.py --out docs/evidencia/AAAA-MM-DD-retrieval-v2-tablas.md
py -m pytest -q
```

Opciones de `build_candidate_pairs`: `--k-visual 50 --k-title 50 --k-same 10
--visual-min 0.78 --title-min 0.70 --title-min-bge 0.65 --phash-max 6 --phash-hub-max 50
[--visual-keep-top N] [--title-keep-top N]
[--no-same-supplier] [--all-listings] [--rebuild] [--limit N] [--chunk 2048] [--stats-json PATH]`.
`--visual-keep-top` / `--title-keep-top` (D-461, D-510; 0 = apagado, como `rv2.3`) conservan los N primeros vecinos
de otros proveedores de cada producto en el carril visual / bge aunque su coseno quede bajo el mínimo; las estadísticas
cuentan esas aristas en `<espacio>_directed_cross_keep_top`. Medido en una muestra al azar de `cv2.8`: 2 de 128 vecinos
visuales de puesto ≤ 3 que `rv2.3` no recuperó eran el mismo artículo (docs/evidencia/2026-09-28-sobreparticion.md;
el mensaje del commit `6718348` dice 0 de 77, la cifra parcial antes del segundo lote de detalle): no se recomienda para
el catálogo entero.
Sin `--rebuild` se niega a escribir sobre una tabla con filas. `--chunk` controla la memoria del
kNN (bloque × n × 4 bytes; con 1024 son ~100 MB).

`enrich_candidate_pairs` por defecto solo rellena filas con la columna en `NULL`; `--all`
recalcula todo (por ejemplo cuando `image_hashes` avanza).

API Python: `retrieval.build_candidate_pairs(k_visual=50, k_title=50, visual_min=0.78,
title_min=0.70, include_same_supplier=True, only_sellable=True, **extra)` devuelve el resultado
en memoria; `retrieval.write_candidate_pairs(res, rebuild=True)` lo persiste.

## 5. Cómo lo consume la fase 3

```sql
-- pares entre competidores con sus señales (lo que puntúa el emparejador)
SELECT * FROM candidate_pairs WHERE NOT same_supplier;
-- bandas D-041 (aceptar / rechazar / árbitro), directamente sobre las columnas
SELECT id,
  CASE WHEN visual_cos >= 0.953 OR phash_min_hamming <= 4
         OR (visual_cos >= 0.783 AND (title_cos_minilm >= 0.867 OR token_jaccard >= 0.81)) THEN 'accept'
       WHEN visual_cos < 0.783 AND coalesce(title_cos_minilm, 0) < 0.95 THEN 'reject'
       ELSE 'judge' END AS band
FROM candidate_pairs WHERE NOT same_supplier;
-- negativos / variantes de calibración
SELECT * FROM candidate_pairs WHERE same_supplier;
```

- Para los 6.5k productos sin visual, el camino solo-texto de D-040 (título ≥ 0.95 o Jaccard ≥ 0.81)
  usa `title_cos_minilm` / `title_cos_bge` / `token_jaccard`.
- **Cuidado con «pHash ≤ 4 ⇒ aceptar»** (H-104): aun sin imágenes genéricas, 325 de 1,338 pares
  entre proveedores con pHash ≤ 4 tienen `visual_cos < 0.783` y la muestra revisada son productos
  distintos. Conviene exigir además `visual_cos ≥ 0.783` (o `visual_max_img` alto).
- `mutual_*`, `rank_*` y `lane_ranks` son las features de grafo de Shopee (rango mutuo, «min2»).
- Los productos de grupos con ≤ 2 proveedores tienen su propia tabla de riesgo en la evidencia §8:
  son los que el juez debe mirar primero (D-014 ajuste 2).

## 6. Limitaciones

- El carril MiniLM a 0.70 domina el volumen de pares (títulos genéricos «organizador», «set»,
  «perfume» se parecen entre sí); es intencional (recall) y lo filtra la fase 3.
- `visual_max_img` no supera al centroide en AUC (estudio de similitud, T7); se guarda porque es
  barato y ayuda con galerías donde solo una foto coincide.
- `image_hashes` estaba incompleta durante la corrida (ver evidencia §6): el carril pHash y
  `phash_min_hamming` son parciales hasta que termine `feat/image-hashes`; basta con
  `build_candidate_pairs --rebuild` + `enrich_candidate_pairs --all`.
- Densidad local (media de las top-k similitudes de cada producto) no se guarda por par; se puede
  derivar de `candidate_pairs` o recalcular en la fase 3 si el emparejador la necesita.

## 7. Refresco 2: enriquecimiento en el build, nombre del build y kNN en hilos (`fix/refresco-2`)

Evidencia: [`docs/evidencia/2026-09-26-ingenieria-refresco-2.md`](evidencia/2026-09-26-ingenieria-refresco-2.md).
Decisiones D-290…D-292 (propuestas del agente-ingenieria), hallazgos H-320…H-323.

```bash
py manage.py build_candidate_pairs --rebuild --chunk 1024 --build-version rv2.2 --stats-json <ruta>
py manage.py build_candidate_pairs --dry-run --limit 20000        # calcula y enriquece, no escribe
py manage.py build_candidate_pairs --rebuild --no-enrich          # comportamiento anterior (columnas NULL)
py manage.py score_candidate_pairs --version ps2 --pairs-build rv2.2
```

- **Enriquecimiento en memoria (D-246 → D-290).** Tras calcular los carriles, `enrich_build_in_memory` rellena
  `visual_max_img` (máximo coseno entre imágenes) y el `phash_min_hamming` de los pares que no vinieron del carril
  pHash, con las mismas funciones que `enrich_candidate_pairs` (`group_reduce_pairs`); `iter_rows` los escribe en
  el `COPY`. En una muestra de 417,405 pares los dos caminos escriben los mismos valores (0 discrepancias) y el
  nuevo tarda 10.5 s frente a 35.9 s del `COPY` + dos `UPDATE` sobre una tabla temporal sin WAL (en
  `candidate_pairs` el `UPDATE` de 7.5 M filas tardó 68 min y dobló la tabla, H-276). `enrich_candidate_pairs` queda
  para builds con `--no-enrich` o anteriores y para rellenar lo que llegue después.
- **`--build-version` (D-241 → D-291).** Nombra `candidate_pairs.build_version` (defecto `rv2.1`, como siempre). Con
  un nombre nuevo por rebuild (`rv2.2`), la procedencia de `pair_scores` (D-164, D-172) distingue los rebuilds y el
  aviso salta si se leen puntuaciones de los pares viejos. `score_candidate_pairs --pairs-build` debe recibir el
  mismo nombre; si no hay filas con ese nombre, el error dice qué builds hay.
- **kNN y pHash por bloques de filas en hilos (D-292).** `argpartition` sobre un bloque de 1024 × n construía un
  índice de 1.2 GB (a 145k) en un solo núcleo: dos tercios del tiempo del carril. Ahora cada bloque de consulta se
  reparte en trozos de 64 filas entre `MSE_RETRIEVAL_THREADS` hilos (defecto min(8, CPUs); numpy suelta el GIL) y el
  pHash filtra los propietarios solo sobre los aciertos. Resultado idéntico (pruebas y comparación sobre datos
  reales); carril visual sintético 277 → 130 s a 145k y 1,227 → 378 s a 240k; pHash 52 → 14 s con 100k hashes.
- **Memoria.** `iter_rows` convierte 200,000 filas a la vez (convertir todas sumaba ≈ 2.2 GB al pico del `COPY`) y
  `fetch_vectors` lee con cursor de servidor (libpq ya no guarda la tabla entera).
- **Estimación a 240k productos y 15 M pares:** pares + enriquecimiento ≈ 28 min (antes ≈ 3 h 10 min). Detalle y
  supuestos en la evidencia §1.4.

