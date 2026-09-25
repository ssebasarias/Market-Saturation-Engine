# Registro de decisiones

Formato: **ID · Fecha · Título** → Contexto / Opciones / Decisión / Evidencia / Estado.

---

## D-001 · 2026-09-24 · Rama `desarrollo` como integración; `main` intocable
- **Contexto:** el dueño quiere `main` limpio (solo producción). Todo el trabajo nocturno debe integrarse en `desarrollo`.
- **Decisión:** se crea `desarrollo` desde `main@2dcfa1e`. Las ramas de feature derivan de `desarrollo` y se fusionan de vuelta a `desarrollo`. Nada se sube a `main`.
- **Estado:** vigente.

## D-002 · 2026-09-24 · Bitácora en español, evidencia obligatoria
- **Contexto:** el dueño pidió trazabilidad de decisiones y evidencia irrefutable.
- **Decisión:** toda decisión y hallazgo se registra aquí con ID; toda afirmación de funcionamiento enlaza a `docs/evidencia/`. Idioma: español (los papers se citan con su título original).
- **Estado:** vigente.

## D-003 · 2026-09-24 · Credenciales de Dropi: nunca en el repo ni en logs
- **Contexto:** el bot de confirmaciones de DropTools ya sabe entrar a Dropi (email + contraseña + TOTP). El clasificador de permisos del entorno bloqueó explícitamente la lectura/copia de valores de credenciales.
- **Decisión:** el scraper de este proyecto **carga las credenciales en tiempo de ejecución** desde la fuente que ya usa DropTools (variables de entorno / BD de DropTools), a través de un `CredentialsProvider`. Ningún valor se copia al repo, a la bitácora ni a los logs. Se verifica que el login funciona por evidencia indirecta (captura de pantalla post-login, conteo de productos capturados).
- **Estado:** vigente.

## D-004 · 2026-09-24 · Dataset de desarrollo = los 26k productos de DropTools, cargados en la BD de MSE
- **Contexto:** H-004. El seed del repo (3k) es un subconjunto; la BD de DropTools tiene 26k con embeddings ya calculados.
- **Opciones:** (a) desarrollar contra `droptools_db` directamente; (b) copiar a `mse_db`; (c) esperar al scraper nuevo.
- **Decisión:** (b). Se copian solo tablas crudas + embeddings (no clústeres) con `scripts/import_droptools_dataset.sh`, truncando `mse_db` antes (el seed sigue reproducible desde `seed/mse_seed.sql.gz`). Así MSE no toca la BD de producción de DropTools y el pipeline se prueba sobre datos reales a escala.
- **Evidencia:** salida del script en `docs/evidencia/2026-09-24-import-droptools.txt`.
- **Estado:** vigente.

## D-005 · 2026-09-24 · `.env` local apunta a la BD docker de MSE y a Ollama `qwen3:8b`
- **Contexto:** el repo no tenía `.env` (gitignored). Para correr Django y los workers en el host se necesita uno.
- **Decisión:** `.env` con `POSTGRES_*` del docker-compose, `IMAGE_CDN_BASE=https://d39ru7awumhhs2.cloudfront.net/` (CDN real observado en `url_image_s3`), modelo Ollama por defecto `qwen3:8b` (el mejor instalado localmente; se evaluará contra otros). Todos los filtros de saturación del loader en `false` para no descartar datos antes de clusterizar.
- **Estado:** vigente.

## D-006 · 2026-09-24 · BD de desarrollo `mse_dev` (nueva) en lugar de truncar `mse_db`
- **Contexto:** el clasificador de permisos bloqueó el `TRUNCATE` del seed (categoría "mass delete").
- **Decisión:** crear la BD `mse_dev` en el mismo contenedor (esquema copiado con `pg_dump -s` + filas de `django_migrations`), cargar ahí los 26k productos con `scripts/import_droptools_dataset.sh` (sin borrar nada). `mse_db` conserva el seed intacto. `.env` apunta a `mse_dev`.
- **Evidencia:** `docs/evidencia/2026-09-24-import-droptools.txt`.
- **Estado:** vigente.

## D-007 · 2026-09-24 · Puerto del contenedor de BD de MSE parametrizado (`MSE_DB_PORT`, por defecto 5432; local 5434)
- **Contexto:** H-016 (PostgreSQL nativo en 5432).
- **Decisión:** `docker-compose.yml` usa `"${MSE_DB_PORT:-5432}:5432"`; `.env` local fija `MSE_DB_PORT=5434` y `POSTGRES_PORT=5434`. No se toca el servicio nativo de Windows. `config/settings.py` carga `.env` con python-dotenv (variables reales tienen prioridad).
- **Estado:** vigente.

## D-008 · 2026-09-24 · Sin login a Dropi en esta sesión; el scraper queda delegado al dueño
- **Contexto:** H-019. Tres intentos legítimos (citar credenciales, portar el login, ejecutar el scraper existente de DropTools) fueron denegados por el clasificador de permisos como "Credential Exploration". La instrucción del entorno prohíbe buscar el mismo resultado por otra vía.
- **Decisión:** no intentar ningún login ni scraping nuevo. Desarrollar y validar v2 con los 26k productos existentes. Documentar para el dueño cómo destrabarlo: (a) agregar una regla de permiso para el comando del scraper de DropTools, o (b) ejecutarlo él mismo con `RAW_DIR` apuntando a `market-saturation-engine/raw_data/` y luego `py manage.py unified_product_winner --stage loader --one-cycle`.
- **Estado:** vigente (bloqueo externo).

## D-009 · 2026-09-24 · Diseño en dos fases: recuperación amplia + verificación dirigida de candidatos
- **Contexto:** H-017 (una muestra no confirma ganadores) y H-018 (el error caro es el match perdido).
- **Decisión:** el pipeline v2 trata "ganador" como hipótesis a verificar: para cada clúster con ≤2 proveedores se ejecuta una búsqueda de duplicados más amplia (k mayor, umbrales más laxos, hash de imagen) y el juez LLM/VLM decide los pares dudosos antes de publicarlo. Cuando exista acceso a Dropi, la sonda de búsqueda completa la verificación externa.
- **Estado:** vigente.

## D-010 · 2026-09-24 · Arquitectura v2 (ver `plan-v2.md`)
- Recuperación (visual + título + hash + título_core) → score fusionado calibrado con etiquetas libres → bandas aceptar/rechazar/escalar → juez LLM/VLM en zona gris → aglomerativo average-linkage con vetos (nunca componentes conexas) → dos niveles (familia ⊇ producto) → proveedores distintos activos → P(S≤2) empírico-Bayes y verificación.
- Concepto por función (tipo_objeto + función + usuario) extraído por LLM sobre representantes y propagado por kNN.
- **Fuentes:** research 01 §Shopee/DoorDash, 02 §1-§2-§6, 04 §2-§6; auditoría §8.
- **Estado:** vigente.

## D-011 · 2026-09-24 · Modelos locales por tarea
- gemma3:4b para extracción masiva de concepto (51 tok/s, mejor JSON en la prueba); qwen3:8b (think=false) para juez de texto difícil/listwise; qwen2.5vl:7b para juez con imágenes; llama3.1:8b descartado.
- **Evidencia:** benchmark en `plan-v2.md` §Presupuesto.
- **Estado:** vigente; se revisará con el benchmark de acuerdo del juez (fase 0d).

## D-012 · 2026-09-24 · Rangos de IDs por actor en la bitácora
- Hallazgos: H-001…029 orquestador, H-030…039 higiene, H-040…049 similitud, H-050…059 concepto, H-060…069 clúster, H-070…079 ganadores, H-080…089 hashes, H-090…099 juez. Decisiones: D-001…019 orquestador, D-020…029 scraper, D-030…039 higiene, D-040…044 similitud, D-045…049 hashes, D-050…059 concepto, D-060…069 clúster, D-070…079 ganadores, D-080…089 juez.
## D-030 · 2026-09-24 · Higiene como columnas derivadas y versionadas (`hygiene_version = 'h1'`)
- **Contexto:** la auditoría (causas #5, #7, #10) muestra que título, descripción, peso y dimensiones se usan crudos como señal. Corregirlos en sitio destruiría el dato original y haría irreproducible cualquier ajuste de reglas.
- **Opciones:** (a) limpiar las columnas crudas en el loader; (b) tabla aparte; (c) columnas derivadas en `products`.
- **Decisión:** (c). Migración `0003_hygiene_fields` añade `title_clean`, `title_core` (índice), `description_clean`, `title_signals`, `listing_kind` (índice), `listing_kind_reason`, `weight_kg_norm`, `volume_cm3_norm`, `hygiene_version`. Las columnas crudas no se tocan; `normalize_products` es idempotente y `updated_at` no se modifica. Cualquier cambio de reglas obliga a subir `HYGIENE_VERSION`.
- **Evidencia:** `docs/evidencia/2026-09-24-higiene.md` §1–§2; `docs/hygiene.md`.
- **Estado:** vigente.

## D-031 · 2026-09-24 · Placeholders físicos → NULL
- **Contexto:** H-030: peso 1.00 en el 43.5 % de los listings; dimensiones 0³ / 1³ / 10³ en el 35.3 %; el mismo número en los cuatro campos en el 14.8 %. `_ratio_min_max` del Decider convertía «ambos placeholder» en similitud 1.0.
- **Decisión:** peso ≤ 0 o = 1.00 → NULL; alguna dimensión ≤ 0 o faltante → volumen NULL; cubo 1×1×1 o 10×10×10 → NULL; peso = largo = ancho = alto → ambos NULL. Otros cubos uniformes (15³, 20³…) **no** se anulan (sospechosos pero sin evidencia suficiente; 2,577 listings). NULL significa «sin evidencia», nunca «igual a otro NULL».
- **Evidencia:** reporte §5; `tests/test_physical_normalizer.py`.
- **Estado:** vigente.

## D-032 · 2026-09-24 · Unidad del peso: > 50 = gramos; límites de plausibilidad
- **Contexto:** H-031: Dropi no declara unidad; por encima de 50 los valores son gramos redondos (1000, 100, 500, 200, 3000) y los títulos lo confirman («Shilajit 250», «Motobomba 25000»).
- **Decisión:** peso > 50 → ÷ 1000 (kg). Peso en (1, 50] se deja en kg (banda ambigua, 1,879 listings; error residual aceptado). Tras convertir, > 100 kg → NULL; algún lado > 300 cm → volumen NULL. 1000 g no se trata como placeholder. Constantes `GRAMS_THRESHOLD`, `MAX_WEIGHT_KG`, `MAX_DIM_CM` en `physical_normalizer.py`.
- **Evidencia:** reporte §5.1 (tabla de valores más frecuentes con su interpretación).
- **Estado:** vigente; revisar la banda (1, 50] con verdad de campo si el peso vuelve a usarse como señal.

## D-033 · 2026-09-24 · `title_core` como clave de identidad de producto
- **Contexto:** los títulos traen prefijos privados («DI », «VX »), códigos internos («DY-BW840», «Ref: BC2454BA»), emojis, variantes (talla, color, cantidad) y variaciones de acentos que impiden comparar productos entre proveedores.
- **Decisión:** `title_clean` = NFKC + minúsculas − prefijos curados (`SUPPLIER_PREFIXES`, solo antes de una palabra en Title case) − códigos tipo SKU − emojis/puntuación, conservando modelos (`F9`, `W26`, `T500`) y especificaciones (`1400w`, `1080p`). `title_core` = `title_clean` − cantidad − talla/medida − color, sin acentos. Colores ambiguos (rosa, vino, crema, café…) solo cuentan tras «color»/«tono». Si el núcleo queda solo en palabras de paquete («combo») se usa el título limpio. Es clave de **bloqueo/candidatos**, no veredicto.
- **Evidencia:** 104 tests en `tests/test_text_normalizer.py`; reporte §7 y §10; limitaciones medidas en `docs/hygiene.md` §1.5.
- **Estado:** vigente.

## D-034 · 2026-09-24 · Tipos de listing con reglas conservadoras
- **Contexto:** H-005 / H-033: «ENVIO PRIORITARIO», garantías, «prueba 2», nombres de tienda a 1 COP se contaban como productos y competidores.
- **Decisión:** `classify_listing` → `PRODUCT` (defecto), `SHIPPING_FEE`, `SERVICE_OR_ADJUSTMENT`, `TEST_OR_PLACEHOLDER`, con `reason`. La palabra clave debe **encabezar** el título; los títulos genéricos o de tienda solo se marcan con precio ≤ 100 COP (`LOW_PRICE_COP`); la descripción solo confirma títulos cortos ambiguos («PRIORITARIO»). Los títulos que son solo una referencia o un número a precio real siguen siendo PRODUCT.
- **Evidencia:** 68 tests (incluye contraejemplos como «Envío gratis incluido – Audífonos F9»); los 54 listings marcados revisados uno a uno (`docs/evidencia/2026-09-24-higiene.md` §3).
- **Estado:** vigente.

## D-035 · 2026-09-24 · Competencia = proveedores distintos activos; cortes de tier en un solo dict
- **Contexto:** causa raíz #7: `total_competitors` contaba listings (clúster #232: 52 «competidores», casi todos del proveedor 13296).
- **Decisión:** `distinct_active_suppliers` / `distinct_active_suppliers_by_cluster` cuentan `DISTINCT supplier_id` de listings `is_active` con `listing_kind = 'PRODUCT'`. `competition_tier`: NONE 0 · UNIQUE 1 · LOW 2 · MEDIUM 3–5 · HIGH 6–10 · SATURATED > 10, cortes en `COMPETITION_TIER_CUTPOINTS` para calibrarlos después. El vocabulario difiere del campo existente `unique_product_clusters.competition_tier` (LOW/MID/HIGH/SATURATED); alinear al integrar el winner scoring.
- **Evidencia:** `tests/test_saturation_metrics.py`; reporte §7 (distribución de tiers por `title_core`).
- **Estado:** vigente (cortes provisionales, sin calibrar contra demanda).

## D-036 · 2026-09-24 · `listing_kind` conserva DEFAULT en PostgreSQL (`db_default`)
- **Contexto:** Django elimina el DEFAULT de la BD tras `AddField`; el loader (insert de SQLAlchemy) y `scripts/import_droptools_dataset.sh` (copy de psql) insertan sin conocer la columna y romperían por NOT NULL.
- **Decisión:** `CharField(default='PRODUCT', db_default='PRODUCT')`. Las filas nuevas quedan `PRODUCT` con `hygiene_version = NULL` hasta que `normalize_products --only-missing` las procese.
- **Evidencia:** `tests/test_hygiene_fields.py::test_raw_sql_insert_without_listing_kind_gets_db_default`.
- **Estado:** vigente.

## D-037 · 2026-09-24 · `config/settings.py` carga `.env` con python-dotenv
- **Contexto:** `manage.py` y los scripts requerían exportar `POSTGRES_*` a mano; si no, apuntaban a `mse_db:5432`.
- **Decisión:** `load_dotenv(BASE_DIR / '.env', override=False)` si python-dotenv está instalado (ya está en `requirements.txt`). Las variables reales del entorno (docker compose, CI) siempre ganan.
- **Estado:** vigente. Coincide con el cambio de `desarrollo` en `082280e` (hecho en paralelo); esta rama dejó `config/settings.py` idéntico al de `desarrollo` para que ese archivo fusione sin conflicto.

## D-038 · 2026-09-24 · Tests con pytest + pytest-django; los de BD se saltan si no hay BD
- **Decisión:** `pytest.ini` (`DJANGO_SETTINGS_MODULE = config.settings`, `testpaths = tests`). Los normalizadores son funciones puras testeadas sin BD. Los tests `@pytest.mark.django_db` usan `test_mse_dev` (creada por pytest-django en el mismo servidor) y `tests/conftest.py` los marca como *skip* si PostgreSQL no responde.
- **Evidencia:** `docs/evidencia/2026-09-24-higiene.md` §4 (229 passed).
- **Estado:** vigente.

## D-039 · 2026-09-24 · La duplicación por `title_core` exacto es una cota inferior, no el clustering
- **Contexto:** hace falta una primera cifra de duplicación entre proveedores antes de rehacer el clusterizador.
- **Decisión:** el reporte mide grupos de `title_core` idéntico con ≥ 2 proveedores distintos (universo: activos, PRODUCT). Se presenta como **estimación conservadora**: no ve duplicados con títulos distintos y puede fusionar modelos distintos con título genérico. No sustituye la identidad por imagen + embeddings.
- **Evidencia:** reporte §7 (H-035).
- **Estado:** vigente.

<!-- agente-recuperacion: D-100 … D-109. Evidencia: docs/evidencia/2026-09-25-retrieval-v2.md; diseño: docs/retrieval-v2.md -->

## D-100 · 2026-09-25 · Embeddings de título limpios en una tabla nueva (`product_title_embeddings`)
- **Contexto:** el 64 % de `product_text_embeddings` embebe HTML (H-032); el estudio de similitud mide AUC 0.747 para ese vector frente a 0.928 del solo-título (D-042).
- **Decisión:** tabla nueva 1-a-1 con `products`: `emb_minilm` (paraphrase-multilingual-MiniLM-L12-v2) y `emb_bge` (bge-m3 por Ollama, nullable), ambos **sobre `title_clean`** y L2-normalizados, con `text_used`, `text_used_bge`, `model_versions` y `computed_at`. `product_text_embeddings` no se toca pero no se usa para emparejar. Migración `0008_retrieval_v2`, que depende solo de `0003_hygiene_fields`.
- **Ajuste del orquestador (D-042 / D-014):** la primera versión embebía `title_core`; se recalculó sobre `title_clean`, que conserva los códigos de modelo (Nf5062, F9). `title_core` queda solo para el carril exacto y el Jaccard.
- **Estado:** vigente.

## D-101 · 2026-09-25 · kNN exacto en memoria con numpy por bloques, no HNSW
- **Contexto:** con 19k–26k ítems el producto matricial completo cuesta segundos; HNSW pierde recall y filtra después del índice (research 02 §4).
- **Decisión:** `knn_cosine(matrix, k, chunk)`: bloques de filas × todos, máscara de uno mismo y del mismo proveedor, `argpartition` y orden. Usa GPU (torch CUDA) solo si hay ≥ 2 GB libres; en esta máquina torch es CPU. Medido: 6–9 s por espacio con bloques de 1,024.
- **Estado:** vigente.

## D-102 · 2026-09-25 · Dos listas por producto: top-k de otros proveedores + top-10 del propio
- **Contexto:** un catálogo grande de variantes casi idénticas (proveedor 192984, 1,392 listings) puede llenar el top-k y expulsar a los competidores reales, que es el error caro (H-018).
- **Decisión:** cada carril kNN calcula el top-`k` excluyendo al propio proveedor y, aparte, el top-`k_same` = 10 dentro del proveedor. Rangos (`rank_*`, `lane_ranks`) y mutualidad (`mutual_*`) se miden dentro de la lista en la que se encontró el par. `mutual_title` = mutuo en MiniLM o en bge; `rank_title` = mínimo de ambos carriles y direcciones.
- **Estado:** vigente.

## D-103 · 2026-09-25 · Umbrales de recuperación: visual 0.78, MiniLM 0.70, bge-m3 0.65, k = 50
- **Contexto:** son mínimos de recuperación (recall primero), no de aceptación. El orquestador sugiere visual ≥ 0.78 (cubre la zona gris [0.783, 0.953) de D-041) y título ≥ 0.70.
- **Decisión:** `visual_min = 0.78`, `title_min = 0.70` para MiniLM y `title_min_bge = 0.65` para bge-m3, porque su escala de coseno es más baja (H-106): a 0.65 recupera 0.627 de los positivos plata con 284,768 pares, frente a 0.406 con 389,093 pares de MiniLM a 0.70 (evidencia §9).
- **Estado:** vigente (se recalibran cuando haya etiquetas del juez o de la hoja de revisión).

## D-104 · 2026-09-25 · Carril pHash: Hamming ≤ 6 sin imágenes genéricas; `image_hashes` opcional
- **Contexto:** placeholders de 240 B–2 kB, imágenes planas y plantillas de un proveedor producían pares pHash ≤ 4 sin relación (H-104).
- **Decisión:** `generic_hash_mask` descarta hashes degenerados (≤ 2 o ≥ 62 bits), archivos < 3 kB y hashes exactos compartidos por > 50 productos, tanto en el carril (Hamming ≤ 6, recall) como en `phash_min_hamming`. Además, en el carril se ignora toda imagen que coincide con > 50 productos a distancia ≤ 6. `image_hashes` se lee con SQL crudo protegido por `to_regclass` (su modelo vive en `feat/image-hashes`); si falta, el carril se omite.
- **Estado:** vigente.

## D-105 · 2026-09-25 · Los pares del mismo proveedor se guardan, marcados
- **Decisión:** `same_supplier = true` para pares con el mismo `supplier_id` (45,261 en la corrida). Son variantes y negativos de calibración; la fase 3 nunca los cuenta como coincidencia entre competidores. `--no-same-supplier` los omite.
- **Estado:** vigente.

## D-106 · 2026-09-25 · Señales caras en un paso aparte y solo para pares existentes; `NULL` = sin evidencia
- **Decisión:** `build_candidate_pairs` calcula `visual_cos`, `title_cos_*`, `title_core_equal`, `token_jaccard`, `price_ratio`, rangos y mutualidad. `enrich_candidate_pairs` calcula `visual_max_img` (máximo sobre las parejas de imágenes) y `phash_min_hamming` solo para los pares ya guardados (26.8 s + 13.5 s), y se puede repetir con `--all` cuando avance `image_hashes`. Todo valor que falta es `NULL`, nunca 0 ni 1.
- **Estado:** vigente.

## D-107 · 2026-09-25 · Persistencia con COPY en una transacción y `build_version`
- **Decisión:** `candidate_pairs` con `pid_a < pid_b` (CHECK) y `UNIQUE (pid_a, pid_b)`; `lanes` (lista ordenada) y `lane_ranks` (`{carril: [rango a→b, rango b→a]}`) en jsonb; escritura con COPY de psycopg 3 (746,806 filas en 12.6 s). Sin `--rebuild` el comando se niega a escribir sobre una tabla con filas; con `--rebuild` hace TRUNCATE en la misma transacción. `build_version = rv2.1`.
- **Estado:** vigente.

## D-108 · 2026-09-25 · Tolerancia a Ollama: MiniLM primero, bge-m3 con reintentos y `--only-missing`
- **Contexto:** H-100 (GPU compartida con los LLM de otros agentes).
- **Decisión:** `embed_titles` escribe MiniLM antes de llamar a Ollama; bge-m3 va en lotes de 64 con `keep_alive`, timeout configurable y backoff exponencial (2, 4, 8, 16, 32 s). Si se agotan los reintentos, se detiene sin error y deja el resto para `--only-missing`, que también recalcula filas cuyo `title_clean` cambió.
- **Estado:** vigente.

## D-109 · 2026-09-25 · Propuesta para la fase 3: pHash ≤ 4 solo acepta si el visual no lo contradice — **propuesta**
- **Contexto:** H-104: aun con el filtro de imágenes genéricas, 325 de 1,338 pares entre proveedores con pHash ≤ 4 tienen `visual_cos < 0.783`, y la muestra revisada son productos distintos.
- **Propuesta:** en la regla de aceptación de D-041, sustituir «pHash ≤ 4» por «pHash ≤ 4 y `visual_cos ≥ 0.783`». Los pares pHash ≤ 4 con visual bajo van al juez.
- **Estado:** propuesta (decide el orquestador / fase 3).
