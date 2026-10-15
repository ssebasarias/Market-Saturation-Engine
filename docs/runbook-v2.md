# Runbook del pipeline v2

Pasos concretos para (1) llegar desde un clon limpio a una lista de ganadores v2, (2) refrescar los datos cuando
el dueño vuelva a correr el scraper de DropTools, (3) etiquetar pares, (4) volver a correr el juez y
(5) resolver los problemas que ya aparecieron. La arquitectura está en [architecture-v2.md](architecture-v2.md).

Convenciones:

- Windows con Git Bash o PowerShell. Python se invoca siempre como **`py`** (nunca `python`); la sesión de
  desarrollo usó Python 3.14.2 ([cronología](bitacora/cronologia.md), 22:15).
- Todos los comandos se ejecutan desde la raíz del repositorio. `py manage.py X` = comando de Django.
- Los tiempos son los **medidos** esta noche en la máquina de desarrollo (RTX 4060 Laptop 8 GB, BD `mse_dev`
  con 25,958 productos), con la fuente al lado. Donde no hay medición se dice.
- Varios tiempos se midieron con la GPU **compartida** entre agentes; con la GPU dedicada son menores.

---

## 1. Requisitos

| Pieza | Para qué | Nota |
|---|---|---|
| Docker Desktop | PostgreSQL 17 + pgvector (`pgvector/pgvector:pg17`) | contenedor `market-saturation-engine-db-1` |
| Python (`py`) + `pip install -r requirements.txt` | Django, workers, scripts | también `imagehash`, `aiohttp`, `pytest`, `pytest-django` (instalados esta noche, [cronología](bitacora/cronologia.md) 22:30) |
| Ollama local | juez (qwen3:8b), concepto (qwen3:8b / gemma3:4b), bge-m3 | `ollama pull qwen3:8b`, `ollama pull bge-m3`; opcionales `gemma3:4b`, `qwen2.5vl:7b` |
| GPU NVIDIA (8 GB bastan) | Ollama y, si hay CUDA en torch, MiniLM/SigLIP | sin GPU todo funciona salvo que el juez y el concepto serán muy lentos (no medido en CPU) |
| Node 20 + `npm install` en `frontend/` | UI v2 | Vite en el puerto 5174 |

---

## 2. De un clon limpio a una lista de ganadores

> **Aviso de honestidad (H-142):** esta secuencia completa **no se ejecutó de principio a fin desde un clon
> limpio** esta noche. Cada paso sí se ejecutó sobre `mse_dev` y tiene evidencia; el orden y los comandos de
> preparación de la BD (§2.2) se reconstruyen a partir de D-006, D-007 y el script de importación.

### 2.1 Clonar y configurar `.env`

```bash
git clone <repo> market-saturation-engine && cd market-saturation-engine
git checkout desarrollo
cp .env.example .env
```

`config/settings.py` carga `.env` con python-dotenv; las variables reales del entorno ganan (D-037). Además de
lo que trae `.env.example`, el v2 necesita estas variables (`.env.example` todavía no las lista, H-140):

| Variable | Valor usado esta noche | Por qué |
|---|---|---|
| `MSE_DB_PORT` | `5434` | puerto del host para el contenedor; 5432 lo ocupa un PostgreSQL nativo de Windows (H-016, D-007) |
| `POSTGRES_PORT` | `5434` | el mismo puerto, para Django y los scripts |
| `POSTGRES_DB` | `mse_dev` | BD de desarrollo con los 26k (D-006); `mse_db` guarda el seed de 3k |
| `POSTGRES_PASSWORD` | la de `docker-compose.yml` (`mse_secret`) | `.env.example` trae `change_me` |
| `IMAGE_CDN_BASE` | `https://d39ru7awumhhs2.cloudfront.net/` | CDN real de las imágenes (D-005). El loader lo usa para `product_images.url`: sin él guarda el relleno `cdn.example.com` y avisa al arrancar (H-216). Los lectores lo usan vía `services/image_urls.py` (D-184) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | juez y concepto |
| `DEMO_OPEN_API` | `1` **solo en local** | abre la API v2 sin login; nunca en una red compartida (H-137) |
| `DJANGO_DEBUG` | `1` en local | — |
| `JUDGE_PROMPT_VERSION` | sin definir (= `pj-v1`) | el clusterizador pide `pj-v2` para candidatos a ganador por su cuenta (D-017) |
| `CSRF_TRUSTED_ORIGINS` | sin definir | por defecto incluye Vite 5173 y 5174 (D-122) |

### 2.2 Base de datos

```bash
docker compose up -d db                       # usa ${MSE_DB_PORT:-5432} como puerto del host
docker exec market-saturation-engine-db-1 createdb -U mse_admin mse_dev
py manage.py migrate                          # 0001 … 0022; activa pgvector
py manage.py showmigrations saturation_engine # deben salir todas con [X]
```

El primer arranque del contenedor carga el seed de 3k en `mse_db` automáticamente (volumen vacío). El pipeline v2
se desarrolló sobre `mse_dev` con los 25,958 productos de DropTools.

**Cargar los datos.** Dos caminos:

1. **Dataset de DropTools** (necesita el contenedor `droptools_db` del dueño):
   ```bash
   DST_DB=mse_dev bash scripts/import_droptools_dataset.sh
   ```
   Copia `suppliers`, `warehouses`, `products`, `product_images` y los embeddings (SigLIP y texto), sin
   clústeres. Se niega si la BD destino ya tiene productos. Resultado esta noche: 25,958 productos, 3,574
   proveedores, 63,700 imágenes, 19,407 embeddings visuales ([salida](evidencia/2026-09-24-import-droptools.txt)).
   No hay tiempo registrado. El script **no** reajusta las secuencias (H-139); hágalo después:
   ```sql
   SELECT setval('product_images_id_seq', (SELECT max(id) FROM product_images));
   ```
   (sin esto el loader falla al insertar imágenes nuevas, H-087).
2. **Datos nuevos del scraper**: ver §3.

### 2.3 Pipeline, en orden

| # | Comando | Tiempo medido | Fuente |
|---|---|---|---|
| 1 | `py manage.py normalize_products` | 40.6 s (1.ª corrida) y 62.9 s (final), 25,958 filas | [higiene §2](evidencia/2026-09-24-higiene.md) |
| 2 | `py manage.py compute_image_hashes` | 47.7 min para 63,700 imágenes (22.3 img/s, depende de la red y del CDN) | [hashes §2](evidencia/2026-09-24-image-hashes.md) |
| 3 | `py manage.py embed_titles` | MiniLM 77.1 s (CPU) + bge-m3 828.4 s (GPU compartida, 29.9 textos/s) | [recuperación §0](evidencia/2026-09-25-retrieval-v2.md), H-100 |
| 4 | `py manage.py build_candidate_pairs --rebuild` | 71.6 s (59 s de cálculo + 12.6 s de `COPY`), 746,806 pares | [recuperación §0](evidencia/2026-09-25-retrieval-v2.md) |
| 5 | `py manage.py enrich_candidate_pairs --visual-max-img --phash` | 42 s | [recuperación §0](evidencia/2026-09-25-retrieval-v2.md) |
| 5b | `py manage.py train_pair_scorer --version ps1` (una vez) y `py manage.py score_candidate_pairs --version ps1` | ~25 s + ~20 s en CPU, 701,545 filas en `pair_scores` | [pair-scorer-v2.md](pair-scorer-v2.md) |
| 5c | `py manage.py build_supplier_groups --version sg-v1` | ≈ 2 s (4,805 cuentas, 109 grupos); idempotente | [supplier-identity.md](supplier-identity.md), [evidencia](evidencia/2026-09-25-supplier-identity.md) |
| 6 | `py manage.py build_clusters_v2 --build cv2.1-nj --no-judge` | 48 s (14 s de cálculo + 20 s de escritura) | [clustering §0](evidencia/2026-09-25-cluster-v2.md) |
| 7 | `py manage.py build_clusters_v2 --build cv2.1 --judge-budget-minutes 45` | 2,750 s (juez 2,709 s; 235 pares juzgados, GPU compartida) | [clustering §0, §2](evidencia/2026-09-25-cluster-v2.md) |
| 7b | `py manage.py build_clusters_v2 --build cv2.1 --judge-cache-only --rebuild` (opcional) | 34 s, sin GPU: reconstruye el build con los veredictos cacheados | [clustering §0](evidencia/2026-09-25-cluster-v2.md) |
| 8 | `py manage.py score_winners_v2 --build cv2.1` | ≈ 45 s (carga 23.8 s + puntuación 8.9 s + escritura) | [ganadores §0](evidencia/2026-09-25-winners-v2.md), [winners-v2.md](winners-v2.md) §8 |
| 8b | `py manage.py publish_build --build cv2.1` | < 1 s: publica el build (el que la API y la UI muestran por defecto) y despublica el anterior | [hardening-1 §1](evidencia/2026-09-25-hardening-1.md), D-170 |
| 9 | `py scripts/winners_report.py --build cv2.1 --out docs/evidencia/AAAA-MM-DD-winners-v2.md --compare-build cv2.1-nj --queue-out docs/evidencia/winners-v2/cola-juez-cv2.1.csv` | ≈ 5 min según [winners-v2.md](winners-v2.md) §8; sus 18 corridas de sensibilidad tardaron 238 s | [ganadores §8](evidencia/2026-09-25-winners-v2.md) |
| 10 | `py manage.py extract_concepts --only-missing --model qwen3:8b --ids-file <candidatos.txt> --max-minutes 60 --unload-others` (opcional) | 1,645 productos/h con la GPU dedicada; los 24,924 grupos completos ≈ 15.1 h | H-052, H-058 |
| 11 | `py manage.py canonicalize_concepts` y `py manage.py propagate_concepts` (opcional) | sin medición a escala (la muestra fue de 60 productos) | [concepto §8–§9](evidencia/2026-09-24-concept-v2.md) |

Notas:

- **Pasos 1–5 sin GPU** salvo bge-m3 (paso 3). Si Ollama no responde, `embed_titles` deja MiniLM escrito y se
  completa después con `embed_titles --only-missing` (D-108).
- **Paso 5c (identidad de proveedor, D-221)** va **justo antes** de `build_clusters_v2`: agrupa las cuentas de Dropi
  del mismo negocio (mismo teléfono, URL o nombre + persona/ciudad) en `supplier_groups`, y los builds cuentan
  identidades (`--supplier-identity auto`, el defecto, la usa si tiene filas). El loader crea cuentas en cada ciclo:
  las que lleguen después cuentan como su propia identidad hasta la siguiente corrida.
- **Pasos 6–7**: el build sin juez (`-nj`) es la línea base barata; el build con juez usa `qwen3:8b` y `pj-v2`
  solo en pares grises que tocan clústeres con ≤ 2 proveedores (D-015, D-017). Libere la GPU antes (§6). Con lo
  adoptado en D-183: `--bands bands-v2vt --scorer-version ps2 --supplier-identity sg-v1` (el defecto de `--bands`
  sigue siendo `bands-v1`, D-222).
- **Paso 8** necesita clústeres PRODUCT del build y lee `pair_decisions` del mismo build. **Después de cada
  `build_clusters_v2 --rebuild` hay que repetirlo**: el rebuild borra en cascada las filas de `winners_v2` de ese
  build ([winners-v2.md](winners-v2.md) §8, D-079).
- **Paso 8b (publicar).** `build_clusters_v2` registra el build en `build_registry` como `building` al empezar y
  `ready` al terminar (`failed` si cae); `score_winners_v2` anota los ganadores en su `summary`. Ninguno de los dos
  publica: la UI sigue mostrando el build publicado hasta que usted corre `publish_build`. Reconstruir el build
  publicado lo despublica (avisa): repita los pasos 8 y 8b. `publish_build --list` muestra el estado de cada build
  y cuál muestra la API; se niega a publicar un build `building`/`failed` o sin ganadores (salvo `--force`).
- **Pasos 10–11** no hacen falta para tener ganadores: sin conceptos, el nivel FAMILY se forma por similitud de
  título (D-016). Van después porque el `--ids-file` (un `product_id` por línea) se arma con los productos de los
  clústeres candidatos del paso 8, que es lo que D-016 prioriza. Para que las familias usen los conceptos nuevos,
  repita los pasos 6–9 con un `--build` nuevo.
- Cada `--build` es independiente: puede tener `cv2.1-nj` y `cv2.1` a la vez y compararlos. `--rebuild` borra
  solo las filas de ese build (nunca `demo`).

### 2.4 Ver los resultados

```bash
py manage.py runserver 0.0.0.0:8011          # API (con DEMO_OPEN_API=1 en local)
cd frontend && npm install && npm run dev    # UI en http://localhost:5174 (proxy /api → 8011)
```

- `http://localhost:5174/v2/ganadores`: tarjetas con proveedores distintos, P(S≤2), S₉₀ y estado de verificación.
- `http://localhost:5174/v2/familias`, `/v2/revision` y la fila «Resumen v2» en `/overview`.
- La API muestra el build **publicado** (paso 8b, D-170); la cabecera de la UI dice cuál y si está publicado. Sin
  build publicado, muestra el build `ready` más reciente con ganadores, y nunca uno que se está escribiendo o que
  falló (H-135). Reconstruir otro build ya no cambia lo que ve la UI (H-149). `?build=cv2.1-nj` fuerza otro.
- Sin un build real, `py manage.py seed_v2_demo` crea un build `demo` ilustrativo con productos reales
  (`--clear` lo borra); la UI avisa cuando muestra el demo (D-119).
- `runserver 0.0.0.0` expone la API a la red local; con `DEMO_OPEN_API=1` eso incluye escrituras (H-137). En
  una red que no sea la suya use `runserver 127.0.0.1:8011` y arranque Vite con
  `VITE_API_TARGET=http://127.0.0.1:8011` (el proxy apunta a `localhost:8011`, que Node puede resolver a IPv6);
  esta variante no se probó.

### 2.4.1 Tendencias de Google Trends (`tr-v1`, opcional; agente-tendencias, D-620…D-624 propuestas)

```bash
py manage.py migrate saturation_engine 0034                       # tabla concept_trends
py manage.py fetch_trends --api http://localhost:8013 --n 60 \
    --save-candidates docs/evidencia/tendencias/candidatos-60.json  # candidatos de la vista por defecto, 17 categorías
py manage.py fetch_trends --candidates-file docs/evidencia/tendencias/candidatos-60.json   # reanuda: salta la caché
py scripts/trends_report.py --candidates docs/evidencia/tendencias/candidatos-60.json --out informe.md
```

- Sin credenciales: endpoints públicos de la web de Trends. Google corta con 429 tras unas decenas de peticiones
  seguidas y el bloqueo puede durar más de una hora (H-641): lance corridas largas como proceso independiente
  (`Start-Process`, las tareas de fondo de la sesión se cortan a los 30 min) y no más de una a la vez.
- La tarjeta del ganador muestra la línea «Google Trends (CO, 12 m)» cuando `concept_trends` tiene la consulta de su
  concepto; no cambia el orden ([evidencia](evidencia/2026-09-30-tendencias.md)).

### 2.4.2 Competidores reales (`comp-v0`, opcional; agente-competencia, D-660…D-669 propuestas)

```bash
py manage.py migrate saturation_engine 0037_market_competitors       # tablas market_scans y market_competitors
# cola por defecto: orden «éxito», conceptos no saturados, los 50 primeros; relanzar cada día busca solo los nuevos
py manage.py fetch_competitors --build cv2.9 --top 50 --engine brave \
    --save-candidates docs/evidencia/competencia/candidatos.json        # Brave: BRAVE_SEARCH_API_KEY en el .env
py manage.py fetch_competitors --candidates-file c.json --engine file --serp-file serp.json   # resultados ya buscados
py manage.py fetch_competitors --candidates-file c.json --refine-photos   # fotos de la franja dudosa, sin buscar
py scripts/analysis/competencia_medicion.py --candidates c.json --out medicion.md
```

- Busca tiendas que ya venden el producto en Colombia, lee su precio (Shopify por `/products/<handle>.js`,
  `/products.json` y `/meta.json`; otras por JSON-LD u Open Graph), sus píxeles de Meta y TikTok y si la tienda ya
  cerró; la tarjeta muestra «Competencia: N tiendas a $min–$max · píxel Meta k · sugerido $P (margen)».
- DuckDuckGo (`--engine ddg`) devolvió el reto anti-bots con User-Agent honesto (2026-10-05): la corrida se detiene
  sola tras 2 bloqueos seguidos. Ritmo: 8–12 s entre búsquedas; corridas de más de 25 min con `Start-Process`.
- Usa bge-m3 de Ollama (`localhost:11434`) y lo descarga al terminar.
  ([evidencia](evidencia/2026-10-05-competencia.md)).

### 2.5 Tests

```bash
py -m pytest -q
```

Crean una BD de pruebas propia por checkout (`test_mse_<hash de la ruta>`, D-121; `MSE_TEST_DB_NAME` la fija) y
se saltan los de BD si PostgreSQL no responde (D-038). Tras la revisión de código: 458 tests en verde
([revisión](evidencia/2026-09-25-code-review-1.md)); con clustering: 624 ([clustering §13](evidencia/2026-09-25-cluster-v2.md));
con ganadores, tras fusionar `desarrollo`: 703 ([cronología](bitacora/cronologia.md), 03:00); tras la revisión 2:
789; tras hardening-1: 827 y 9 de frontend con `cd frontend && npm test`
([hardening-1](evidencia/2026-09-25-hardening-1.md)).

---

## 3. Refrescar los datos tras correr el scraper de DropTools

El login a Dropi está bloqueado en las sesiones de agente (H-019, D-008): el scraper lo ejecuta el dueño.

```bash
# 0) El dueño corre el scraper de DropTools con la salida en este repo:
#    RAW_DIR=<ruta>/market-saturation-engine/raw_data   (archivos raw_products_*.jsonl)
# 1) Carga (un ciclo y sale); lee RAW_DIR/*.jsonl y los archiva en RAW_DIR/processed/
RAW_DIR=<ruta>/raw_data py manage.py unified_product_winner --stage loader --one-cycle
# 1b) Embedding visual de los productos nuevos (worker v1; ver la nota). Con un torch con CUDA: el `py` global
#     de esta máquina es solo CPU (H-270); el venv de DropTools sí tiene CUDA (D-242). Anote la hora de la
#     última línea «No hay pendientes» (o fije un corte T, D-243): es el --created-before del paso 6
PYTHONIOENCODING=utf-8 VECTORIZER_TEXT_PER_CYCLE=0 VECTORIZER_COMPILE=false   C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner --stage vectorizer --skip-checks --one-cycle
#     Como daemon (desde fix/refresco-2, §3.1): ciclos acotados en un bucle externo y, si hay corte T, primero lo anterior
#     while true; do C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner \
#         --stage vectorizer --skip-checks --max-cycles 600 --prefer-created-before 2026-09-25T15:00:00-05:00; sleep 30; done
# 1c) Fotos cambiadas (H-566, D-552): marca los embeddings de imagen cuya fila ya tiene otra foto (el vectorizador de
#     1b los rehace solo). Idempotente, ≈ 30 s; hace falta mientras el loader corra sin el código de fix/reembed
py manage.py mark_stale_embeddings --dry-run && py manage.py mark_stale_embeddings --apply
# 2) Higiene solo de las filas nuevas o con otra versión de reglas
py manage.py normalize_products --only-missing
# 3) Hashes de las imágenes nuevas
py manage.py compute_image_hashes --only-missing
# 4) Embeddings de título nuevos o cuyo title_clean cambió
py manage.py embed_titles --only-missing
# 5) Pares candidatos: siempre completo (un solo build en la tabla). Desde fix/refresco-2 el build calcula
#    visual_max_img y phash_min_hamming antes del COPY (D-246/D-290: sin el UPDATE de 68 min) y se nombra con
#    --build-version (D-291: rv2.2 el siguiente; el defecto sigue siendo rv2.1)
py manage.py build_candidate_pairs --rebuild --chunk 1024 --build-version rv2.2 --stats-json docs/evidencia/refresco/pairs-stats.json
#    enrich_candidate_pairs solo para un build con --no-enrich o anterior a D-246, o para rellenar lo que llegó después
py manage.py enrich_candidate_pairs --visual-max-img --phash
# 5b) Re-puntuar los pares nuevos: tras cada rebuild las filas de ps1 describen los pares viejos hasta
#     repetir este paso. Cada fila guarda su procedencia (pairs_build_version, features_hash, model_sha1);
#     el clusterizador y ganadores avisan si leen puntuaciones de otro build de pares (D-164, D-172)
#     --pairs-build = el --build-version del paso 5: con un nombre nuevo por rebuild la procedencia distingue los
#     rebuilds (H-272) y el aviso salta con las filas viejas; si no coincide, el comando dice qué builds hay
py manage.py score_candidate_pairs --version ps2 --pairs-build rv2.2 --summary-json docs/evidencia/refresco/score-ps2.json
# 5c) Identidad de proveedor: cuentas del mismo negocio -> un proveedor (D-221); justo antes de los clústeres
py manage.py build_supplier_groups --version sg-v1
# 6) Clústeres y ganadores con un build NUEVO (no pise el anterior para poder comparar);
#    con lo adoptado en D-183: bandas bands-v2vt, scorer ps2 (psb-v2), identidades sg-v1
py manage.py build_clusters_v2 --build cv2.2-nj --no-judge --bands bands-v2vt --scorer-version ps2 --supplier-identity sg-v1
py manage.py build_clusters_v2 --build cv2.2 --judge-budget-minutes 45 --bands bands-v2vt --scorer-version ps2 --supplier-identity sg-v1
#     Con el loader en marcha, fije la foto del catálogo (D-240, H-271): solo listados cargados hasta el corte, con zona.
#     Sin GPU libre para el juez: --judge-cache-only (así se hizo cv2.5, D-243)
py manage.py build_clusters_v2 --build cv2.5 --bands bands-v2vt --scorer-version ps2 --supplier-identity sg-v1     --judge-cache-only --created-before 2026-09-25T15:00:00-05:00 --summary-json docs/evidencia/cluster-v2/summary-cv2.5.json
py manage.py score_winners_v2 --build cv2.2 --pair-scores-version ps2   # cuenta con la identidad que registró el build
#     ranking-v2 (propuesta D-230…D-235): además la compuerta de valor y rank_v2 (--ranking ranking-v1 es el defecto)
py manage.py score_winners_v2 --build cv2.2 --pair-scores-version ps2 --ranking ranking-v2
# 6b) Revisar y publicar: hasta aquí la UI sigue mostrando el build publicado anterior (D-170)
py scripts/ranking_report.py --build cv2.2 --all-builds --out docs/evidencia/ranking-v2/informe-cv2.2.md
py manage.py publish_build --list
py manage.py publish_build --build cv2.2
# 6c) Lista para el dropshipper tester (CSV + MD + hoja de etiquetado; solo lectura)
py scripts/export_winners_for_tester.py --build cv2.2 --top 100 --deliverable-only --out docs/evidencia/tester/cv2.2/
# 7) Conceptos de los productos nuevos, en ventanas; reanuda solo
py manage.py extract_concepts --only-missing --model qwen3:8b --max-minutes 480 --unload-others
py manage.py canonicalize_concepts
py manage.py propagate_concepts
```

Notas del refresco:

- **Antes del paso 1**, compruebe la secuencia de `product_images` (§2.2, H-087).
- **Paso 1b (vectorizer).** La secuencia de refresco del plan no lo menciona (H-143), pero sin él los productos
  nuevos no tienen embedding visual: quedan en el camino solo-texto, cuyo recall de duplicados es ≈ 18 %
  (H-072) y salen `UNVERIFIED`. Medido el 2026-09-25 en GPU (venv de DropTools): ≈ 15,800–18,500 productos/h,
  limitado por la descarga; en CPU ≈ 0.23 productos/s (inviable). `model_version` lleva el tipo de dato (`fp16` en GPU,
  `fp32` en CPU): un proceso en CPU re-vectoriza todo lo que la GPU ya hizo, y `build_candidate_pairs` lee
  `product_embeddings` sin filtrar por versión (H-270, [refresco §3](evidencia/2026-09-25-refresco-cv2.5.md)). En modo
  daemon acumulaba memoria (H-218): ver §3.1.
- **Refresco medido a escala (2026-09-25, [evidencia](evidencia/2026-09-25-refresco-cv2.5.md) §0, §9):** con 145,456
  productos, pares 1,093 s (8.1 M pares, pico 6.6 GB), `enrich_candidate_pairs` 4,104 s (el `UPDATE` masivo es el
  cuello, H-276), `ps2` 425 s, `build_clusters_v2` sin juez en vivo 486 s (107k listados), `score_winners_v2` 617 s;
  cadena tras el vectorizador ≈ 2 h 15 min. Los pasos pesados necesitan 6–7 GB de memoria cada uno: no los corra con
  el vectorizador y Docker a la vez si la memoria comprometida está al límite (H-274, H-279), y vigile el disco (la
  BD pasó de 6.5 a 15 GB).
- **Informes tras el refresco (H-278, corregido en fix/refresco-2):** `scripts/supplier_identity_report.py` y
  `scripts/label_agreement_report.py` toman el scorer (y los umbrales, `psb-v2` para `ps2`) del build en
  `build_registry`; `--pair-scores-version` / `--scorer-version`, `--scorer-accept`, `--scorer-reject` lo fuerzan. El
  informe dice de dónde salió. Antes, el de identidades puntuaba con `ps1` y el de acuerdo rotulaba `psb-v1`.
- **Pares a ≈ 240k (estimación de fix/refresco-2, [evidencia](evidencia/2026-09-26-ingenieria-refresco-2.md)):**
  pares + enriquecimiento ≈ 28 min (antes ≈ 3 h 10 min: kNN y pHash ≈ 55 min y el `UPDATE` ≈ 2 h). El kNN y el pHash corren
  por bloques de filas en hilos (`MSE_RETRIEVAL_THREADS`, defecto min(8, CPUs); resultado idéntico con 1).
- El **paso 5** reemplaza todos los pares (`TRUNCATE` + `COPY`). Mientras corre, la cola de revisión de la API
  queda bloqueada (H-135: esta parte sigue abierta; la publicación de builds de clústeres ya es atómica, D-170).
- El **paso 7** puede ir antes del 6 si hay tiempo de GPU: así las familias del build nuevo ya usan los
  conceptos. Con la GPU compartida el reloj se multiplica ×4 a ×8 (H-058).
- La cobertura del scrape (qué fracción del catálogo de Dropi se ve) sigue siendo desconocida; los `p_low`
  describen la saturación **dentro de lo scrapeado** ([winners-v2.md](winners-v2.md) §9).
- **ranking-v2 en un build ya publicado** (sin repuntuar, sin tocar `rank`, `winner_score`, `is_candidate` ni
  `verification_status`): `py manage.py score_winners_v2 --build cv2.3 --ranking ranking-v2 --ranking-only`
  (≈ 30 s en `cv2.3`: lectura 4 s, escritura 28 s). Lee los listados **de hoy**: repítalo tras refrescar el catálogo o los hashes, porque la regla de
  la foto y los precios cambian ([winners-v2.md](winners-v2.md) §12.6). Una repuntuación con `ranking-v1` (defecto)
  deja esas columnas en `NULL`. Antes del paso 6, el paso 2 (higiene) debe haber clasificado los listados: el comando
  avisa si hay candidatos sin `hygiene_version`.

### 3.1 El vectorizador como daemon (desde `fix/refresco-2`)

- **Python:** el del venv de DropTools (`torch` con CUDA); el `py` global es solo CPU (H-270, D-242). Desde la raíz
  de MSE: `C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner --stage
  vectorizer --skip-checks`.
- **Variables:** `VECTORIZER_TEXT_PER_CYCLE=0` (el pase de texto v1 necesita `sentence_transformers`, que ese venv no
  tiene), `VECTORIZER_COMPILE=false`, `PYTHONIOENCODING=utf-8`. Opcionales: `VECTORIZER_MAX_CYCLES`,
  `VECTORIZER_PREFER_BEFORE`, `VECTORIZER_STALE_SHARE` (0.25: parte de cada ciclo para las imágenes marcadas como
  foto cambiada; 1 = vaciar esa cola primero), `VECTORIZER_STALE_SCAN_EVERY` (100 ciclos entre escaneos de
  `source_url`; D-551), `VECTORIZER_GC_EVERY` (1 = `gc.collect` + `torch.cuda.empty_cache` cada ciclo; su
  coste medido en la prueba de memoria, con torch y 500,000 objetos longevos, es ≈ 0.1–0.15 s por ciclo; con SigLIP
  cargado no se midió).
- **Reinicios:** `--max-cycles N` sale con código 0 al completar N ciclos (con o sin trabajo; un ciclo son 50
  productos, ≈ 6–15 s en GPU) y un bucle externo lo relanza; el proceso nuevo reanuda solo (toma los productos sin
  embedding). Úselo en vez de `timeout 5400`, que mata el proceso a mitad de un ciclo:
  ```bash
  export PYTHONIOENCODING=utf-8 PYTHONUTF8=1 VECTORIZER_TEXT_PER_CYCLE=0 VECTORIZER_COMPILE=false
  while true; do
    C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner --stage vectorizer \
      --skip-checks --max-cycles 600 >> raw_data/logs/vectorizer-night.log 2>&1
    sleep 30
  done
  ```
  600 ciclos ≈ 1–1.5 h. Cada línea «Cycle N OK» del log trae ahora la memoria privada del proceso y lo que liberó el
  GC. Una memoria privada de ≈ 9–10 GB desde el arranque es la reserva del runtime de CUDA y del modelo, no una fuga
  (H-328); lo que debe vigilarse es que no crezca ciclo a ciclo.
- **Con un corte T** (D-240, D-243): `--prefer-created-before <T con zona>` atiende primero los pendientes creados
  antes de T y completa cada ciclo con los demás (H-275: en `cv2.5` se entremezclaban por `product_id` y la espera
  duró 4.5 h).
- **Memoria (H-218, H-324):** ya no se crea un event loop por ciclo (los loops cerrados y sus transportes SSL
  quedaban como basura cíclica hasta una colección completa del GC, rara con torch cargado); las imágenes PIL se
  cierran al terminar el ciclo. `py scripts/vectorizer_memory_probe.py` repite N ciclos contra un servidor HTTPS
  local sin GPU ni BD para comprobarlo.

---

## 4. Etiquetar pares en la UI

1. Abra `http://localhost:5174/v2/revision`.
2. Elija la cola:
   - **`winners`**: primero los vecinos de otros proveedores **fuera** de cada clúster ganador (¿duplicado no
     encontrado?) y después pares internos (¿la fusión es correcta?). Es la cola que más mueve la lista de
     ganadores (D-113, H-110).
   - **`gray`**: pares entre proveedores con `visual_cos` ∈ [0.80, 0.95), en orden pseudoaleatorio estable.
   - **`random`**: muestra uniforme; es la única que estima tasas sin sesgo (D-115).
3. Teclas: **1** mismo · **2** variante · **3** distinto · **4** no sé · **→** siguiente. Los atajos no actúan
   mientras se escribe en un campo ni se repiten al mantener la tecla (H-133).
4. Cada etiqueta es una fila de **`pair_labels`** con `source='HUMAN'`, `labeled_by` (por defecto `"dueño"`,
   D-114), `origin` = la cola (`candidate_pairs:gray`, …; D-123) y `notes` opcional. Re-etiquetar el mismo par
   actualiza la fila.
5. Conteos: `GET /api/v2/review/stats/` (`by_label`, `by_origin`, `eval_ready`…; `claude`, `by_source_detail` y
   `human_vs_claude` para las etiquetas de Claude).
6. Los pares que solo etiquetó Claude **siguen en la cola** (D-192) y llegan con `claude_label`: re-etiquetarlos
   mide el acuerdo y, si discrepan, la etiqueta humana gana (D-191).

### 4.1 Etiquetas de Claude (scripts)

Claude etiqueta lotes de pares fuera de la UI; el protocolo completo (criterios, formato, riesgos) está en
[etiquetas-claude.md](etiquetas-claude.md).

```bash
# 1) Lote para el anotador: mismas colas que la UI; excluye pares con etiqueta HUMAN o CLAUDE y los de otros lotes.
#    Fotos a raw_data/label_cache/ (512 px); exporte desde el checkout donde se va a etiquetar (rutas absolutas).
py scripts/export_review_pairs.py --batch-id b01 --queues winners,random,gray --per-queue 100
# 2) El anotador escribe docs/evidencia/etiquetas-claude/batches/b01/labels.csv
#    (pair_id,pid_a,pid_b,label,confidence,reason)
# 3) Importar como source='CLAUDE' (idempotente; primero simulación)
py scripts/import_claude_labels.py docs/evidencia/etiquetas-claude/batches/b01/labels.csv \
    --batch-dir docs/evidencia/etiquetas-claude/batches/b01 --dry-run
py scripts/import_claude_labels.py docs/evidencia/etiquetas-claude/batches/b01/labels.csv \
    --batch-dir docs/evidencia/etiquetas-claude/batches/b01
# 4) Acuerdo con juez, scorer ps1, build publicado y humanos
py scripts/label_agreement_report.py --out docs/evidencia/etiquetas-claude/acuerdo-b01.md
# 5) Un build NUEVO las usa (§3, pasos 6 y 6b)
py manage.py build_clusters_v2 --build cv2.N --judge-cache-only
py manage.py score_winners_v2 --build cv2.N
py manage.py publish_build --build cv2.N
```

Qué pasa después con las etiquetas:

- El **siguiente `build_clusters_v2`** las usa: SAME/VARIANT ⇒ arista aceptada (`HUMAN`), DIFFERENT ⇒ veto
  ([cluster-v2.md](cluster-v2.md) §2). Las de Claude entran igual, con `band_source = 'CLAUDE'`; si un par tiene
  las dos, gana la humana (D-190, D-191).
- **`score_winners_v2`** las cuenta al verificar: un SAME con otro proveedor puede llevar un ganador a ≥ 3
  proveedores y marcarlo `REJECTED` ([winners-v2.md](winners-v2.md) §3).
- Son la semilla del **gold set** que todavía no existe (H-144): con ~300–500 pares se pueden calibrar las
  bandas, medir al juez y calcular B-cubed (research 01 §1, research 02 §3).

---

## 5. Volver a correr el juez

El juez no tiene comando propio: lo invoca el clusterizador sobre la zona gris priorizada.

```bash
# 0) GPU libre para un solo modelo (ver §6): descargue gemma3/qwen2.5vl si están cargados
# 1) Build con juez: pares grises que tocan clústeres con ≤ 2 proveedores, por fused descendente
py manage.py build_clusters_v2 --build cv2.1 --rebuild --judge-budget-minutes 45
#    --judge-max-pairs N         tope de pares
#    --judge-cache-only          solo aplica veredictos ya cacheados (sin GPU)
#    --judge-classes a,b         incluye también la clase b (resto de la zona gris)
#    --vision                    escala a qwen2.5vl:7b los dudosos de clase a (desactivado por defecto, D-015)
# 2) Puntúe ganadores otra vez sobre ese build
py manage.py score_winners_v2 --build cv2.1 --rebuild
# 3) Si era el build publicado, el rebuild lo despublicó: publíquelo de nuevo (D-170)
py manage.py publish_build --build cv2.1
```

- El prompt `pj-v2` se usa en esta pasada (D-017). Fuera de ella el valor por defecto es `pj-v1`
  (`JUDGE_PROMPT_VERSION`, D-089). Las versiones no comparten caché.
- La caché (`pair_judgments`) hace que una segunda pasada solo pague los pares nuevos; los fallos no se cachean.
  Cada veredicto guarda `input_hash` (las dos publicaciones + versión de prompt + modo + modelo, D-171): si un
  listado cambió después del juicio, el veredicto no se aplica (tampoco con `--judge-cache-only`; el resumen lo
  cuenta en `judge.cache_input_hash`) y una pasada con GPU lo vuelve a pedir y sobrescribe la fila (H-193).
- Política de veredictos (D-015): SAME/VARIANT ⇒ aceptar; DIFFERENT_MODEL con confianza ≥ 0.8 ⇒ rechazar con
  veto; cualquier otro «distinto», UNSURE o fallo ⇒ sigue gris (no rechaza ni verifica).
- **Qué pares juzgar primero:** `scripts/winners_report.py --queue-out …` escribe la cola de pares grises
  ordenada por valor de información para verificar los N mejores candidatos `PENDING`
  ([winners-v2.md](winners-v2.md) §8). En `cv2.1`: los 100 / 1,000 primeros cuestan 92 / 1,099 juicios
  (≈ 18 min / 3.5 h) y todos los `PENDING`, 20,759 (≈ 66 h); la cola ya calculada está en
  `docs/evidencia/winners-v2/cola-juez-cv2.1.csv` (H-079). Hoy el clusterizador ordena la zona gris por `fused`,
  no por esa cola (D-069 propone una cola mixta).
- Costo de referencia: qwen3:8b ≈ 13.35 s de cómputo por par, 3.71 GPU·h por 1,000 pares (H-096). En el build
  `cv2.1`, 45 min juzgaron 235 pares (11.53 s de reloj por par); juzgar toda la clase `a` (149,453 pares)
  costaría ≈ 477 h de GPU (H-067).
- `--judge-cache-only --rebuild` reconstruye un build con juez sin GPU a partir de `pair_judgments` (34 s), por
  ejemplo después de cambiar una regla que no afecta a qué pares se juzgan ([cluster-v2.md](cluster-v2.md) §3).
- Para medir un prompt nuevo: `py scripts/judge_benchmark.py run --configs text:qwen3:8b@pj-vN …` y
  `… report` ([benchmark §1](evidencia/2026-09-24-judge-benchmark.md)); cualquier cambio de texto del prompt exige
  una `prompt_version` nueva (D-087).

---

## 6. Problemas conocidos

| Síntoma | Causa | Solución | Ref. |
|---|---|---|---|
| Django: `password authentication failed` aunque la contraseña es correcta | un PostgreSQL 17 nativo de Windows escucha en 5432 y responde antes que el contenedor | `MSE_DB_PORT=5434` y `POSTGRES_PORT=5434` en `.env`; no hace falta tocar el servicio nativo | H-016, D-007 |
| `UnicodeEncodeError: 'charmap' codec…` al redirigir la salida de un comando o script | en Windows la salida redirigida usa cp1252 | ya corregido en `manage.py` y los scripts; para scripts viejos o de otras ramas: `PYTHONIOENCODING=utf-8` | H-124, D-124 |
| `extract_concepts` o el juez esperan minutos sin respuesta; el log de Ollama dice `evicting` | otro modelo ocupa la VRAM y su `keep_alive` se renueva con cada uso | agrupar trabajos por modelo; `extract_concepts --unload-others`; o descargar a mano: `curl http://localhost:11434/api/generate -d '{"model":"gemma3:4b","keep_alive":0}'` | H-054, D-056 |
| `embed_titles` no avanza con bge-m3 | la GPU está ocupada por un LLM | se detiene sin error dejando MiniLM escrito; repetir `embed_titles --only-missing` con la GPU libre | H-100, D-108 |
| El loader falla con `duplicate key value … product_images_pkey` | `product_images_id_seq` quedó en 1 tras la importación con `\copy` | `SELECT setval('product_images_id_seq', (SELECT max(id) FROM product_images));` | H-087 |
| `migrate` falla con `duplicate key … django_migrations … id=1` | `django_migrations_id_seq` desincronizada (BD creada con `pg_dump -s` + filas copiadas) | `SELECT setval('django_migrations_id_seq', (SELECT max(id) FROM django_migrations));` y repetir `migrate` | H-087 |
| `compute_image_hashes` reporta `http_403` | la clave ya no existe en S3 (1,544 imágenes) o tiene `#`/`%` sin codificar | las primeras no tienen arreglo; para las segundas se prueba la URL guardada y, tras el 4xx, la clave codificada entera (`image_url_candidates`) | H-080, H-081, H-220 |
| `compute_image_hashes` o el vectorizador fallan el 100 % con `ClientConnectorDNSError`; `product_images.url` empieza por `https://cdn.example.com/` | el loader corrió sin `IMAGE_CDN_BASE` y guardó el dominio de relleno (el log de arranque del loader lo avisa con un WARNING) | los lectores ya lo resuelven al leer (`services/image_urls.py`); definir `IMAGE_CDN_BASE` en `.env` y reiniciar el loader. Corregir las filas es decisión del dueño: sentencia exacta en D-184 | H-216, D-184 |
| El embedding visual, el centroide o la foto válida (`photo_content`) de un producto no corresponden a su foto de hoy | el loader reescribe `product_images.url` por posición y el vectorizador no rehacía productos ya vectorizados (sobre todo productos importados de DropTools que el scraper profundo recargó) | con `fix/reembed`: el loader marca `image_embeddings.stale_since` y el vectorizador los rehace (reiniciar ambos tras fusionar); para lo anterior, `py manage.py mark_stale_embeddings --dry-run` / `--apply` desde el checkout principal; después `mark_photo_content` | H-566, H-570, D-551, D-552 |
| El POST de etiquetas devuelve 403 con sesión de Django | faltaba `X-CSRFToken` / origen de Vite no confiable | corregido; si sirve la UI desde otro origen, añádalo a `CSRF_TRUSTED_ORIGINS` | H-134, D-122 |
| El POST de etiquetas devuelve 415 | se envió un formulario en vez de JSON | enviar `Content-Type: application/json` | H-122 |
| La UI muestra el build `demo` | no hay otro build de clústeres | correr los pasos 6–8 de §2.3 o pasar `?build=` | D-111, D-119 |
| La cola de revisión o el resumen tardan o se bloquean | un `build_candidate_pairs --rebuild` en curso (TRUNCATE + COPY) | esperar a que termine; no abrir la UI durante builds | H-135 |
| La UI sigue mostrando el build anterior tras construir y puntuar uno nuevo | la API muestra el build **publicado** | `py manage.py publish_build --build <nuevo>` (`--list` para ver el estado) | D-170 |
| `publish_build` se niega: «no tiene ganadores puntuados» o «está 'building'» | falta `score_winners_v2`, o el build cayó / sigue escribiéndose | puntuar primero; si el build quedó `building` por un kill, reconstruirlo con `--rebuild` | D-170 |
| `[scorer] AVISO: … filas calculadas sobre otro build de candidate_pairs` (o «sin procedencia») | `pair_scores` no se re-puntuó tras `build_candidate_pairs --rebuild` | `py manage.py score_candidate_pairs --version ps1 --pairs-build <build de pares>` | D-164, D-172 |
| `[juez] caché: N veredictos obsoletos (el listado cambió)` | título, precio, descripción o imagen de un listado cambiaron tras su juicio | es lo esperado: esos pares siguen grises; una pasada con juez los vuelve a pedir | H-193, D-171 |
| `build_candidate_pairs` se queda sin memoria | kNN en bloques demasiado grandes | `--chunk 1024` (bloque × n × 4 B: ≈ 0.6 GB a 145k, ≈ 1 GB a 240k); `--chunk 512` con el vectorizador en marcha; `MSE_RETRIEVAL_THREADS=4` reduce los temporales por hilo | [recuperación §0](evidencia/2026-09-25-retrieval-v2.md), [ingeniería §1](evidencia/2026-09-26-ingenieria-refresco-2.md) |
| `psycopg.DatabaseError: out of memory for query result`, `WinError 10055`, `can't start new thread`, `MemoryError` sueltos | memoria comprometida de Windows agotada (vectorizador ≈ 9–10 GB, Docker/WSL ≈ 12 GB, otros procesos) | correr los pasos pesados de uno en uno; `fetch_vectors` ya lee con cursor de servidor (sin copia de libpq) | H-274, H-279, H-326 |
| El vectorizador en daemon crece en memoria privada y los ciclos se alargan | un event loop nuevo por ciclo dejaba loops y transportes SSL como basura cíclica (H-218, H-324) | desde fix/refresco-2: un solo loop, `gc.collect` + `empty_cache` por ciclo y `--max-cycles` en un bucle externo (§3.1) | H-218, H-324 |
| `curl http://localhost:8011/...` tarda ~0.2 s de más | resolución IPv6→IPv4 en Windows | usar `127.0.0.1` | [UI §3](evidencia/2026-09-25-ui-v2.md) |
| Dos `pytest` en worktrees distintos se borran la BD de pruebas | nombre de BD compartido (antes de D-121) | ya corregido: una BD por checkout | H-130 |
| `import psycopg` falla con «DLL load failed while importing _psycopg: Una directiva de Control de aplicaciones bloqueó este archivo»; `votos_muestra.py` y los `psycopg.connect` de `scripts/` no corren | Smart App Control bloquea de forma intermitente el `.pyd` sin firma de `psycopg_binary`; Django cae a psycopg2 | el pipeline ya funciona con los dos drivers (`services/pg_compat.py`); para los scripts con `psycopg.connect` propio, usar psycopg2 o pedir al dueño una excepción para `site-packages\psycopg_binary`; ensayo: `PYTHONPATH=<carpeta con un psycopg.py que lanza ImportError> py -m pytest …` | H-705, H-715, H-720, D-700, D-701 |
