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

## D-013 · 2026-09-25 · Esquema de salida v2: `clusters_v2`, `cluster_membership_v2`, `winners_v2`, `pair_labels`
- **Contexto:** los clústeres v1 (`unique_product_clusters`) mezclan conteo de listados, tiers nunca calculados y persistencia que corrompe contadores (H-011, H-012). Los agentes de clustering, ganadores y UI necesitan un contrato común desde ya para trabajar en paralelo.
- **Decisión:** el orquestador define los modelos en `saturation_engine/models/clustering_v2.py` (migración `0009_clusters_v2`, depende de 0003): `ClusterV2` con dos niveles (FAMILY ⊇ PRODUCT), `n_suppliers` = proveedores distintos activos con listados vendibles, `n_suppliers_verified`, coherencia, tier; `ClusterMembershipV2` con `join_method` (AUTO_ACCEPT, JUDGE_TEXT, JUDGE_VISION, TITLE_EXACT, PHASH, HUMAN, SINGLETON, PROPAGATED) y confianza; `WinnerV2` con `p_low_saturation` (P(S≤2)), `s_upper90`, `verification_status` (UNVERIFIED/PENDING/VERIFIED/REJECTED) y bitácora de verificación; `PairLabel` para etiquetas humanas/LLM (semilla del conjunto de evaluación). `concept_key` es cadena (no FK) porque `Concept` vive en otra rama.
- **Consecuencia:** v1 no se toca; la UI v2 lee estas tablas; el clusterizador v2 escribe con `build_version` para poder comparar corridas.
- **Estado:** vigente.
<!-- agente-similitud: D-040 … D-044 (PROPUESTAS; decide el orquestador). Evidencia: docs/evidencia/2026-09-24-similarity-study.md -->

## D-040 · 2026-09-24 · Clustering con average-linkage exacto sobre visual + título, con cannot-link suave — **propuesta**
- **Contexto:** las componentes conexas encadenan productos sin relación (H-046). El average-linkage las acota (H-047).
- **Opciones:**
  - (a) componentes conexas con umbral;
  - (b) kNN mutuo;
  - (c) average-linkage solo visual;
  - (d) average-linkage sobre la fusión 0.6·visual + 0.4·título, con cannot-link suave entre listados del mismo proveedor.
- **Propuesta:** opción (d).
  - Corte en 0.85 para el nivel «producto»; 0.88 si se busca un SKU estricto.
  - Se calcula exacto dentro de cada componente del grafo ≥ corte.
  - Las componentes conexas quedan solo como diagnóstico, con alarma si una componente supera 50 productos.
  - Los 6,551 productos sin embedding visual usan un camino solo-texto: coseno de título ≥ 0.95, o Jaccard ≥ 0.81.
- **Comportamiento esperado** (T12): 1,751 clústeres multi-proveedor que cubren 5,138 productos, con tamaño máximo 19 y p99 de 10.
- **Evidencia:** T12, T9b, `componentes_top10.md`.
- **Estado:** propuesta.

## D-041 · 2026-09-24 · Umbrales por pares y árbitro priorizado en la zona gris — **propuesta**
- **Contexto:** la zona gris visual es ancha (H-044), y con pocos duplicados reales entre los candidatos la precisión cae (T9b).
- **Propuesta:**
  - **Aceptar automáticamente** si se cumple cualquiera de:
    - coseno visual ≥ 0.953;
    - pHash ≤ 4;
    - coseno visual en [0.783, 0.953) y además (coseno de título ≥ 0.867 o Jaccard ≥ 0.81).
  - **Rechazar automáticamente** si el coseno visual es < 0.783 y el coseno de título es < 0.95.
  - **El resto va a un árbitro** (un VLM que ve imágenes y títulos). Primero los pares que tocan clústeres candidatos a «ganador».
  - Los umbrales se recalibran después de etiquetar `review_pairs.csv`.
- **Evidencia:** T9, T10, T11, T11b.
- **Estado:** propuesta.

## D-042 · 2026-09-24 · El embedding solo-título reemplaza al vector título+HTML para emparejar — **propuesta**
- **Contexto:** H-041 y H-049.
- **Propuesta:**
  - Usar un embedding solo del título con MiniLM, normalizado con NFKC, minúsculas y espacios. **Sin quitar códigos.**
  - Añadir el Jaccard de tokens del título como señal.
  - La descripción, si se usa, va limpia de HTML y en un embedding aparte.
- **Evidencia:** T3, T7, `proxies_casos_limite.md`.
- **Estado:** propuesta.

## D-043 · 2026-09-24 · pHash solo dentro del vectorizador, como aceptación automática — **propuesta**
- **Contexto:** H-045. El pHash es preciso pero cubre muy pocos pares.
  - Una descarga aparte cuesta 439.8 kB por imagen (T4), unos 11 GB para 26 mil productos.
- **Propuesta:** calcular el pHash cuando el vectorizador ya descargó la imagen, y usarlo solo para aceptar pares (hamming ≤ 4 fuerza la unión).
  - Aporte esperado: saca de la zona gris 13 de 104 pares con imagen casi idéntica (T11).
- **Estado:** propuesta.

## D-044 · 2026-09-24 · Contar proveedores distintos y validar con la hoja de revisión — **propuesta**
- **Contexto:** H-048 y H-042.
- **Propuesta:**
  - El número de competidores de un clúster es el número de **proveedores distintos**, no de listados.
  - Mantener el cannot-link suave entre listados del mismo proveedor.
  - Etiquetar `docs/evidencia/similarity-study/review_pairs.csv` (120 pares en 4 bandas visuales) con VLM y/o humano antes de congelar umbrales.
  - Volver a correr `scripts/similarity_study.py` como prueba de regresión.
- **Estado:** propuesta.

## D-014 · 2026-09-25 · Se adoptan las propuestas del estudio de similitud (D-040…D-044) con dos ajustes
- **Contexto:** `docs/evidencia/2026-09-24-similarity-study.md` (H-040…H-049): fusión 0.6·visual + 0.4·título AUC 0.986; componentes conexas encadenan hasta 2,039 productos; average-linkage sobre la fusión con cannot-link suave de mismo proveedor limita a 19; zona gris visual [0.783, 0.953) con ~121k pares entre proveedores sin resolver por título.
- **Decisión:** el clusterizador v2 usa average-linkage sobre la fusión con corte 0.85 (0.88 estricto) y cannot-link suave entre listados del mismo proveedor (D-040); bandas por pares según D-041; embedding de título sobre `title_clean` conservando códigos (D-042; `title_core` solo para el carril exacto y el Jaccard); pHash solo como señal de aceptación (D-043); conteo de proveedores distintos (D-044).
- **Ajustes:** (1) el pHash ya se está calculando para las 63,700 imágenes en `feat/image-hashes` (no dentro del vectorizador, para no bloquear); (2) el árbitro de la zona gris se prioriza por impacto: primero los pares que tocan clústeres con ≤2 proveedores (candidatos a ganador), luego el resto según presupuesto de GPU. Los umbrales se congelan solo cuando el dueño etiquete `review_pairs.csv` (120 pares) o la pantalla "Revisión de pares".
- **Estado:** vigente.

## D-045 · 2026-09-24 · Tabla `image_hashes`: una fila por imagen con pHash/dHash/aHash 8×8
- **Contexto:** research 01 §5 recomienda pHash/dHash como señal barata de "misma foto re-subida"; plan v2 fase 0c.
- **Opciones:** (a) columnas en `product_images`; (b) tabla aparte por imagen; (c) solo la imagen principal.
- **Decisión:** (b) `image_hashes` (PK = `image_id`, FK redundante `product_id`, `phash`/`dhash` indexados, `phash_int` bigint para XOR+popcount en SQL, `width`/`height`/`bytes`, `status`+`error`, `computed_at`), para todas las imágenes de la galería, con `imagehash` 4.3.2. No se tocan tablas de otras ramas; los bytes no se guardan. Migración `0004_image_hashes` dependiente solo de `0002_initial` (el orquestador añade la migración de fusión con `0003_hygiene_fields`).
- **Evidencia:** `docs/evidencia/2026-09-24-image-hashes.md`. **Estado:** vigente.

## D-046 · 2026-09-24 · Umbrales de uso del hash de imagen
- **Contexto:** H-082…H-085. pHash idéntico no garantiza el mismo producto: la mitad de los idénticos entre proveedores son fotos genéricas.
- **Decisión:**
  - Etiqueta positiva libre: `free_positive_pairs(max_hamming=2)` → 747 pares, 95 % de precisión visual (19/20 a d=0 y a d=2).
  - Candidato fuerte / feature del Decider: distancia ≤ 4 sin fondo plano ni genérica (939 pares); a d=4 hay variantes de color (pHash no ve el color).
  - Features por par: `min_hamming`, `n_image_pairs`, `low_information`. Nunca usar como match fotos de fondo plano ni distancias ≥ 6.
- **Estado:** vigente; revisar con el gold set del juez (fase 0d).

## D-047 · 2026-09-24 · Tres filtros de fotos genéricas, aplicados por imagen antes de emparejar
- **Contexto:** H-083, H-086. El umbral de > 50 productos solo atrapa 2 hashes.
- **Decisión:** (1) placeholders: pHash en > 50 productos (siempre excluidos); (2) fondo plano: aHash con `|unos − 32| ≥ 13`; (3) genérica: la foto aparece a ≤ 4 bits en ≥ 6 productos cuyos títulos no comparten palabras (< 50 % de pares). Los filtros quitan imágenes, no productos: un par puede seguir emparejado por otra foto. Las familias grandes con títulos coherentes (un producto viral re-publicado por muchos proveedores) se conservan, porque son justo la señal de saturación.
- **Estado:** vigente.

## D-048 · 2026-09-24 · Codificar la clave S3 completa al descargar imágenes
- **Contexto:** H-081. `product_images.url` es la clave cruda; `#` y `%` rompen la URL.
- **Decisión:** `resolve_image_url()` (en `services/image_hashing.py`) aplica `quote(key, safe="/")` a la parte posterior al CDN (y antepone `IMAGE_CDN_BASE` a las rutas relativas, como el loader). Se recomienda que el vectorizer use la misma función; no se cambió en esta rama para no pisar otros trabajos. No aplicar a `url_image_s3`, que ya viene codificada.
- **Estado:** vigente (adopción en el vectorizer pendiente).

## D-049 · 2026-09-24 · Búsqueda multi-índice por palomar y descarga cortés
- **Contexto:** hacían falta los casi-duplicados (≤ 4 bits) entre 62k hashes sin perder pares y sin castigar el CDN.
- **Opciones:** bloqueo por los primeros 16 bits (pierde los pares que difieren ahí), BK-tree (lento en Python), multi-índice.
- **Decisión:** multi-índice exacto en numpy: 64 bits en `max_hamming + 1` segmentos; dos hashes a ≤ k bits coinciden en al menos un segmento (verificado contra fuerza bruta en tests; 1.2 s a d ≤ 4, 6.8 s a d ≤ 10). Descarga: 16 conexiones, tope global de 25 req/s, 2 reintentos con backoff, el tope se divide a la mitad ante 429/503, una descarga por URL distinta, hash en memoria.

## D-110 · 2026-09-25 · API v2 como paquete aparte bajo `/api/v2/`, solo lectura salvo etiquetas
- **Contexto:** fase 5 del plan v2; la API v1 lee `unique_product_clusters` y no se toca.
- **Decisión:** paquete `saturation_engine/views/v2/` montado en `/api/v2/` (overview, winners, clusters/{id}, families, review/pairs GET/POST, review/stats); serializers DRF con campos explícitos; paginación de 24; `IsAdminRole` en todo v2 (superficie del dueño; exponerlo a clientes se decide después); errores de parámetros → 400 por parámetro.
- **Evidencia:** [evidencia](../evidencia/2026-09-25-ui-v2.md) §3, `tests/test_api_v2.py`.
- **Estado:** vigente.

## D-111 · 2026-09-25 · Build por defecto = el más reciente que no sea `demo`
- **Decisión:** la API muestra un build a la vez: `?build=` si se pide; si no, el de `created_at` más reciente distinto de `demo`; el demo solo si no hay otro. Así el demo puede quedarse en la BD y el build real del clusterizador v2 lo reemplaza en la UI sin tocar nada.
- **Evidencia:** test `test_counts_and_default_build_prefers_non_demo`.
- **Estado:** vigente hasta `fix/hardening-1`; allí la reemplaza D-170 (build publicado; «el más reciente» queda
  solo como respaldo entre builds `ready` con ganadores).

## D-112 · 2026-09-25 · Tablas de otras ramas: SQL crudo tras `to_regclass` + lista blanca de columnas, por petición
- **Contexto:** `candidate_pairs`, `pair_judgments`, `product_concepts`, `concepts` no están en `desarrollo` y cambian en caliente (H-117).
- **Decisión:** `OptionalTables` comprueba existencia y columnas en cada petición; los SELECT se arman solo con columnas de una lista blanca fija (`NULL AS col` si falta); si falta la tabla, los campos salen vacíos y un bloque `available` lo indica; la cola de revisión cae a pares de `title_core` idéntico.
- **Evidencia:** tests `test_optional_tables_missing_degrade`, `test_evidence_with_partial_candidate_pairs_columns`, `test_fallback_title_core_when_candidate_pairs_missing`.
- **Actualización (rama `fix/tests-after-merge`, tras fusionar `feat/retrieval-v2` e `feat/image-hashes`):** `candidate_pairs` (migración 0008) e `image_hashes` (0004) ya existen siempre. Una `candidate_pairs` vacía (antes de `build_candidate_pairs`) dejaba la cola de revisión vacía, con `fallback: false` y sin aviso; ahora `OptionalTables.has_rows()` hace que la cola la trate como ausente y caiga a `title_core` (test `test_empty_candidate_pairs_falls_back_to_title_core`). Overview y evidencia del clúster siguen diciendo `available: true` con 0 filas. En los tests, la ausencia se simula renombrando la tabla dentro de la transacción (`tests/optional_tables.py`) y las filas se crean con los modelos; `pair_judgments`, `product_concepts` y `concepts` siguen con DDL ad hoc (solo si no existen) hasta que se fusionen sus modelos.
- **Estado:** vigente hasta que esas tablas se fusionen con sus modelos.

## D-113 · 2026-09-25 · Colas de revisión: `gray`, `winners`, `random`
- **Decisión:** `gray` = pares entre proveedores distintos con `visual_cos` ∈ [0.80, 0.95) en orden pseudoaleatorio estable (`md5` del par); `winners` = ¾ vecinos de otros proveedores **fuera** de clústeres ganadores (más fuertes primero) + ≥ ¼ pares internos; `random` = muestra uniforme (`TABLESAMPLE SYSTEM (5)` con respaldo a escaneo completo). Siempre se excluyen pares con etiqueta humana, del mismo proveedor o no vendibles, y los `skip` que manda el cliente.
- **Por qué:** H-110 (el error caro es el duplicado no encontrado) y H-111 (la zona gris no se puede revisar entera).
- **Estado:** vigente.

## D-114 · 2026-09-25 · Escritura de etiquetas humanas
- **Decisión:** `POST /api/v2/review/pairs/` normaliza `pid_a < pid_b`, valida productos existentes y distintos, `labeled_by` por defecto `"dueño"` (H-114) y hace `update_or_create` por (par, `HUMAN`, `labeled_by`): 201 al crear, 200 al re-etiquetar.
- **Estado:** vigente.

## D-115 · 2026-09-25 · Semántica de las etiquetas para el conjunto de evaluación
- **Decisión:** `SAME` y `VARIANT` = positivo a nivel PRODUCT (las variantes van en el mismo clúster, D-013); `DIFFERENT` = negativo; `UNSURE` se excluye de las métricas. Las métricas se ponderan por cola de origen (solo `random` estima tasas sin sesgo).
- **Evidencia:** `docs/ui-v2.md` §«Cómo las etiquetas alimentan el conjunto de evaluación».
- **Estado:** vigente.

## D-116 · 2026-09-25 · Origen de la etiqueta como prefijo `[origen=…]` de `notes` (sin migración)
- **Contexto:** H-115; el agente UI no puede crear migraciones.
- **Decisión:** el POST acepta `origin` (regex `[a-z0-9_:.-]{1,64}`) y lo guarda como prefijo `[origen=<cola>] ` de `notes`; `review/stats` devuelve `by_origin`. Cuando exista la columna, una migración de datos puede extraerlo con la misma regex.
- **Estado:** provisional (pedido al orquestador: columna `PairLabel.origin` + `updated_at`).

## D-117 · 2026-09-25 · Ganadores filtrados por el build de su clúster; tier derivado si falta
- **Decisión:** `winners` y `overview` filtran `WinnerV2` por `cluster.build_version` (no por `WinnerV2.build_version`, H-118). Si `competition_tier` es NULL se deriva de `n_suppliers` con los cortes de `saturation_metrics.COMPETITION_TIER_CUTPOINTS` (D-035), también al filtrar por tier.
- **Estado:** vigente.

## D-118 · 2026-09-25 · `margin_est` se interpreta como fracción
- **Decisión:** 0.35 = 35 %; la UI multiplica por 100 si |valor| ≤ 5 y si no lo muestra tal cual. La fase 4 debe escribir fracciones.
- **Estado:** vigente hasta que D-013 fije la unidad.

## D-119 · 2026-09-25 · Build de demostración y límites de la UI v2
- **Decisión:** `seed_v2_demo` crea el build `demo` solo con productos reales: familias temáticas fijas, clústeres PRODUCT = grupos exactos de `title_core` entre proveedores, `join_method` derivado de señales reales, P(S≤2)/S₉₀/puntaje/bitácora ilustrativos y marcados `"demo": true`; `--clear` borra únicamente `build_version='demo'`. La UI v2 es en español, sin dependencias nuevas (fetch + CSS con las variables existentes, `frontend/src/views/v2/v2.css`). Las etiquetas de prueba del agente (`labeled_by='agente-ui-prueba'`) se borran tras verificar.
- **Evidencia:** [evidencia](../evidencia/2026-09-25-ui-v2.md) §2, §4.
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

<!-- agente-ganadores: D-070 … D-079. Diseño: docs/winners-v2.md; evidencia: docs/evidencia/2026-09-25-winners-v2*.md -->

## D-070 · 2026-09-25 · Modelo de saturación: prior → muestreo π → error de clustering «ancla» → unidades pendientes explícitas
- **Contexto:** auditoría §5 (todo clúster de un listado era candidato; listados en vez de proveedores; sin incertidumbre); R04 §2 y §6; H-105 (1 de cada 3 productos «únicos por título» tiene un gemelo visual de otro proveedor).
- **Opciones:** (a) regla ingenua `n_suppliers ≤ 2`; (b) `K̃ = Binom(K, ρ) + Poisson(λ)` con `ρ` según la fracción de pares grises sin resolver (atajo del encargo); (c) (b) con ancla y con las unidades pendientes concretas del clúster como mezcla.
- **Decisión:** (c). Se usa `K̃ = 1 + Binom(K − 1, ρ) + Poisson(λ)`: un clúster siempre contiene al menos un proveedor de su propio producto (lectura por ítem del recall B-cubed de R04 §6.2). Cada par gris sin juzgar, par aceptado sin fusionar o par juzgado igual sin fusionar es una unidad (otro clúster o proveedor) con probabilidad `q_j`; si es un duplicado real añade **todos** sus proveedores nuevos. Así, un fragmento de un clúster saturado cuenta como tal. `P(S | datos) = Σ_d P(D=d) · P(S | K̃ = k + d)`, con enumeración exacta. `π = 1` por defecto («dentro de la foto»), configurable con `--pi`. El modo (b) queda como `--error-model rho` y como fila de la sensibilidad.
- **Evidencia:** tests con números calculados a mano (tabla de R04 §2.2 reproducida); sensibilidad en la evidencia §8: con (b), casi todos los ganadores ingenuos siguen pasando.
- **Estado:** vigente.

## D-071 · 2026-09-25 · Prior Binomial Negativa por MLE marginal deconvolucionada, sobre el estrato con imagen
- **Contexto:** R04 §2.3 pide un prior empírico-Bayes ajustado sobre los `k` observados, condicionado a `k ≥ 1`.
- **Decisión:** `S = 1 + BinNeg(r, μ)`, ajustada por máxima verosimilitud de la **marginal** de `k` bajo el modelo completo (prior → π → `ρ̄`, `λ`), con Nelder–Mead en escala log y arranque por momentos (fórmula cerrada también disponible, `method="moments"`). Los conteos son los clústeres PRODUCT del build **con embedding visual**: `ρ` alto, deconvolución bien identificada. Los clústeres solo-texto tienen conteos deprimidos por `ρ = 0.18` y sesgarían el prior. El prior se aplica a todos los clústeres. Con un build de menos de 200 clústeres (el demo), el ajuste usa los grupos de `title_core` exacto del catálogo (D-039).
- **Evidencia:** en la evidencia §1, las frecuencias esperadas por el modelo coinciden con las observadas para k = 1…5.
- **Estado:** vigente; re-ajustar con los S de las sondas cuando existan (R04 §5).

## D-072 · 2026-09-25 · Intrusos: `λ = 0.10 · media(k − 1)` en vez de 0.05 constante
- **Contexto:** H-071. Con `λ = 0.05` por clúster, la deconvolución del prior degenera (`r → 0.001`) y el modelo concluiría que la mayoría de los clústeres de 2 proveedores son 1 proveedor más un intruso. La media de `k − 1` en los grupos de title_core es 0.045, menor que 0.05.
- **Decisión:** `λ = ε · media(k − 1)`, con `ε = 0.10` = 1 − precisión de un enlace aceptado (fusionado ≥ 0.90 → 0.876 con prior 2 %, T9b). Así, `P(par falso | k = 2) ≈ ε`, que es lo que significa la precisión. `λ = 0` si todos los demás proveedores entraron por el juez o por un humano (encargo). `--lam` fuerza una constante.
- **Estado:** vigente.

## D-073 · 2026-09-25 · `ρ` medido con los datos: 0.88 con imagen, 0.18 solo-texto; sin imagen el estado es UNVERIFIED
- **Contexto:** H-072. El encargo sugería 0.92 / 0.75.
- **Decisión:** `ρ` es la probabilidad de que un duplicado real se recupere **y** no se rechace automáticamente, es decir, de que acabe fusionado o pendiente. Con imagen: 0.922 × 0.95 = 0.88. Solo-texto: 0.18, medido sobre 3,897 duplicados definidos por imagen. Un clúster sin ningún miembro con embedding visual y sin pendientes queda **UNVERIFIED**, no VERIFIED, porque la búsqueda de duplicados no pudo examinarlo.
- **Estado:** vigente; re-medir cuando existan etiquetas humanas.

## D-074 · 2026-09-25 · Probabilidad `q` de las unidades pendientes, estimada con los pares juzgados
- **Decisión:**
  - Gris sin juzgar: Beta(2, 18) por tramo (**sin foto** / **con foto y fused < 0.75** / **con foto y fused ≥ 0.75**). Se actualiza con los pares grises juzgados de ese tramo (`pair_decisions` del build más `pair_judgments` sobre sus pares), con el número de SAME **dividido por la sensibilidad del juez, 0.5**. El benchmark del juez (§6, §8b) mide 60–70 % de «mismo» en título idéntico y 20–40 % en visual ≥ 0.95. No se resta su tasa de falso «mismo» (5–10 %): se yerra hacia penalizar los grises (principio de recall del plan v2, D-009). El tramo sin foto se separa porque el 80 % de los pares juzgados no tiene foto (H-066), mientras que el 87 % de la zona gris sí la tiene.
  - Aceptado por reglas pero sin fusionar: Beta(5, 5), actualizada con los pares ACCEPT juzgados.
  - Juzgado SAME/VARIANT sin fusionar: 0.9.
  - Juzgado DIFFERENT: resuelto (su error residual queda en `ρ`).
  - Unidad = el clúster PRODUCT del mismo build al que pertenece el otro listado (con todos sus proveedores nuevos) o, si no tiene clúster, su proveedor. La representa su par más fuerte.
- **Evidencia:** H-076.
- **Estado:** vigente.

## D-075 · 2026-09-25 · Reglas del estado de verificación
- **Decisión:** se aplica la primera que se cumpla.
  1. `REJECTED`: duplicados juzgados llevan un clúster de ≤ 2 a ≥ 3 proveedores.
  2. `PENDING`: quedan pares grises entre proveedores sin juzgar (o el juez no estuvo seguro).
  3. `UNVERIFIED`: no hay tablas de pares, o el clúster no tiene imagen.
  4. `VERIFIED`: todos los pares grises juzgados, o ninguno.

  Solo cuentan los pares que podrían añadir un proveedor. `verification_log` usa el formato que ya muestra la UI (`step`, `detail`, `pid_a`, `pid_b`, `verdict`, `n_suppliers_verified`).
- **Estado:** vigente.

## D-076 · 2026-09-25 · Candidatos: FDR bayesiana α = 0.10 más tope local `lfdr ≤ 2α`
- **Contexto:** H-074. La FDR pura de conjunto admitió en `cv2.1-nj` clústeres con `p_low = 0.38`, arrastrados por miles de casi seguros, y la UI puede ordenar los candidatos por margen o precio.
- **Decisión:** `is_candidate` = elegible (1–2 proveedores, listados suficientes, precio plausible, estado ≠ REJECTED), dentro del mayor prefijo con media de `1 − p_low ≤ α` y con `1 − p_low ≤ 2α` para cada candidato. Con α = 0.10 son 0.2, el umbral de reporte de Efron (2010). Recortar el prefijo mantiene la FDR del conjunto ≤ α. `--lfdr-max 1.0` da la regla literal del encargo.
- **Estado:** vigente.

## D-077 · 2026-09-25 · Orden por cota conservadora en cubetas de riesgo 1-2-5; desempate por margen (recortado) y stock; sin demanda
- **Decisión:**
  - `p_low_lb` es el posterior con `ρ` en el percentil 10 y cada `q` en el percentil 90 (Beta con 30 pseudo-observaciones), con `λ = 0`.
  - `winner_score = lo + 0.999·(hi − lo)·(0.8·min(margen, 0.70)/0.70 + 0.2·hay_stock)`, donde `[lo, hi)` es la cubeta de `p_low_lb` en la serie 0.5, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.998, 0.999.
  - `rank` va de 1 a N entre los candidatos por `winner_score`, y luego por `p_low`.
  - Nunca se usa el número de listados como demanda. No hay proxy de demanda (H-075).
- **Por qué:** con cubetas fijas de 0.05, un riesgo de 3.5 % empataba con uno de 0.14 % y el margen decidía. Con margen sin recortar, los precios sugeridos inflados (≥ 0.85, 1 % de los listados) ocupaban el top.
- **Estado:** vigente.

## D-078 · 2026-09-25 · Plausibilidad de precios
- **Decisión:**
  - `margin_est` descarta los precios de venta o sugeridos < 1,000 COP y los márgenes brutos > 0.90.
  - Un clúster cuyos listados vendibles están todos por debajo de 1,000 COP no es elegible: la regla PRICE_GAP le rechaza todos los parecidos y parece único por construcción.
- **Evidencia:** H-073.
- **Estado:** vigente.

## D-079 · 2026-09-25 · Persistencia de `winners_v2`
- **Decisión:**
  - Hay una fila por clúster PRODUCT del build (no solo por candidato), con upsert idempotente (`bulk_update` de las existentes). `--rebuild` borra antes las del build.
  - `WinnerV2.build_version` = build del clúster.
  - `ClusterV2.competition_tier` se recalcula desde el recuento.
  - `ClusterV2.n_suppliers` / `n_suppliers_verified` no se tocan: son del clusterizador. Las diferencias de recuento se registran en `breakdown` y en la evidencia.
  - `breakdown.params` guarda todos los parámetros efectivos, el prior y la versión del modelo (`wv2.1`).
  - Un `build_clusters_v2 --rebuild` borra en cascada las filas `winners_v2` del build. Hay que volver a ejecutar `score_winners_v2 --build <b>` (≈ 45 s) después de cada rebuild. El reporte fija `q` a la corrida persistida para describirla exactamente.
- **Estado:** vigente.
## D-080 · 2026-09-25 · Interfaz única del juez: `services/pair_judge.py` + caché `pair_judgments` (propuesta)
- **Contexto:** el árbitro viejo era solo texto, tenía un prompt contradictorio, ignoraba la confianza y cacheaba los fallos (auditoría §3.4; H-010).
- **Decisión (propuesta):** todo juicio LLM/VLM de pares pasa por `judge_pair` / `judge_listwise`, con:
  - relación de 5 clases y `same_product = SAME|VARIANT`;
  - prompt versionado (`pj-v1`, lista `pjl-v1`) y esquema JSON acotado;
  - caché `pair_judgments` (pid_a < pid_b; clave única con modo, modelo y versión; hash de entrada para invalidar);
  - fallos (JSON inválido, imagen ausente) nunca cacheados; errores de infraestructura como excepción, nunca como «no match».
- **Evidencia:** `docs/pair-judge.md`; 86 tests; 0 JSON inválidos en 360 juicios (H-090).
- **Estado:** propuesta (implementada en `feat/pair-judge`, migración `0005_pair_judgments`).

## D-081 · 2026-09-25 · gemma3:4b fuera del rol de juez de pares (propuesta)
- **Contexto:** H-091. Sin regla es liberal (65 % «mismo» en negativos duros); con la regla completa su lista de comprobación colapsa y lo vuelve todo «distinto».
- **Decisión (propuesta):** gemma3:4b sigue para extracción masiva (D-011) y como pre-filtro barato, no como juez que decida un match.
- **Estado:** propuesta.

## D-082 · 2026-09-25 · Regla de coherencia: pasar a modo «ligero» en la próxima versión (propuesta)
- **Contexto:** H-091/H-092. La regla completa (modelo, capacidad o combo en «no» ⇒ DIFFERENT_MODEL) cambió 99/160 veredictos de gemma3 y 4/160 de qwen3. Los campos `mismo_modelo` y `misma_capacidad` no son fiables en modelos de 4–8B. El modo ligero (solo tipo o función en «no» ⇒ DIFFERENT) no cambió ningún veredicto crudo.
- **Decisión (propuesta):** en la versión siguiente del juez (`pj-v2`), aplicar solo la regla ligera y conservar la decisión cruda. Mientras tanto, los consumidores leen `relation_raw` y `comparison` de `pair_judgments.evidence` si necesitan otra política.
- **Estado:** propuesta (requiere nueva `prompt_version` para no mezclar cachés).

## D-083 · 2026-09-25 · Prompt `pj-v2`: la duda va a UNSURE y se usan las señales ya calculadas (propuesta, sin medir)
- **Contexto:** H-092/H-093. `pj-v1` nunca produce UNSURE y resuelve la duda como DIFFERENT_MODEL, que es el error caro para ganadores (H-018). El juez de texto no sabe que las fotos son casi idénticas.
- **Decisión (propuesta):**
  1. Regla 2: si solo coincide la categoría general, responder UNSURE.
  2. DIFFERENT_MODEL/DIFFERENT exigen una diferencia concreta visible en ambas publicaciones (referencia, capacidad, piezas, función, usuario).
  3. Añadir a «DATOS CALCULADOS» el coseno visual SigLIP y la distancia pHash del par.
  4. Regla de coherencia ligera (D-082).
  5. Quitar `solo_variantes` (95.6 % «no» en qwen3).
  6. Validar con la hoja de revisión humana antes de adoptarlo.
- **Estado:** propuesta; no se midió esta noche porque el orquestador pidió liberar la GPU.

## D-084 · 2026-09-25 · Modelo y modo por banda de similitud visual (propuesta)
- **Contexto:** reporte del benchmark §4–§7 y §11. Todas las configuraciones de `pj-v1` se inclinan a «distinto» y ninguna emite UNSURE (H-092). La visión no aportó discriminación (H-097).
- **Decisión (propuesta):**
  - **≥ 0.95:** aceptar primero por evidencia determinista (pHash casi idéntico, `title_core` idéntico). El resto va a qwen3:8b texto con `pj-v2`. Un DIFFERENT_* sin conflicto concreto no rechaza.
  - **0.85–0.95:** qwen3:8b texto como juez de la zona gris. Para ganadores, solo rechaza con un conflicto concreto.
  - **0.80–0.85:** sin juez por defecto (rechazo), salvo señales de texto fuertes.
  - **Candidatos a ganador:** consenso qwen3:8b texto + qwen2.5vl:7b visión, y los desacuerdos van a revisión humana.
  - **gemma3:4b:** nunca decide un match.
- **Costo por 1.000 pares:** 3.71 GPU·h (qwen3 texto), 4.64 GPU·h (qwen2.5vl visión), 8.35 GPU·h (consenso); 0.220 / 0.268 / 0.488 kWh.
- **Estado:** propuesta. Muestra de visión chica (39 pares).

## D-085 · 2026-09-25 · Etiquetas plata = consenso de dos configuraciones; los desacuerdos van a revisión humana (propuesta)
- **Contexto:** κ entre modelos < 0.7 (H-094); DoorDash etiqueta con consenso de dos VLM (research 01 §4).
- **Decisión (propuesta):**
  - Un par entra como etiqueta plata solo si qwen3:8b (texto) y qwen2.5vl:7b (visión) coinciden en `same_product`.
  - Los desacuerdos van a la hoja de revisión del dueño (fase 6 del plan). Los 15 del reporte §9 son la semilla.
  - Ninguna etiqueta del juez entrena al Decider sin pasar por este filtro.
- **Estado:** propuesta.

## D-086 · 2026-09-25 · Uso compartido de la GPU: mismo `num_ctx` y trabajos agrupados por modelo (propuesta)
- **Contexto:** H-098; solo cabe un modelo en la RTX 4060.
- **Decisión (propuesta):**
  - `JUDGE_NUM_CTX = 6144`, igual que concept-v2.
  - Los trabajos del juez se agrupan por modelo (todos los pares de texto, luego todos los de visión), no se intercalan.
  - Los benchmarks reportan `compute_s` además del tiempo de pared.
- **Estado:** propuesta (el `num_ctx` ya está implementado).

## D-087 · 2026-09-25 · Versión de prompt vigente: `pj-v1` / `pjl-v1`; la próxima, `pj-v2` (propuesta)
- `pj-v1`: el prompt medido en este benchmark (regla de coherencia completa). Los veredictos en `pair_judgments` de mse_dev llevan esa versión.
- `pj-v2` (D-083) cambia las reglas y la política de la regla de coherencia. Debe usar otra versión para que la caché no mezcle criterios.
- **Estado:** propuesta.

## D-015 · 2026-09-25 · Reglas de uso del juez mientras el prompt esté sesgado
- **Contexto:** benchmark del juez (H-090…H-099): con `pj-v1` los tres modelos se inclinan a "distinto" y nunca emiten UNSURE; gemma3:4b acepta el 65 % de los negativos duros en crudo; qwen3:8b solo confirma el 60–70 % de los pares con título idéntico. Para detectar ganadores, un "distinto" falso fragmenta el clúster y fabrica un ganador falso (H-018).
- **Decisión:** (1) único juez de zona gris: `qwen3:8b` texto; gemma3:4b nunca decide un match; visión desactivada por defecto. (2) SAME/VARIANT ⇒ ACCEPT; DIFFERENT_MODEL con confianza ≥ 0.8 ⇒ REJECT; cualquier otro "distinto" ⇒ sigue GRAY (no rechaza, no verifica). (3) Presupuesto de juez esta noche ≤ 45 min, solo pares que tocan clústeres con ≤2 proveedores. (4) El agente-juez implementa y mide `pj-v2` (duda → UNSURE, conflicto concreto obligatorio, señales numéricas como dato); si cumple ≥90 % "mismo" en título idéntico y ≤10 % en negativos duros, pasa a ser el prompt por defecto.
- **Estado:** vigente.

## D-050 · 2026-09-24 · Ficha de concepto con dominio de uso de lista cerrada (25) y nunca adivinar
- **Contexto:** H-013/H-020. El clasificador v1 producía texto libre en inglés, sin vocabulario, y no guardaba nada si fallaba. El encargo pide separar por **función** (peluche térmico ≠ peluche de juguete ≠ peluche para perro) y unir variantes.
- **Opciones:** (a) clasificar el título en una taxonomía profunda (GPT/GS1); (b) ficha plana {tipo, función, usuario, dominio de uso, concepto, variantes}; (c) solo embeddings.
- **Decisión:** (b), según research 03 §3/§5.
  - `dominio_uso` sale de una lista fija de 25 dominios en español (`services/concept_taxonomy.py`), impuesta por `enum` en el JSON Schema. La lista incluye `fiestas_eventos`, `bienestar_sexual` y `no_producto`, que en la prueba de research 03 faltaban.
  - `no_clasificado` solo se usa al guardar, cuando la respuesta no valida; el LLM nunca lo ve.
  - La conversión de respuestas libres acepta únicamente alias inequívocos.
  - `usuario_objetivo` también usa `enum` (7 valores), que es más barato y consistente que el texto libre.
- **Evidencia:** `docs/evidencia/2026-09-24-concept-v2.md` §2; H-050.
- **Estado:** vigente.

## D-051 · 2026-09-24 · Salida del LLM con claves cortas y opcionales omitidas (prompt vigente `concept-v2.4`)
- **Contexto:** la generación domina la latencia (H-052). Con claves largas y `null` explícitos (v2.0), cada producto costaba ~130 tokens.
- **Decisión:**
  - El LLM responde `tipo, funcion, usuario, dominio, concepto, variante{…}, combo, vendible, [marca], [motivo]`.
  - Omite las claves vacías y los ejemplos van en JSON compacto.
  - `result_from_obj` traduce las claves a los campos de `ProductConcept` y acepta también las claves largas.
  - Los campos del modelo de datos son los del encargo.
- **Evidencia:** H-052 (×1,93 productos/h en gemma3:4b).
- **Estado:** vigente.

## D-052 · 2026-09-24 · La forma o el personaje nunca entran al concepto, tampoco "astronauta"
- **Contexto:** el encargo cita "proyector de estrellas astronauta" como ejemplo de concepto, pero también exige que oso, conejo y jirafa sean el mismo concepto. El plan v2 (principio 4) define la familia como función + tipo de objeto, **sin** atributos de variante. Research 02 §2 separa tres niveles: concepto → línea de producto → SKU. H-018 advierte que el error caro es fragmentar.
- **Decisión:**
  - El concepto es grueso y prioriza el recall: forma, animal y personaje, con licencia o no, van siempre a `variante.personaje`.
  - "Proyector Astronauta" queda como `proyector de estrellas`, sin el personaje en el concepto.
  - Separar el astronauta de la tortuga le toca al nivel producto (fase 3, imagen + juez), que nunca cruza conceptos.
- **Estado:** vigente. Es un desvío consciente del ejemplo del encargo. Si el dueño quiere conceptos más finos, basta cambiar la regla 2 del prompt.

## D-053 · 2026-09-24 · Agrupación por título conservadora (`dedup_key`) y local
- **Decisión:**
  - `dedup_key` = NFKC + minúsculas + sin tildes + sin puntuación + espacios colapsados. Plegar las tildes une "envío"/"envio".
  - Color, talla y números se **conservan**, porque el grupo copia `atributos_variante` del representante.
  - La clave agresiva (sin colores, tallas ni números) se descarta: apenas baja de 24.924 a 23.838 grupos y mezcla títulos genéricos.
  - Representante del grupo: el miembro con la descripción más larga.
  - El orquestador la cambiará por el normalizador compartido de `feat/data-hygiene`.
- **Evidencia:** H-051.
- **Estado:** vigente (provisional hasta la fusión con higiene).

## D-054 · 2026-09-25 · Un producto por llamada por defecto (`--batch-size 1`); lotes de hasta 5 solo como opción
- **Contexto:** el encargo pide medir si 5 productos por prompt es más rápido por producto (25 productos, en vivo).
- **Decisión:** modo individual. Con la GPU dedicada el lote da +2,6 % (qwen3) y −1 % (gemma3), y en gemma3 la consistencia del concepto baja (11/25 idénticos al modo individual). El modo lote queda disponible, con recaída al modo individual para los ítems rotos.
- **Evidencia:** H-053; `docs/evidencia/2026-09-24-concept-v2.md` §4.3.
- **Estado:** vigente.

## D-055 · 2026-09-25 · Modelo por defecto `qwen3:8b` para la corrida masiva; gemma3:4b solo si hay que terminar en una noche
- **Contexto:** el plan v2 (D-011) proponía gemma3:4b para la extracción masiva por velocidad. La validación muestra otra cosa:
  - qwen3 une variantes (5–7/9 peluches de juguete con el mismo concepto, frente a 2–3/9 de gemma3);
  - qwen3 acierta más dominios (87/93 % frente a 83/88 %);
  - gemma3 comete errores de `no_producto` sobre productos reales, que los sacarían del conteo de competidores.
- **Costo:** qwen3 ≈ 15,1 h de GPU dedicada para los 24.924 grupos (dos ventanas con `--max-minutes` y `--only-missing`); gemma3 ≈ 7,8 h.
- **Decisión:** `qwen3:8b`, un producto por llamada, `--order groups`. Si el orquestador necesita cobertura total en una sola noche, usar gemma3:4b y luego reprocesar con qwen3 por prioridad (`--ids-file` con los candidatos a ganador).
- **Modifica:** D-011 (solo en la parte de la extracción de conceptos).
- **Estado:** vigente.

## D-056 · 2026-09-24 · Qué se guarda cuando algo falla
- **Decisión:**
  - Respuesta que no valida (parse o schema, tras 1 reintento con temperatura 0,3): se guarda `no_clasificado` con el motivo en `raw_json._meta.error`. Así nunca bloquea la cola, que era la inanición del v1 (H-013), y se reprocesa con `--retry-failed`.
  - Error de transporte (timeout, Ollama caído, HTTP): **no** se guarda. Tras 3 seguidos la corrida aborta y los grupos quedan para `--only-missing`.
  - El precalentamiento hace 1 intento: si el modelo no carga en 180 s, el comando termina con un mensaje (H-054).
  - `--unload-others` (opcional) descarga los demás modelos antes de empezar.
  - Las fichas `PROPAGATED_KNN` las reemplaza el LLM en `--only-missing`.
- **Estado:** vigente.

## D-057 · 2026-09-24 · Centinela "sin identificar" para avisos crípticos
- **Contexto:** con título en clave y sin descripción ("A053"), gemma3 inventó "camiseta básica" (prompt v2.1).
- **Decisión:**
  - La regla 6 y un ejemplo fijo ("REF B-217") piden `concepto = "sin identificar"`, con el dominio más probable según las categorías.
  - v2.3 restringió el centinela a títulos que no nombran ningún objeto: qwen3 había marcado "JOGGER HOMBRE AZUL REY XL".
  - Esas fichas no se canonizan ni sirven de semilla. Son candidatas a una pasada con VLM (research 03, recomendación 8).
- **Estado:** vigente.

## D-058 · 2026-09-25 · Canonización por dominio y propagación kNN conservadora
- **Canonización:**
  - Embeddings bge-m3 (`/api/embed`, lotes de 64, caché en `datasets/cache/concept_bge_m3.npy`) de cada cadena `concepto`.
  - Aglomerativo de enlace promedio con coseno ≥ 0,90, dentro de cada dominio.
  - La clave es `dominio|slug` de la cadena más frecuente.
  - `Concept.embedding` = centroide ponderado. Es idempotente; los huérfanos quedan con `n_products=0` (`--prune` los borra).
- **Propagación:**
  - Solo desde semillas `LLM` o `PROPAGATED_TITLE` con `concept_key`, nunca desde otras propagaciones kNN.
  - El título se embebe en NFKC y minúsculas (H-057), con caché en `datasets/cache/title_bge_m3.npy`.
  - Toma los 10 vecinos más cercanos y cuenta solo los que tienen coseno ≥ 0,80.
  - Asigna si el mejor vecino tiene coseno ≥ 0,92, la mayoría llega a ≥ 0,67 (redondeado; 2/3 pasa) y el vecino más parecido está en esa mayoría (veto top-1).
  - `--evaluate` mide cobertura y precisión con leave-one-out; `--replace-knn` vuelve a votar las fichas kNN.
- **Evidencia:** H-056, H-057.
- **Estado:** vigente. Los umbrales hay que recalibrarlos a escala; se sugiere ~0,87 para la canonización.

## D-059 · 2026-09-24 · Migración `0007_product_concepts` aplicada en `mse_dev`; BD de pruebas propia
- `0007` depende solo de `0002_initial`: `0006` queda reservada para la migración de fusión. Se aplicó con `migrate saturation_engine 0007_product_concepts`, que convive con `0003_hygiene_fields` y `0004_image_hashes`, ya aplicadas por otras ramas.
- Los tests de concepto crean `test_mse_dev_concept`, con sufijo propio, para no chocar con sesiones pytest de otras ramas, que destruyen `test_mse_dev` al empezar.
- `pytest.ini`, `tests/__init__.py` y `tests/conftest.py` son byte a byte los de `feat/data-hygiene` (726ac7e), para fusionar sin conflictos.
- **Estado:** vigente.

<!-- agente-cluster: D-060 … D-069 (fase 3, rama feat/cluster-v2). Evidencia: docs/evidencia/2026-09-25-cluster-v2.md -->

## D-060 · 2026-09-25 · Bandas por par `BANDS_V1`: D-041 + D-109 + camino sin visual de D-040 + veto de precio ×4
- **Contexto:** la fase 3 debe decidir 746,806 pares (701,545 entre proveedores) con señales baratas y dejar para el juez solo la zona gris.
- **Decisión:** `fused = 0.6·visual + 0.4·título MiniLM` (sin visual: título, marcado `no_visual`). Orden: mismo proveedor → `SAME_SUPPLIER`; `price_ratio < 0.25` con `title_core` distinto → `REJECT/PRICE_GAP` (salvo que el precio menor sea < 1,000 COP, un marcador de posición, H-038); ACCEPT si `title_core` igual y visual ≥ 0.70, pHash ≤ 4 **y** visual ≥ 0.783 (D-109), visual ≥ 0.953, o visual en [0.783, 0.953) con título ≥ 0.867 o Jaccard ≥ 0.81; sin visual, ACCEPT con título ≥ 0.95 o Jaccard ≥ 0.81 (D-040); REJECT si visual < 0.783 y título < 0.95, o sin visual con título < 0.867, Jaccard < 0.5 y bge-m3 < 0.80 (D-069); el resto `GRAY`. Etiquetas humanas mandan (DIFFERENT = veto). Todo en `services/clustering_v2/config.py`.
- **Evidencia:** evidencia §1 (bandas); solo 378 de los 111,380 `PRICE_GAP` habrían sido ACCEPT por señales.
- **Estado:** vigente.

## D-061 · 2026-09-25 · Average-linkage exacto disperso implementado a mano; componentes conexas solo como diagnóstico
- **Opciones:** (a) scipy `linkage` denso por componente conexa; (b) montículo sobre pares de clústeres con aristas.
- **Decisión:** (b): mapas `{vecino: suma de pesos}`, enlace = suma/(|A|·|B|) con arista ausente = 0, invalidación perezosa por versión, vetos sumados al fusionar, corte 0.85, tamaño máximo 200 con re-agrupado a corte +0.01. Es UPGMA exacto (test contra `scipy.cluster.hierarchy.linkage`), sin matriz densa y en < 1 s para 25,904 nodos. Las componentes conexas del grafo ACCEPT se reportan como diagnóstico (alarma > 50).
- **Estado:** vigente.

## D-062 · 2026-09-25 · Piso de peso para aristas aceptadas: 0.88 automáticas, 0.90 juez, 0.95 humanas
- **Contexto:** con peso = `fused`, 3,332 de 11,360 pares aceptados (29 %) —y 1,492 de 2,791 `VISUAL_HIGH`— tienen `fused` < 0.85: dos singletons unidos por una aceptación no se fusionarían nunca al corte 0.85 (títulos distintos del mismo producto, H-102).
- **Decisión:** peso = `max(fused, piso)`; el piso de 0.90 para el juez es el del encargo. `SAME_SUPPLIER` pesa `fused × 0.5`; `GRAY`/`REJECT` no son aristas. Con la media sobre todas las parejas, el piso solo habilita pares y casi-cliques: una cadena sigue sin colapsar.
- **Estado:** vigente.

## D-063 · 2026-09-25 · Variantes del mismo proveedor: paso aparte que no añade proveedores; `join_method = SAME_SUPPLIER`
- **Contexto:** con el *cannot-link* suave (×0.5) un proveedor que re-publica cada talla/color queda con un listing en el clúster y el resto como singletons UNIQUE: ganadores falsos (H-011, H-048).
- **Decisión:** tras el average-linkage, (1) un singleton cuyo casi duplicado del **mismo** proveedor (`fused ≥ 0.92`) está en un clúster de varios miembros se une a él (decidido sobre el estado previo: no hace de puente) y (2) los singletons restantes con casi duplicados de su proveedor se agrupan entre sí por average-linkage a 0.92. Ningún paso cambia el conjunto de proveedores de un clúster. Las membresías que solo entraron por este paso llevan `join_method = "SAME_SUPPLIER"`: **valor nuevo** (el campo no tiene `choices`; la UI muestra el texto crudo). Se pide al orquestador añadir `JOIN_SAME_SUPPLIER` a `ClusterMembershipV2` y su etiqueta en la UI.
- **Estado:** vigente (pendiente la constante en el modelo).

## D-064 · 2026-09-25 · Tabla `pair_decisions` (migración `0015_pair_decisions`)
- **Decisión:** una fila por par y build con `band`, `band_initial` (antes del juez), `reason`, `fused`, `no_visual`, `edge_weight`, `join_method`, `veto`, `judge_priority` (a/b), `judge_relation(_raw)`, `judge_confidence`, `judge_model`, `judge_mode`, `judge_prompt_version`, `judge_cached`; `UNIQUE (pid_a, pid_b, build_version)`, `CHECK pid_a < pid_b`; escritura con COPY (746,806 filas en ≈ 14 s). La migración depende de `0014_merge_0007_0013` (se renumeró de 0013→0014→0015 al fusionar `desarrollo` dos veces; en `mse_dev` se renombró la fila de `django_migrations`, la tabla no cambió).
- **Consecuencia:** la fase 4 acota el número real de proveedores de cada clúster con sus pares `GRAY` sin recalcular nada.
- **Estado:** vigente.

## D-065 · 2026-09-25 · FAMILY = concepto mayoritario + average-linkage bge-m3 entre representantes (corte 0.80)
- **Decisión:** clústeres PRODUCT con el mismo concepto (`product_concepts`, clave real de `concepts` o `dominio:concepto`) arrancan juntos; luego average-linkage sobre el coseno bge-m3 de los representantes (kNN exacto k = 30, aristas ≥ 0.70, corte 0.80) con la regla de no mezclar dos conceptos. Fila FAMILY solo con ≥ 2 clústeres PRODUCT o con concepto; `concept_key` solo si existe en `concepts`; membresías FAMILY `PROPAGATED`.
- **Estado:** vigente; el corte se revisa con la cobertura de conceptos (hoy 78 productos).

## D-066 · 2026-09-25 · Árbitro según D-015: qwen3:8b texto, solo clase a por `fused`, listwise ≤ 8, visión apagada
- **Decisión:** primera pasada solo-ACCEPT → clases (`a` = toca un clúster con ≤ 2 proveedores); se juzga la clase `a` por `fused` descendente, agrupando hasta 8 candidatas por objetivo (`judge_listwise`, `pjl-v1`) o `judge_pair` si hay una; listwise solo si el prompt de lista es de la misma generación que el de pares. Veredicto → banda: SAME/VARIANT ⇒ ACCEPT; DIFFERENT_MODEL ≥ 0.8 ⇒ REJECT con veto; lo demás sigue GRAY. Caché: se reusan los veredictos de `pair_judgments` solo de `qwen3:8b` (gemma3:4b excluido). Escalado a visión solo con `--vision`, en una segunda fase. Si `pair_judge` no importa, el build sigue como `--no-judge`.
- **Ajuste D-017:** la pasada usa `prompt_version = "pj-v2"` con las señales de `candidate_pairs` (`visual_cos`, `phash_min`); como no existe `pjl-v2`, se juzga par a par (las candidatas de un objetivo siguen juntas en la cola); un REJECT de `pj-v2` exige además conflicto concreto; la caché solo reusa `qwen3:8b` + `pj-v2`; `num_predict` del modo lista = 300 + 230·k (H-065).
- **Estado:** vigente.

## D-067 · 2026-09-25 · `n_suppliers_verified` = `n_suppliers` solo si el juez miró ≥ 1 par del clúster y no queda ninguno gris pendiente
- **Decisión:** en builds con juez, un clúster PRODUCT tiene `n_suppliers_verified = n_suppliers` solo si el juez dio veredicto sobre al menos uno de sus pares entre proveedores y no queda ningún par `GRAY` que pueda añadirle un proveedor nuevo; si no, `NULL`. En el build sin juez siempre `NULL`. La primera versión (sin exigir veredicto) marcaba 8,252 clústeres con ≤ 2 proveedores como «verificados» solo porque sus pares eran REJECT por señales débiles: se corrigió y `cv2.1` se reconstruyó desde la caché del juez (1 clúster verificado).
- **Estado:** vigente.

## D-068 · 2026-09-25 · Builds `cv2.1-nj` (línea base sin juez) y `cv2.1` (con juez, el que consume la fase 4)
- **Decisión:** dos `build_version` en las mismas tablas para comparar; `--rebuild` borra solo las filas de su build y el comando se niega a tocar `demo`. La fase 4 (ganadores v2) debe leer **`cv2.1`**.
- **Estado:** vigente.
## D-016 · 2026-09-25 · Presupuesto de GPU de la noche: verificación de ganadores antes que cobertura de concepto
- **Contexto:** la GPU (una RTX 4060 con Ollama) es el cuello de botella. Concepto v2 completo cuesta ≈15 h con qwen3:8b (H-05x); el juez cuesta ≈3.7 GPU·h por 1,000 pares (H-09x). Ambos son secuenciales en la misma GPU y los cambios de modelo bloquean.
- **Decisión:** orden de uso de la GPU: (1) medición de `pj-v2` (≤40 min); (2) juez de zona gris solo sobre pares que tocan clústeres con ≤2 proveedores (≤45 min, D-015); (3) extracción de concepto con `qwen3:8b` priorizada por `--ids-file` = productos de clústeres candidatos a ganador (hasta agotar la ventana antes de que despierte el dueño); (4) canonicalización y propagación kNN. La cobertura total de concepto queda como tarea de día (puede correr en background con `--max-minutes` en ventanas sucesivas; el comando reanuda solo).
- **Consecuencia:** el nivel FAMILY de los clústeres sin concepto se forma por corte laxo de similitud de título (D-013/fase 3), y se refinará cuando el concepto cubra el catálogo.
- **Estado:** vigente.
## D-088 · 2026-09-25 · `pj-v2` implementado y medido: mejora el recall, pero no cumple el objetivo
- **Contexto:** D-083 y D-015 §4. Objetivo: con qwen3:8b en texto, ≥ 90 % «mismo» en título idéntico entre proveedores y ≤ 10 % en negativos duros del mismo proveedor.
- **Qué se hizo:**
  - `PROMPT_VERSION` es configurable (`JUDGE_PROMPT_VERSION`); los textos de `pj-v1` quedaron idénticos, así que su caché sigue válida.
  - `pj-v2` añade:
    - la duda va a UNSURE;
    - campo `conflicto` obligatorio para DIFFERENT_* (si no es concreto, el veredicto pasa a UNSURE);
    - señales `pair_signals` como dato (coseno SigLIP, pHash mínimo, Jaccard de título);
    - regla de coherencia ligera; sin `solo_variantes`.
- **Resultado (65 pares):**
  - título idéntico: 60 % → 70 % (✗);
  - negativos duros: 5 % → 10 % (✓, en el límite);
  - banda ≥ 0.95: 20 % → 40 %;
  - UNSURE: 0 → 2;
  - cómputo: 11.77 → 12.57 s/par.
- **Por qué no alcanza:** qwen3:8b declara DIFFERENT_MODEL con «conflictos» no concretos. En 4 de los 6 fallos de título idéntico cita datos de una sola publicación («X vs desconocido») o campos genéricos.
- **Evidencia:** `docs/evidencia/2026-09-24-judge-benchmark.md` §8b y §14; `results.csv` (config `text:qwen3:8b@pj-v2`).
- **Estado:** implementado; no adoptado como versión por defecto.

## D-089 · 2026-09-25 · La versión por defecto sigue siendo `pj-v1`; `pj-v2` solo si se pide explícitamente para recall (propuesta)
- **Decisión:**
  - `JUDGE_PROMPT_VERSION` queda en `pj-v1`, porque `pj-v2` no cumplió ambos objetivos (D-088).
  - Para verificar candidatos a ganador, donde pesa el recall, se recomienda llamar a `judge_pair(..., prompt_version="pj-v2")`.
  - Con ambas versiones rige D-015: un DIFFERENT_* solo rechaza con un conflicto concreto y confianza alta.
- **Siguiente paso propuesto:**
  - filtro determinista más estricto de conflictos: descartar «vs desconocido/no mencionado», nombres de campo, y peso/medidas;
  - pocos ejemplos resueltos en el prompt (títulos idénticos → SAME);
  - o un modelo más grande o `qwen3-vl:8b`;
  - validar con la hoja de revisión humana.
- **Estado:** vigente para el código (valor por defecto); el resto, propuesta.

## D-017 · 2026-09-25 · `pj-v2` para verificar candidatos a ganador; `pj-v1` por defecto en el resto
- **Contexto:** medición de `pj-v2` (D-088/D-089): 70 % "mismo" en títulos idénticos (vs 60 %), 10 % en negativos duros, 40 % en banda ≥0.95 (vs 20 %), UNSURE 3 %, +6.8 % de cómputo. No alcanza el objetivo del 90 %, pero para candidatos a ganador el recall pesa más.
- **Decisión:** el clusterizador v2 llama al juez con `prompt_version="pj-v2"` (variable `JUDGE_PROMPT_VERSION`) en la pasada priorizada sobre clústeres con ≤2 proveedores; en cualquier otro uso queda `pj-v1`. Se mantiene D-015: un "distinto" sin conflicto concreto no rechaza. La verificación completa de ganadores requiere la hoja de revisión humana (pantalla "Revisión de pares") o un modelo mayor.
- **Estado:** vigente.
## D-120 · 2026-09-25 · Las escrituras de enriquecimiento verifican la identidad del par, no solo el `id`
- **Contexto:** H-120. `write_candidate_pairs` reinicia la identidad en cada `--rebuild`.
- **Decisión:** todo `UPDATE` masivo de `candidate_pairs` desde un cálculo previo casa `id` + `pid_a` + `pid_b`. Un rebuild intermedio deja esos valores sin escribir; se recuperan con otro `enrich --only-missing`.
- **Estado:** vigente (revisión, `fix/review-1`).

## D-121 · 2026-09-25 · Una base de datos de pruebas por checkout
- **Contexto:** H-130. Varios agentes corren `pytest` a la vez contra el mismo PostgreSQL.
- **Decisión:** `tests/conftest.py` usa `test_mse_<sha1 de la ruta del checkout>[:10]`. `MSE_TEST_DB_NAME` la fija, y ningún subpaquete de tests redefine el nombre.
- **Estado:** vigente.

## D-122 · 2026-09-25 · Escrituras de la API v2: solo JSON, y CSRF cuando hay sesión
- **Contexto:** H-122 y H-134.
- **Decisión:**
  - El POST de etiquetas acepta solo `application/json`.
  - La UI envía `X-CSRFToken` (cookie `csrftoken`).
  - `CSRF_TRUSTED_ORIGINS` (variable de entorno) incluye por defecto los orígenes de Vite 5173 y 5174.
  - `DEMO_OPEN_API` sigue siendo solo para uso local (ver H-137).
- **Estado:** vigente.

## D-123 · 2026-09-25 · `PairLabel.origin` es la fuente de la cola de revisión (cierra D-116)
- **Decisión:**
  - La API escribe la columna.
  - El prefijo `[origen=…]` de `notes` se mantiene por compatibilidad y solo sirve de respaldo en `review/stats`.
  - La migración 0014 rellena las etiquetas anteriores.
  - Reetiquetar sin `origin` conserva la cola original.
- **Estado:** vigente.

## D-124 · 2026-09-25 · La salida de comandos y scripts es UTF-8
- **Contexto:** H-124.
- **Decisión:**
  - `manage.py` reconfigura stdout/stderr a UTF-8 si no lo son.
  - Todo script que imprima símbolos o títulos hace lo mismo al arrancar.
  - Los archivos se abren siempre con `encoding="utf-8"`.
- **Estado:** vigente.

## D-125 · 2026-09-25 · Publicar builds de forma atómica (vigente para los clústeres, implementada como D-170)
- **Contexto:** H-135.
- **Decisión (propuesta):**
  - `candidate_pairs` se construye en una tabla de staging y se publica con `RENAME` en una transacción corta.
  - Los builds de clústeres v2 se registran con `status` (`BUILDING`/`COMPLETE`), y la API solo elige builds `COMPLETE`.
- **Estado:** **vigente (implementada)** para los builds de clústeres en `fix/hardening-1`: registro con estado y
  publicación explícita (D-170, [evidencia](../evidencia/2026-09-25-hardening-1.md)). La parte de `candidate_pairs` (staging + `RENAME`) sigue
  propuesta: el `TRUNCATE` + `COPY` todavía bloquea las lecturas ≈ 13 s (H-135).

<!-- agente-docs: D-130 … D-134. Evidencia: docs/evidencia/2026-09-25-docs-v2.md -->

## D-130 · 2026-09-25 · Documentación del v2 en español, con dos puertas de entrada; los docs v1 se conservan como históricos
- **Contexto:** el README y `architecture.md`, `data-flow.md`, `saturation-detection.md` y `the-decider.md` describían el v1, en inglés, incluido lo que la auditoría demostró roto (H-015). Una sesión nueva no podía entender el v2 sin leer toda la bitácora.
- **Decisión:**
  - `README.md` se reescribe en español: qué hace el v2, inicio rápido, API y páginas, sección de honestidad (verificado / no verificado) e índice de toda la documentación. Las capturas v1 se conservan marcadas «pipeline v1 (histórico)».
  - `docs/architecture-v2.md` (componentes, flujo, tablas, builds, migraciones, modelos) y `docs/runbook-v2.md` (ejecución, refresco, etiquetado, juez, problemas) son las dos puertas de entrada.
  - Los cuatro docs v1 no se borran: llevan un aviso «Documento del pipeline v1 (histórico)» y una sección «Qué cambió en v2 y por qué» con enlaces a la auditoría.
- **Estado:** vigente.

## D-131 · 2026-09-25 · Toda cifra de la documentación cita su evidencia; los enlaces se comprueban con un script
- **Decisión:**
  - Cada número de un documento lleva al lado el archivo de `docs/evidencia/` o el ID `H-`/`D-` de donde sale. Lo no medido se dice («no medido»); una sección cuya evidencia final aún no existe se marca «pendiente de evidencia final».
  - Antes de confirmar cambios de documentación: `py docs/evidencia/docs-v2/check_links.py` (enlaces relativos y anclas al estilo GitHub; sale con 1 si hay rotos).
- **Evidencia:** [docs-v2 §3](../evidencia/2026-09-25-docs-v2.md).
- **Estado:** vigente.

## D-132 · 2026-09-25 · La tabla de rangos de IDs de `docs/bitacora/README.md` es la fuente de verdad
- **Contexto:** H-145 (rangos usados fuera de D-012 sin registrar; cabecera de `hallazgos.md` contradictoria) y H-146 (ID duplicado).
- **Decisión:** la tabla de `docs/bitacora/README.md` amplía D-012 con los rangos asignados después y con los libres (H-150 en adelante; D-090…D-099 y D-135 en adelante). Una sesión nueva anota su rango allí antes de escribir el primer ID. Los duplicados históricos no se renumeran.
- **Estado:** vigente.

## D-133 · 2026-09-25 · Actualizar `.env.example` y el comentario de `docker-compose.yml` para el v2 — **propuesta**
- **Contexto:** H-140.
- **Propuesta:** que la plantilla incluya `MSE_DB_PORT`, `DEMO_OPEN_API` (comentada, solo local), `DJANGO_DEBUG`, `JUDGE_TEXT_MODEL`, `JUDGE_PROMPT_VERSION`, `JUDGE_NUM_CTX`, `CSRF_TRUSTED_ORIGINS` y `MSE_TEST_DB_NAME`, con la contraseña del contenedor y el CDN real; y que `docker-compose.yml` sugiera `ollama pull qwen3:8b` y `ollama pull bge-m3`. Es un cambio de configuración, fuera del alcance de la rama de documentación; mientras tanto `docs/runbook-v2.md` §2.1 lista las variables.
- **Estado:** propuesta (decide el orquestador).

## D-134 · 2026-09-25 · Refresco con vectorizer y prueba de humo desde un clon limpio — **propuesta**
- **Contexto:** H-142 y H-143.
- **Propuesta:**
  1. El refresco de datos incluye `unified_product_winner --stage vectorizer --one-cycle` después del loader (así lo documenta ya `docs/runbook-v2.md` §3, paso 1b), y se mide su tiempo la primera vez.
  2. Antes de proponer `desarrollo` para `main`, una prueba de humo desde un clon limpio: BD vacía, `migrate` 0001…0017, importación de una muestra y pipeline completo con un build de prueba, con su evidencia.
- **Estado:** propuesta (decide el orquestador).
## D-069 · 2026-09-25 · Pares sin foto: GRAY con Jaccard ≥ 0.5 o bge-m3 ≥ 0.80; próxima cola del juez mixta — **propuesta** en su 2.ª parte
- **Contexto:** H-069 (MiniLM subestima títulos cortos) y H-066 (con `fused` descendente el juez solo ve pares sin foto).
- **Decisión (vigente):** un par sin visual es `GRAY` si MiniLM ≥ 0.867, Jaccard ≥ 0.5 o bge-m3 ≥ 0.80; si no, `REJECT/NO_VISUAL_LOW_TITLE` (`BANDS_V1.no_visual_gray_*`).
- **Propuesta (decide el orquestador):** repartir el presupuesto del juez entre pares sin foto (texto) y pares con foto dudosa (visual en [0.85, 0.953) con título medio), p. ej. 50/50, o priorizar por una P(mismo) calibrada en vez de `fused`; y usar el nivel FAMILY y los pares GRAY pendientes (`pair_decisions`) como cota superior de proveedores en la fase 4.
- **Estado:** vigente / propuesta.

## D-140 · 2026-09-25 · Etiquetas del scorer `psl-v1` con procedencia por fila — **propuesta**
- **Contexto:** H-160, H-163; brief del orquestador; research 01 §6; estudio de similitud (T4/T7).
- **Decisión (propuesta):** positivas = pHash ≤ 2 sin fotos genéricas, `title_core` idéntico + visual ≥ 0.70, juez qwen3:8b SAME/VARIANT ≥ 0.7 (pj-v1/pjl-v1/pj-v2, último veredicto por generación de prompt), humanas; negativas = mismo proveedor con `title_core` distinto y categorías disjuntas (tope 200 por proveedor, sin misma foto: pHash ≤ 4 o visual ≥ 0.97), claras (visual < 0.60 y MiniLM < 0.50, tope = nº de positivas), juez pj-v2 DIFFERENT_MODEL ≥ 0.8 con conflicto, humanas. Solo pares de `candidate_pairs` y del juez entre proveedores. Conflictos → fuera, salvo etiqueta humana. Umbrales en `services/pair_scorer/config.py` (`LABELS_V1`).
- **Estado:** propuesta (implementada en `feat/pair-scorer-v2`).

## D-141 · 2026-09-25 · Anti-fuga: enmascarado E2 balanceado por patrón y grupos disjuntos — **propuesta**
- **Contexto:** H-161, estudio de similitud E2, auditoría §4.
- **Decisión (propuesta):** NaN en el grupo de título (`title_cos_*`, `token_jaccard`, `title_core_equal`, `rank_title`, `mutual_title`, `n_lanes`) para las positivas por `title_core` y en `phash_min_hamming` para las de pHash; cada negativa recibe un patrón de enmascarado sacado sin reemplazo de los de las positivas de su estrato con/sin foto. `n_lanes` cuenta solo carriles kNN. Las variantes sin enmascarar y con enmascarado ingenuo se reportan siempre.
- **Estado:** propuesta (implementada).

## D-142 · 2026-09-25 · CV agrupada, corrección de sesgos de fuente y modelo pequeño — **propuesta**
- **Contexto:** H-162, H-164, H-165; auditoría §4 (split aleatorio, 111 filas).
- **Decisión (propuesta):** GroupKFold (5) sobre componentes conexas del grafo de pares etiquetados (0 productos en dos folds); rangos del mismo proveedor recalculados entre otros proveedores; pesos balanceados por clase dentro de cada estrato con/sin foto; copias sin foto del 50 % de las filas con título; LightGBM 300 árboles, 15 hojas, `min_child_samples` 50, monotonía (incluye peso y volumen); `same_dominio` fuera. Métricas por fold (media ± sd), también sin negativos claros y sobre las etiquetas del juez.
- **Estado:** propuesta (implementada).

## D-143 · 2026-09-25 · Calibración: isotónica fuera de fold + prior por estrato anclado en las reglas — **propuesta**
- **Contexto:** H-163, H-166; research 01 §6 y 02 §1.
- **Decisión (propuesta):** isotónica sobre puntuaciones fuera de fold con encogimiento de cada bloque hacia π_L (2 pseudo-observaciones); `p_same` = cambio de prior de π_L (0.3044) a π_T por estrato: fracción del estrato que acepta `BANDS_V1` (2.05 % con foto, 0.88 % sin foto). EM y MPE se reportan en el manifiesto; si hay ≥ 200 etiquetas humanas aleatorias, π_T se estima con ellas.
- **Estado:** propuesta.

## D-144 · 2026-09-25 · Bandas `psb-v1`: ACCEPT p ≥ 0.90, REJECT p < 0.00378 (FNR ≤ 2 %) — **propuesta**
- **Contexto:** H-167. El brief pedía [0.05, 0.90] ajustando el FPR ≤ 1 %.
- **Opciones:** (a) nominal p < 0.05: zona gris 14,237, pero FNR 25.5 % y 7 de 12 SAME del juez rechazados; (b) umbral por FNR ≤ 2 %: zona gris 74,604, 0 SAME del juez rechazados, Σ p rechazada 218.
- **Decisión (propuesta):** (b). ACCEPT se mantiene en 0.90 (FPR en negativos duros 0.05 %). Los umbrales viven en `scoring.json` de cada versión.
- **Estado:** propuesta; decide el orquestador.

## D-145 · 2026-09-25 · Cómo consumen `pair_scores` el clustering y los ganadores — **vigente** (salvo (3))
- **Contexto:** H-167, H-168, H-169; D-062, D-066, D-069.
- **Decisión (propuesta):** (1) reglas, juez y humanos mandan; ps1 solo decide pares GRAY. (2) GRAY con p ≥ 0.90 → ACCEPT, `join_method = SCORER`, peso `max(fused, 0.88)`; GRAY con p < 0.00378 → REJECT sin veto. (3) La cola del juez se ordena por ganancia esperada para candidatos a ganador (p × proveedores nuevos de un clúster con ≤ 2 proveedores), no por `fused` (H-066). (4) Fase 4: `q` por par pendiente = `p_same`; por proveedor nuevo, 1 − Π(1 − p). (5) `pair_decisions` guarda la versión del scorer; se filtra `pair_scores` por `model_version` y se comprueba `features_version`.
- **Estado:** vigente desde 2026-09-25 04:55 (encargo del orquestador al `agente-cv22`). (1), (2) y (5) se
  implementan en D-147 (`clustering_v2`, build `cv2.2`) y (4) en D-148 (`winners_v2` wv2.3). **(3), ordenar la
  cola del juez por ganancia esperada, sigue propuesta** (D-149). Evidencia:
  [`2026-09-25-cluster-v2-cv22.md`](../evidencia/2026-09-25-cluster-v2-cv22.md).

## D-146 · 2026-09-25 · Cola de revisión humana de desacuerdos y reentrenamiento `ps2` — **propuesta**
- **Contexto:** H-160, H-166, H-168.
- **Decisión (propuesta):** añadir a la hoja de revisión (D-123) una cola `scorer` estratificada: ACCEPT por reglas con p < 0.05 (4,002), GRAY con p en [0.3, 0.9) y una muestra aleatoria (`random`) para estimar π_T y la precisión real. Reentrenar `ps2` cuando haya ≥ 200 etiquetas humanas; `same_dominio` vuelve cuando el concepto cubra el catálogo.
- **Estado:** propuesta.
<!-- agente-uifix: D-150 … D-154 (correcciones de la UI/API v2 sobre cv2.1, rama fix/ui-v2-defects). Evidencia: docs/evidencia/2026-09-25-ui-v2-fixes.md -->

## D-150 · 2026-09-25 · La cola `winners` recorre los candidatos por rank con índices parciales, sin JIT y sin anti-join de juzgados
- **Contexto:** H-150. `GET /api/v2/review/pairs/?strategy=winners` tardaba 16–20 s en `cv2.1`: cargaba las 21,464 filas `WinnerV2` y filtraba 746,806 `candidate_pairs` con `= ANY(25,904 pids)`.
- **Decisión:**
  - Solo candidatos del build; un `JOIN LATERAL` por miembro busca sus pares pendientes; los candidatos se recorren por rank y el plan corta en el `LIMIT` (Incremental Sort).
  - Migración `0019_review_indexes` (depende de `0017`, `CREATE INDEX CONCURRENTLY`): `winners_v2_cand_rank_idx` (`build_version, rank` donde `is_candidate`) y `pair_dec_pend_a_idx` / `pair_dec_pend_b_idx` (`pid, build_version` en bandas GRAY/ACCEPT entre proveedores).
  - Las consultas de la cola corren con `SET LOCAL jit = off` (`fetch_dicts(jit=False)`): el JIT costaba ~0.8 s por consulta.
  - Los pares juzgados entran en la lista `skip` en lugar de un `NOT EXISTS`, cuyo anti-join llevaba al plan completo (287 ms frente a 8 ms).
  - La UI cancela con `AbortController` la petición anterior (StrictMode, cambio de estrategia, desmontaje).
- **Evidencia:** 17–20 s → 0.11–0.14 s por curl; en la UI, 3 ms (abortada) + 156 ms. [UI v2 fixes §2](../evidencia/2026-09-25-ui-v2-fixes.md).
- **Estado:** vigente en `fix/ui-v2-defects`; la adopta el orquestador al fusionar.

## D-151 · 2026-09-25 · Un «ganador» es un candidato (`is_candidate`); las demás filas `WinnerV2` son clústeres puntuados
- **Contexto:** H-151. `score_winners_v2` escribe una fila por clúster PRODUCT (21,464) y la UI trataba cada fila como un ganador.
- **Decisión:**
  - API: `overview.winners.candidates_by_status`; `dominios[].n_winners`, el orden `winners` de familias y la cola de revisión cuentan solo candidatos. `winners.total` / `by_status` / `families.winners_inside` conservan su significado (clústeres puntuados) para no romper el contrato.
  - UI: «Ganadores v2 (candidatos)» y «Clústeres de producto» en el Resumen. «Ganadores v2» lista por defecto `candidate=1`, con la casilla «ver todos los clústeres». La insignia es «candidato #rank». El estado de verificación solo se muestra en candidatos y en clústeres de ≤ 2 proveedores; los de 3 o más muestran su nivel. Familias muestra «N candidatos».
- **Evidencia:** [UI v2 fixes §3](../evidencia/2026-09-25-ui-v2-fixes.md).
- **Estado:** vigente en `fix/ui-v2-defects`.

## D-152 · 2026-09-25 · Prioridad y filtros de la cola `winners`: rank, luego `judge_priority` y `fused`; sin fotos genéricas ni pares ya juzgados
- **Contexto:** H-152. La cola ordenaba por similitud sobre todo el catálogo y la encabezaban pares con la foto `PRIVADO.png` (pHash `d3700a4c2d9d96fa`, 11 productos).
- **Decisión:**
  - **Vecinos externos:** bandas pendientes de `pair_decisions` (GRAY, ACCEPT sin fusionar). Sin decisiones del build, `candidate_pairs` con visual ≥ 0.783, título ≥ 0.867 o `title_core` igual.
  - **Pares internos:** candidatos de 2 proveedores, el enlace más débil primero; al menos ¼ de la página.
  - **Orden:** `rank` del candidato; dentro del rank, `judge_priority` (a < b) y `fused` descendente.
  - **Fotos genéricas:** se excluyen los pares cuya foto principal comparte pHash exacto con ≥ 6 productos de títulos incoherentes, pesa menos de 3 KB o termina en `PRIVADO.png` (`image_duplicates.generic_main_image_products`). Si una página trae productos genéricos, se vuelve a pedir sin ellos, hasta 3 rondas.
  - **Pares juzgados:** se excluyen los que tienen veredicto de confianza ≥ 0.8 que no sea UNSURE, salvo `?include_judged=1` (casilla «incluir juzgados»).
- **Evidencia:** la primera página son 15 vecinos de candidatos PENDING (ranks 125–383) y 5 pares internos; de 455 pares pendientes con foto genérica, 0 llegan a la cola. [UI v2 fixes §4](../evidencia/2026-09-25-ui-v2-fixes.md).
- **Estado:** vigente en `fix/ui-v2-defects`.

## D-153 · 2026-09-25 · `winner_score` `wv2.2` = `p_low` + bonificaciones acotadas; orden estricto entre candidatos
- **Contexto:** H-153. La clave `wv2.1` (cubeta de `p_low_lb` + margen recortado en 0.70 + stock) saturaba: 245 candidatos empataban en 0.998999 y el rank salía del `cluster_id`.
- **Decisión:**
  - `winner_score = p_low + 0.02·clip(margen,0,1) + 0.01·hay_foto + 0.005·log1p(min(listados,20)) − 0.005·sin_pares + 0.001·stock normalizado (log1p, tope 10,000)`, en [0, 1.05). Es monótono en `p_low` y en cada término.
  - Los empates exactos entre candidatos bajan 1e-9 cada uno en el orden `(−score, −p_low, cluster_id)`, anotado en `breakdown.score.tie_break`. El puntaje se guarda con 9 decimales.
  - `sin_pares` = ningún par de `candidate_pairs` entre proveedores toca el clúster.
  - Config `wv2.2`; pesos en `stats.SCORE_WEIGHTS` (`score_weights` en la config). `is_candidate` no cambia.
  - El stock se añadió como desempate porque la fórmula del encargo dejaba 37 valores distintos en el top 50 y la ganancia por unidad no ayudaba (46).
- **Evidencia:** re-puntuado de `cv2.1`: 13,427 puntajes distintos (antes 4,882), ranks 1–50 distintos (antes 1 valor), mismo md5 del conjunto de candidatos y de los estados. `docs/winners-v2.md` §5; [UI v2 fixes §5](../evidencia/2026-09-25-ui-v2-fixes.md).
- **Estado:** vigente en `fix/ui-v2-defects`; `cv2.1` ya está re-puntuado en `mse_dev`.

## D-154 · 2026-09-25 · Detalles de la UI v2: estado guardado, búsqueda por palabras, formato es-CO, sin bloques vacíos
- **Contexto:** H-154.
- **Decisión:**
  - **Detalle:** la tarjeta «Proveedores» muestra el `verification_status` guardado («verificado»). `n_suppliers_verified` usa el paso `result` de `verification_log` cuando el del clusterizador es NULL.
  - **Búsqueda:** `?q=` (winners y families) se parte en palabras (hasta 8), unidas con AND e ILIKE por palabra, en cualquier orden.
  - **Formato:** todos los números de la UI v2, y los KPI v1 del Overview, con `toLocaleString('es-CO')` y plurales concordados.
  - **Bloque vacío:** «Evidencia entre miembros» se oculta en clústeres de un solo listado.
- **Evidencia:** «proyector astronauta» = «astronauta proyector» = 14 clústeres; capturas `fix-1` y `fix-2`. [UI v2 fixes §6](../evidencia/2026-09-25-ui-v2-fixes.md).
- **Estado:** vigente en `fix/ui-v2-defects`.

## D-147 · 2026-09-25 · Fuente de banda `SCORER` en el clustering v2: solo los pares que siguen GRAY; build `cv2.2`
- **Contexto:** D-144 (bandas `psb-v1`), D-145 (1), (2) y (5), H-167 y H-170. Es un encargo del orquestador.
- **Decisión:**
  - **Alcance.** Tras las reglas, las etiquetas humanas y el juez, cada par entre proveedores que sigue GRAY y
    tiene fila en `pair_scores` (`model_version` ps1, `features_version` psf-v1) se decide así:
    - `p ≥ 0.90` → ACCEPT (`SCORER_ACCEPT`, `join_method = SCORER`, peso `max(fused, 0.88)`);
    - `p < 0.00378` → REJECT (`SCORER_REJECT`) **sin veto**;
    - en medio, sigue GRAY.
  - **Configuración.** `SCORER_V1` en `clustering_v2/config.py`; opciones `--scorer-version` y `--no-scorer`.
  - **Registro.** `pair_decisions` guarda `band_source` (RULES/HUMAN/JUDGE/SCORER), `p_same` y `scorer_version`
    (migración `0021_pair_decisions_scorer`). `band_initial` no cambia. Se añade
    `ClusterMembershipV2.JOIN_SCORER`.
  - **Orden.** El scorer corre después del juez en vivo, así que el juez conserva la precedencia.
- **Evidencia:** [`2026-09-25-cluster-v2-cv22.md`](../evidencia/2026-09-25-cluster-v2-cv22.md) §1–§2. La zona gris baja
  de 159,617 a 74,602 pares, 62 clústeres ≤ 2 ganan proveedores, tamaño máximo 13 y pureza 0.789.
- **Estado:** vigente en `feat/cluster-scorer-integration` (build `cv2.2` escrito en `mse_dev`); la adopta el orquestador
  al fusionar.

## D-148 · 2026-09-25 · Ganadores `wv2.3`: `q = p_same` por par gris pendiente y 1 − Π(1 − p) por unidad; las decisiones del scorer no son veredictos
- **Contexto:** D-145 (4), H-169, H-173 y H-174.
- **Decisión:**
  - **`q`.** Un par gris pendiente con fila en `pair_scores` aporta `q = p_same`. Una unidad pendiente, sea otro
    clúster o un proveedor, recibe `q = 1 − Π(1 − p)` sobre sus pares puntuados; si además tiene pares sin
    puntuación, entra la `q` por tramo del más fuerte. Sin pares puntuados, la unidad se trata como en wv2.2.
  - **Configuración.** `USE_PAIR_SCORES = True`; `WINNERS_V1.version = "wv2.3"`; el `winner_score` sigue en wv2.2.
    Opciones `--pair-scores-version` y `--no-pair-scores`.
  - **Decisiones del scorer.** `SCORER_REJECT` queda resuelto, como un REJECT de reglas, y puede dejar el clúster
    VERIFIED. Un `SCORER_ACCEPT` sin fusionar es «aceptado sin fusionar» (`q_accept`); nunca es «juzgado SAME» y
    nunca da REJECTED.
- **Evidencia:** [`2026-09-25-cluster-v2-cv22.md`](../evidencia/2026-09-25-cluster-v2-cv22.md) §3. Los candidatos pasan de
  13,427 a 16,961 (+1,721 por el clustering y +1,813 por `q`); VERIFIED de 4,346 a 5,826. Con p × 10 quedarían
  12,944.
- **Estado:** vigente en `feat/cluster-scorer-integration` (`winners_v2` de `cv2.2` escrito con wv2.3); la adopta el
  orquestador al fusionar.

## D-149 · 2026-09-25 · Qué falta para confiar en `cv2.2`: marcar lo verificado por el scorer, revisar sus ACCEPT y ordenar la cola del juez por ganancia — **propuesta**
- **Contexto:** H-172 (1 error «combo frente a componente» en 10 ACCEPT), H-174 (la lista depende del prior de ps1),
  H-175 (1,455 VERIFIED sin juicio) y D-145 (3).
- **Propuesta:**
  1. **UI:** distinguir «verificado por el juez» de «verificado por el scorer». El dato ya está en
     `winners_v2.breakdown.pending.gray_scored` (> 0 y `gray_judged` = 0).
     **Implementado** (2026-09-25, agente-revision2, rama `fix/review-2`): campo `verification_basis`
     (`judge` / `scorer` / `mixed` / `none`) en `/api/v2/winners/` (tarjetas y filtro `?basis=`) y en
     `/api/v2/clusters/{id}/` (`winner_detail` y `winner` de los resúmenes); insignias «verificado (juez)» /
     «verificado (scorer)» y filtro «Resueltos por» en la UI. `verification_status` no cambia. En `cv2.2`, candidatos
     VERIFIED: 1 `judge`, 1,455 `scorer`, 4,321 `none`. Docs: [ui-v2.md](../ui-v2.md) (`GET /api/v2/winners/`),
     [winners-v2.md](../winners-v2.md) §3.
  2. **Revisión humana**, antes de tomar como definitivos los +3,534 candidatos:
     - los 133 pares `SCORER_ACCEPT`, que son baratos, y los 39 fusionados primero;
     - una muestra aleatoria de `SCORER_REJECT` que tocan el top-1,000;
     - la cola `random` de D-123 y D-146, para estimar π_T.
  3. **Negativas de ps2:** añadir el patrón «combo frente a componente» (título con `combo`, `kit`, `+` o `set`
     frente a uno de sus componentes).
  4. **Juez:** ordenar la cola por `p_same × proveedores nuevos` de un clúster con ≤ 2 proveedores, en lugar de
     `fused` (D-145 (3)). La cola por candidato ya existe en `winners-v2/cola-juez-cv2.2.csv`.
  5. **Paso de variantes:** revisar por qué D-063 dejó separados «pin de uñas» y «pin uñas» (mismo proveedor, H-176).
- **Estado:** punto 1 implementado (`fix/review-2`); puntos 2–5, propuesta; decide el orquestador.

<!-- agente-revision2: D-160 … D-165 (revisión de código 2). Evidencia: docs/evidencia/2026-09-25-code-review-2.md -->

## D-160 · 2026-09-25 · Salida de consola: UTF-8 y búfer por líneas en `manage.py` y en los scripts
- **Contexto:** H-180 y H-181. Amplía D-124.
- **Decisión:**
  - `saturation_engine/console.utf8_stdio()` reconfigura stdout/stderr a UTF-8 cuando no lo son y, si no son una
    terminal, les pone búfer por líneas;
  - lo llama `manage.py` y todo script de `scripts/` que imprima símbolos o títulos, como primera línea de `main()`;
  - un log de una corrida en segundo plano debe mostrar el progreso mientras corre. Para procesos ya lanzados,
    `PYTHONUNBUFFERED=1`.
- **Evidencia:** [revisión 2 §H-180, §H-181](../evidencia/2026-09-25-code-review-2.md).
- **Estado:** vigente en `fix/review-2`.

## D-161 · 2026-09-25 · Escrituras concurrentes de concepto: sin pisar fichas y sin cachés mezcladas
- **Contexto:** H-184 y H-185. `extract_concepts`, `canonicalize_concepts` y `propagate_concepts` pueden coincidir
  en el tiempo, porque las cadenas se lanzan en segundo plano.
- **Decisión:**
  - `propagate_concepts` escribe solo donde no hay ficha (`INSERT … ON CONFLICT DO NOTHING`) o donde hay una ficha
    kNN (`UPDATE` condicionado a la fuente). Nunca reemplaza una ficha LLM o de título;
  - `EmbeddingCache` se escribe de forma atómica (`os.replace`) y el archivo de claves guarda el modelo y el SHA-1 de
    la matriz. Si algo no cuadra, se recalcula en vez de servir vectores ajenos.
- **Estado:** vigente en `fix/review-2`.

## D-162 · 2026-09-25 · Respuestas de LLM por lotes: `n` solo si es una numeración 1..k única
- **Contexto:** H-183. Es la misma regla que H-121 para el juez por lista.
- **Decisión:**
  - la posición declarada por el modelo (`n`) se usa solo si es una numeración única 1..k;
  - una numeración 0..k-1 se desplaza en uno;
  - en cualquier otro caso manda la posición, que fija la gramática (`minItems = maxItems = k`).

  Aplica a la extracción de concepto por lotes (`items_by_position`) y a todo lote nuevo. No se toca el esquema
  enviado a Ollama: `minimum`/`maximum` en enteros puede no estar soportado.
- **Estado:** vigente en `fix/review-2`.

## D-163 · 2026-09-25 · La `q` de ganadores debe seguir la política de confianza del juez del clusterizador — **propuesta**
- **Contexto:** H-188. La `q` por tramo usa hoy:
  - los DIFFERENT débiles del build;
  - los `pair_judgments` de cualquier modelo o prompt, incluidos gemma3:4b, visión y pj-v1/pjl-v1;
  - la mayoría entre modelos, con los empates resueltos como SAME.

  ARBITER_V1/D-015 no aceptan esos veredictos para decidir.
- **Propuesta:**
  - para `q` (`judged_samples`), usar solo `trusted_models`/`trusted_prompt_versions` de ARBITER_V1;
  - decidir y documentar si los `JUDGE_WEAK_DIFFERENT` cuentan. Contarlos es compatible con la corrección por
    sensibilidad de D-074;
  - la cola `winners` (`_judged_keys`) debería excluir pares con el mismo criterio.
- **Impacto medido** (solo lectura), candidatos de `cv2.1` (wv2.2):

  | veredictos usados para `q` | candidatos |
  |---|---|
  | actual | 13,427 |
  | solo los del build | 12,533 |
  | solo decisivos | 10,995 |

  En `cv2.2` (wv2.3, `q = p_same`) no cambia: 16,961.
- **Estado:** propuesta; decide el orquestador.

## D-164 · 2026-09-25 · Procedencia de `pair_scores` y re-puntuado tras cada rebuild de pares — **vigente (implementada)**
- **Contexto:** H-190.
- **Decisión:**
  - **Vigente.** El runbook re-puntúa (`score_candidate_pairs --version ps1`) tras cada
    `build_candidate_pairs --rebuild` y tras `train_pair_scorer --force`.
  - **Propuesta, con migración.**
    - Añadir `pairs_build` (el `build_version` de `candidate_pairs`) y `model_sha1` (el SHA-1 de `model.txt` +
      `scoring.json`) a `pair_scores`.
    - `load_pair_scores` y `attach_pair_scores` rechazarían filas de otro build de pares o de otro modelo, igual que
      ya hacen con `features_version` (D-145 (5)).
- **Estado:** **vigente (implementada)** en `fix/hardening-1` (D-172): columnas `pairs_build_version`,
  `features_hash` y `model_sha1` (el `model_sha1` propuesto aquí), llenadas por `score_candidate_pairs`. A diferencia
  de la propuesta, los lectores **avisan** (log + contadores del resumen) en vez de rechazar las filas de otro build
  ([evidencia](../evidencia/2026-09-25-hardening-1.md) §3).

## D-165 · 2026-09-25 · «sin identificar» y el dominio de respaldo nunca son concepto para el clustering
- **Contexto:** H-182. `canonicalize_concepts` ya los deja sin `concept_key`, pero `load_concepts` les rearmaba una
  clave común por dominio y las familias los juntaban.
- **Decisión:** `load_concepts` omite las fichas sin `concept_key` cuyo concepto es «sin identificar» o cuyo
  dominio es `no_clasificado`. Esos productos se tratan como si no tuvieran ficha.
- **Acción pendiente:** reconstruir `cv2.2` (`--judge-cache-only --rebuild`) y volver a puntuar sus ganadores para
  quitar sus 12 familias «sin identificar».
- **Estado:** vigente en `fix/review-2`.

<!-- agente-hardening: D-170 … D-174 (hardening 1: recomendaciones abiertas de las revisiones 1 y 2). Evidencia: docs/evidencia/2026-09-25-hardening-1.md -->

## D-170 · 2026-09-25 · Registro de builds con estado y publicación explícita; la API muestra el build publicado
- **Contexto:** D-125, H-135, H-149. La API elegía el build con el `created_at` más reciente (D-111): uno a medio
  puntuar o reconstruido para comparar pasaba a la UI sin aviso.
- **Decisión:**
  - tabla `build_registry` (`building` · `ready` · `published` · `failed`; como mucho un `published` por `kind`,
    índice único parcial);
  - `build_clusters_v2` confirma `building` antes del trabajo y `ready` al final (`failed` si cae); reconstruir el
    build publicado lo despublica y lo avisa; `score_winners_v2` anota los ganadores en `summary`;
  - `py manage.py publish_build --build <b>` publica y despublica el anterior en una transacción; se niega (salvo
    `--force`) con un build `building`/`failed`, sin ganadores o `demo`; registra un build sin fila;
  - build por defecto de la API: publicado → `ready` (o sin registro) más reciente con ganadores → más reciente →
    `demo`; nunca `building`/`failed`. Reemplaza D-111. Se expone en el overview (`build`, `published_build`),
    en `GET /api/v2/builds/` y en la cabecera de la UI;
  - la migración 0022 registra los builds existentes como `ready` y publica el que mostraba la API (`cv2.2`).
- **Consecuencia:** la cadena de fondo deja `cv2.3` sin publicar; la UI lo mostrará tras
  `py manage.py publish_build --build cv2.3`.
- **Evidencia:** [hardening-1 §1](../evidencia/2026-09-25-hardening-1.md).
- **Estado:** vigente en `fix/hardening-1`.

## D-171 · 2026-09-25 · `input_hash` del juez: las dos publicaciones + versión + modo + modelo; sin hash = obsoleto
- **Contexto:** H-193. El clusterizador reutilizaba veredictos sin mirar `input_hash`, y el juez aceptaba filas con
  hash vacío.
- **Decisión:**
  - `input_hash = judge_input_hash(a, b, prompt_version, mode, model)`: SHA-1 de las dos `ListingView` completas en
    orden de pid, versión `ih2`; no incluye la plantilla (la fija `prompt_version`) ni las señales de
    `candidate_pairs`;
  - el juez vuelve a juzgar y sobrescribe (con `created_at` nuevo) si el hash falta o no coincide; el clusterizador
    descarta esos veredictos antes de elegir el mejor por par, también con `--judge-cache-only`, y los cuenta;
  - migración 0022: una fila recibe el hash nuevo solo si su hash viejo se reproduce con los productos actuales; si
    no, NULL (se vuelve a juzgar). En `mse_dev`: 848 de 848 verificadas.
- **Evidencia:** [hardening-1 §2](../evidencia/2026-09-25-hardening-1.md).
- **Estado:** vigente en `fix/hardening-1`.

## D-172 · 2026-09-25 · Procedencia de `pair_scores`: se registra y se avisa, no se rechaza
- **Contexto:** D-164, H-190.
- **Decisión:**
  - `pairs_build_version`, `features_hash` (SHA-1 del vector de features que vio el modelo) y `model_sha1`
    (`model.txt` + `scoring.json`), nulas, llenadas por `score_candidate_pairs`;
  - la banda del scorer del clusterizador y la `q = p_same` de ganadores cuentan las filas de otro build de
    `candidate_pairs` o sin procedencia y avisan (log + resumen) nombrando `score_candidate_pairs`; **no** las
    descartan: rechazarlas apagaría el scorer en silencio tras un rebuild con los mismos pares, y la corrección es
    re-puntuar;
  - la migración 0022 rellena `pairs_build_version` solo donde es demostrable (en `mse_dev`: 701,545 filas →
    `rv2.1`).
- **Evidencia:** [hardening-1 §3](../evidencia/2026-09-25-hardening-1.md).
- **Estado:** vigente en `fix/hardening-1`.

## D-173 · 2026-09-25 · Claves canónicas de concepto estables entre corridas
- **Contexto:** H-196 y los puntos de orden de H-197.
- **Decisión:**
  - `cluster_concepts` ordena su entrada; con los conceptos existentes, un grupo conserva la clave del concepto de
    su dominio cuyos alias cubren ≥ 50 % de sus fichas (cadenas ponderadas por `n_products`), una clave por grupo
    (el que comparte más fichas), y conserva el nombre viejo mientras siga siendo una de sus cadenas;
    `canonicalize_concepts --fresh-keys` recupera la clave de la cadena más frecuente;
  - `knn_vote` desempata por índice de semilla; `extract_concepts` agrupa en orden de `product_id`.
- **Nota:** no se corrió contra `mse_dev`; aplica en la próxima `canonicalize_concepts` tras fusionar.
- **Evidencia:** [hardening-1 §5](../evidencia/2026-09-25-hardening-1.md).
- **Estado:** vigente en `fix/hardening-1`.

## D-174 · 2026-09-25 · Cola de revisión: qué va en `skip`, cuándo está agotada y cuándo actúan los atajos
- **Contexto:** H-195 (restos de H-138).
- **Decisión:**
  - `skip` lleva solo omitidos, POST pendientes y pares en cola (tope 300 en la UI, 500 en la API); los etiquetados
    los excluye el servidor;
  - «No quedan pares» solo con una respuesta vacía; una respuesta de pares ya vistos es «límite de pares omitidos»
    y se ofrece recargar;
  - sin un par visible no hay escucha de teclado; el segundo clic de un doble clic no etiqueta;
  - toda vista v2 descarta respuestas viejas (número de petición o `AbortController`);
  - la lógica pura de la UI se prueba con `npm test` (`node --test`, sin dependencias).
- **Evidencia:** [hardening-1 §4](../evidencia/2026-09-25-hardening-1.md).
- **Estado:** vigente en `fix/hardening-1`.

## D-180 · 2026-09-25 · El scraper de DropTools se ejecuta desde esta sesión (supera D-008) y se añade un modo profundo por API
- **Contexto:** el dueño pidió hoy explícitamente scraping continuo del catálogo; el clasificador de permisos permitió ejecutar el scraper existente de DropTools (`unified_product_winner --stage scraper`) con `RAW_DIR` apuntando a `raw_data/` de este repo. H-210 explica por qué el modo actual rinde ~100 productos por login.
- **Decisión:** (1) el scraper vive en DropTools (rama `feat/scraper-catalog-deep`, worktree `../DropTools-wt-scraper`); este repo solo consume `raw_data/*.jsonl` con el loader en daemon. (2) Modo profundo: un login, paginación de `v4/index` por `startData/pageSize` con `page.evaluate(fetch)`, esperas 3.5-7.5 s entre páginas, pausas largas cada 12-20 páginas, backoff en 429, sin enriquecimiento por defecto, publicación atómica por tramos y estado reanudable. (3) El enriquecimiento de detalle se hará después y solo para candidatos. (4) La cuenta es la admin de DropTools (id 2); ningún secreto en logs ni bitácora (D-003).
- **Estado:** vigente. D-008 pasa a «superada».
<!-- agente-etiquetas: D-190 … D-194 (fuente CLAUDE en pair_labels, lotes para el anotador, acuerdo). Evidencia: docs/evidencia/2026-09-25-etiquetas-claude.md -->

## D-190 · 2026-09-25 · Fuente de etiquetas `CLAUDE`: verdad-terreno de confianza con procedencia propia
- **Contexto:** `pair_labels` está vacía (H-144) y el dueño no puede etiquetar cientos de pares de golpe. Claude
  (Fable 5.1) va a etiquetar lotes como anotador con criterio de dropshipper; sus etiquetas deben servir ya al
  clustering, a los ganadores y al reentrenamiento del scorer, sin confundirse con las humanas.
- **Decisión:**
  - `PairLabel.SOURCE_CLAUDE = "CLAUDE"`; `labeled_by = "claude-fable-5.1"`; `origin` = la cola del par (el mismo
    texto que guardaría la UI); `notes = "[conf=<alta|media|baja>] <razón>"`. Sin migración (`source` es texto libre);
  - `TRUSTED_LABEL_SOURCES = ("HUMAN", "CLAUDE")` en `services/labels_common.py`, constante única que usan
    clustering (`data.load_human_labels`), ganadores (`scoring._human_verdicts`) y scorer (`pair_scorer.labels`);
    `LLM` sigue fuera (los veredictos del juez van por `pair_judgments`);
  - en las bandas una etiqueta CLAUDE actúa como una humana (razón `HUMAN_*`, unión `HUMAN`, piso 0.95, veto) y solo
    `pair_decisions.band_source = 'CLAUDE'` dice quién decidió; el resumen del build lleva `universe.labels_by_source`
    y el manifiesto del scorer `human_label_counts.by_source`;
  - se cargan con `scripts/import_claude_labels.py` (idempotente); la API solo escribe HUMAN.
- **Alternativa descartada:** razones y métodos de unión propios (`CLAUDE_SAME`, join `CLAUDE`): tocaba el piso de
  pesos, los vetos, el orden de métodos de unión y la verificación de ganadores; `band_source` basta para auditar.
- **Evidencia:** [etiquetas-claude](../evidencia/2026-09-25-etiquetas-claude.md), `tests/test_claude_labels.py`.
- **Estado:** propuesta (vigente en `feat/claude-labels`; la adopta o no el orquestador al fusionar).

## D-191 · 2026-09-25 · Precedencia HUMAN > CLAUDE; UNSURE no decide ni tapa a la otra fuente
- **Contexto:** el dueño y un tester re-etiquetarán pares que Claude ya etiquetó; con «la más reciente» una etiqueta
  de Claude importada después pisaría la corrección humana.
- **Decisión:**
  - para cada par manda la primera fuente de `TRUSTED_LABEL_SOURCES` con una etiqueta decisiva (SAME, VARIANT o
    DIFFERENT), sin mirar fechas;
  - dentro de cada fuente se conserva la regla de antes: la más reciente en clustering y scorer, la mayoría de
    anotadores en el camino de respaldo de ganadores (empate ⇒ SAME);
  - `UNSURE` se ignora como antes y **no tapa** la etiqueta decisiva de la fuente siguiente: un humano que dice «no
    sé» no contradice a Claude. Si ninguna fuente decide, el par queda con UNSURE (que nadie usa).
- **Evidencia:** `labels_common.resolve_trusted` / `pick_by_precedence` y sus tests (precedencia, UNSURE, fuentes
  no confiables, `pid_a = pid_b`).
- **Estado:** propuesta (vigente en `feat/claude-labels`).

## D-192 · 2026-09-25 · La cola de revisión humana no excluye los pares de Claude y muestra su etiqueta
- **Contexto:** para medir el acuerdo HUMAN–CLAUDE los humanos tienen que ver pares que Claude ya etiquetó.
- **Decisión:**
  - `GET /api/v2/review/pairs/` sigue excluyendo **solo** pares con etiqueta HUMAN (`QUEUE_EXCLUDED_SOURCES`);
  - cada par trae `claude_label: {label, notes, labeled_by, created_at}` o `null` (la etiqueta CLAUDE más reciente);
  - `review/stats` conserva sus claves (HUMAN) y añade `claude`, `by_source_detail` y `human_vs_claude`; el overview
    expone `labels = {total, human, claude}`;
  - el despacho de colas pasa a `queue_pairs(...)` sin `request` (lo reutilizan los scripts), con `label_sources` y
    `seed` para la cola `random`.
- **Pendiente:** la UI todavía no muestra `claude_label` (no se tocó `frontend/`).
- **Evidencia:** `tests/test_claude_labels.py::ClaudeLabelsApiTests`.
- **Estado:** propuesta (vigente en `feat/claude-labels`).

## D-193 · 2026-09-25 · Lotes para el anotador: mismas colas que la UI, sin juez ni scorer a la vista
- **Contexto:** el anotador necesita pares con fotos y texto en disco; las colas ya existen en la API.
- **Decisión:**
  - `scripts/export_review_pairs.py` usa `queue_pairs` + `enrich_pairs` (mismo SQL y mismo `origin` que la UI);
    excluye por defecto pares con etiqueta HUMAN o CLAUDE y los de otros lotes de la carpeta; un par sale una vez
    aunque esté en dos colas;
  - el lote lleva título, `title_core`, precio, proveedor, categorías, descripción ≤ 400 caracteres sin HTML, rutas
    de fotos, señales y contexto, pero **no** veredictos del juez ni `p_same`: así el acuerdo con juez y scorer se
    mide sin anclaje;
  - fotos a `raw_data/label_cache/<pid>/` (principal + 2 de galería distintas, 512 px, JPEG 80), nunca en `docs/`;
    caché por URL de origen; se prueban la URL guardada y la clave S3 codificada (H-220);
  - lotes en `docs/evidencia/etiquetas-claude/batches/<lote>/` (`pairs.json`, `manifest.md`, `labels.csv`).
- **Evidencia:** lote de prueba en `docs/evidencia/etiquetas-claude/prueba/smoke/`.
- **Estado:** propuesta (vigente en `feat/claude-labels`).

## D-194 · 2026-09-25 · Medir el acuerdo antes de fiarse de Claude; criterio para retirarlo
- **Contexto:** H-221 (circularidad) y que Claude no es verdad-terreno por definición.
- **Decisión:**
  - `scripts/label_agreement_report.py` mide Claude frente al juez (último veredicto ≥ 0.7), al scorer `ps1`
    (entrenado sin etiquetas de Claude) sobre el build de pares vigente, a `pair_decisions` del build publicado
    apartando lo que decidió la propia etiqueta, y a los humanos (κ de Cohen desde 20 pares);
  - **propuesta de umbral:** si con ≥ 50 pares re-etiquetados por humanos (mejor de la cola `random`) el acuerdo
    binario HUMAN–CLAUDE es < 90 % o el κ binario < 0.8, se quita `"CLAUDE"` de `TRUSTED_LABEL_SOURCES` (una línea,
    sin borrar filas) y se reconstruye el build. Los umbrales son una política, no una medición: el orquestador o el
    dueño pueden cambiarlos.
- **Evidencia:** informe con 0 etiquetas en `docs/evidencia/etiquetas-claude/acuerdo-0-etiquetas.md`; tests en
  `tests/test_claude_labels_scripts.py`.
- **Estado:** propuesta.

## D-181 · 2026-09-25 · Se adoptan D-190…D-194 (fuente `CLAUDE`, precedencia HUMAN > CLAUDE, exportación sin señales del juez, umbral de retirada)
- **Contexto:** el dueño delegó hoy en Claude el etiquetado de pares con criterio de dropshipper para calibrar el clustering y reentrenar el scorer, y un dropshipper tester re-etiquetará una muestra. El agente-etiquetas entregó la rama `feat/claude-labels` (855 tests) con D-190…D-194 como propuestas y H-220/H-221.
- **Decisión:** se adoptan las cinco: fuente `CLAUDE` en `pair_labels` (`labeled_by = claude-fable-5.1`); precedencia HUMAN > CLAUDE en clustering, ganadores y scorer; la cola humana no excluye pares con etiqueta CLAUDE (para medir acuerdo); el exportador no muestra veredictos del juez ni `p_same` al anotador; la fuente CLAUDE se retira de las bandas si con ≥ 50 pares re-etiquetados por humanos el acuerdo binario baja de 90 % o κ de 0.8 (D-194). El informe de acuerdo aparta los pares ya decididos por HUMAN/CLAUDE (H-221) para no medir a Claude consigo mismo.
- **Estado:** vigente. Fusionado en `desarrollo` (commit `9118b04`).

## D-182 · 2026-09-25 · Programa de anotación con criterio de Claude: lotes exportados, anotadores Opus en paralelo bajo el protocolo del orquestador, control de calidad por muestreo
- **Contexto:** el dueño delegó el etiquetado en Claude («confío en tu criterio»). Etiquetar cientos de pares con fotos no cabe en el contexto del orquestador; D-181 fija la fuente CLAUDE.
- **Decisión:** (1) el orquestador (Fable 5.1) escribe el protocolo (`docs/evidencia/etiquetas-claude/protocolo-anotador.md`: las fotos mandan, el título desempata, combo ≠ componente, fotos genéricas → UNSURE, confianza declarada) y lo mantiene; (2) los lotes se anotan en paralelo por subagentes Opus 5.5 (50–75 pares cada uno) que ven todas las fotos y no ven señales del sistema; (3) `labeled_by` queda en `claude-fable-5.1` porque el criterio y la responsabilidad son del orquestador, y la evidencia de cada lote dice qué modelo anotó; (4) el orquestador revisa por muestreo 20 pares de la cola `winners` de cada lote y anota el acuerdo con los anotadores en la evidencia; si el acuerdo binario baja de 90 %, se re-anota el lote; (5) prioridad de colas: `winners` e `intra` (afectan directamente a los candidatos), luego `gray`, y `random` solo para estimar tasas.
- **Estado:** vigente.

<!-- agente-calibracion: D-210 … D-216 (calibración con las 600 etiquetas CLAUDE, rama feat/calibracion-etiquetas). Evidencia: docs/evidencia/2026-09-25-calibracion-etiquetas.md -->

## D-210 · 2026-09-25 · Bandas `bands-v2`: guardas contra los falsos ACCEPT de `cv2.3`; lo que detienen queda GRAY — **propuesta**
- **Contexto:** H-240…H-242, H-245. En `cv2.3`, 20 de los 63 pares etiquetados que las bandas aceptaron son DIFFERENT
  (precisión 66.7 % [54–77]); `VISUAL_TITLE` acierta 5/10 en la muestra de la cola `gray`.
- **Decisión (propuesta):** `BANDS_V2` en `clustering_v2/config.py` = `BANDS_V1` más:
  1. `TITLE_EXACT` con visual ≥ 0.80 (antes 0.70) y `VISUAL_JACCARD` ya no re-acepta pares de `title_core` igual;
  2. `title_core` compartido por más de 4 listados del catálogo = título plantilla: `TITLE_EXACT` exige visual ≥ 0.90 y
     nunca aplica sin visual (tampoco `TEXT_ONLY`);
  3. códigos de modelo distintos en el título crudo (NF9250 frente a NF8070) detienen toda regla de texto
     (`TITLE_EXACT`, `VISUAL_TITLE`, `VISUAL_JACCARD`, `TEXT_ONLY`) y, entre listados del mismo proveedor, anulan la
     arista `SAME_SUPPLIER` y el paso de variantes (`SAME_SUPPLIER_MODEL_CODE`, peso 0);
  4. `TEXT_ONLY` solo si un lado no tiene foto; si los dos la tienen, el visual está pendiente y el par espera en GRAY;
  5. `VISUAL_TITLE` apagada.

  Lo detenido queda `GRAY` con motivo propio (`GRAY_MODEL_CODE`, `GRAY_GENERIC_TITLE`, `GRAY_TITLE_LOW_VISUAL`,
  `GRAY_TEXT_IMAGE_PENDING`, `GRAY_VISUAL_TITLE`), nunca `REJECT`, y lo decide el scorer o el juez. Se elige con
  `build_clusters_v2 --bands bands-v2`; `bands-v1` sigue por defecto y no cambia (tests con y sin contexto).
- **Evidencia:** sobre las 600 etiquetas (solo reglas) la precisión de ACCEPT pasa de 39/59 = 66.1 % a 22/23 = 95.7 %
  [79–99] y corrige 19 de los 20 falsos ACCEPT; el recobrado de positivos baja de 41.1 % a 23.2 % (pierde 7 VARIANT de
  títulos plantilla y 10 aciertos de `VISUAL_TITLE`). En la población, ACCEPT de las reglas 11,360 → 4,923.
- **Riesgo:** más GRAY; con `p_same` subconfiado (H-243) la fase de ganadores cuenta esos pares como poco probables y
  puede inflar candidatos (ver D-216).
- **Estado:** propuesta; decide el orquestador.

## D-211 · 2026-09-25 · Scorer `ps2`: `ps1` reentrenado con las etiquetas CLAUDE (`human_weight` 1) — **propuesta**
- **Contexto:** D-146 pedía reentrenar con etiquetas humanas; D-181 adoptó las etiquetas CLAUDE como verdad-terreno.
- **Decisión (propuesta):** `train_pair_scorer --version ps2 --human-weight 1` (features `psf-v1`, 5,549 etiquetas:
  95 `pos_human` + 486 `neg_human` + libres); el peso 1 es el mejor de 1 / 5 / 20 en la validación cruzada de 5 folds
  agrupados sobre los 600 pares CLAUDE (AUC 0.877 / 0.860 / 0.848; `ps1` 0.875; libre 0.870). `pair_scores` con
  `model_version = ps2` (701,545 filas, `model_sha1`, `pairs_build_version = rv2.1`); `ps1` no se toca.
- **Consecuencia:** la mejora de discriminación es mínima (H-244); lo útil de `ps2` son sus umbrales recalibrados
  (D-212). Features nuevas (`psf-v2`) quedan propuestas en D-216.
- **Estado:** propuesta.

## D-212 · 2026-09-25 · Bandas `psb-v2` para `ps2`: ACCEPT p ≥ 0.50, REJECT p < 0.005 — **propuesta**
- **Contexto:** H-243 (`p_same` subconfiado en la zona difícil); D-144 (REJECT por FNR ≤ 2 %, ACCEPT por FPR en negativos
  duros ≤ 1 %).
- **Decisión (propuesta):** `SCORER_V2` (`SCORER_CONFIGS["ps2"]`): ACCEPT `p ≥ 0.50` (fuera de fold: 17/17 correctos en
  las etiquetas CLAUDE; FPR 0.17 % en los negativos duros de todas las etiquetas); REJECT `p < 0.005` (FNR 1/95 en las
  positivas CLAUDE y 1.8 % en todas las positivas fuera de fold). `--scorer-version ps2` los toma solos; `--scorer-accept`
  / `--scorer-reject` los cambian.
- **Evidencia:** con `bands-v2`, `ps2 · psb-v2` añade 5 aciertos y ningún falso ACCEPT sobre las 600 etiquetas; en la
  población, 927 `SCORER_ACCEPT` y 64,740 `SCORER_REJECT` (con `ps1 · psb-v1`: 133 y 84,885).
- **Estado:** propuesta.

## D-213 · 2026-09-25 · Medir sin circularidad: `--no-labels`, `p_same` fuera de fold y builds de laboratorio `cv2.4-lab*`
- **Contexto:** H-221. Un build que usa las etiquetas CLAUDE las «acierta» por construcción.
- **Decisión:** `build_clusters_v2 --no-labels` (y `BuildOptions.use_labels`) construye solo con señales; la comparación
  de builds (`scripts/calib_build_compare.py`) corre en memoria `bands-v1 + ps1` y `bands-v2 + ps2` sin etiquetas, esta
  última con el `p_same` fuera de fold de los 600 pares; los builds persistidos `cv2.4-lab-v1` (control: `bands-v1` +
  `ps1` + etiquetas) y `cv2.4-lab` (`bands-v2` + `ps2 · psb-v2` + etiquetas), con juez solo de caché, se comparan con
  `cv2.3` en el universo común y **no se publican**.
- **Estado:** vigente como método del agente-calibracion; los builds `cv2.4-lab*` quedan en `ready` para inspección.

## D-214 · 2026-09-25 · Identidad de proveedor `supplier_group_id` (`sg-v1`) — **propuesta, no implementada**
- **Contexto:** H-212, H-248.
- **Decisión (propuesta):** `supplier_group_id` = menor `supplier_id` de la componente conexa de las cuentas enlazadas
  por (a) el mismo teléfono normalizado, (b) la misma URL de tienda normalizada o (c) el mismo nombre de tienda
  normalizado **y** además la misma ciudad o el mismo nombre de persona; una clave compartida por más de 4 cuentas es un
  «hub» y no enlaza (`app.dropi.co` la comparten 66). Código de medición: `services/supplier_identity.py`
  (`GROUPING_V1`). Implementación propuesta: tabla `supplier_groups (supplier_id, supplier_group_id, criterio, enlaces)`
  recalculada tras cada carga; `n_suppliers` y los ganadores cuentan grupos, no cuentas; la UI muestra las cuentas del
  grupo. El nivel «solo nombre» no enlaza (marcas revendidas por varias tiendas, p. ej. «Sokany»).
- **Evidencia:** 113 grupos con 245 cuentas (132 sobrantes, 2.9 % de 4,515); 40 de los 437 candidatos de `cv2.3` con 2
  proveedores son una sola identidad (31 solo por teléfono/URL); 22 clústeres de 3 proveedores bajan a ≤ 2.
- **Estado:** propuesta; decide el orquestador (toca migración, `saturation_metrics` y ganadores).

## D-215 · 2026-09-25 · Criterio de capacidad del anotador: consumible → VARIANT; tamaño de un bien duradero → DIFFERENT
- **Contexto:** `docs/etiquetas-claude.md` decía «otra capacidad → DIFFERENT» y el protocolo del anotador «otra
  capacidad del mismo modelo → VARIANT».
- **Decisión:** cantidad de un consumible o tamaño del pack (ml, g, unidades; x1 frente a x3) → VARIANT; tamaño de un
  bien duradero que cambia el uso (olla 3 L frente a 10 L, regleta 60 frente a 120 cm, zapatero de 8 frente a 10
  niveles) → DIFFERENT. Escrito igual en los dos documentos. Las razones de las 600 etiquetas que citan tamaño o
  capacidad ya siguen este criterio (recarga Toppik 50 g / 100 g → VARIANT; zapatero 10 / 8 niveles → DIFFERENT): no hay
  que re-etiquetar.
- **Estado:** vigente en la documentación del anotador (encargo del orquestador).

## D-216 · 2026-09-25 · Qué falta antes de adoptar `bands-v2`: `q` recalibrada, features `psf-v2` y visual pendiente — **propuesta**
- **Contexto:** H-241, H-243, H-244, H-246, H-247.
- **Propuesta:**
  1. no usar `p_same` crudo como `q` de ganadores mientras esté subconfiado: recalibrarlo con la muestra aleatoria
     etiquetada (colas `random` + `gray`, pesos por estrato) o subir la `q` por tramo;
  2. `psf-v2`: añadir al scorer el conflicto de códigos de modelo, la frecuencia del `title_core` y «foto pendiente»;
  3. vectorizar (GPU, otro día) los 16,676 listados activos con foto y sin `embedding_visual`, que hoy alimentan
     `TEXT_ONLY` y el `TITLE_EXACT` sin visual;
  4. ampliar la cola `random` a ≥ 200 pares para estimar π_T (D-143).
- **Estado:** propuesta.

## D-183 · 2026-09-25 · Se adoptan las guardas de alta precisión de `bands-v2` (con `VISUAL_TITLE` activa), el scorer `ps2` con umbrales `psb-v2`, y la identidad de proveedor `sg-v1` pasa a implementarse
- **Contexto:** informe del agente-calibracion (`docs/evidencia/2026-09-25-calibracion-etiquetas.md`, D-210…D-216, H-240…H-249) sobre las 600 etiquetas CLAUDE. Con `bands-v1` la precisión de los ACCEPT por reglas es 66.7 % en los estratos difíciles; `TITLE_EXACT` sin foto y `TEXT_ONLY` producen la mayoría de los falsos; el conflicto de códigos de modelo coincide con DIFFERENT en 24/24 pares; `p_same` de `ps1` está subconfiado; `VISUAL_TITLE` deja ≈ 2,000 falsos ACCEPT en la población pero apagarla baja el recobrado de 42 % a 28 % y sube los candidatos pendientes.
- **Decisión:** (1) se adoptan las guardas: conflicto de códigos de modelo veta las reglas de texto (también entre variantes del mismo proveedor), `title_core` compartido por > 4 listados exige visual ≥ 0.90, `TITLE_EXACT` exige visual ≥ 0.80, `TEXT_ONLY` solo cuando falta la foto de un lado; toda guarda deja el par en GRAY, nunca en REJECT. (2) `VISUAL_TITLE` sigue activa (opción intermedia: 88.6 % de precisión de co-agrupación) hasta que se recalibre `q` (D-216). (3) `ps2` con `psb-v2` (ACCEPT p ≥ 0.50, REJECT p < 0.005) sustituye a `ps1`/`psb-v1` en los builds nuevos; el modelo vive en `models/pair_scorer/ps2` (no versionado) con procedencia en su `manifest.json`. (4) La identidad de proveedor `sg-v1` (teléfono, URL de tienda, o nombre normalizado + ciudad/persona) se implementa como columna derivada y los ganadores cuentan identidades, no cuentas (encargo al agente-proveedores, H-250…H-259 / D-220…D-229). (5) El recobrado perdido se recupera con el juez sobre la cola GRAY (GPU, esta noche), las etiquetas CLAUDE y nuevos lotes de anotación centrados en pares GRAY positivos probables.
- **Por qué recobrado antes que precisión en la lista final:** el error caro para la lista de ganadores es el duplicado no fusionado (un producto saturado que parece único, H-018); las guardas solo mueven pares a GRAY, donde el juez y el scorer siguen decidiendo, así que no se pierde recobrado definitivo, solo automático.
- **Estado:** vigente. Fusionado en `desarrollo` (`99dfd9e`).

<!-- agente-proveedores: D-220 … D-229 (identidad de proveedor sg-v1 materializada, conteo de identidades, bands-v2vt; rama feat/supplier-identity). Evidencia: docs/evidencia/2026-09-25-supplier-identity.md -->

## D-220 · 2026-09-25 · `supplier_groups`: una fila por cuenta, una versión a la vez, reglas `sg-v1` con exclusiones explícitas
- **Contexto:** D-183 (4) encarga materializar la propuesta D-214 (H-212, H-248).
- **Decisión:** tabla `supplier_groups` (migración `0023_supplier_identity`): `supplier_id` PK/FK, `group_id` = menor
  `supplier_id` de la componente conexa, `version`, `reason` (`phone` > `url` > `name_person` > `name_city`, el enlace
  más fuerte de la cuenta; `self` si está sola: se guardan **todas** las cuentas para distinguir «sola» de «llegó después
  de la construcción»), `evidence` (clave normalizada, otra cuenta, hasta 10 enlaces), `created_at` (se conserva si la
  fila no cambia). Una versión materializada a la vez. Comando `build_supplier_groups --version sg-v1` idempotente
  (actualiza solo lo que cambia) y determinista, con `--dry-run`, `--impact-build` e informe con teléfonos enmascarados.
  Reglas `sg-v1` = D-214 con estas correcciones: (1) los enlaces de registro de afiliado (`app.dropi.co/auth/register`,
  `app.seventyblock.com`, `app.vendeovende.com`) se descartan antes de contar (antes caían como hub); (2) tope propio
  para URLs (`max_url_share` 4; antes usaba el del teléfono); (3) en redes y plataformas la clave es host + ruta hasta
  el primer segmento no genérico (`wa.me/message/<código>`, `admin.shopify.com/store/<x>`); (4) la persona de contacto
  apoya un enlace por nombre solo si no es genérica (nombres de pila comunes o compartida por > 10 cuentas); (5) el
  enlace nombre + ciudad exige un nombre distintivo (no una sola palabra genérica: «Novedades», «Bodega», «Chic»).
  No se usan bodegas, categoría, plan, logo ni `user_verified`.
- **Evidencia:** H-250, H-251, H-253; [supplier-identity.md](../supplier-identity.md).
- **Estado:** implementada en `feat/supplier-identity` (sin fusionar); `supplier_groups` ya poblada en `mse_dev`.

## D-221 · 2026-09-25 · Qué cuenta identidades y qué sigue siendo por cuenta
- **Contexto:** D-183 (4): «los ganadores cuentan identidades, no cuentas».
- **Decisión:** con `--supplier-identity` (clustering: `auto` por defecto = `sg-v1` si hay filas, `none`, o una versión
  exigida; ganadores: `build` por defecto = la versión que registró el build) cuentan identidades
  `clusters_v2.n_suppliers` (PRODUCT y FAMILY), `n_suppliers_verified`, `competition_tier`, la clase de prioridad del juez
  (clase `a` = toca un clúster de ≤ 2 identidades), y en ganadores `k`, P(S ≤ 2), las unidades pendientes (un par hacia
  otra cuenta de la misma identidad ya no añade proveedor), el prior por `title_core` y la regla «verificado por el
  juez». Se guardan `clusters_v2.n_accounts`, `clusters_v2.supplier_identity_version` y `breakdown.n_accounts` /
  `supplier_identity_version`. **Siguen por cuenta** las bandas, `same_supplier` de los pares, las aristas
  `SAME_SUPPLIER` y el paso de variantes: la partición no cambia (45,764 clústeres con y sin identidad, H-252). La
  verificación SQL y el control de recuento de ganadores comparan en la unidad que registró el build.
  `n_suppliers_verified` conserva el significado de D-067 (conteo tras la verificación del juez), ahora en identidades;
  el encargo mencionaba «identidades con alguna cuenta verificada», pero `user_verified` no lo usa el motor y la columna
  nunca significó eso: no se añadió ese conteo.
- **Evidencia:** H-252; `tests/test_supplier_identity_counts.py`.
- **Estado:** implementada en `feat/supplier-identity` (sin fusionar).

## D-222 · 2026-09-25 · `bands-v2vt` en `BANDS_CONFIGS`; los defectos de `--bands` y del scorer no cambian
- **Contexto:** D-183 (2) adopta las guardas de `bands-v2` con `VISUAL_TITLE` activa.
- **Decisión:** `BANDS_V2VT` = `BANDS_V2` con `visual_title_enabled = True` y `version = "bands-v2vt"` (test que exige
  que solo difieran esos dos campos). Documentada como **vigente** en `cluster-v2.md` §10 junto a `bands-v2` (propuesta) y
  `bands-v1` (anterior). El defecto de `build_clusters_v2 --bands` sigue siendo `bands-v1` (y el scorer `ps1`) para que
  los comandos de los builds anteriores los reproduzcan: el orquestador pasa `--bands bands-v2vt --scorer-version ps2`.
  Coste conocido: `VISUAL_TITLE` puede aceptar un par de `title_core` igual con visual en [0.783, 0.80) que la guarda de
  `TITLE_EXACT` deja en GRAY (el falso «YERBA MAGIC», H-240).
- **Estado:** implementada en `feat/supplier-identity`; cambiar los defectos lo decide el orquestador.

## D-223 · 2026-09-25 · Contrato de la API para las identidades y tarjeta con «cuentas»
- **Decisión:** `/api/v2/winners/` y los resúmenes de clúster añaden `n_accounts` y `supplier_identity_version` (nulos en
  builds anteriores a 0023); el detalle del clúster, `n_accounts` en `winner_detail` y `group_id` en cada listado (todo
  `ProductBrief` lo trae: `COALESCE(supplier_groups.group_id, supplier_id)`); `/api/v2/families/` cuenta
  `total_suppliers` en identidades (según la versión de los clústeres hijos) y añade `total_accounts`. La tarjeta de
  ganador muestra «1 proveedor (2 cuentas)» cuando hay más cuentas que identidades (cambio de 5 líneas en
  `WinnersV2.jsx`; `vite build` y `npm test` sin fallos).
- **Estado:** implementada en `feat/supplier-identity` (sin fusionar).
## D-184 · 2026-09-25 · URLs de imagen: se resuelven al leer con una sola función y el loader usa `IMAGE_CDN_BASE`; corregir las filas guardadas queda para el dueño
- **Contexto:** H-216. Unas 32,000 filas de `product_images` llevan el dominio de relleno `cdn.example.com`, lo que
  bloquea los hashes y el vectorizador de hoy. El clasificador denegó el UPDATE masivo (cronología, 10:08), así que
  el arreglo tenía que hacerse en código. Además, la regla «ruta relativa → CDN» estaba copiada en cuatro sitios
  (API v2, juez, hashes, informe del scorer), cada uno con su propio valor por defecto.
- **Decisión:**
  1. `saturation_engine/services/image_urls.py` es la **única** regla para leer `product_images.url` y
     `products.url_image_s3`. `resolve_image_url(url)` sustituye el prefijo de relleno (`https://`, `http://` o
     `//cdn.example.com/`) por la base, prefija las rutas relativas, deja intactas las URLs absolutas de otros
     dominios y no toca la codificación (H-220: `%20` sigue igual). `image_url_candidates(url)` devuelve lo que
     prueba un descargador, en orden: primero la URL guardada tal cual (solo se codifica lo que no puede ir en una
     URL, respetando los `%XX`) y, tras un 4xx, la clave S3 codificada entera (`#`, `?`, `%`, `+`…). La base sale del
     entorno (`IMAGE_CDN_BASE`), después de `settings.IMAGE_CDN_BASE` y, si no hay ninguna, del CloudFront de Dropi.
     Una base de relleno nunca se usa (WARNING).
  2. Lectores que la usan: `compute_image_hashes` (agrupa por la URL resuelta y prueba las formas en orden,
     `ImageFetcher.fetch_first`), `image_hashing` (la reexporta, sin copia propia), el descargador del vectorizador,
     la API v2 (`views/v2/common.resolve_image`: foto principal y galería de tarjetas, detalle de clúster, cola de
     revisión), `scripts/export_review_pairs.py` (a través de la API y de `claude_labels.url_variants`), el juez
     (`pair_judge.resolve_image_url` y `download_image`), las vistas v1 (`client_safe`, `cluster_audit` y la
     anotación del eval, `cluster_service`, `gold_mine_service`), `eval_annotation_io`, los informes de duplicados,
     `scripts/cluster_scorer_report.py`, `scripts/similarity_study.py` y el registro de decisiones del
     clusterizador v1.
  3. Loader: `IMAGE_CDN` sale de `IMAGE_CDN_BASE` y el relleno queda solo como último recurso. Al arrancar, el loader
     registra qué base usa y avisa con un WARNING si es el relleno.
  4. Las filas ya guardadas no se tocan. **Acción del dueño**, cuando lo decida (el sistema funciona igual antes y
     después, porque los lectores ya resuelven el relleno):
     `UPDATE product_images SET url = replace(url, 'https://cdn.example.com/', 'https://d39ru7awumhhs2.cloudfront.net/') WHERE url LIKE 'https://cdn.example.com/%';`
- **Por qué al leer y no solo en el loader:** las filas ya escritas (y las de cualquier copia futura del loader
  público) seguirían rotas. Resolver al leer las arregla sin tocar la BD, y la función compartida elimina las
  copias de la regla que divergían.
- **Consecuencias operativas:** el loader en marcha (lanzado desde el checkout principal) sigue escribiendo el
  relleno hasta que se fusione esta rama y se reinicie; eso no afecta a los lectores. `compute_image_hashes
  --only-missing --retry-errors` reintenta primero los 403 reales antiguos (orden `is_main DESC, id`): para las filas
  de hoy conviene `--only-missing` y, después, `--retry-errors` (los 9,004 errores de DNS de hoy).
- **Estado:** implementada en `fix/image-cdn-placeholder` (agente-cdn), pendiente de fusión por el orquestador.
  Evidencia: `docs/evidencia/2026-09-25-image-cdn.md`.

<!-- agente-ranking: D-230 … D-235 (compuerta de valor ranking-v2, orden rank_v2, API/UI, exportación para el tester; rama feat/ranking-v2). Evidencia: docs/evidencia/2026-09-25-ranking-v2.md -->

## D-230 · 2026-09-25 · ranking-v2 como capa aparte: columnas nuevas, `--ranking` y `--ranking-only`; v1 intacto
- **Contexto:** H-214, H-260: la lista de ganadores está dominada por artículos triviales; hay que cambiarlo sin tocar
  la definición de saturación ni los builds ya publicados.
- **Decisión:** migración `0024_winner_ranking_v2` con `winners_v2.is_deliverable`, `winner_score_v2`, `rank_v2`,
  `ranking_version` y `ranking_breakdown` (nulas) e índice parcial `(build_version, rank_v2) WHERE is_deliverable`.
  `RANKINGS` en `services/winners_v2/ranking.py`: `ranking-v1` (el comportamiento actual, defecto) y `ranking-v2`.
  `score_winners_v2 --ranking ranking-v2` puntúa como siempre y además escribe las cinco columnas; con `ranking-v1` una
  repuntuación las deja en `NULL` (describirían otra puntuación). `--ranking-only` no repuntúa: lee `is_candidate` y
  `p_low_saturation` guardados y escribe solo las cinco columnas (ni `updated_at`). La explicación de la compuerta va en
  `ranking_breakdown` y no en `breakdown`, para no reescribir el `breakdown` de un build publicado.
- **Alternativas descartadas:** cambiar `winner_score` (rompe la reproducibilidad de los builds anteriores y mezcla
  saturación con valor); guardar la compuerta en `breakdown` (obliga a reescribir una columna v1).
- **Evidencia:** huella md5 de las columnas v1 de `cv2.3` idéntica antes y después ([evidencia §3](../evidencia/2026-09-25-ranking-v2.md));
  `tests/test_winners_v2_ranking.py::test_ranking_only_touches_only_the_new_columns`.
- **Estado:** propuesta (implementada en `feat/ranking-v2`; migración aplicada en `mse_dev`; columnas escritas solo en `cv2.3`).

## D-231 · 2026-09-25 · Compuerta de valor: `PRODUCT`, precio ≥ 17,000, margen ≥ 0.20 con sugerido plausible, stock > 0, foto válida
- **Decisión:** un candidato es entregable si ninguna regla lo excluye y se guardan todas las que fallan:
  listado representativo `PRODUCT`; precio del proveedor (mediana de los listados vendibles) ≥ 17,000 COP (p20 de los
  candidatos de `cv2.3`); margen relativo (`margin_est`) ≥ 0.20 (= sugerido 1.25 × venta, p25 del catálogo) y, si no hay
  sugerido plausible, `margen_desconocido`; stock total > 0; título con ≥ 2 palabras informativas (D-232); alguna foto
  resoluble cuyas descargas de hoy no fallaron todas (H-266).
- **Evidencia:** H-261, H-262, H-266; sensibilidad en el [informe §4.1](../evidencia/ranking-v2/informe-cv2.3.md).
- **Estado:** propuesta.

## D-232 · 2026-09-25 · Título genérico = ≤ 1 palabra informativa (el encargo decía ≤ 2)
- **Contexto:** H-262. Con ≤ 2 salen 1,551 entregables más, en su mayoría productos concretos; los triviales de dos
  palabras ya los excluye el precio.
- **Decisión:** `generic_title_max_tokens = 1`, configurable. Palabra informativa: ≥ 3 caracteres, ≥ 2 letras, fuera de
  `ranking.UNINFORMATIVE` (palabras funcionales, unidades, marketing), sin repetir.
- **Estado:** propuesta; el orquestador puede volver a 2 cambiando un número.

## D-233 · 2026-09-25 · Orden `winner_score_v2` lexicográfico: banda de riesgo > margen acotado > señales > margen
- **Decisión:** `winner_score_v2 = banda + cubeta_margen/10 + señales/100 + fracción_margen/10⁴`;
  banda 5…1 = lfdr ≤ 0.01/0.02/0.05/0.10/0.20; margen acotado = mediana de `min(sugerido, 3.2 × venta) − venta` (3.2 = p95
  del catálogo) en cubetas que se duplican de 5,000 a 80,000 COP (80,000 = p95 de los candidatos, tope); señales de
  producto establecido (VARIABLE con ≥ 2 variaciones, `user_verified`, ≥ 3 fotos, stock ≥ 100 = mediana); fracción del
  margen dentro del tope. `rank_v2` = 1…M entre los entregables; empates por P(S ≤ 2) y el `product_id` más antiguo
  (solo desempate, registrado en `ranking_breakdown.order.tie_break`). El plan del proveedor no se usa (H-263).
- **Por qué sin pesos:** cada nivel solo cuenta cuando los anteriores empatan y los cortes salen de percentiles medidos;
  no hay constantes que ajustar a ojo. La saturación va primero porque es la regla del dueño.
- **Evidencia:** H-260, H-263, H-267; [winners-v2 §12.3](../winners-v2.md).
- **Estado:** propuesta.

## D-234 · 2026-09-25 · Contrato de API y UI de ranking-v2
- **Decisión:** `/api/v2/winners/?deliverable=1|0` (otro valor → 400) y `ordering=rank_v2|score_v2` (nulos al final);
  tarjetas con `is_deliverable`, `winner_score_v2`, `rank_v2`, `ranking_version`, `gate_failed`; `meta.ranking_version`;
  `winner_detail.ranking` = `{version, is_deliverable, winner_score_v2, rank_v2, breakdown}`; `winner` mini con
  `is_deliverable` y `rank_v2`. UI: casilla «entregables» (cambia al orden `rank_v2`), orden «Ranking v2 (valor)», chips
  «entregable · v2 #N» y «excluido: <reglas>».
- **Evidencia:** `tests/test_api_v2.py::WinnersV2Tests::test_ranking_v2_fields_filter_and_ordering`; `vite build` y `npm test`.
- **Estado:** propuesta (implementada).

## D-235 · 2026-09-25 · Exportación para el dropshipper tester
- **Decisión:** `scripts/export_winners_for_tester.py --build <b> --top N [--deliverable-only] --out <dir>` escribe
  `ganadores.csv` (UTF-8 con BOM), `ganadores.md` y `hoja-de-etiquetado.md` (10 instrucciones: `ganador` / `no ganador`
  / `duda` + por qué). Con `--deliverable-only`, los entregables por `rank_v2`; sin él, todos los candidatos por
  `winner_score_v2`, con los excluidos marcados (grupo de control). Si el build no tiene las columnas escritas, se calculan
  en memoria y el encabezado lo dice. Sin datos personales de terceros: solo el título (con correos y series de ≥ 7
  dígitos enmascarados), precios, conteos de proveedores y cuentas, foto y enlace a Dropi
  (`https://app.dropi.co/dashboard/product-details/<product_id>/<slug>`).
- **Evidencia:** [tester/cv2.3/](../evidencia/tester/cv2.3/ganadores.md) (prueba; `cv2.3` no se entrega, H-214); 100/100 fotos
  con `HEAD` 200.
- **Estado:** propuesta (implementada).

## D-185 · 2026-09-25 · Se adopta `ranking-v2` (compuerta de valor + orden lexicográfico) para la lista entregable; `is_candidate` y la saturación no cambian
- **Contexto:** H-214 (los primeros candidatos de `cv2.3` son listados únicos y triviales) y el informe del agente-ranking (`docs/evidencia/2026-09-25-ranking-v2.md`, D-230…D-235, H-260…H-267): el orden v1 lo decide el término de margen relativo porque P(S ≤ 2) está en su techo para miles de candidatos, y eso premia artículos baratos con sugeridos inflados (top-50 v1: precio mediano 7,250 COP, sugerido/venta 7.1×).
- **Decisión:** se adoptan D-230…D-235 como vigentes: compuerta (`is_deliverable`: precio ≥ 17,000 COP, margen relativo ≥ 0.20 con sugerido plausible ≤ 3.2× venta, stock > 0 en algún listado, título con ≥ 2 palabras informativas, foto válida, `listing_kind = PRODUCT`) y orden v2 (banda de riesgo 1 − P(S ≤ 2) → margen absoluto acotado → señales de producto establecido → margen → antigüedad). `score_winners_v2 --ranking ranking-v2` en todos los builds nuevos; la lista para el tester sale de `scripts/export_winners_for_tester.py --deliverable-only`. Pendiente (H-264): marcar réplicas de marca y artículos para adultos en la exportación para que el tester los juzgue con ese contexto; no se filtran todavía.
- **Estado:** vigente. Fusionado en `desarrollo` (`331955f`). Migración 0024 aplicada en `mse_dev`.

<!-- agente-refresco: D-240 … D-249 (refresco del pipeline, build cv2.5). Evidencia: docs/evidencia/2026-09-25-refresco-cv2.5.md -->

## D-240 · 2026-09-25 · `build_clusters_v2 --created-before`: el build se hace sobre una foto fija del catálogo
- **Contexto:** H-271. El loader carga ≈ 10,000–14,000 productos por hora mientras corre la cadena de refresco; lo que llega después de los embeddings y los pares entra al build como clústeres de un listado sin verificar.
- **Decisión:** opción `--created-before <ISO con zona>` en `build_clusters_v2`: el universo son los listados activos vendibles con `products.created_at <= corte`; el resumen la guarda en `options.created_before`; una fecha sin zona es error (el `TIME_ZONE` del proyecto es UTC). El corte de `cv2.5` es la hora de la última línea «No hay pendientes» del vectorizador. Sin la opción, nada cambia.
- **Alternativas descartadas:** pausar el loader (proceso de otro actor; la pasada `deep` sigue escribiendo `jsonl`); filtrar por «tiene embedding» (dejaría fuera productos sin foto válida que sí se procesaron).
- **Evidencia:** H-271; `tests/test_cluster_v2_created_before.py` (3 tests; 20 en verde con `tests/test_cluster_v2_db.py`).
- **Estado:** propuesta, implementada en `fix/refresco-corte-catalogo` (`faa163f`, worktree `../mse-wt-refresco`), sin fusionar.

## D-241 · 2026-09-25 · El build de pares del refresco conserva el nombre `rv2.1`
- **Contexto:** el encargo pedía un build de pares `rv2.2`; `build_candidate_pairs` no tiene opción de versión (H-272).
- **Decisión:** se respeta el mecanismo existente: el rebuild escribe `rv2.1` y `ps2` se puntúa con `--pairs-build rv2.1`. La procedencia de `ps2` se comprueba con `scored_at` posterior a `candidate_pairs.created_at` y con el número de filas. Añadir `--build-version` a `build_candidate_pairs` (y cambiar los defectos de `score_candidate_pairs`, `train_pair_scorer` y los scripts de calibración) queda como propuesta para otra rama.
- **Estado:** propuesta (así se ejecuta este refresco; la adopta o no el orquestador).

## D-242 · 2026-09-25 · (propuesta) Relanzar el vectorizador en la GPU con el venv de DropTools
- **Contexto:** H-270. El `py` global no tiene CUDA; el venv de DropTools sí (`torch 2.12.0.dev+cu128`) y puede ejecutar el vectorizador de MSE.
- **Propuesta:** detener el vectorizador en CPU y relanzarlo desde la raíz de MSE con `C:/Users/guerr/Documents/DropTools/venv/Scripts/python.exe manage.py unified_product_winner --stage vectorizer --skip-checks`, con `VECTORIZER_TEXT_PER_CYCLE=0` (el pase de texto v1 necesita `sentence_transformers`) y `VECTORIZER_COMPILE=false`, añadiendo al mismo log. En GPU la versión es `fp16`, la de los 19,362 embeddings existentes. Probar antes con `--one-cycle`. La alternativa duradera es instalar un `torch` con CUDA en el `py` global (decisión del dueño: cambia el entorno de todos los procesos).
- **Por qué no se ejecutó:** el clasificador de permisos denegó al agente detener el proceso del orquestador (12:24).
- **Estado:** propuesta; la decide el orquestador o el dueño.

## D-243 · 2026-09-25 · `cv2.5` es una foto con corte T = 15:00 y juez solo caché (decisión del orquestador, registrada por el agente-refresco)
- **Contexto:** H-275. La línea «No hay pendientes» del vectorizador no iba a llegar hoy (loader ≈ 15,000 productos/h, vectorizador ≈ 16,000–18,500/h) y la GPU seguía ocupada por SigLIP.
- **Decisión (orquestador, mensajes de las 14:57, 15:30 y 18:58):** corte T = 2026-09-25T15:00:00-05:00 con `build_clusters_v2 --created-before`; esperar a que no quedaran productos anteriores a T sin embedding `fp16-v1`, con plazo final a las 19:30 (quedaban 1,534); `--judge-cache-only` en `cv2.5` (el juez en vivo irá en un build posterior esta noche); resto de opciones como D-183 (`bands-v2vt`, `ps2`, `sg-v1`) y `ranking-v2`.
- **Estado:** aplicada en `cv2.5`.

## D-244 · 2026-09-25 · Se publica `cv2.5`
- **Contexto:** criterios del encargo: tests de API en verde, ganadores puntuados con `is_deliverable`, cifras sin absurdos.
- **Decisión:** publicar (`publish_build --build cv2.5`, 21:43). `tests/test_api_v2.py` 64 en verde; 51,298 candidatos y 24,791 entregables; 79.2 % de clústeres de un listado (85.3 % en `cv2.3`); `UNVERIFIED` 1,915 (2,701 en `cv2.3`); verificación SQL sin discrepancias. `cv2.3` (π ≈ 0.11, H-214) queda despublicado.
- **Límites que viajan con él:** sin juez en vivo (842,129 GRAY), foto con corte T, ≈ 6,700 listados solo texto (H-275), réplicas de marca sin marcar (H-264).
- **Evidencia (enlace añadido por el orquestador, D-187 (3)):** H-277 y `docs/evidencia/2026-09-25-refresco-cv2.5.md` §«Por qué publiqué», `docs/evidencia/refresco/`.
- **Estado:** vigente (operativa); el orquestador puede publicar el build con juez que lo sustituya.

## D-245 · 2026-09-25 · `build_candidate_pairs --chunk 1024` en el refresco
- **Contexto:** H-274: memoria comprometida al límite con el vectorizador y Docker en marcha.
- **Decisión:** bloques de 1,024 filas en el kNN (defecto 2,048; runbook §6). No cambia los pares, solo el pico de memoria de cada bloque (≈ 0.6 GB en vez de ≈ 1.2 GB con 145k productos). k y umbrales, los de siempre.
- **Evidencia (enlace añadido por el orquestador, D-187 (3)):** memoria por paso en `docs/evidencia/refresco/` (curva y picos medidos por el agente-refresco); la cifra «0.6 GB / 1.2 GB» se mantiene como estimación del agente hasta repetir la medición.
- **Estado:** aplicada en el refresco.

## D-246 · 2026-09-25 · (propuesta) Calcular `visual_max_img` y `phash_min_hamming` dentro de `build_candidate_pairs`
- **Contexto:** H-276: el enriquecimiento tarda 68 min a 145k productos por dos `UPDATE` de 7 millones de filas, y duplica el tamaño de la tabla.
- **Propuesta:** calcular ambas columnas en memoria antes del `COPY` (el cálculo de `visual_max_img` tarda 12 s) y dejar `enrich_candidate_pairs` para rellenar huecos; y, aparte, `--build-version` en `build_candidate_pairs` (D-241) y `--pair-scores-version` en `supplier_identity_report.py` (H-278).
- **Estado:** propuesta; sin implementar.

## D-186 · 2026-09-25 · Plan de la segunda noche autónoma (25→26 de septiembre)
- **Contexto:** instrucción del dueño a las 21:45: trabajar toda la noche sin preguntas, seguir scrapeando, investigar literatura con citas, encontrar los «pasos que faltan entre el clasificador y el clusterizador», probar alternativas en ramas y quedarse solo con las que mejoren la evidencia, documentar para otras sesiones (`.claude/`), y tener el informe de la mañana listo pero entregarlo solo cuando lo pida. Recursos: GPU RTX 4060 8 GB, Ollama (gemma3:4b, qwen3:8b, qwen2.5vl:7b), 15.6 GB de RAM (limitante: la VM de Docker retiene ≈ 12 GB tras los builds).
- **Decisión:**
  1. **Datos:** al terminar la pasada `deep` (≈ 23:00) se lanza una **segunda pasada completa desde 0** para recuperar el ≈ 20 % de ítems que el orden aleatorio deja fuera (H-217); el loader dedupe por `product_id`, así que las repeticiones no inflan proveedores. Loader y vectorizador (ciclos de 90 min por H-218) siguen toda la noche.
  2. **GPU por ventanas:** vectorizador hasta que alcance la cola; después benchmark del juez sobre las 600 etiquetas (modelos y prompts alternativos), juez sobre la cola GRAY de candidatos, conceptos solo para productos de clústeres candidatos, y build final de la mañana (≈ 06:00) con todo lo anterior.
  3. **Investigación y arquitectura en paralelo:** agente-investigacion (revisión bibliográfica con citas, `docs/research/05`), agente-arquitectura (auditoría 2 con datos de `cv2.5`, pasos faltantes y plan de experimentos), agente-skills (`.claude/` con skills, agentes y handoff). Sus propuestas se ejecutan en ramas `exp/*`; solo se fusiona lo que mejore las métricas sobre las etiquetas o la calidad de los candidatos.
  4. **Etiquetado continuo:** lotes `b03+` sobre la cola `winners` de `cv2.5`; reentrenar `ps3` con ≥ 1,000 etiquetas; control de calidad del orquestador por lote (D-182).
  5. **Gobernanza:** un revisor de bitácora (modelo Sonnet) cada ≈ 2 h que busque contradicciones, duplicados, decisiones sin evidencia y cosas ya intentadas; sus notas van a `docs/evidencia/revisiones-bitacora/`.
  6. **Informe de la mañana:** `docs/bitacora/informe-dia-2026-09-25.md` (se actualiza en cada hito) + una página HTML resumen; se entrega solo a petición del dueño.
- **Estado:** vigente.

<!-- agente-ingenieria: D-290 … D-299 (refresco 2: enriquecimiento en el build de pares, --build-version, kNN en hilos, informes con el scorer del build, vectorizador; rama fix/refresco-2). Evidencia: docs/evidencia/2026-09-26-ingenieria-refresco-2.md -->

## D-290 · 2026-09-25 · (propuesta) `build_candidate_pairs` enriquece en memoria antes del `COPY` (implementa D-246)
- **Contexto:** H-276: `enrich_candidate_pairs` tardó 68 min a 8.1 M pares por dos `UPDATE` masivos y dobló la tabla.
- **Decisión propuesta:** el build calcula `visual_max_img` y el `phash_min_hamming` que falta con las mismas funciones
  del enriquecimiento y los escribe en el `COPY` (por defecto; `--no-enrich` conserva el camino anterior).
  `enrich_candidate_pairs` queda para builds con `--no-enrich` o anteriores y para rellenar lo que llegue después.
- **Evidencia:** H-320 (0 discrepancias en 417,405 pares; 10.5 s frente a 35.9 s en tablas temporales sin WAL).
- **Estado:** propuesta (rama `fix/refresco-2`); vigente si el orquestador la fusiona.

## D-291 · 2026-09-25 · (propuesta) El próximo rebuild de pares se llama `rv2.2` (`--build-version`)
- **Contexto:** D-241 / H-272: todos los rebuilds se llamaban `rv2.1` y la procedencia de `pair_scores` no los distinguía.
- **Decisión propuesta:** `build_candidate_pairs --build-version rv2.2` en el próximo refresco y `score_candidate_pairs
  --pairs-build rv2.2`; un nombre nuevo por rebuild desde entonces. El defecto sigue siendo `rv2.1` para no romper
  nada (`train_pair_scorer --pairs-build` también).
- **Estado:** propuesta.

## D-292 · 2026-09-25 · (propuesta) kNN y pHash por bloques de filas en hilos (`MSE_RETRIEVAL_THREADS`)
- **Contexto:** H-321: el `argpartition` de filas enteras en un núcleo era 2/3 del tiempo del kNN; a 240k el cálculo
  de pares solo, con el código anterior, rondaba 1 h.
- **Decisión propuesta:** bloques de 64 filas en `min(8, CPUs)` hilos (`MSE_RETRIEVAL_THREADS=1` vuelve al camino
  secuencial); el pHash filtra propietarios solo sobre los aciertos. Resultado idéntico. `--chunk 1024` sigue
  siendo el recomendado; `--chunk 512` si el vectorizador está en marcha.
- **Estado:** propuesta.

## D-293 · 2026-09-25 · (propuesta) Los informes usan el scorer y los umbrales del build (H-278)
- **Decisión propuesta:** `supplier_identity_report.py` (`--pair-scores-version`) y `label_agreement_report.py`
  (`--scorer-version`, `--scorer-accept`, `--scorer-reject`) resuelven el scorer desde `build_registry`
  (`services/build_scorer.py`) y dicen de dónde salió; `build_clusters_v2` registra `scorer_config`.
- **Evidencia:** H-327.
- **Estado:** propuesta.

## D-294 · 2026-09-25 · (propuesta) Vectorizador: un solo event loop, `gc`/`empty_cache` por ciclo y `--max-cycles` en un bucle externo
- **Contexto:** H-218, H-324, H-328.
- **Decisión propuesta:** operar el daemon con el código de `fix/refresco-2` en un bucle externo con
  `--max-cycles 600` (≈ 1–1.5 h) en vez de `timeout 5400` (que mata a mitad de ciclo); vigilar la memoria privada que
  ahora trae cada línea del log. Modo de operación en el runbook §3.1.
- **Estado:** propuesta.

## D-295 · 2026-09-25 · (propuesta) Con un corte T, el vectorizador corre con `--prefer-created-before T`
- **Contexto:** H-275: la espera del corte de `cv2.5` duró 4.5 h porque los pendientes anteriores y posteriores a T se
  entremezclaban por `product_id`.
- **Decisión propuesta:** al fijar T (D-240/D-243), relanzar el vectorizador con `--prefer-created-before T` (o
  `VECTORIZER_PREFER_BEFORE`): atiende primero lo anterior a T y completa cada ciclo con lo demás (H-325).
<!-- agente-arquitectura: D-280 … D-289 (auditoría 2 del pipeline con datos de cv2.5; todas propuestas). Evidencia: docs/evidencia/2026-09-25-auditoria-pipeline-2.md -->

## D-280 · 2026-09-25 · (propuesta) Paso «contexto de vecindario» (`product_context`, `ctx-v1`) entre la recuperación y las bandas
- **Contexto:** pregunta del dueño («entre el clasificador y el clusterizador faltan pasos»). El mismo coseno significa cosas distintas según el vecindario (H-311, H-312: rango mutuo 1 → 84 %, vecindario denso → 30 %); el concepto no entra al emparejamiento y está fragmentado (H-310, H-313); el dominio sí se deduce de los vecinos (80–86 %).
- **Propuesta:** tabla `product_context` (una fila por listado; `build_product_context`, CPU) con `r10_visual`, `r10_bge`, `n_nb_085`, `n_nb_090`, k-ocurrencia, `top_nb` y `dominio_ctx` / `tipo_ctx` por voto 2-de-3 de vecinos ≥ 0.85 con ficha LLM, sobre un vocabulario **grueso** de tipos (canonizar los 5,191 `tipo_objeto`); por par, en `enrich_candidate_pairs`: `mutual_rank`, `gap`, `csls`, `snn`, `same_sup_close`, `same_dominio_ctx`. Uso: features `psf-v2` (junto a D-251), prioridad de la cola del verificador (D-253) y una regla «sobresale del fondo» (visual ≥ 0.85 y gap ≥ 0.15: 31/33 en las etiquetas; o rango mutuo 1: 31/37) que solo adelanta el par en la cola, no lo acepta. **No** como bloqueo.
- **Validación:** AUC en `b03` entrenando con b01–b02 ≥ 0.85 (hoy `ps2` 0.827, visual 0.797); precisión de ACCEPT ≥ 95 % con recobrado ≥ 50 % en la cola `winners`; `tipo_ctx` ≥ 70 % de acierto con ≥ 50 % de cobertura (LOO). Expectativa honesta: la ganancia fuera de muestra sobre visual + título fue +0.002 (H-312).
- **Estado:** propuesta.

## D-281 · 2026-09-25 · (propuesta) No bloquear por concepto antes del kNN; k adaptativo en el carril visual
- **Contexto:** como bloqueo, el concepto perdería el 41 % de los positivos con ficha (otra clave) y el 9 % (otro dominio) (H-313); la regla de la casa es recobrado primero (H-018). El límite real del kNN es el top-50 fijo: 4.4 % de los listados con visual tiene más de 50 parecidos ≥ 0.90 (H-315).
- **Propuesta:** `build_candidate_pairs --k-visual-adaptive`: si el 50.º vecino de otro proveedor tiene coseno ≥ 0.88, ampliar la lista hasta 200 mientras siga ≥ 0.88; el dominio de `product_context` entra como feature, nunca como filtro.
- **Validación:** positivos etiquetados recuperados (hoy faltan 2/199) con ≤ +25 % de pares; pares GRAY nuevos que tocan candidatos. Correr con el vectorizador parado (H-274).
- **Estado:** propuesta.

## D-282 · 2026-09-25 · (propuesta) Verificar la cabeza de la lista con el anotador Claude antes de cada exportación al tester, buscando también duplicados con otra foto
- **Contexto:** en el top-100 del tester casi no hay vecinos visuales fuertes (4 pares ≥ 0.85, ninguno ≥ 0.90), pero el 29 % de los candidatos auditados en `b03` tenía un duplicado no fusionado y el 53 % de los duplicados perdidos junto a candidatos tiene visual < 0.85 o no tiene foto (H-314); `p_same` los puntúa 0.04–0.31 (H-316, H-243); el juez local no discrimina en esa zona (H-092, H-097).
- **Propuesta:** cola nueva `verif` en `export_review_pairs.py`: para los N primeros entregables por `rank_v2`, sus vecinos pendientes de otra identidad de cualquier banda (≤ 5, por `p_same` × identidades nuevas) y 3–5 vecinos de **texto** de otra identidad sin gemelo visual (bge ≥ 0.80 o palabras informativas iguales). Se anota con el mismo circuito que `b01`–`b03` (protocolo y QC de D-182) y el resultado se refleja en `verification_status` con base `claude`. El juez local calibrado (D-252) queda para el resto de la zona gris cuando su benchmark lo apruebe.
- **Validación:** tasa de candidatos del top-N con ≥ 1 duplicado y con ≥ 3 identidades (Wilson); acuerdo con el veredicto del tester (D-194).
- **Estado:** propuesta.

## D-283 · 2026-09-25 · (propuesta) `PRICE_GAP` consciente de paquetes y errores de un cero; fotos marcador fuera de las reglas de foto y de la compuerta
- **Contexto:** H-317 (1,312 vecinos ≥ 0.90 de candidatos rechazados por `PRICE_GAP`, 27 % con señal de paquete, 149 con cociente ≈ 10; 8 de 13 decididos en la revisión visual son el mismo producto, H-316; ningún par etiquetado de la regla con visual ≥ 0.90). D-215: un paquete de un consumible es VARIANT. 240 entregables con foto marcador.
- **Propuesta:** en `bands.py`, con visual ≥ 0.93, `PRICE_GAP` no se aplica (el par queda GRAY, motivo `GRAY_PACK_PRICE`) si algún título trae cantidad o paquete (`title_signals.quantity`, «docena», «x mayor», «caja», «paq», «N unid») o el cociente de precios está en 10 ± 15 %; el precio se compara por unidad cuando la cantidad es conocida. `PHASH` y `VISUAL_HIGH` no aceptan si alguna foto es marcador (`generic_main_image_products`), y la compuerta `sin_foto` de ranking-v2 incluye los marcadores.
- **Validación:** lote de 100 pares `PRICE_GAP` con visual ≥ 0.90: ≥ 30 % SAME/VARIANT y 0 falsos ACCEPT nuevos (la regla solo manda a GRAY).
- **Estado:** propuesta.

## D-284 · 2026-09-25 · (propuesta) Cierre transitivo controlado: *must-link* solo con aristas de alta precisión, puentes cortados y GRAY como «desconocido»
- **Contexto:** H-318 (70 % de las ACCEPT sin fusionar; componente de 13,612 listados por `VISUAL_TITLE`, 279 sin ella; 2,699 puentes en las 20 mayores). Research 05 P6 propone *correlation clustering* sobre log-odds a medio plazo.
- **Propuesta:** en `clustering_v2`, (1) cierre transitivo solo con `VISUAL_HIGH`, `PHASH` sin marcadores, `TITLE_EXACT` con guardas, `SCORER_ACCEPT` y SAME de humano/Claude/juez, cortando puentes entre grupos densos; (2) average-linkage que excluya de la media los pares GRAY (con un mínimo de evidencia observada) en vez de contarlos 0; `VISUAL_TITLE` como arista débil.
- **Validación:** build de laboratorio `--dry-run --no-labels`: co-agrupación con recobrado ≥ 40 % y precisión ≥ 95 % sobre las etiquetas (hoy 23–33 %); candidatos afectados ≤ 133.
- **Estado:** propuesta; prioridad baja para la lista ≤ 2 (H-318), alta para la pureza y las familias.

## D-285 · 2026-09-25 · (propuesta) Cobertura en la lista entregable: π medido, aviso de borde y cobertura local por proveedores del vecindario
- **Contexto:** H-319 (candidatos 53,057 → 46,093 con π = 0.45 y 0 con π = 0.35; `cv2.5` en π ≈ 0.44); D-254 (captura–recaptura, π por proveedor); H-215 (la búsqueda simple no es censo).
- **Propuesta:** (1) cada build entregable se puntúa con el π̂ de D-254 y su evidencia incluye la curva de `auditoria2_cobertura.py`; (2) no entregar con π̂ < 0.45 sin avisar de que la lista está en el borde de la FDR; (3) verificación externa por **cobertura local**: para los N primeros entregables, recorrer el catálogo completo de las identidades que venden sus vecinos visuales y de texto (`v4/index` con `supplier_id`, H-211), puntuar esos listados contra el candidato y guardar el resultado en `external_probes`; (4) prior por dominio (`dominio_ctx`) en lugar del global.
- **Validación:** proveedores nuevos encontrados por candidato del top-100; candidatos y top-100 con π̂; N̂ estable ± 2 % entre pasadas.
- **Estado:** propuesta; (3) toca DropTools y lo decide el dueño.

## D-286 · 2026-09-25 · (propuesta) Orden de los experimentos de la auditoría 2
- **Propuesta:** X1 verificación Claude del top-200 (D-282) → X2 `PRICE_GAP` con paquetes (D-283) → X3 `psf-v2` con vecindario en la rama `exp/fusion-psf2` (D-280, D-251) → X4 juez calibrado en la primera ventana de GPU (D-252) → X5 π medido tras la pasada (D-285) → X6 cierre controlado (D-284) → X7 k adaptativo (D-281) → X8 tipo por vecindario (D-280). Criterios numéricos y coste en [auditoría 2 §4](../evidencia/2026-09-25-auditoria-pipeline-2.md).
- **Por qué este orden:** X1 y X2 actúan sobre la lista que ve el tester y no usan GPU; el vecindario (X3, X8) mejora poco fuera de muestra (H-312); el grafo pesa poco para ≤ 2 (H-318).
- **Estado:** propuesta; la adopta o no el orquestador.
## D-187 · 2026-09-25 · Encargos de la noche que revisan decisiones anteriores; D-106 queda superada si se adopta D-246
- **Contexto:** revisión de bitácora de las 22:00 (`docs/evidencia/revisiones-bitacora/2026-09-25-2200.md`): el agente-ingenieria (rama `fix/refresco-2`, D-246: calcular `visual_max_img` y `phash` dentro de `build_candidate_pairs`) contradice D-106 («señales caras en un paso aparte», noche anterior) sin citarla; los rangos H-300…H-339 / D-270…D-309 no estaban en el README de `desarrollo`; D-244/D-245 citan cifras sin enlace a evidencia; el disco (15 GB libres) no tenía dueño.
- **Decisión:** (1) D-106 pasa a **superada** en el momento en que se fusione `fix/refresco-2` con la medición de tiempos (motivo: el `UPDATE` de 7.5 M filas del enriquecimiento tardó 68 min en `cv2.5` y sería ≈ 2 h a 240k; la separación en un paso aparte ya no compensa). (2) Los rangos de la noche quedan en el README de `desarrollo`; al fusionar las ramas nocturnas, en `README.md` gana la versión de `desarrollo` (el archivo no es de unión). (3) D-244 y D-245 deben enlazar H-277 y la evidencia de memoria por paso (`docs/evidencia/refresco/`); lo corrige el orquestador al cerrar la noche. (4) Disco: dueño = orquestador; antes del build de la mañana se comprueba `Get-PSDrive C` y, si quedan < 10 GB, no se puntúan versiones adicionales del scorer ni se conservan builds de laboratorio (se borran `cv2.4-lab*` con `build_clusters_v2 --rebuild` o el comando de limpieza que exista).
- **Estado:** vigente.


<!-- agente-investigacion: D-250 … D-259 (propuestas de la revisión bibliográfica 05). Documento: docs/research/05-revision-bibliografica-2026-09-25.md -->

## D-250 · 2026-09-25 · (propuesta) Paso de fusión de evidencia calibrada entre las bandas y el clustering
- **Contexto:** hoy la banda la decide la primera regla que aplica y las demás fuentes (etiquetas, juez, `ps2`) se superponen por precedencia. Las reglas tienen exactitudes muy distintas (`TITLE_EXACT` 65.7 %, `VISUAL_TITLE` 66.7 %, `PHASH` 83.3 %, REJECT ~100 %; H-240, H-242) y `p_same` es subconfiado (H-243). Literatura: Fellegi y Sunter (1969), Dawid y Skene (1979), Snorkel (Ratner et al., 2017), Wu et al. (2023); research 05 §3.1.
- **Propuesta:** un modelo de etiquetas (Dawid–Skene semi-supervisado o logística apilada con CV agrupada) que tome como votos la regla, el logit de `ps2`, el juez y CLAUDE/HUMAN; restricciones de transitividad; calibración sobre las colas `gray` + `random`. Salida: `P(mismo)` por par, bandas por precisión objetivo y pesos log(p/(1−p)) para el clusterizador en lugar de los pisos de D-062.
- **Validación:** experimento E1 de research 05 §4 (recobrado con precisión ≥ 95 % frente a `bands-v2` + `ps2` 96.4 % / 28.4 % y `bands-v2vt` 83.7 % / 37.9 %; ECE).
- **Estado:** propuesta; sin implementar.

## D-251 · 2026-09-25 · (propuesta) Features `psf-v2`: densidad local (CSLS, k-ocurrencia), TF-IDF de títulos, frecuencia de `title_core`, códigos de modelo e imágenes en ráfaga
- **Contexto:** con `psf-v1` no hay umbral que separe los errores de `VISUAL_TITLE` (H-242) y más etiquetas no suben la AUC (H-244). Los títulos plantilla y las fotos genéricas son *hubs* (Radovanović et al., 2010). Literatura: CSLS (Conneau et al., 2018), *burstiness* (Jégou et al., 2009), Sparkly (Paulsen et al., 2023), SoftTFIDF (Cohen et al., 2003); research 05 §3.2.
- **Propuesta:** `csls_visual`, `csls_bge` (K = 10), k-ocurrencia, `title_tfidf_cos` (n-gramas de caracteres 3–5), `title_core_freq`, `model_code_conflict` / `model_code_shared` (hoy son guardas de banda, H-246) y `visual_max_img` sin imágenes que aparecen en muchos productos. Reentrenar como `ps3`.
- **Validación:** E2 (AUC +0.02 en CV agrupada o ≥ 5 de los 20 falsos ACCEPT por debajo de 0.5 sin perder positivos).
- **Estado:** propuesta; sin implementar.

## D-252 · 2026-09-25 · (propuesta) El juez decide con P(SAME) del token, calibrada y comprobada en los dos órdenes; la confianza verbalizada deja de decidir vetos
- **Contexto:** la regla de cluster-v2 §3.5 veta con «DIFFERENT_MODEL y confianza ≥ 0.8», pero esa confianza es verbalizada y no informa (H-020, H-092, H-094; Xiong et al., 2024). Ollama local devuelve logprobs (H-282). Literatura: Kadavath et al. (2022), Zhao et al. (2021), Zheng et al. (2023); research 05 §3.3.
- **Propuesta:** P(SAME) desde `top_logprobs` del token de la decisión; calibración contextual del sesgo del prompt; isotónica frente a las etiquetas; juicio en (A,B) y (B,A) en una muestra y en todo candidato a entregar (si no coinciden, UNSURE). El veto exige P(DIFFERENT) calibrada alta y conflicto concreto.
- **Validación:** E3 (AUC de P(SAME) > AUC de la confianza verbalizada + 0.05; consistencia ≥ 90 %; ECE ≤ 0.10).
- **Estado:** propuesta; sin implementar.

## D-253 · 2026-09-25 · (propuesta) Cola del juez por valor de consulta y deducción transitiva
- **Contexto:** 842,129 pares GRAY en `cv2.5` frente a ≈ 300 juicios por hora (H-067, H-277); el orden por `fused` gasta el presupuesto en pares sin foto (H-066). Complementa D-149. Literatura: García-Soriano et al. (2020), Wang et al. (2013); research 05 §3.3.
- **Propuesta:** pivotes = candidatos entregables por `rank_v2`; se consultan sus vecinos grises con más probabilidad de añadir proveedor. Antes de cada llamada se deducen por transitividad los pares ya resueltos (A=B y B=C ⇒ A=C; A=B y B≠C ⇒ A≠C) y se registra cuántas llamadas se ahorran.
- **Estado:** propuesta; sin implementar.

## D-254 · 2026-09-25 · (propuesta) π medido en los builds entregables y censo del catálogo por proveedor
- **Contexto:** H-280: catálogo ≈ 243,000 productos; `cv2.5` se puntuó con π = 1 y su universo es π ≈ 0.44; una pasada por offset cubre ≈ 63 %. H-078: con π bajo y el prior re-ajustado, los candidatos se desploman. Research 04 §2–3 y research 05 §3.4.
- **Propuesta:** (1) medir π por captura–recaptura en cada pasada (script del anexo de research 05) y pasarlo a `score_winners_v2 --pi` en los builds que se entregan, con la corrida en seco (E5) como informe previo; (2) π por proveedor cuando se capture `total_products` de cada ficha (H-211); (3) después de la segunda pasada de D-186, un recorrido proveedor por proveedor (≈ 24 h) para cerrar el censo, si el dueño autoriza el cambio en DropTools.
- **Estado:** propuesta; cambia de forma drástica la lista entregable, así que lo decide el orquestador o el dueño.

## D-255 · 2026-09-25 · (propuesta) Identidad de proveedor `sg-v2` con un modelo Fellegi–Sunter (Splink)
- **Contexto:** los enlaces por nombre de `sg-v1` son débiles (H-253) y los *hubs* (`app.dropi.co`, bodega 7582) se excluyen a mano (H-248). Literatura: Fellegi y Sunter (1969), Splink (Linacre et al., 2022), SoftTFIDF (Cohen et al., 2003), libphonenumber; research 05 §3.7.
- **Propuesta:** comparaciones por niveles (teléfono E.164, URL, nombre SoftTFIDF, persona, ciudad, bodega) con m/u por EM y ajuste por frecuencia del valor; validar contra los grupos de `sg-v1` por teléfono y revisar a mano los nuevos.
- **Estado:** propuesta; sin implementar.

## D-256 · 2026-09-25 · (propuesta) Inventario privado como columna de la lista del tester antes de usarlo en el ranking
- **Contexto:** H-281 (clústeres con inventario privado 2.3 veces más saturados; ≈ 600 entregables de `cv2.5` lo tienen). No hay otra señal de demanda (H-075). Literatura: Zhu y Liu (2018) y Chevalier y Goolsbee (2003); research 05 §3.9.
- **Propuesta:** añadir «usuarios con inventario privado» y «unidades» a la exportación del tester; confirmar con el dueño qué significa el campo; solo después, una bonificación acotada en ranking-v2. Guardar el stock por pasada para tener Δstock (`product_stock_log`).
- **Estado:** propuesta; sin implementar.

<!-- agente-experimentos: D-310 … D-319 (propuestas para el build de la mañana; rama exp/fusion-psf2). Evidencia: docs/evidencia/2026-09-26-experimentos-fusion-psf2.md -->

## D-310 · 2026-09-26 · (propuesta) El build de la mañana puntúa ganadores con π medido: vendibles del universo / 243,200
- **Contexto:** H-280/H-345 (N̂ ≈ 243,200 estable; π(`cv2.5`) = 0.440, puntuado con π = 1); H-343 (efecto moderado: −5 % de candidatos con π = 0.75; desaparecen los de 2 proveedores; el top-100 se mantiene). D-254.
- **Propuesta:** `score_winners_v2 --pi <n_universo / 243200>` con `n_universo` = listados vendibles del universo del build (resumen de `build_clusters_v2`); ≈ 0.72–0.80 según el corte. Antes, `py scripts/exp/pi_sensitivity_lite.py --build <build> --pis 1.0,<π>` para el informe; después de cada tanda de la segunda pasada, `py scripts/exp/capture_recapture.py` para actualizar N̂.
- **Riesgo:** con π bajo la cabeza cae en la misma banda de lfdr y el orden lo decide el margen (H-343); con π ≥ 0.72 no ocurre (P(S ≤ 2 | k = 1) ≥ 0.98).
- **Estado:** propuesta.

## D-311 · 2026-09-26 · (propuesta) No llevar la fusión de evidencia (D-250) al build; mantener `bands-v2vt + ps2 · psb-v2`
- **Contexto:** H-340: con las fuentes de hoy (regla + `ps2`; el juez sin veredictos sobre etiquetas) la fusión no mejora el recobrado a igual precisión en `winners + intra` (base 94.3 % / 50.8 %; fusión 96 % / 37–39 %; híbridos ≈ `bands-v2 + ps2`).
- **Propuesta:** no adoptar; repetir E1 cuando exista una fuente que separe dentro de `VISUAL_TITLE` (juez con logprobs, E3) y etiquetas en los estratos sin medir (D-314). `services/evidence_fusion.py` y `scripts/exp/fusion_evidence.py` quedan como banco de pruebas.
- **Veredicto del experimento:** repetir con más datos.
- **Estado:** propuesta.

## D-312 · 2026-09-26 · (propuesta) `q` de ganadores recalibrada: `score_winners_v2 --q-logit-shift 1.73` (responde a D-363 (3))
- **Contexto:** H-342 (`ps2` subestima ≈ 3.4× los duplicados pendientes; +1.73 en logit calibra la muestra probabilística, ECE 0.046 → 0.009 fuera de fold), H-332/D-303 (agente-ps3, misma conclusión), D-216.
- **Propuesta:** fusionar `feat(winners)` de esta rama (opción `--q-logit-shift`, config `q_gray_logit_shift`, por par antes de `q_gray_scale`, registrada en `breakdown.params`; defecto 0 = `wv2.3`) y usar 1.73 en el build de la mañana mientras el scorer siga siendo `ps2`. Efecto en `cv2.5` (H-343): 51,298 → 40,533 candidatos (π = 1), 37,648 con π = 0.75. Si se re-ancla el prior del scorer (D-303 (b)), el desplazamiento se vuelve a medir con `scripts/exp/q_recalibration.py`.
- **Estado:** propuesta.

## D-313 · 2026-09-26 · (propuesta) Adoptar la columna `inventario_privado` en la exportación del tester, sin tocar el ranking
- **Contexto:** H-346; D-256 pedía la columna antes de cualquier bonificación.
- **Propuesta:** fusionar `feat(tester)` de esta rama y usarla en la exportación del build de la mañana. Con los veredictos del tester sobre esas filas se decide si entra en `rank_v2`.
- **Veredicto del experimento:** adoptar (informativo).
- **Estado:** propuesta.

## D-314 · 2026-09-26 · (propuesta) Próximo lote de Claude estratificado por regla
- **Contexto:** H-341 (`VISUAL_HIGH` con 2 etiquetas para 37,527 pares, `VISUAL_JACCARD` sin ninguna, `VISUAL_TITLE` 29 para 101,068), H-347 (`LOW_SIGNAL` con visual 0.68–0.78 y título alto esconde duplicados de ganadores), H-344 (`psx1` solo podría ayudar dentro de `VISUAL_TITLE`, sin etiquetas suficientes para saberlo).
- **Propuesta:** 300 pares en orden md5 dentro de cada estrato: 80 `VISUAL_HIGH`, 80 `VISUAL_TITLE`, 60 `LOW_SIGNAL` con visual ≥ 0.68 y MiniLM ≥ 0.72, 40 `PHASH`, 20 `VISUAL_JACCARD`, 20 `GRAY_GENERIC_TITLE`. Con ellos, repetir E1 y E2 (`--train-batches` / `--holdout-batches` ya lo permiten).
- **Estado:** propuesta.

## D-315 · 2026-09-26 · (propuesta) No adoptar `psx1` (`psf-v2`); conservar el código de features como experimento
- **Contexto:** H-344 (ΔAUC −0.002 [−0.015, +0.012]; ganancia solo en `TITLE_EXACT`, ya cubierto por las guardas).
- **Propuesta:** `models/pair_scorer/psx1/` queda registrado (`features_version = psf-v1+psf-v2x`, «no puntuar `pair_scores`»); el cálculo de `psf-v2` (`pair_scorer/features_v2.py`) sirve para la tabla `product_context` de D-280 si se construye.
- **Veredicto del experimento:** no adoptar.
- **Estado:** propuesta.
<!-- agente-skills: D-270 … D-279 (carpeta .claude/; rama docs/claude-skills). Evidencia: docs/evidencia/2026-09-25-claude-skills.md -->

## D-270 · 2026-09-25 · `.claude/` como capa operativa del repositorio; la bitácora sigue siendo la memoria — **propuesta**
- **Contexto:** D-186 (3) encarga documentar para otras sesiones; H-300 y H-301 muestran conocimiento que solo vivía en
  la sesión (scratchpad, memoria, logs).
- **Decisión:** `.claude/` guarda el **cómo**: skills (`.claude/skills/<nombre>/SKILL.md`, con `name` y una
  `description` que dice cuándo usarla; pasos, comandos exactos, comprobaciones, errores conocidos y una sección final
  «qué está verificado / no verificado hoy»), agentes (`.claude/agents/<rol>.md`, briefs base con rango de IDs a pedir al
  orquestador) y el traspaso (`.claude/HANDOFF.md`). El **porqué** y las cifras siguen en `docs/bitacora/` y
  `docs/evidencia/`: las skills citan IDs y archivos en vez de copiar cifras, salvo tiempos medidos con su fuente.
  Quien cambie un flag vigente con una decisión nueva actualiza la skill en la misma rama.
- **Opciones descartadas:** ampliar solo el runbook (Claude Code no lo carga por tarea ni reparte roles); guardar la
  memoria de sesión en el repo (tiene autorizaciones por día y datos de la cuenta).
- **Evidencia:** [evidencia](../evidencia/2026-09-25-claude-skills.md).
- **Estado:** propuesta (la adopta o no el orquestador al fusionar `docs/claude-skills`).

## D-271 · 2026-09-25 · Las herramientas operativas reutilizables se versionan junto a su skill — **propuesta**
- **Contexto:** H-301.
- **Decisión:** los scripts que sirven a más de una sesión viven en `.claude/skills/<skill>/scripts/`, sin credenciales,
  sin rutas de una sesión (resuelven la raíz del checkout y el `.env`) y con su uso en el docstring: `sql_ro.py`,
  `run_step.sh`, `memwatch.ps1`, `foto-bd.sql`, `pendientes-corte.sql`, `resumen-build.sql`, `contact_sheet.py`,
  `merge_parts.py`, `spotcheck_sheets.py`, `bitacora_lint.py`. El scratchpad queda para lo desechable. Los scripts que
  producen tablas de evidencia de una fase siguen en `scripts/` con tests (regla 3 de evidencia).
- **Evidencia:** [evidencia §2](../evidencia/2026-09-25-claude-skills.md) (cada script probado).
- **Estado:** propuesta.

## D-272 · 2026-09-25 · `.claude/HANDOFF.md` se sobreescribe en cada cierre y lo mantiene el orquestador — **propuesta**
- **Contexto:** `estado-actual.md` es la foto del sistema; faltaba un traspaso operativo (procesos vivos y cómo
  reanudarlos, ramas a medias, pendientes del dueño, primeros pasos) que una sesión nueva lea antes que nada.
- **Decisión:** `.claude/HANDOFF.md` con la plantilla de la skill `mse-handoff`; se sobreescribe en cada cierre (no es
  de unión: en un conflicto gana `desarrollo`, como `estado-actual.md` y el README por D-187 (2)); lo escribe el
  orquestador (o quien cierre la sesión) y enlaza a la bitácora para las cifras. La primera versión (22:15) la escribió
  el agente-skills.
- **Evidencia:** [evidencia](../evidencia/2026-09-25-claude-skills.md), `.claude/skills/mse-handoff/`.
- **Estado:** propuesta.

<!-- agente-verif: D-320 … D-329 (cola verif y base de verificación claude, rama feat/verif-queue). Evidencia: docs/evidencia/2026-09-26-verif-queue.md -->

## D-320 · 2026-09-26 · (propuesta) Cola `verif`: la cabeza de la lista de entregables se verifica con todos sus pares pendientes de otra identidad y con vecinos de título sin par visual
- **Contexto:** D-282 (propuesta de la auditoría 2); H-310 (39 % de los candidatos «verificados» sin que nadie mire un par), H-314 (53 % de los duplicados perdidos junto a candidatos con visual < 0.85 o sin foto), H-316/H-317 (paquetes y ceros de más rechazados por `PRICE_GAP` con visual ≥ 0.93).
- **Decisión propuesta:** cola `verif` en `views/v2/verif_queue.py`, servida por la API (`strategy=verif`) y por `export_review_pairs.py --queues verif --top N`. Para los N primeros entregables por `rank_v2`: (a) `verif:top` = todos los pares de `pair_decisions` del build con un listado vendible de otra identidad `sg-v1`, fuera del clúster, que ninguna etiqueta decidió, en cualquier banda (REJECT —de regla o del scorer— solo con visual o título ≥ 0.85); (b) `verif:text` = hasta 5 vecinos de título (kNN exacto sobre `product_title_embeddings`, bge-m3, coseno ≥ 0.80) de otra identidad, sin par visual (visual < 0.85 o desconocido), uno por identidad. Tope 12 por candidato con huecos reservados para (b), 1,600 en total; excluye pares con etiqueta HUMAN/CLAUDE y de otros lotes. Diferencias con D-282: (a) no se limita a 5 pares por candidato (todos los pendientes, para que el candidato pueda quedar VERIFIED) y el orden es banda (no REJECT primero) + `p_same`; (b) solo por embedding de título, sin «palabras informativas iguales».
- **Validación:** lote `b04` sobre `cv2.5` top-100 (evidencia); tras anotarlo, tasa de candidatos del top-100 con ≥ 1 duplicado y con ≥ 3 identidades (Wilson) y acuerdo con el tester (D-194).
- **Estado:** propuesta (agente-verif); vigente solo si el orquestador la adopta.

## D-321 · 2026-09-26 · (propuesta) `wv2.4`: base de verificación `claude`, fuente de cada veredicto y etiquetas superpuestas al build al puntuar
- **Contexto:** D-149 (1) (base `judge`/`scorer`/`mixed`/`none`) no distinguía una etiqueta CLAUDE de un veredicto del juez, y solo contaba pares GRAY; las etiquetas importadas después de un build (el caso de `b03` y del lote `verif`) no llegaban a los ganadores hasta reconstruir los clústeres.
- **Decisión propuesta:** en `score_winners_v2` (`wv2.4`): cada veredicto lleva su fuente (JUDGE / HUMAN / CLAUDE; `band_source` de `pair_decisions`); `label_overlay` (defecto, `--no-label-overlay` para reproducir `wv2.3`) superpone las etiquetas HUMAN > CLAUDE de `pair_labels` a las decisiones del build y añade los pares etiquetados que el build no cargó; `breakdown.verification_basis` ∈ {`judge`, `scorer`, `claude`, `mixed`, `none`} (`claude` = pares de cualquier banda decididos por Claude; `judge` = juez en grises + etiquetas humanas) y `breakdown.n_pairs_claude`; un clúster solo texto cuyos pares externos examinó una etiqueta pasa de UNVERIFIED a VERIFIED. API (`?basis=claude`, `n_pairs_claude`), UI y exportación del tester (`base_verificacion`, «VERIFIED (claude)») la muestran.
- **Validación:** tests con fixtures (`tests/test_winners_v2_claude_basis.py`, `tests/test_api_v2.py`); en datos reales, tras importar `b04`, `score_winners_v2 --build cv2.5 --dry-run` para contar candidatos por `estado:base` (`summary.candidates_by_basis`) antes de escribir.
- **Riesgos:** repuntuar un build publicado cambia su lista; la verificación con Claude es circular respecto a las etiquetas CLAUDE (la prueba externa es el tester).
- **Estado:** propuesta (agente-verif); vigente solo si el orquestador la adopta.

## D-188 · 2026-09-25 · Se adoptan D-290…D-295 (enriquecimiento dentro de `build_candidate_pairs`, `--build-version`, informes con el scorer del build, vectorizador sin fuga con `--max-cycles`, prioridad `--prefer-created-before`); D-106 queda superada
- **Contexto:** informe del agente-ingenieria (`docs/evidencia/2026-09-26-ingenieria-refresco-2.md`, H-320…H-328): 35.9 s → 10.5 s en 417k pares con 0 discrepancias; estimación 189 → 28 min a 240k; fuga del vectorizador = event loop nuevo por ciclo + transportes SSL de descargas abortadas (H-218 explicado); 1,030 tests.
- **Decisión:** vigentes en el build de la mañana: `build_candidate_pairs --rebuild --chunk 1024 --build-version rv2.2` (sin `enrich_candidate_pairs`), `score_candidate_pairs --pairs-build rv2.2`, informes con `--scorer-version` del build, vectorizador con `--max-cycles 600` en bucle externo y `--prefer-created-before` con el corte del build. D-106 pasa a superada (D-187 (1)).
- **Estado:** vigente. Fusionado en `desarrollo`.

## D-189 · 2026-09-25 · Se adoptan D-320 y D-321 (cola `verif` del top y capa de etiquetas en la puntuación de ganadores, `wv2.4`); D-282 de la auditoría 2 queda implementada
- **Contexto:** informe del agente-verif (`docs/evidencia/2026-09-26-verif-queue.md`, H-350…H-352): 44 de los 100 primeros entregables de `cv2.5` no tienen ningún par que revisar (base `none`); 145 candidatos tienen pares etiquetados que el build dejó sin decidir (H-351); la búsqueda exacta de vecinos de título con bge-m3 tarda ≈ 7 min por 100 candidatos (H-352).
- **Decisión:** (1) antes de cada exportación al tester se exporta y anota la cola `verif` de los top-N entregables (hoy `b04`: 362 pares, 56 candidatos); (2) `score_winners_v2` aplica por defecto las etiquetas HUMAN/CLAUDE existentes sobre las decisiones del build (`wv2.4`, `--no-label-overlay` para reproducir builds antiguos) y expone `verification_basis = claude` y `n_pairs_claude`; (3) pendiente: índice vectorial sobre `emb_bge` (migración) cuando haya ventana de BD.
- **Estado:** vigente. Fusionado en `desarrollo` (`8af8487`).

<!-- agente-ps3: D-300 … D-304 (scorer ps3 con las 900 etiquetas CLAUDE, umbrales psb-v3; checkout principal, sin cambios de código). Evidencia: docs/evidencia/2026-09-26-scorer-ps3.md -->

## D-300 · 2026-09-26 · No adoptar `ps3` en el build de la mañana: seguir con `ps2` · `psb-v2` — **propuesta**
- **Contexto:** encargo del orquestador (adoptar `ps3`/`psb-v3` si mejora a `ps2`); D-183 (`ps2` · `psb-v2` vigente); D-188 (el build de la mañana reconstruye los pares como `rv2.2` y re-puntúa el scorer sobre ellos).
- **Decisión (propuesta):** mantener `ps2` · `psb-v2` en el build de la mañana (re-puntuado sobre `rv2.2` según D-188). `ps3` queda registrado en `models/pair_scorer/ps3` (`model_sha1 d6eb808b…`, procedencia en el manifiesto) y **sin puntuar**.
- **Por qué:** `ps3` no mejora a `ps2` en AUC (b03: 0.815 frente a 0.821, IC de la diferencia [−0.043, +0.025]) ni en recobrado a FPR igual (≤ 1 DIFFERENT aceptado en b03: 28 frente a 29 de 104) (H-331); con `psb-v3`, de los 1,251,418 pares que decide el scorer en `cv2.5` dejaría 1,007,558 GRAY en vez de 842,129 y 6,632 ACCEPT en vez de 6,948; no resuelve ninguno de los 41 positivos GRAY de b03 (H-333).
- **Estado:** propuesta.

## D-301 · 2026-09-26 · Bandas `psb-v3` para `ps3`: ACCEPT p ≥ 0.55, REJECT p < 0.015 — **propuesta, condicionada**
- **Contexto:** D-144 (REJECT por FNR ≤ 2 %, ACCEPT por FPR bajo); la escala de `ps3` no es la de `ps2` (π_T 0.0402 frente a 0.0205, H-330), así que `psb-v2` no le sirve.
- **Decisión (propuesta):** si algún día se adopta `ps3`, usar ACCEPT p ≥ 0.55 (fuera de fold: 44/46 correctos, FPR 2/510 = 0.39 %, recobrado 22.3 %) y REJECT p < 0.015 (FNR 3/197 = 1.5 %). Sin cambiar código: `build_clusters_v2 … --scorer-version ps3 --scorer-accept 0.55 --scorer-reject 0.015` (tras `score_candidate_pairs --version ps3`). Los umbrales son ruidosos (un par cambia la decisión) y no se validaron contra todas las etiquetas porque la CV interna está degenerada (H-334).
- **Estado:** propuesta; vigente solo si se adopta `ps3` (D-300 propone no hacerlo).

## D-302 · 2026-09-26 · Partir la componente gigante en la CV interna del scorer antes de reentrenar sobre ≥ 8 M pares — **propuesta**
- **Contexto:** H-334: con los pares de hoy un fold de `train.assign_folds` tiene el 87 % de las etiquetas; la isotónica, `reject_below_fnr` y el `oof.csv` salen de un modelo entrenado con el 13 %.
- **Decisión (propuesta):** en `assign_folds`, si la mayor componente supera 1/`n_folds` de las filas, repartir sus pares por un agrupador más fino (p. ej., el producto de menor id del par, o el proveedor) conservando 0 productos en dos folds para las etiquetas HUMAN/CLAUDE; registrar en el manifiesto los tamaños de fold y avisar si uno supera el 40 %. Cambio de código (para un agente de código); verificar con la CV externa de `docs/evidencia/scorer-ps3/ps3_cv.py --stage cv`.
- **Estado:** propuesta.

## D-303 · 2026-09-26 · La `q` de ganadores necesita un `p_same` anclado en la población vigente — **propuesta**
- **Contexto:** H-332 (`ps2` guardado subestima P(mismo) unas 3.5 veces en la muestra probabilística de hoy; suma de p 192,847 frente a 528,016 de un modelo re-anclado); H-243, D-148, D-216.
- **Decisión (propuesta):** separar el uso del scorer en bandas (discriminación: `ps2` vale) del uso en `q` (calibración: hace falta el prior de la población vigente). Opciones: (a) reentrenar el scorer sobre el build de pares de cada refresco y usarlo como `--pair-scores-version` de ganadores; (b) recalcular π_T en `score_candidate_pairs` sin reentrenar. Medirlo antes en un build de laboratorio (candidatos, VERIFIED/PENDING y lista del tester frente al build publicado). Requiere D-302 si se reentrena.
- **Estado:** propuesta.

## D-304 · 2026-09-26 · Cargar pares con cursor de servidor y calcular features por bloques en la aplicación — **propuesta**
- **Contexto:** H-335 (8 corridas fallidas por memoria con 8.1 M pares; a 240k productos serán ≈ 13–15 M, H-279).
- **Decisión (propuesta):** llevar a `features.load_pair_frame` el cursor de servidor (mismo SQL y orden) y a `build_features` el cálculo por bloques con los rangos pseudo-cruzados una vez; opcionalmente, columnas en disco (`np.memmap`) en `train_pair_scorer` y `score_candidate_pairs`. El script de evidencia (`docs/evidencia/scorer-ps3/ps3_cv.py`, funciones `load_pair_frame_streaming` y `build_features_chunked`) muestra la equivalencia (250,000 filas idénticas) y que así corren con la memoria al límite.
- **Estado:** propuesta.

## D-330 · 2026-09-26 · (propuesta) `bands-v3` (a): `PRICE_GAP` consciente de paquetes; lo rescatado queda GRAY y el scorer no lo acepta
- **Contexto:** D-283 y H-317 (8 de 13 `PRICE_GAP` decididos de la revisión visual eran el mismo producto en paquete o con un cero de más; ninguna etiqueta de la regla con visual ≥ 0.90). En las 900 etiquetas no hay ningún `PRICE_GAP` con visual ≥ 0.93 (H-360): el rescate solo se puede medir en la revisión visual y en la población. `ps2` aceptaría (p ≥ 0.5) 20 de los rescatados de `cv2.5`, entre ellos perfumes originales frente a réplicas y zapateros distintos (H-362).
- **Decisión (propuesta):** `BANDS_V3` = `BANDS_V2VT` + `price_gap_pack_aware`: un par con cociente de precios < 0.25 y `title_core` distinto **no** se rechaza (queda GRAY, motivo `GRAY_PACK_PRICE`) si la foto es la misma (`visual_cos ≥ pack_visual_min` 0.93 o `phash_min_hamming ≤ pack_phash_max` 2, nunca a través de una foto marcador, D-331) **y** algún título crudo vende paquete o cantidad (`bands.pack_signal`: «x5», «x 10», «x200und», «docena», «pack», «paquete», «set de», «caja de 12 / caja x / caja de sachets», «12 unidades», «3 pares», «al por mayor», «mayoreo»…; no cuentan medidas «30 x 40», «x 30 cm», «X 100 ML», ni números con cero delante «01 Caja») **o** el cociente inverso está en `pack_price_ratio_band` [8, 12] (un cero de más). `pack_price_blocks_scorer`: el scorer no acepta esos pares (sí puede rechazarlos, p < 0.005): son duplicados pendientes con q = `p_same` para ganadores y pares para el juez / la cola de verificación. No se implementó el precio por unidad de D-283 (la cantidad del título no es fiable: «x 60 cápsulas», «x 200 ml»).
- **Opciones descartadas:** dejar que el scorer acepte (84 % en la revisión a ojo de los 22 con p ≥ 0.5, H-362); rescatar con visual ≥ 0.90 (la banda 0.90–0.93 es el mismo producto el 45 % de las veces, H-311).
- **Evidencia:** [evidencia](../evidencia/2026-09-26-bands-v3.md) §3–§5; `tests/test_bands_v3.py` (los 8 pares de paquete de la auditoría pasan a GRAY; los 5 DIFFERENT siguen en `PRICE_GAP`).
- **Estado:** propuesta (la adopta o no el orquestador; ver D-333).

## D-331 · 2026-09-26 · (propuesta) `bands-v3` (b): con una foto principal marcador, `PHASH` y `VISUAL_HIGH` no aceptan y el scorer tampoco
- **Contexto:** H-317 (fotos «PRODUCTO PRIVADO», «imagen no disponible», logos fabrican vecinos ≥ 0.95 y aristas `PHASH` falsas); H-150/H-152 (la cola de revisión ya filtra la foto principal genérica). En `cv2.5` el 93 % de las aristas `PHASH`/`VISUAL_HIGH` con marcador lo tienen en los dos lados y la muestra de las de un lado también es banner contra banner (H-363).
- **Decisión (propuesta):** `placeholder_photo_guard: ["PHASH", "VISUAL_HIGH"]`: esas reglas no aceptan si una de las dos fotos principales es marcador; el par queda GRAY (`GRAY_PLACEHOLDER_PHOTO`); `placeholder_photo_blocks_scorer`: el scorer (cuya primera feature es el coseno visual) no lo acepta, sí puede rechazarlo. Las reglas con evidencia de texto (`TITLE_EXACT`, `VISUAL_TITLE`, `VISUAL_JACCARD`, `TEXT_ONLY`) siguen igual (la lista es configurable). La marca sale de `image_duplicates.placeholder_main_images(small_files=False)` en `data.attach_placeholder_images` (≈ 10 s sobre el catálogo): nombre de archivo con palabra fuerte («privado», «no disponible», «sin imagen», «placeholder») o débil sola («logo.jpg», «Shopify-Logo.png»), logo reutilizado como foto principal de ≥ 2 listados, pHash plano, 3 pHash conocidos vistos a ojo (Corato, «imagen no disponible»), pHash exacto en ≥ 6 productos con títulos incoherentes; sin la regla < 3 KB de la cola de revisión (miniaturas reales) y sin fiarse del hash si la misma URL tiene otro pHash en la galería (H-361, H-365).
- **Evidencia:** [evidencia](../evidencia/2026-09-26-bands-v3.md) §2, §5.2; `tests/test_bands_v3.py`, `tests/test_placeholder_photos.py`.
- **Estado:** propuesta.

## D-332 · 2026-09-26 · (propuesta) `ranking-v2m`: la compuerta `sin_foto` también excluye las fotos marcador
- **Contexto:** H-317: 240 entregables de `cv2.5` con foto principal genérica (regla H-152); la compuerta de ranking-v2 no los ve.
- **Decisión (propuesta):** `RANKINGS["ranking-v2m"]` = ranking-v2 con `gate.exclude_placeholder_photo`: un listado cuya foto principal es marcador (misma detección que D-331) no cuenta como foto; si todos los listados con URL la tienen, `photo_status = placeholder` y el candidato falla `sin_foto`; si otro listado del clúster tiene foto válida, pasa y se muestra esa. `ranking_breakdown.gate.values.photo_placeholders` cuenta los listados con marcador y el resumen del comando trae `photo_placeholder` (candidatos con algún listado marcador, candidatos con todos). `ranking-v2` no cambia (sus filas escritas siguen significando lo mismo); `--ranking ranking-v2m` lo activa.
- **Evidencia:** [evidencia](../evidencia/2026-09-26-bands-v3.md) §5.3 (H-364).
- **Estado:** propuesta.

## D-333 · 2026-09-26 · (propuesta) Recomendación para el build de la mañana: `--bands bands-v3` con `--ranking ranking-v2m`, tras un `--dry-run`
- **Contexto:** criterio del encargo: 0 falsos ACCEPT nuevos y ≥ 30 % de los pares de paquete rescatados a GRAY. Medido: 0 falsos ACCEPT nuevos en las 900 etiquetas y por construcción en la población (bands-v3 solo quita ACCEPT o cambia REJECT por GRAY, y el scorer no acepta lo rescatado ni lo marcado); 8/8 pares de paquete de la auditoría a GRAY (H-360, H-362). El efecto sobre la lista es pequeño y va en la dirección segura (H-362…H-364).
- **Decisión (propuesta):** adoptar `bands-v3` y `ranking-v2m` juntos en el build de la mañana (`build_clusters_v2 … --bands bands-v3`, `score_winners_v2 … --ranking ranking-v2m`), después de un `build_clusters_v2 --bands bands-v3 --dry-run` que confirme el bloque `bands_v3` del resumen (marcadores, pares rescatados) frente a esta evidencia. Juntas porque la guarda de marcador puede partir clústeres saturados unidos por banners y dejar candidatos nuevos cuya única foto es el banner: ranking-v2m los saca de la lista entregable. Lanzar el lote de etiquetado de D-283 (100 `PRICE_GAP` con visual ≥ 0.90) para medir el rescate con etiquetas.
- **Estado:** propuesta; el orquestador decide.

## D-360 · 2026-09-26 · Se adoptan π medido, `q` recalibrada (+1.73 en logit) e `inventario_privado` para el build de la mañana `cv2.7`
- **Contexto:** informe del agente-experimentos (`docs/evidencia/2026-09-26-experimentos-fusion-psf2.md`, H-340…H-347; D-310, D-312, D-313 propuestas): E1/E2 (fusión de evidencia, `psf-v2`) no mejoran y no se adoptan (D-311, D-315); π medido reduce a 0 los candidatos con 2 proveedores con π ≥ 0.72 (D-310); `ps2` subestima P(mismo) ≈ 3.4–3.5× (H-342, D-312); `inventario_privado` se añade como columna informativa del tester (D-313).
- **Decisión:** se adoptan D-310 (`score_winners_v2 --pi <vendibles del universo / 243,200>`), D-312 (`--q-logit-shift 1.73`) y D-313 (columna `inventario_privado` en la exportación del tester, sin tocar el ranking) para el build de la mañana y los siguientes. Captura–recaptura: catálogo 243,200 ± 1,500; cobertura vista ≈ 65 % en el momento de la fusión.
- **Evidencia:** [experimentos fusión psf2](../evidencia/2026-09-26-experimentos-fusion-psf2.md); `cronologia.md` 01:05 del 26. Cuerpo reescrito el 26 a las 09:05 (revisión de bitácora 3): el original D-191 se perdió al deduplicar (D-364).
- **Estado:** vigente. Fusionado en `desarrollo` (`exp/fusion-psf2`, 1,060 tests). Actor: orquestador.

## D-361 · 2026-09-26 · Se adoptan `bands-v3` y `ranking-v2m` (D-330…D-333) para el build de la mañana `cv2.7`
- **Contexto:** informe del agente-bandas (`docs/evidencia/2026-09-26-bands-v3.md`, H-360…H-365): sobre las 900 etiquetas, `bands-v3` = `bands-v2vt` en precisión (88.9 %) y recobrado (40.2 %) con 0 falsos ACCEPT nuevos; rescata a GRAY 8/8 pares de paquete de la auditoría y 601 `PRICE_GAP` de `cv2.5` (los 20 que `ps2` habría aceptado: 15 mismo producto, 1 distinto, 4 dudosos); las fotos marcador dejan de aceptar 2,050 aristas de banner y `ranking-v2m` saca 204 entregables cuyas fotos son todas marcador (ninguno del top-100). 1,151 tests. Hallazgo aparte H-365: `image_hashes` desalineado con las URL en 4,043 productos (pendiente).
- **Decisión:** `build_clusters_v2 --bands bands-v3` y `score_winners_v2 --ranking ranking-v2m` en `cv2.7` y siguientes; el detector de marcadores corregido (archivo < 3 KB y «logo» ya no bastan) es el único vigente para bandas, ranking y cola de revisión. Pendiente: lote de 100 `PRICE_GAP` anotados (D-283) y corrección de H-365.
- **Estado:** vigente. Fusionado en `desarrollo` (`dbe4b27`).

<!-- agente-refresco-manana: D-340 … D-349 (build de la mañana cv2.7). Evidencia: docs/evidencia/2026-09-26-refresco-cv2.7.md -->

## D-340 · 2026-09-26 · Se publica `cv2.7` (corte 23:45, `bands-v3`, juez en vivo, π 0.6897, `q` +1.73, `ranking-v2m`); `cv2.5` queda `ready` para comparar
- **Contexto:** encargo del orquestador (D-186 (2), D-188, D-189, D-360, D-361, D-363): cadena completa con corte T = 2026-09-25T23:45:00-05:00, publicar si los tests de la API pasan, `is_deliverable` está calculado y las cifras son razonables frente a `cv2.5` (D-244).
- **Decisión:** publicado a las 05:59:25 con `--notes` que registran corte, flags, π y juez. π = 167,740 vendibles del universo / N̂ 243,200 = 0.6897 (la captura–recaptura repetida da N̂ 243,202–243,651; con 243,651 sería 0.6884, diferencia despreciable: no se repuntuó).
- **Por qué:** `tests/test_api_v2.py` 65 passed; 22,711 entregables `ranking-v2m`; 76.5 % de clústeres de un listado (< 79.2 % de `cv2.5`); 0 discrepancias en la verificación SQL del build y en el recuento de ganadores; la subida de `UNVERIFIED` (1,915 → 3,076 candidatos) es proporcional al camino solo texto del universo y no al fallo del corte (H-371); menos candidatos que `cv2.5` con más catálogo, como se esperaba con π < 1 y la `q` recalibrada (H-343).
- **Límites:** 1,840,047 pares siguen GRAY (el juez decidió 346, H-372); informe de identidades sin generar (H-373); la cola `verif` `b05` (292 pares) está exportada pero sin anotar.
- **Estado:** vigente (acción operativa dentro del encargo).

## D-341 · 2026-09-26 · (propuesta) En builds con juez en vivo, descargar el modelo del juez al terminar su fase; el informe de identidades fuera de la cadena a ≥ 160k listados
- **Contexto:** H-374 (el juez retiene 6.8 GB privados del host y la fase siguiente del build sube a 10.9 GB); H-373 (el informe de identidades no termina en 20 min).
- **Propuesta:** (1) lanzar junto a `build_clusters_v2 … --judge-budget-minutes N` un vigilante que, al aparecer `[juez] N pares texto` en el log, llame a `/api/generate` con `keep_alive: 0` para el modelo del juez (así se hizo en `cv2.7`; script en la evidencia §11); mejor aún, que el propio comando lo descargue al salir de la fase (cambio de código, para un agente de código). (2) `supplier_identity_report.py` se corre aparte, con la máquina libre, o se reduce a la muestra de clústeres que cambian entre cuentas e identidades.
- **Estado:** propuesta.

## D-362 · 2026-09-26 · `cv2.7` es el build entregable de la mañana; se adoptan D-340 (publicación) y D-341 (descargar el juez de Ollama al terminar su fase); la lista del tester se repuntúa con `b05`
- **Contexto:** informe del agente-refresco-manana (`docs/evidencia/2026-09-26-refresco-cv2.7.md`, H-370…H-375): cadena de 3 h 22 min; pares `rv2.2` con enriquecimiento dentro en 15 min (11.2 M pares); juez qwen3:8b `pj-v2` juzgó 346 pares en 60 min (10.4 s/par) de una cola de 2.2 M; π = 0.6897; 49,803 candidatos, 22,711 entregables, 0 candidatos de 2 identidades; del top-100 de `cv2.5`, 70 siguen, 21 pasan a PENDING fuera del top, 8 dejan de ser candidatos (5 por las etiquetas de `b04`). Informe de identidades cortado a los 20 min (H-373); `ranking_report.py` no admite `ranking-v2m` (H-375). Disco: 12 GB libres, BD 19 GB.
- **Decisión:** (1) `cv2.7` publicado (D-340); (2) el juez se descarga de Ollama al terminar su fase en todo build (D-341); (3) tras importar `b05` (1,554 etiquetas) se repite `score_winners_v2 --build cv2.7 --pair-scores-version ps2 --ranking ranking-v2m --pi 0.6897 --q-logit-shift 1.73` y se reexporta la lista del tester; (4) el juez de texto a 10 s/par no escala a 2 M de pares GRAY: la verificación de la cabeza sigue siendo la cola `verif` + anotación, y el presupuesto del juez se reserva para candidatos (D-145 (3)); (5) pendientes: `ranking_report --ranking`, informe de identidades por muestras.
- **Estado:** vigente.

## D-363 · 2026-09-26 · `ps3` no se adopta; el build de la mañana usa `ps2` re-puntuado sobre `rv2.2`, y la `q` de ganadores se recalibra (prior desactualizado)
- **Contexto:** informe del agente-ps3 (`docs/evidencia/2026-09-26-scorer-ps3.md`, H-330…H-336, D-300…D-304): con 900 etiquetas `ps3` da AUC 0.815 frente a 0.821 de `ps2` en el lote limpio `b03`; ninguno de los 41 positivos GRAY de candidatos se resolvería con `psb-v3` sin aceptar falsos; `ps2` subestima P(mismo) ≈ 3.5× en los pares de hoy (prior anclado en 0.0205 frente a 0.0402), lo que infla P(S ≤ 2).
- **Decisión:** `ps3` queda registrado con procedencia pero no se puntúa ni se adopta; `ps2` con `psb-v2` sigue vigente; la `q` se corrige con `--q-logit-shift 1.73` (D-360); la validación cruzada de `train_pair_scorer` debe agrupar por componente conexa (D-302) antes de reentrenar. (Esta decisión sustituye a la que se escribió por error con el ID D-190 y se perdió al deduplicar; nota de colisión según el README.)
- **Estado:** vigente.

## D-364 · 2026-09-26 · Nota de colisión de IDs: las decisiones nocturnas del orquestador se numeran D-360…D-369
- El orquestador escribió D-190…D-193 la noche del 25→26 dentro del rango del agente-etiquetas (D-190…D-199, sesión diurna). La revisión de bitácora de las 06:51 lo detectó. Las cuatro decisiones pasan a D-363 (`ps3`), D-360 (experimentos: π, `q`, inventario privado), D-361 (`bands-v3` + `ranking-v2m`) y D-362 (`cv2.7` entregable); las D-190…D-193 originales del agente-etiquetas se conservan. Rango «orquestador-noche» anotado en el README.
<!-- agente-ingenieria-2: D-350 … D-359 (rama fix/ingenieria-2; todas propuestas). Evidencia: docs/evidencia/2026-09-26-ingenieria-2.md -->

## D-350 · 2026-09-26 · (propuesta) Hashes desalineados: corregir con `fix_image_hashes_alignment.py` tras cada pasada y arreglar el loader; borrar las filas huérfanas lo decide el dueño
- **Contexto:** H-365, H-380 (el loader no borra posiciones que ya no están en la galería ni invalida `image_hashes`; 4,626 productos con la foto principal casi seguro con el hash de otra foto; 44,239 filas huérfanas).
- **Decisión propuesta:** (1) el orquestador corre `py scripts/fix_image_hashes_alignment.py --apply` (alcance `dup`, ≈ 8,800 filas pendientes, ≈ 8 min) ahora y tras cada pasada del scraper, antes del build; `--scope gallery` no compensa (3.3 % de sus filas cambian). (2) Cambio de código en el loader (otro agente, con test): al hacer el *upsert* de la galería, `ON CONFLICT … DO UPDATE … WHERE product_images.url IS DISTINCT FROM excluded.url RETURNING id` para borrar el `image_hashes` (y los embeddings por imagen, si los hay) de las filas cuya URL cambió, y borrar las posiciones ≥ longitud de la galería. (3) Borrar las 44,239 filas huérfanas que ya existen es un `DELETE` masivo sobre una tabla compartida: pendiente del dueño (como D-184).
- **Estado:** propuesta.

## D-351 · 2026-09-26 · (propuesta) El informe de identidades de cada build se genera por muestra: `--sample 5000 --top 100`
- **Contexto:** H-373 (el build entero no termina en 20 min), H-381 (278 s con la muestra), D-341 (2).
- **Decisión propuesta:** en la cadena de `mse-refresco` §4, `py scripts/supplier_identity_report.py --build cv2.N --sample 5000 --top 100 --out …`. La cabeza (100 primeros entregables) y los clústeres con más cuentas que identidades van en censo; el resto se estima (FDR ponderada) y el informe lo dice. π y `q` salen de `winners_v2.breakdown.params` del build. `load_build(cluster_ids=…, row_cache=…)` y las opciones `compute_p_low_lb` / `smax_k_cap` de `score_build` son para informes; `score_winners_v2` no cambia (defectos).
- **Estado:** propuesta; implementa D-341 (2).

## D-352 · 2026-09-26 · (propuesta) `ranking_report.py` usa el ranking registrado en el build
- **Contexto:** H-375, H-383.
- **Decisión propuesta:** sin `--ranking`, la compuerta es la de `winners_v2.ranking_version` y la cabecera dice cuál y de dónde; `--ranking ranking-v1|ranking-v2|ranking-v2m` la fuerza (`ranking-v1`, sin compuerta, se compara con `ranking-v2`, el uso original del script).
- **Estado:** propuesta.

## D-353 · 2026-09-26 · (propuesta) Lotes estratificados por regla con las colas `rule:<MOTIVO>`; `b06` cubre D-283 y parte de D-314
- **Contexto:** D-314 (lote por regla), D-283 (100 `PRICE_GAP` con la misma foto), H-341, H-347, H-384 (`VISUAL_HIGH` sin ninguna etiqueta).
- **Decisión propuesta:** los lotes para medir la precisión de las reglas salen de `export_review_pairs.py --queues rule:<MOTIVO>,…` (muestra aleatoria con semilla por estrato, población y pares abiertos en el manifiesto para ponderar, `origin = rule:<motivo>`). `b06` = 100 `rule:PRICE_GAP` (misma foto: visual ≥ 0.93 o pHash ≤ 2) + 100 `rule:VISUAL_TITLE` + 100 `rule:LOW_SIGNAL` (visual ≥ 0.68, título ≥ 0.85), exportado sin anotar. El siguiente lote completa D-314: `rule:VISUAL_HIGH` (80), `rule:PHASH` (40), `rule:VISUAL_JACCARD` (20), `rule:GRAY_GENERIC_TITLE` (20).
- **Estado:** propuesta; la cola queda implementada en `views/v2/rule_queue.py` (la API no la ofrece).

## D-370 · 2026-09-26 · Convención de etiquetado: original frente a réplica con la misma foto es DIFFERENT
- **Contexto:** en el lote `b06` dos anotadores decidieron distinto el mismo caso (perfume de marca con foto y caja idénticas, un lado a 4–7× el precio del otro y con «original» en el título o en el nombre del proveedor): uno SAME/VARIANT, otro DIFFERENT (H-391). Sin convención la precisión de `PRICE_GAP` depende del anotador.
- **Decisión:** el par es **DIFFERENT** (confianza media si un título dice «original», «1.1», «réplica» o el proveedor se llama «originales»; baja si solo lo sugieren el precio y la marca), con la razón «original vs réplica» para poder filtrarlos después. Motivo: el comprador no recibe lo mismo y son mercados distintos; para la lista del tester las réplicas de marca se marcan aparte (H-264). Se reetiquetaron 3 pares de la parte 1 de `b06` (362306-1883666, 1653287-2232405, 342906-1876697) antes de importar. El protocolo (`docs/etiquetas-claude.md`, `protocolo-anotador.md`) incorpora la regla.
- **Estado:** vigente. Actor: orquestador.

## D-371 · 2026-09-26 · Antes de `cv2.8`, medir y adoptar `bands-v4` (agente-bandas-2) si mejora a `bands-v3` con las 1,854 etiquetas; `VISUAL_TITLE` no sigue como ACCEPT sin estrechar
- **Contexto:** H-390 (ACCEPT `VISUAL_TITLE` al 43 %), H-391 (`PRICE_GAP` misma foto al 64 %), H-392 (marcadores por proveedor), D-283, D-353, D-361. El scorer solo no basta (48.5 % GRAY).
- **Decisión:** el agente-bandas-2 (rama `feat/bands-v4`, IDs H-400…H-409 / D-380…D-389) busca, con la mitad de los pares para ajustar y la otra para medir, una sub-regla de `VISUAL_TITLE` con precisión ≥ 90 %, alternativas a `PRICE_GAP` misma foto (tokens de paquete/combo y original/réplica, o pasar al scorer), y marcadores por frecuencia; estima el impacto en candidatos con SQL sobre `cv2.7` sin correr la cadena (RAM). El orquestador adopta `bands-v4` para `cv2.8` solo si la precisión medida en la mitad de validación supera a `bands-v3` y el volumen que va al juez cabe en el presupuesto (`--judge-budget-minutes`). Si no hay resultado a tiempo, `cv2.8` sale con `bands-v3` y `VISUAL_TITLE` se degrada a GRAY solo para los pares que tocan candidatos (a decidir con los números del agente).
- **Estado:** vigente, **parcial**: el agente-bandas-2 se detuvo a las 09:22 por petición del dueño con análisis (H-400, H-401) pero sin `BANDS_V4`, tests ni impacto medido; su recomendación y la del orquestador: `cv2.8` con `bands-v3` mientras no se mida. Retomar desde `feat/bands-v4@3b11fdf`. Actor: orquestador.

<!-- agente-bandas-3: D-380 … D-389 (bands-v4 terminado; rama feat/bands-v4). Evidencia: docs/evidencia/2026-09-26-bands-v4.md (parte 2) -->

## D-380 · 2026-09-27 · `bands-v4` (implementada, propuesta): `VISUAL_TITLE` pasa a GRAY y `PRICE_GAP` con la misma foto solo rechaza con palabra de combo o de original/réplica; `bands-v4pg` = solo la segunda parte
- **Contexto:** H-390, H-391, D-371; H-402…H-404. El agente-bandas-2 dejó análisis sin código (H-400, H-401).
- **Decisión (propuesta):** `BANDS_V4` en `clustering_v2/config.py` (`--bands bands-v4`) = `bands-v3` + `visual_title_enabled = False` (motivo `GRAY_VISUAL_TITLE`; el scorer puede aceptar o rechazar) + `price_gap_same_photo_needs_text` (un `PRICE_GAP` con visual ≥ 0.93 o pHash ≤ 2, sin foto marcador, solo es REJECT si un título dice combo/kit/promo/«+» u original/originales/1.1/réplica — `bands.combo_signal`, `replica_signal` —; si no, `GRAY_SAME_PHOTO_PRICE`, después del rescate de paquetes de `bands-v3`) + `same_photo_price_blocks_scorer` (el scorer no acepta esos pares). `BANDS_V4PG` (`--bands bands-v4pg`) = `bands-v3` + solo la parte `PRICE_GAP`. Ninguna regla acepta ni rechaza más que en `bands-v3`; 55 tests nuevos. El defecto del comando sigue siendo `bands-v1`. Sin sub-regla de `VISUAL_TITLE`: ninguna llega a 90 % en validación cruzada (H-402).
- **Medido:** con 2,600 etiquetas, precisión del ACCEPT de las reglas 73.5 % → 91.1 %, del REJECT 96.7 % → 98.8 %, recobrado 55 % → 38 % (H-403); `PRICE_GAP` misma foto 64 % → 97 % dentro de muestra (H-404).
- **Estado:** propuesta. Actor: agente-bandas-3. Rama `feat/bands-v4` (sin fusionar).

## D-381 · 2026-09-27 · Recomendación para `cv2.8`: construirlo con `bands-v4pg`; no apagar `VISUAL_TITLE` hasta verificar los candidatos que crea y recalibrar q en su zona
- **Contexto:** D-371 (adoptar `bands-v4` si supera a `bands-v3` y el volumen del juez cabe en el presupuesto); H-405…H-409.
- **Decisión (propuesta):** (1) `cv2.8` con `--bands bands-v4pg`: `PRICE_GAP` 92.7 % → 99.2 % en las etiquetas, rechazos falsos del mismo producto ≈ 1,840 → ≈ 60 en la población, 97 → 79 candidatos en los clústeres que toca, partición y prior sin cambios, 2,310 pares GRAY más para el juez. (2) `VISUAL_TITLE` sigue aceptando en `cv2.8`: sus fusiones supervivientes son correctas el 67 % [48–81] de las veces (H-407); apagarla pierde ≈ 40,600 fusiones correctas por ≈ 21,500 falsas evitadas y añade ≈ 2,650 candidatos que el modelo evalúa con una q subconfiada (H-409); además, los 177,420 pares nuevos de clase «a» no caben en el presupuesto del juez (≈ 346 pares/h, H-405): la condición de D-371 no se cumple. (3) La degradación a GRAY «solo para los pares que tocan candidatos» (alternativa de D-371) no se recomienda: los 141 candidatos con un par `VISUAL_TITLE` entre clústeres ya lo cuentan como pendiente (q de aceptado sin fusionar 0.387) y la q de GRAY sería parecida (0.34).
- **Estado:** propuesta; la adopción es del orquestador. Actor: agente-bandas-3.

## D-382 · 2026-09-27 · Qué falta para apagar `VISUAL_TITLE` y qué queda fuera de `bands-v4`
- **Decisión (propuesta):** (1) etiquetar la lista `docs/evidencia/bands-v4/verif-nuevos-candidatos-cv2.7.csv` (60 candidatos que solo crea `bands-v4`, 57 pares `VISUAL_TITLE` quitados hacia otra identidad): si ≥ 80 % son DIFFERENT, los candidatos nuevos son reales y se puede adoptar `bands-v4`; (2) recalibrar q en la zona `VISUAL_TITLE` (desplazamiento propio o isotónica con sus 128 etiquetas; hoy q media 0.34 frente a 43 % de positivos) y la `rho` del modelo de ganadores para una partición con menos fusiones, y repetir `scripts/analysis/bands_v4_winners.py`; (3) medir `VISUAL_JACCARD` (heredaría 6,932 pares con 3 etiquetas, H-408) y validar fuera de muestra la regla `PRICE_GAP` (un lote `rule:price_gap` de 60 pares con la misma foto que no sean de b06); (4) las fotos marcador por frecuencia (`services/placeholder_frequency.py`, H-401) quedan como herramienta de análisis, fuera de las bandas, hasta medirlas con etiquetas.
- **Estado:** propuesta. Actor: agente-bandas-3.

## D-390 · 2026-09-27 · Las etiquetas CLAUDE que orquesta esta sesión llevan `labeled_by = claude-opus-5.5`
- **Contexto:** D-182 (3) fija `labeled_by = claude-fable-5.1` porque el criterio es del orquestador; la skill `mse-etiquetado` §2 pide decidir en una decisión nueva si el orquestador es otro modelo. Esta sesión la orquesta Claude Opus 5.5.
- **Decisión:** los lotes anotados desde el 2026-09-27 (empezando por `b08`) se importan con `--labeled-by claude-opus-5.5`. La fuente sigue siendo `CLAUDE` (misma confianza, D-191; misma retirada, D-194). Ningún código filtra por `labeled_by` salvo la idempotencia de `import_labels` (búsqueda en el código a las 22:20). Permite medir más adelante el acuerdo entre orquestadores.
- **Estado:** vigente. Actor: orquestador-noche-27.

## D-391 · 2026-09-27 · Los trabajos de GPU de MSE usan el venv propio `.venv` (CUDA), no el de DropTools
- **Contexto:** orden del dueño del 27 (DropTools se puede leer y usar pero no modificar; antes de su aclaración de las 22:17 el clasificador había denegado leer DropTools); H-270 (el `py` global es solo CPU); H-411 (paridad de embeddings).
- **Decisión:** `.venv` en la raíz de MSE (ignorado por git) con `torch` cu128 + `requirements.txt` + `imagehash`, `sentencepiece`, `protobuf`. El vectorizador y cualquier paso con PyTorch en GPU se lanzan con `.venv/Scripts/python.exe`; las skills `mse-refresco` y `mse-handoff` se actualizan. Ventajas: MSE no depende del entorno de otro proyecto y ahora el venv sí tiene `imagehash` y `sentence_transformers` (el de DropTools no). El scraper sigue en DropTools (se usa sin modificarlo).
- **Estado:** vigente desde las 22:26 (bucle del vectorizador). Actor: orquestador-noche-27.

## D-392 · 2026-09-27 · `cv2.7` no se repuntúa con `b08`: el lote entra en `cv2.8`
- **Contexto:** D-362 (3) pide repuntuar el build tras importar un lote `verif`; H-412 (solo 4 VARIANT que tocan 3 candidatos); RAM (el vectorizador ocupa ≈ 9–10 GB y `score_winners_v2` es un paso pesado).
- **Decisión:** no se repuntúa `cv2.7` esta noche; `b08` (y todo lo que se importe antes) se aplica en `cv2.8`. Motivo: el efecto esperado es de ≤ 3 candidatos y el paso compite por la RAM con el vectorizador y los agentes.
- **Estado:** vigente. Actor: orquestador-noche-27.

<!-- agente-investigacion-3: D-400 … D-409 (rama docs/research-06; todas propuestas). Evidencia: docs/research/06-inventario-privado-baratijas-nombres-2026-09-28.md -->

## D-400 · 2026-09-27 · (propuesta) Mostrar el inventario privado en la ficha de producto de la UI, sin excluir ni repuntuar
- **Contexto:** H-420…H-422, H-414, H-415; H-281/H-346 (clústeres con inventario privado tienen más identidades: 12.0 % con ≥3 frente a 5.2 %, y son candidatos/entregables con menor frecuencia); H-421 (ninguna fuente pública de Dropi confirma una restricción de venta).
- **Decisión propuesta:** añadir a la tarjeta/detalle de `/v2/ganadores` el mismo bloque que ya existe en la exportación del tester (`inventario_privado`: entradas, usuarios, unidades), con una nota de que no cambia el conteo de proveedores de MSE y de que su significado exacto no está confirmado por Dropi. No excluir del listado (606 de 22,710 entregables de `cv2.5` ya lo tienen, 3 en el top-100, H-346). Rama sugerida `exp/ui-private-inventory-flag` (o dentro de `feat/saturacion-n`, del agente-ui-filtros). Métrica de éxito: el bloque aparece sin cambiar `is_deliverable`/`rank_v2` de ningún clúster.
- **Estado:** propuesta.

## D-401 · 2026-09-27 · (propuesta) Sonda dirigida con el MCP sobre 5-10 productos con inventario privado, para confirmar en la propia interfaz de Dropi qué distingue al producto
- **Contexto:** H-421 (sin confirmación pública); a las 22:34 del 27 el clasificador denegó explorar credenciales para el login del MCP («Credential Exploration»): las sondas quedan pendientes de que el dueño autorice el login del día (D-003, D-008).
- **Decisión propuesta:** cuando el dueño autorice el login del día, revisar en el catálogo general de Dropi 5-10 productos de `e7-inventario-privado-cv2.5.md` (p. ej. clústeres con 9-21 usuarios de inventario privado) para ver si el listado muestra alguna marca o aviso visible y si el buscador general los devuelve igual que cualquier otro producto. Captura de pantalla obligatoria (memoria de sesión). Costo: ~15 min de un agente, sin GPU.
- **Estado:** propuesta; bloqueada hasta autorización del dueño.

## D-402 · 2026-09-27 · (propuesta) Señal «código de proveedor compartido» en el pipeline de pares
- **Contexto:** H-426, H-427 (2 pares SAME sin ninguna palabra en común salvo un código alfanumérico corto tipo SKU, p. ej. «a9», «k9»).
- **Decisión propuesta:** extraer con una expresión regular (letra(s) + 1-4 dígitos, 2-6 caracteres) los tokens de cada título; si dos listados de distinto proveedor comparten un código así y ninguna otra regla los junta hoy, marcarlos con una bandera de alta prioridad para el juez (no auto-aceptar: 2 casos no bastan para fijar precisión). Medir primero la precisión de la regla sobre las 377 etiquetas CLAUDE existentes antes de tocar producción. Rama `exp/shared-code-band`; build `-lab`; sin GPU, minutos de CPU. Es la recomendación de mayor impacto esperado sobre H-018 de este documento (§3.4).
- **Estado:** propuesta.

## D-403 · 2026-09-27 · (propuesta) Diccionario corto de sinónimos para sondas del buscador de Dropi y, si mide bien, para normalizar `title_clean` antes del embedding
- **Contexto:** H-426 (6 patrones, incluida la tabla de sinónimos regionales, español/inglés y marca/genérico).
- **Decisión propuesta:** (1) usar la tabla de sinónimos del documento 06 §3.2 en las próximas sondas manuales del buscador de Dropi vía MCP (D-401); (2) en un build `-lab`, probar normalizar `title_clean` con el diccionario antes de `embed_titles` (bge-m3) sobre una muestra de los 38 pares de H-426 y medir si sube el coseno de título por encima de 0.65 (el umbral de `title_knn_bge`, D-103) para los que hoy quedan fuera del carril. Rama `exp/title-synonyms`. Costo: lote pequeño (≤ 500 títulos), minutos de Ollama compartido.
- **Estado:** propuesta.

## D-404 · 2026-09-27 · (propuesta) Sustituir el margen puramente relativo por un piso de margen absoluto, probando primero sin el piso de precio
- **Contexto:** H-422/H-423 (43.6 % de los entregables con menos de 30,000 COP de margen absoluto), H-424 (economía externa: 30,500-65,800 COP de costos estimados por pedido entregado), H-425 (el margen relativo ya hace el trabajo fino), H-429 (simulación de 6 compuertas), H-415 (evidencia del orquestador con 792 clústeres de rotación alta).
- **Decisión propuesta:** probar en un build de laboratorio la **propuesta E** de H-429 (`margin_abs ≥ 20,000 COP` y `margin_rel ≥ 0.20`, **sin** `sale_price_min_cop`), porque es la única que rescata casos reales como el producto 136588 (43,900 COP de margen absoluto, precio 6,000, 1,534 unidades rotadas) sin dejar pasar al 2011689 (margen absoluto 5,699 COP). Antes de llevarla a producción: revisar a mano los 57 candidatos con precio < 5,000 COP que pasarían (riesgo de pseudoproductos, H-415, H-422). Si esa revisión encuentra demasiado ruido, usar la propuesta D (precio ≥15,000, margen absoluto ≥20,000, margen relativo ≥0.15 → 19,602 entregables) como alternativa más conservadora. Rama `exp/value-gate-abs-margin`; aplicar con `score_winners_v2 --ranking-only` sobre `cv2.7`/`cv2.8`, sin GPU, minutos.
- **Estado:** propuesta.

## D-405 · 2026-09-27 · (propuesta) Validar cualquier compuerta de valor nueva contra la rotación de inventario privado (H-414) como señal de demanda independiente
- **Contexto:** H-414 (rotación = separado − stock, señal de demanda no confirmada con Dropi), H-415 (792 clústeres de 1 proveedor con rotación ≥ 50 unidades; solo 117 entregables hoy), H-422.
- **Decisión propuesta:** para cada propuesta de compuerta (B-F de H-429 y cualquier variante nueva), medir cuántos de los ≈792 clústeres de alta rotación de H-415 quedarían entregables: una buena compuerta debería dejar pasar a la mayoría de los que además tengan margen absoluto sano, y no debería rescatarlos solo por tener precio bajo. No implementar ningún cambio de compuerta sin esta medición.
- **Estado:** propuesta.

## D-406 · 2026-09-27 · (propuesta) Medir en todo el catálogo cuántos productos tienen un título no informativo tipo «en modificación»
- **Contexto:** H-428 (2 casos en una muestra de 377 pares etiquetados: «en modificacion» y una frase publicitaria en vez de nombre).
- **Decisión propuesta:** `SELECT count(*) FROM products WHERE lower(trim(title)) IN (...)` u otro patrón conocido, de solo lectura, para dimensionar el problema antes de proponer una regla de higiene (excluir de candidatos o de la compuerta de valor). Costo: minutos, sin GPU.
- **Estado:** propuesta.

## D-407 · 2026-09-27 · (propuesta) Tolerancia a errores tipográficos conocidos en nombres de ingredientes y marcas transliteradas
- **Contexto:** H-426(e) (ashawagandha/ashawanda, comprensor/compresor).
- **Decisión propuesta:** añadir una lista corta de correcciones conocidas (no un corrector general) al mismo diccionario de D-403, solo para las sondas del buscador de Dropi; no tocar el pipeline de retrieval sin medir precisión (riesgo de falsos positivos entre ingredientes parecidos pero distintos, ej. «ginseng»/«ginkgo»).
- **Estado:** propuesta.

## D-408 · 2026-09-27 · (propuesta) Medir si el inventario privado (en especial ≥3 usuarios) es un canal de competencia invisible al clusterizador
- **Contexto:** H-281/H-346 (más identidades en clústeres con inventario privado); inferencia propia (no confirmada) de que un usuario de inventario privado puede revender el producto sin crear un listado propio, y por tanto sin que `sg-v1` lo cuente como identidad adicional.
- **Decisión propuesta:** sobre una muestra etiquetada (verif o CLAUDE) comparar la tasa de acierto de «duplicado no fusionado» (H-018) entre clústeres con y sin inventario privado; si el inventario privado correlaciona con más error de sub-fusión, considerar usarlo como covariable de riesgo en el ranking (banda) en vez de solo mostrarlo (D-400). No implementar sin la medición.
- **Estado:** propuesta.

## D-409 · 2026-09-27 · (propuesta) Documentar en `winners-v2.md §12` la economía externa que justifica el piso de margen
- **Contexto:** H-424 (cifras de terceros, no de Dropi, que hoy no están en ningún documento del repo).
- **Decisión propuesta:** añadir una subsección a `docs/winners-v2.md §12.2` con la tabla de H-424 (marcada «fuentes secundarias, no auditadas») para que la próxima sesión no tenga que rehacer esta búsqueda, y para que quede explícito qué falta verificar con datos propios (una campaña real de MSE o del dueño).
- **Estado:** propuesta.

## D-393 · 2026-09-27 · Adopción de la investigación 06: `ranking-v3` (margen absoluto ≥ 20,000 COP y relativo ≥ 0.20, sin piso de precio) para `cv2.8`; inventario privado visible en la UI
- **Contexto:** research 06 (rama `docs/research-06`, fusionada a las 22:52), H-414, H-415, H-420…H-429, propuestas D-400…D-409.
- **Decisión:** (1) **se adoptan D-404 y D-405**: nueva versión `ranking-v3` = `ranking-v2m` con `margin_abs_min_cop = 20,000` (motivo nuevo `margen_absoluto_bajo`) y sin `sale_price_min_cop` (el margen relativo ≥ 0.20 y la regla de sugerido plausible, margen ≤ 0.90, siguen); antes de usarla en `cv2.8` se valida contra la rotación del inventario privado (D-405) y se revisan a mano los listados de costo < 5,000 COP que entren. La simulación de H-429 da 20,457 entregables (−9.9 % frente a 22,710) y rescata casos como 136588. El piso de 20,000 es un **mínimo** («no baratija»): la UI deja subirlo (explorador del agente-ui-filtros). (2) **Se adopta D-400**: la ficha muestra el inventario privado (usuarios, unidades, rotación) sin excluir ni repuntuar; ya pedido al agente-ui-filtros a las 22:36. (3) **Se adopta D-409** (documentar la economía externa en `winners-v2.md` §12, marcada como fuentes secundarias; **pendiente**: lo escribe el agente-ranking-3 en `feat/ranking-v3`). (4) D-401, D-403 y D-407 quedan bloqueadas por el login del MCP (pendiente del dueño); D-402, D-406 y D-408 pasan a la lista de experimentos sin fecha.
- **Estado:** vigente. Actor: orquestador-noche-27. Implementación: agente-ranking-3 (rama `feat/ranking-v3`, IDs H-465…H-469 / D-445…D-449).
## D-440 · 2026-09-27 · (propuesta) Adoptar las reglas h2 de `listing_kind` (despacho express/asegurado, pedido suelto, kind `DIGITAL`) y correr `normalize_products --only-missing` en el refresco `cv2.8`
- **Contexto:** H-415 (ruido no marcado en la cabeza de la rotación de inventario privado), H-460 (10 de 194,566 `PRODUCT` activos cambian con las reglas nuevas, 0 falsos positivos revisados), H-461 (los 2 «productos digitales» de ejemplo de H-415 en realidad son libros físicos reales; no se persiguieron con una regla).
- **Decisión propuesta:** fusionar `fix/listing-kind-3` a `desarrollo` (tests: 1,211 passed, incluida la BD de pruebas D-121) y, en el próximo refresco (`cv2.8`), correr `py manage.py normalize_products --only-missing` (recalcula también el backlog de productos nuevos que aún no tienen higiene, no solo los 10 de esta rama). No hay `UPDATE` manual pendiente: a diferencia de otros arreglos, la higiene siempre se puede recalcular desde las columnas crudas (`docs/hygiene.md` principio 1), así que no queda ninguna sentencia SQL como acción del dueño.
- **Estado:** propuesta; sin fusionar, sin push. Evidencia: [`docs/evidencia/2026-09-28-listing-kind-3.md`](../evidencia/2026-09-28-listing-kind-3.md).

## D-394 · 2026-09-27 · Se adopta D-440 (higiene h2: «despacho …» como flete, «PEDIDO» como servicio, tipo `DIGITAL`); se aplica en `cv2.8`
- **Contexto:** H-415, H-460, H-461; rama `fix/listing-kind-3` fusionada a las 23:04 (1,211 tests pasan según el agente; 10 listados cambian de tipo con 0 falsos positivos en la revisión manual).
- **Decisión:** vigente desde `cv2.8`: el refresco corre `py manage.py normalize_products --only-missing` (reprocesa todo el catálogo por el cambio `HYGIENE_VERSION` h1 → h2) antes de los pares. El precio ≤ 100 COP (299 listados) no tiene regla: lo cubre la compuerta de valor (sugerido plausible, D-393).
- **Estado:** vigente. Actor: orquestador-noche-27.

## D-445 · 2026-09-27 · (propuesta) Aplicar `margin_abs_min_cop` de `ranking-v3` sobre el margen acotado (`margin_bounded`), no el crudo, o exigir `markup ≤ markup_cap` en los rescates de precio
- **Contexto:** H-468 (los 57 entregables baratos de `ranking-v3` en `cv2.7` deben su margen absoluto a un sugerido inflado 5.0–10.0× la venta, todos por encima del `markup_cap` de 3.2× que ya usa el orden; con margen acotado ninguno pasaría. Los 36 rescates limpios del conjunto de alta rotación, H-466, tienen un patrón más moderado — 2.33–8.32×, mediana 3.48× — pero la mayoría también por encima de 3.2×).
- **Decisión propuesta:** medir sobre el conjunto completo de 20,457 entregables simulados de `ranking-v3` (no solo sobre los 57 baratos o los 36 de rotación) cuántos perderían la entregabilidad si el gate usara `margin_bounded` en vez de `margin_abs`, y cuántos de esa pérdida son casos como H-422 (136588: margen sano incluso acotado) frente a casos como los 57 baratos (margen que solo existe por el sugerido inflado). Solo con esa medición decidir si conviene el cambio antes de `cv2.8`; no implementar sin ella (mismo principio de D-405).
- **Estado:** propuesta. Actor: agente-ranking-3 (rama `feat/ranking-v3`).

## D-395 · 2026-09-27 · `ranking-v3` se usa en `cv2.8` con el margen crudo; D-445 (margen acotado) no se adopta como exclusión: se muestra un aviso de sugerido alto
- **Contexto:** D-393, D-445 (propuesta del agente-ranking-3), H-465…H-469, H-414 (rotación del inventario privado). Rama `feat/ranking-v3` fusionada a las 23:18 (1,188 tests pasan según el agente).
- **Medición del orquestador** (SQL de solo lectura sobre `cv2.7`, 23:18; consulta en `docs/evidencia/2026-09-27-d445-margen-acotado.sql`): de los 20,457 entregables simulados con `ranking-v3`, aplicar el piso de 20,000 COP al margen acotado (sugerido ≤ 3.2 × costo) quitaría **433 (2.1 %)**: 211 con sugerido > 5 × costo y 222 entre 3.2 y 5 ×. Entre ellos, productos con demanda demostrada como 136588 (6,000 → 49,900, 1,534 unidades rotadas, H-415).
- **Decisión:** no se excluye por sugerido alto; la rotación muestra que esos productos se venden. En la ficha, la API y la lista del tester se marca «sugerido > 5 × el costo: verifique el precio de mercado» (lo implementa el explorador del agente-ui-filtros o, si no llega, el refresco de `cv2.8`). `caja blanca envios` y el pseudoproducto «pedido <nombre>» (H-469) pasan a la lista de higiene.
- **Estado:** vigente. Actor: orquestador-noche-27.
<!-- agente-proveedores-2: D-430 … D-439 (identidad de proveedor sg-v2; rama feat/supplier-identity-v2). Evidencia: docs/evidencia/2026-09-28-supplier-identity-v2.md -->

## D-430 · 2026-09-27 · Identidad de proveedor `sg-v2`: `sg-v1` + co-subidas (≥ 3 a ≤ 10 min) + nombre común con catálogo
- **Contexto:** H-413 (`sg-v1` une 2 de 13 parejas de `b08`), H-450 (la co-subida separa operación común de foto de fábrica), H-452, H-457.
- **Opciones:** (a) proporción de catálogo idéntico: descartada, une perfumerías sin evidencia (H-453); (b) 2 co-subidas: +17 enlaces, 12 dudosos; (c) 4–5: pierde enlaces SAME y positivas por mención (H-452); (d) bodegas o SKU: no identifican (H-455).
- **Decisión:** `GROUPINGS["sg-v2"]` = reglas de `sg-v1` sin cambios + `link_co_upload` 3 (productos del lado con menos, misma foto exacta de un pHash de ≤ `max_photo_share` 10 cuentas o mismo archivo original no genérico, primeras subidas a ≤ `co_upload_window_s` 600 s) + `link_name_catalog` (nombre distintivo común tienda/persona de ≤ 4 cuentas y ≥ 1 foto exacta o co-subida; solo persona: ≥ 1 listado idéntico con título de Jaccard ≥ 0.7 o co-subida). `sg-v1` sigue siendo la versión por defecto.
- **Evidencia:** [evidencia](../evidencia/2026-09-28-supplier-identity-v2.md); `tests/test_supplier_identity_v2.py`, `tests/test_supplier_groups_db.py`.
- **Estado:** propuesta. Actor: agente-proveedores-2.

## D-431 · 2026-09-27 · `build_supplier_groups` no reemplaza las filas de otra versión sin `--replace-version`
- **Contexto:** `supplier_groups` guarda una versión a la vez (`supplier_id` es la clave primaria); escribir `sg-v2` borraría las filas de `sg-v1` con las que se contó `cv2.7` (`score_winners_v2 --supplier-identity build` fallaría y la API mostraría otros `group_id`).
- **Decisión:** si la tabla tiene filas de otra versión, el comando falla antes de escribir salvo con `--replace-version`; `--dry-run` y `--compare-version` miden sin escribir. La corrida de siempre (`--version sg-v1` sobre filas `sg-v1`) no cambia.
- **Evidencia:** `test_sg_v2_does_not_replace_another_version_by_accident`.
- **Estado:** propuesta. Actor: agente-proveedores-2.

## D-432 · 2026-09-27 · Propuesta para `cv2.8`: contar identidades con `sg-v2`
- **Contexto:** H-451, H-452, H-456 (2,129 clústeres de `cv2.7` pasarían a k = 1; 3,048 de los 4,062 que bajan de k lo hacen solo por uniones SAME), H-454 (riesgo: redes de aliados).
- **Decisión propuesta:** `cv2.8` (o el primer build que todavía no haya empezado `build_clusters_v2`) usa `sg-v2`: `build_supplier_groups --version sg-v2 --replace-version --compare-version sg-v1 --report-out …` justo antes de `build_clusters_v2 --supplier-identity sg-v2`, y el informe del build cita las cifras de §6b. Si el orquestador prefiere no asumir el riesgo de H-454, la alternativa es seguir con `sg-v1` y medir `sg-v2` en un build de laboratorio. Un lote de etiquetas de **pares de cuentas** (las 32 UNSURE + los grupos de 4) decidiría las dudas.
- **Evidencia:** [evidencia §4–§6](../evidencia/2026-09-28-supplier-identity-v2.md).
- **Estado:** propuesta. Actor: agente-proveedores-2.

## D-433 · 2026-09-27 · `sg-v2` no se escribe en `mse_dev` esta noche
- **Contexto:** instrucción del orquestador (solo si el comando escribe filas nuevas con su propia versión sin tocar las de `sg-v1`); D-431; `cv2.7` publicado se contó con `sg-v1`.
- **Decisión:** todo se mide en memoria (`--dry-run --compare-version`, guion de validación); la tabla sigue con `sg-v1`. Se escribe `sg-v2` solo cuando un build la vaya a usar (D-432). Guardar varias versiones a la vez exigiría cambiar la clave de `supplier_groups` (migración; la rama `feat/saturacion-n` ya trae una `0025`): queda como mejora posible, no hecha.
- **Estado:** vigente para esta rama (no escribe nada). Actor: agente-proveedores-2.

## D-396 · 2026-09-27 · `cv2.8` usa `sg-v2` si la verificación de sus enlaces dudosos da ≥ 90 % de acierto; si no, `sg-v1`
- **Contexto:** H-413, H-450…H-457, D-430…D-433 (propuestas del agente-proveedores-2, rama `feat/supplier-identity-v2` fusionada a las 23:22; 1,214 tests pasan según el agente). `sg-v2`: 12/14 parejas de `b08` unidas (`sg-v1`: 2), 0/60 negativas unidas; 86 enlaces nuevos = 54 SAME + 32 UNSURE en su revisión; en `cv2.7` 4,062 clústeres bajarían de k y 2,129 pasarían a k = 1. Riesgo abierto: la red de 4 tiendas de Cali que sube el mismo catálogo a la vez (H-454).
- **Decisión:** se adopta D-432 con condición: el agente-cuentas verifica esta noche los enlaces UNSURE y los grupos de ≥ 3 cuentas de `sg-v2` mirando catálogos, precios y fotos. Si el acierto entre los decididos es ≥ 90 %, `cv2.8` genera `sg-v2` con `--replace-version` justo antes de `build_clusters_v2` (D-433: la tabla guarda una versión a la vez); si no, se ajusta la regla o se usa `sg-v1`. Criterio para las redes de tiendas: si comparten stock y catálogo subido a la vez, para el dropshipper son **un mismo proveedor** (la competencia real es el stock, no la vitrina).
- **Estado:** vigente (condicionada). Actor: orquestador-noche-27. IDs del agente-cuentas: H-470…H-474 / D-450…D-454.
<!-- agente-ui-filtros: D-420 … D-429 (rama feat/saturacion-n; todas propuestas). Evidencia: docs/evidencia/2026-09-28-explorador-saturacion.md -->

## D-420 · 2026-09-27 · (propuesta) Explorador por saturación `sat-v1`: P(S ≤ m) para m = 1…4 con el mismo modelo y una vista anidada por m
- **Contexto:** pedido del dueño (27 sep, 22:00: «pocos» es 2, 3 o 4 según el dropshipper); H-410 (todos los candidatos de `cv2.7` tienen k = 1).
- **Decisión propuesta:** P(S ≤ m) = la función de distribución del posterior de v1 en m (sin parámetros nuevos) e intervalo creíble 90 % de S; elegible para m = lo de v1 con umbral m (k ≤ m, no rechazado para m: k + juzgados iguales ≥ m + 1, precio plausible siempre comprobado); seleccionado para m = la FDR bayesiana de v1 (α 0.10, lfdr ≤ 0.20) con P(S ≤ m), **anclada a `is_candidate` para m = 2**; vista m = seleccionados para algún j ≤ m (`sat_view_m`). Columnas nuevas (migración 0025); nada de v1 ni del ranking cambia.
- **Estado:** propuesta. Evidencia: H-440, H-442; [winners-v2.md §14](../winners-v2.md).

## D-421 · 2026-09-27 · (propuesta) Compuerta de valor en todo clúster con k ≤ 4, con la versión de ranking del build; entregable en m = vista m ∧ compuerta
- **Decisión propuesta:** `gate_passed` y los valores (precio, margen absoluto y relativo) para todo clúster con 1 ≤ k ≤ 4; los candidatos conservan la evaluación de su `ranking_breakdown` (los entregables de m = 2 son los `is_deliverable`); la versión se lee del build o de `--explorer-gate` (con `ranking-v3`, D-393, cambia sola). No se toca `value_gate` ni `RANKINGS`.
- **Estado:** propuesta.

## D-422 · 2026-09-27 · (propuesta) Orden de la vista m: banda de riesgo de P(S ≤ m) + parte de valor de `winner_score_v2`
- **Decisión propuesta:** `score_m = banda(1 − P(S ≤ m)) + cubeta_margen/10 + señales/100 + fracción_margen/10⁴` (la forma lexicográfica de §12.3; sin pesos nuevos). La UI lo muestra como «puntaje ★» con su lectura (entero = seguridad, 1.er decimal = margen, 2.º = señales).
- **Estado:** propuesta.

## D-423 · 2026-09-27 · (propuesta) `--explorer` en builds nuevos; `--explorer-only` para builds ya puntuados, desde el `breakdown` y re-puntuando solo los truncados que podrían entrar
- **Contexto:** H-441 (10 unidades por `breakdown`), H-443.
- **Decisión propuesta:** `score_winners_v2 --explorer` calcula el explorador en la misma corrida (exacto). `--explorer-only` reconstruye cada posterior del `breakdown` guardado; los clústeres con unidades truncadas cuya cota podría entrar en una vista se re-puntúan con los parámetros fijados del build (solo los `p_same` de sus pares); los demás guardan la cota y no entran en las vistas 1, 3 y 4. En todos, P(S ≤ 2) es la guardada. Un `score_winners_v2` normal sin `--explorer` borra las columnas.
- **Estado:** propuesta.

## D-424 · 2026-09-27 · (propuesta) API y UI del explorador: `?max_suppliers=1…4` y chips en `/v2/ganadores`; la vista por defecto no cambia
- **Decisión propuesta:** parámetros `max_suppliers`, `scope`, `min_p` (sobre P(S ≤ m)), `suppliers`, `min_margin`, `min_margin_pct`, `min_price`, `max_price`, `min_demand`, `deliverable` (= compuerta del explorador con m), órdenes `score_m`, `p_m`, `margin_abs`, `margin_pct`, `demand`; `explorer_counts` en el meta con los filtros de valor; `markup_warning` (D-395). UI: fila «¿Cuántos proveedores aceptas como máximo?» con «Lista del tester» por defecto; en el explorador «solo con margen real» marcada y ganancia ≥ 20,000 COP por defecto (D-393), proveedores vistos en grande con rango probable, seguridad ≤ m, costo / sugerido / ganancia, señales, demanda, avisos y ayuda en lenguaje de dropshipper.
- **Estado:** propuesta. Evidencia: [evidencia §4](../evidencia/2026-09-28-explorador-saturacion.md), [ui-v2.md](../ui-v2.md).

## D-425 · 2026-09-27 · (propuesta) Indicio de demanda por clúster: dropshippers con inventario privado y unidades que salieron, solo conteos y fuera del puntaje
- **Contexto:** H-414 (SQL del orquestador de las 22:36), H-444.
- **Decisión propuesta:** `demand_users` (usuarios distintos que no son el proveedor del listado) y `demand_units` (Σ max(`last_quantity_separed` − `stock`, 0)) sobre los listados vendibles del clúster, con `tester_export.summarize_private_inventory` (que ahora también suma la rotación); filtro `min_demand` y orden «señal de demanda»; nunca nombres ni ids de usuario; no entra en `score_m` (también es competencia entre dropshippers).
- **Estado:** propuesta.

## D-426 · 2026-09-27 · (acción hecha; el explorador sigue siendo propuesta) Columnas del explorador escritas en `cv2.7` sin tocar v1 ni el ranking
- **Decisión:** la migración 0025 se aplicó en `mse_dev` a las 22:47 (solo ella) y `--explorer-only` escribió las columnas del explorador de los 114,302 clústeres con k ≤ 4 de `cv2.7` a las 23:21. Huella md5 de las columnas v1 + ranking de los 116,310 ganadores idéntica antes y después (`2c31f566…`); la API por defecto devuelve las mismas tarjetas. No reconstruye ni despublica `cv2.7`. Para deshacerlo: `explorer.clear_explorer("cv2.7")` o `migrate saturation_engine 0024` (borra las columnas).
- **Estado:** hecho.

## D-427 · 2026-09-27 · (propuesta) Para `cv2.8`: fusionar `feat/saturacion-n` y puntuar con `--explorer`
- **Decisión propuesta:** tras fusionar (migración 0025 después de la hoja que haya en `desarrollo`; si otra rama numeró 0025, renumerar esta), `score_winners_v2 --build cv2.8 … --ranking ranking-v3 --explorer` y `scripts/explorer_report.py --build cv2.8`. Con `sg-v2` (D-430…D-433) y más censo, revisar si los k = 2 y 3 entran en «hasta 3/4» (H-440).
- **Estado:** propuesta.

## D-397 · 2026-09-27 · Se adopta el explorador por saturación `sat-v1` (D-420…D-427) y se puntúa `cv2.8` con `--ranking ranking-v3 --explorer`
- **Contexto:** H-410, H-440…H-444, D-420…D-427 (propuestas del agente-ui-filtros; rama `feat/saturacion-n` fusionada a las 23:33). Suite completa de `desarrollo` con las 5 ramas de la noche: **1,265 passed** (23:34, 77 s); `npm run build` correcto. Migración 0025 aplicada en `mse_dev` a las 22:47 por el agente; `--explorer-only` escribió solo las columnas del explorador en `cv2.7` (huella md5 de las columnas v1 y de ranking idéntica; la API por defecto sigue dando 49,802 / 22,710).
- **Decisión:** vigente para `cv2.8`: `score_winners_v2 --build cv2.8 … --ranking ranking-v3 --explorer` y `scripts/explorer_report.py --build cv2.8` en la evidencia del refresco; la vista por defecto (lista del tester, m = 2) no cambia. En `cv2.7` con π = 0.69 ningún clúster de k = 3–4 entra en «hasta 4» (H-440: P(S ≤ 4) media 0.049 y 0.008); se vuelve a medir con el π de la segunda pasada y `sg-v2`. Si alguien re-ordena `cv2.7` con `--ranking-only`, debe repetir `--explorer-only`.
- **Estado:** vigente. Actor: orquestador-noche-27.

## D-398 · 2026-09-27 · `cv2.8` se construye con `--bands bands-v4pg` (solo la corrección de `PRICE_GAP`); `VISUAL_TITLE` sigue aceptando hasta cumplir D-382
- **Contexto:** D-371, H-390, H-402…H-409, D-380…D-382 (agente-bandas-3; rama `feat/bands-v4` fusionada a las 23:45; suite de `desarrollo` 1,320 passed a las 23:46). Con 2,600 etiquetas: `PRICE_GAP` misma foto 63.9 % → 96.8 % [84–99] (dentro de muestra) con `bands-v4pg`; apagar `VISUAL_TITLE` sube la precisión de los ACCEPT de 73.5 % a 91.1 % pero, a nivel de clúster, deshace fusiones mayormente correctas (de los pares del estrato al azar que siguen juntos en `cv2.7`, 18/27 = 67 % son el mismo producto), parte 11,844 clústeres, fabrica ≈ +2,650 candidatos (casi todos mitades de clústeres de 2 identidades) y añade 177,420 pares para un juez que resuelve ≈ 346 por hora.
- **Decisión:** se adopta D-381: `cv2.8` usa `bands-v4pg`. D-371 queda **cerrada**: `bands-v4` completa no se usa hasta cumplir D-382 (etiquetar los candidatos nuevos que crearía y bajar la cola del juez). Motivo: para el dueño es peor un falso «pocos proveedores» (un clúster partido) que un ganador perdido por una fusión de más.
- **Nota:** H-40x señala que la `q` del modelo de ganadores está subconfiada en esa zona (0.34 frente a 43 % de positivos reales): candidato a recalibrar en `cv2.8`.
- **Estado:** vigente. Actor: orquestador-noche-27 (23:46).

<!-- agente-cuentas: D-450 … D-453 (propuestas; verificación de sg-v2 para D-396). Evidencia: docs/evidencia/2026-09-27-sg-v2-verificacion.md -->

## D-450 · 2026-09-27 · Se cumple la condición de D-396: `cv2.8` puede contar identidades con `sg-v2`
- **Contexto:** D-396, D-432, H-452, H-454, H-470…H-474.
- **Decisión:** las 32 uniones dudosas dan 28 / 29 = 96.6 % de acierto entre las decididas (≥ 90 %), los 86 enlaces nuevos 82 / 83 = 98.8 % y los grupos ≥ 3, 14 / 15 (el fallo viene de `sg-v1`, H-474). `cv2.8` genera `sg-v2` con `--replace-version` justo antes de `build_clusters_v2`, como fija D-396, con o sin el ajuste D-451. La red de Cali cuenta como un proveedor (stock común, H-472).
- **Riesgo:** n = 29 en las dudosas (Wilson 95 %: 0.83–0.99) y una sola revisora. Si no se aceptara el criterio de redes de D-396, las dudosas bajarían a 23 / 29 = 0.79 (5 parejas de la red de Cali).
- **Evidencia:** [evidencia §0](../evidencia/2026-09-27-sg-v2-verificacion.md), [`verificacion-cuentas.csv`](../evidencia/supplier-identity-v2/verificacion-cuentas.csv).
- **Estado:** propuesta. Actor: agente-cuentas.

## D-451 · 2026-09-27 · `co_upload` no cuenta las co-subidas de la migración de diciembre de 2023 salvo IDs contiguos (cambio de código propuesto, no hecho)
- **Contexto:** H-471.
- **Decisión:** en `services/supplier_identity.catalog_evidence` (pura), un par de productos cuyas dos horas de galería caen en los días de la migración (2023-12-06, 07, 11, 12, 19 y 20, hora de Bogotá; constante `MIGRATION_DAYS` y parámetro `migration_max_id_gap = 20` en `GROUPINGS["sg-v2"]`) solo cuenta como co-subida si |`product_a` − `product_b`| ≤ 20. Cambia `n_co_upload` (enlace `co_upload` y la rama de co-subida de `name_catalog`); fotos comunes y listados idénticos no cambian. Tests puros: un par de la migración con Δid 1,300 no cuenta, con Δid 3 sí, y fuera de la migración nada cambia.
- **Efecto medido** (en memoria, con los pares de productos de las 140 cuentas implicadas): caen 3 de los 86 enlaces nuevos (65024 / 65102 DIFFERENT, 10156 / 12067 UNSURE y 24933 / 32477 SAME, cuyo grupo sigue entero por 29544); quedan 83: 81 SAME, 0 DIFFERENT, 2 UNSURE. Ningún enlace `name_catalog` cambia. Con ≤ 10 caería además una SAME (15048 / 22728). Efecto en k de `cv2.7`: no medido.
- **Versión:** `sg-v2` no se ha escrito en ninguna BD (D-433), así que puede entrar en `GROUPINGS["sg-v2"]` antes de `cv2.8`; si ya se hubiera materializado, sería `sg-v2.1`. No hace falta para cumplir D-396.
- **Evidencia:** [evidencia §4](../evidencia/2026-09-27-sg-v2-verificacion.md).
- **Estado:** propuesta. Actor: agente-cuentas.

## D-452 · 2026-09-27 · Revisar el enlace `name_city` de `sg-v1` con nombres de palabras genéricas (no para `cv2.8`)
- **Contexto:** H-474.
- **Decisión:** para `sg-v3`, un enlace `name_city` cuyo nombre normalizado esté formado solo por palabras de rubro o genéricas («perfumeria», «mayorista», «importaciones»…) exige además catálogo común con co-subida o SKU privado común. En `cv2.8` no se toca: el error está igual con `sg-v1`.
- **Evidencia:** [evidencia §6](../evidencia/2026-09-27-sg-v2-verificacion.md).
- **Estado:** propuesta. Actor: agente-cuentas.

## D-453 · 2026-09-27 · Señales a medir para `sg-v3`: SKU privados comunes, agotados sincronizados y subida en secuencia (no para `cv2.8`)
- **Contexto:** H-472, H-473: las dudosas se resolvieron con señales que las reglas no usan.
- **Decisión:** medir, con parejas al azar como negativas (como en H-452), tres enlaces: (1) SKU «privados» comunes (sin espacios, no solo dígitos, ≥ 4 caracteres; descontando los códigos que comparten > 4 cuentas, que son del fabricante o del importador) en productos con foto común; (2) agotados sincronizados (≥ 5 parejas con foto común en stock 0 en las dos cuentas y ≤ 1 en una sola); (3) varias cuentas que crean el mismo producto en secuencia estricta en ≥ 3 días distintos.
- **Evidencia:** [evidencia §5, §7](../evidencia/2026-09-27-sg-v2-verificacion.md).
- **Estado:** propuesta. Actor: agente-cuentas.

## D-399 · 2026-09-27 · Condición de D-396 cumplida: `cv2.8` usa `sg-v2` (con el ajuste D-451 si llega antes del build)
- **Contexto:** D-396; verificación del agente-cuentas (H-470…H-474, D-450…D-453; commit `b19f4c9`): enlaces UNSURE del autor 28/29 = 96.6 % [83–99] entre decididos; grupos ≥ 3 cuentas 14/15; los 86 enlaces nuevos 82/83 = 98.8 %. La red de 4 tiendas de Cali comparte stock (agotados sincronizados: 23 frente a ≈ 0.4 esperados) → un proveedor según D-396. El único enlace erróneo viene de la reescritura en lote de galerías de diciembre de 2023 (H-471).
- **Decisión:** se adopta D-450: `cv2.8` genera `sg-v2` con `build_supplier_groups --version sg-v2 --replace-version --compare-version sg-v1` justo antes de `build_clusters_v2 … --supplier-identity sg-v2`. D-451 (en la ventana de diciembre de 2023, co-subida solo con `product_id` a ≤ 20) se implementa en una rama corta; si no está fusionada cuando empiece el refresco, `cv2.8` sale con `sg-v2` tal cual (82/83). D-452 y D-453 (`sg-v3`) quedan para después.
- **Estado:** vigente. Actor: orquestador-noche-27 (23:50).
## D-455 · 2026-09-27 · (propuesta) Cola `verif` más estrecha: `--verif-max-per-identity` (recomendado 2), `--verif-min-title` (0.65), `--verif-min-visual` (0.28)
- **Contexto:** H-412, H-413 (agente-verif, cola `verif` del top-300 de `cv2.7`: 0.6 % de positivos); H-475…H-479 (agente-verif-2, análisis de señales sobre `b05`+`b08`, 938 pares etiquetados).
- **Decisión propuesta:** tres opciones nuevas en `VerifOptions`/`export_review_pairs.py`, todas con default = comportamiento actual (`max_per_identity=0` sin tope, `min_title=0.0` y `min_visual=0.0` sin piso). Para la próxima verificación de cabeza (p. ej. `cv2.8`), usar `--verif-max-per-identity 2 --verif-min-title 0.65 --verif-min-visual 0.28`: sobre `b05`+`b08` quita 118/897 DIFFERENT (13.2 %) sin perder ningún SAME/VARIANT/UNSURE medido (41/41 conservados).
- **Estado:** propuesta. Evidencia: [2026-09-27-verif-queue-2.md](../evidencia/2026-09-27-verif-queue-2.md). Actor: agente-verif-2.

## D-456 · 2026-09-27 · (propuesta) No implementar un filtro de «misma categoría» en la cola `verif`
- **Contexto:** H-478: exigir categoría compartida habría descartado 7 de los 41 positivos/UNSURE medidos, incluidos 2 VARIANT confirmados (piscinas de pelotas de distinto color, categorías de catálogo distintas).
- **Decisión propuesta:** no agregar `--verif-same-category` (ni de las opciones sugeridas por el encargo). Restringido solo a banda GRAY sería seguro sobre los datos medidos pero la ganancia es marginal (5/29 GRAY-DIFFERENT) frente a llevar categorías a `verif_queue.py` (hoy no las consulta).
- **Estado:** propuesta. Evidencia: [2026-09-27-verif-queue-2.md §2](../evidencia/2026-09-27-verif-queue-2.md). Actor: agente-verif-2.

## D-465 · 2026-09-28 · La verificación de la cabeza de `cv2.8` usa la cola `verif` estrecha (D-455) y se prueba anotarla con Sonnet
- **Contexto:** H-412, H-475…H-479, D-455, D-456 (agente-verif-2; rama `feat/verif-queue-2` fusionada a las 00:00). Con `--verif-max-per-identity 2 --verif-min-title 0.65 --verif-min-visual 0.28` sobre `b05`+`b08` quedan 820 de 938 pares (−12.6 %) conservando los 5 positivos y los 36 UNSURE; el filtro por categoría se descarta (D-456: perdería 2 de 4 VARIANT).
- **Decisión:** se adopta D-455 con esos valores para la cola `verif` de `cv2.8`. Como el ahorro es pequeño, se mide además si un anotador Sonnet reproduce las etiquetas Opus de `b08` (parte 7, 65 pares): con acuerdo binario ≥ 95 % y sin perder positivos, los lotes `verif` se anotan con Sonnet y el orquestador hace el control de calidad D-182 (4).
- **Estado:** vigente (la segunda parte, pendiente de la medición). Actor: orquestador-noche-27 (00:01).

## D-434 · 2026-09-28 · Se implementa D-451 en `sg-v2`: una co-subida con una hora de la migración de diciembre de 2023 solo cuenta con `product_id` a ≤ 20
- **Contexto:** H-471 (la hora del archivo de los productos con ID ≤ 404,010 es la de una migración de galerías en 6 días de diciembre de 2023), D-451 (propuesta del agente-cuentas), encargo del orquestador (D-399 adopta `sg-v2` para `cv2.8`); H-458 (efecto).
- **Decisión:** `services/supplier_identity`: `MIGRATION_DAYS` (2023-12-06, 07, 11, 12, 19, 20, hora de Bogotá), `MIGRATION_MAX_PRODUCT_ID = 404_010`, `migration_time(product_id, ts)` y el parámetro `migration_max_id_gap` de `catalog_evidence`; `GROUPINGS["sg-v2"]["migration_max_id_gap"] = 20`. Si la hora de **alguno** de los dos productos es de la migración, el par cuenta como co-subida solo si los IDs distan ≤ 20 (D-451 decía «las dos»: sobre los datos de hoy da lo mismo, y una sola hora de migración ya no fecha la subida). Fotos comunes, listados idénticos y `sg-v1` no cambian. Se cambia `sg-v2` en su sitio (no `sg-v2.1`) porque ninguna BD tiene filas de `sg-v2` (consulta de las 23:51).
- **Evidencia:** [evidencia §11](../evidencia/2026-09-28-supplier-identity-v2.md); tests `test_migration_time`, `test_catalog_evidence_ignores_migration_co_uploads_unless_ids_are_contiguous`, `test_sg_v2_drops_the_migration_link_and_keeps_contiguous_ones`.
- **Estado:** propuesta (rama `fix/sg-v2-dic2023`). Actor: agente-proveedores-2.

## D-466 · 2026-09-28 · Los lotes de etiquetas siguen anotándose con Opus (no con Sonnet)
- **Contexto:** D-465 (segunda parte), H-485 (acuerdo binario 93.1 % < 95 %; los 4 desacuerdos son falsos positivos de Sonnet).
- **Decisión:** la anotación de pares (lotes `verif` y de reglas) sigue con subagentes Opus; Sonnet queda para tareas sin juicio visual fino (código acotado, revisión de bitácora, investigación con fuentes). Se puede reintentar con un brief que insista en marca/modelo si el coste obliga.
- **Estado:** vigente. Actor: orquestador-noche-27 (00:11).

<!-- agente-recobrado: D-460 … D-464 (propuestas a partir de H-480…H-484). Evidencia: docs/evidencia/2026-09-28-auditoria-recobrado.md -->

## D-460 · 2026-09-28 · (propuesta) Sub-cola `verif:visual` por puesto para verificar la cabeza de ganadores
- **Contexto:** H-481, H-483: la cola `verif` no trae vecinos visuales y sus pisos (0.85 / 0.80) excluyen las copias; con los 3 primeros vecinos por foto y por título se encuentran 10 de 11 ganadores con copia.
- **Decisión propuesta:** en `verif_queue.py`, por cada miembro de un entregable de la cabeza: los **3 primeros vecinos visuales** (centroide SigLIP) de otra identidad y los **3 primeros por bge**, **sin piso de coseno**, fuera del clúster y sin etiqueta, con origen `verif:visual` / `verif:text-rank`. Los pisos de D-455 (`min_title`, `min_visual`) no se aplican a esta sub-cola (quitarían 11 de 26 positivos). Coste medido en la muestra: ≈ 6 pares por ganador (top-300 ≈ 1,800 pares); tasa de positivos esperada ≈ 4 % frente al 0.6 % de `b08`.
- **Evidencia:** [auditoría §8, Tabla 4](../evidencia/2026-09-28-auditoria-recobrado.md).
- **Estado:** propuesta. Actor: agente-recobrado.

## D-461 · 2026-09-28 · (propuesta) Recuperación por puesto: conservar los 3 primeros vecinos visuales aunque el coseno sea < 0.78
- **Contexto:** H-481: el piso `visual_min = 0.78` de `build_candidate_pairs` deja fuera 11 de los 12 pares no recuperados, todos entre los 10 primeros vecinos del ganador.
- **Decisión propuesta:** opción `--visual-keep-top N` (3) que conserva los N primeros vecinos visuales de otros proveedores sin piso de coseno, además del carril actual. Medir antes en seco (`--dry-run`) el número de pares nuevos a la escala de `cv2.8`. No sirve sin D-462: `LOW_SIGNAL` los rechazaría.
- **Evidencia:** [auditoría Tabla 3, §8](../evidencia/2026-09-28-auditoria-recobrado.md).
- **Estado:** propuesta, no implementada. Actor: agente-recobrado.

## D-462 · 2026-09-28 · (propuesta) `LOW_SIGNAL` no rechaza un par de vecinos de primer puesto: va a GRAY con motivo propio
- **Contexto:** H-482: 8 copias de 5 ganadores rechazadas por `LOW_SIGNAL`; la regla acierta ≈ 98 % por par pero tumba 5 de 60 ganadores.
- **Decisión propuesta:** para `bands-v5`, si el candidato está entre los 3 primeros vecinos (visual o título, `lane_ranks` de `candidate_pairs`) del otro listado, el par va a GRAY (`GRAY_TOP_RANK`) en vez de REJECT, al menos cuando toca un clúster candidato a ganador; lo resuelve el juez o una etiqueta. Medir la precisión y el volumen con las etiquetas `recobrado:*` y las de reglas antes de adoptar.
- **Evidencia:** [auditoría §6, §8](../evidencia/2026-09-28-auditoria-recobrado.md).
- **Estado:** propuesta. Actor: agente-recobrado.

## D-463 · 2026-09-28 · (propuesta) Rasgos de puesto en el scorer y las 58 etiquetas `recobrado:*` como positivos difíciles
- **Contexto:** H-482: `ps2` dio `p_same` ≤ 0.043 a los 10 pares copia con decisión; `candidate_pairs` ya guarda `rank_visual`, `rank_title` y `lane_ranks`.
- **Decisión propuesta:** en el próximo scorer (`ps3`…) añadir rasgos de puesto (puesto del otro en cada carril y su mínimo) y entrenar con las etiquetas de esta auditoría si se importan (`origin` = `recobrado:<carril>`). No evaluarlo sobre ellas mismas (H-221).
- **Evidencia:** [auditoría Tabla 2](../evidencia/2026-09-28-auditoria-recobrado.md), `docs/evidencia/auditoria-recobrado/pares-juzgados.csv`.
- **Estado:** propuesta. Actor: agente-recobrado.

## D-464 · 2026-09-28 · (propuesta) El recobrado de ganadores se mide en cada build con este método y se informa aparte de la precisión
- **Contexto:** H-480, H-483: la verificación de la cabeza medía solo precisión; el recobrado estimado (≈ 32 % de entregables con copia) es la métrica que más dinero cuesta al dropshipper.
- **Decisión propuesta:** repetir esta auditoría en `cv2.8` con la misma semilla y estratos (scripts en `docs/evidencia/auditoria-recobrado/scripts/`), separando copias anteriores y posteriores al corte T y contando identidades con `sg-v2`; publicar «% de ganadores con copia» junto a la precisión de reglas. Mientras no exista D-460, la UI y el informe al tester no deberían presentar «1 proveedor» como verificado.
- **Evidencia:** [auditoría §5, §9](../evidencia/2026-09-28-auditoria-recobrado.md).
- **Estado:** propuesta. Actor: agente-recobrado.

## D-467 · 2026-09-28 · Auditoría de recobrado: se adoptan D-460 y D-464 para `cv2.8`; D-461…D-463 quedan como experimentos de laboratorio
- **Contexto:** H-480…H-484 (agente-recobrado, commit `3bc8a49`): 11 de 60 entregables de `cv2.7` tienen copia SAME/VARIANT de otra identidad no emparejada (≈ 32 % extrapolado [13–51 %]; top-20: 3/20); el coseno visual no separa copias (0.738) de distintos (0.725), el puesto sí (copia = vecino visual nº 1 de otra identidad en 9 de 11). 58 pares juzgados importados a las 00:32 (`labeled_by=claude-opus-5.5`, origen `recobrado:*`; 2,658 etiquetas CLAUDE). Control del orquestador sobre 8 pares con las fotos a tamaño completo: 7/8, con el octavo dudoso (bolso con malla lateral frente a caja CH-M802).
- **Decisión:** (1) **D-460** para `cv2.8`: sub-cola `verif:nbr` (3 vecinos por foto + 3 por título bge de otra identidad por entregable de la cabeza, sin piso de coseno y sin el `--verif-min-title` de D-465) para verificar el top-100 antes de entregar la lista del tester; la implementa el agente-verif-3. (2) **D-464**: la auditoría se repite en cada build y, hasta que exista la sub-cola, la lista no dice «1 proveedor verificado» sino «1 proveedor observado». (3) D-461 (retener top-3 visual < 0.78), D-462 (`LOW_SIGNAL` → GRAY para vecinos nº 1) y D-463 (rasgos de puesto en el scorer) cambian la recuperación de todo el catálogo: se prueban en un build de laboratorio, no en `cv2.8`, porque todo producto tiene un vecino nº 1 y sin un juez que separe añadirían incertidumbre a todos por igual.
- **Estado:** vigente. Actor: orquestador-noche-27 (00:32).

## D-468 · 2026-09-28 · Desempate por demanda en el orden de `ranking-v3`
- **Contexto:** H-483 (los 1,223 primeros puestos de `rank_v2` de `cv2.7` comparten 4 valores de puntaje y los ordena el `cluster_id`), H-414 (rotación del inventario privado), petición del dueño («qué tan interesante es»).
- **Decisión:** dentro del mismo puntaje, `ranking-v3` ordena primero por la señal de demanda del clúster (rotación del inventario privado, luego dropshippers con inventario), después por P(S ≤ 2) continuo y al final por el `product_id` más antiguo; se registra en `ranking_breakdown.order.tie_break`. No cambia bandas, compuerta ni entregables. `ranking-v3` no se ha usado aún en ningún build, así que se enmienda en su sitio. Implementa el agente-ranking-4.
- **Estado:** vigente. Actor: orquestador-noche-27 (00:32).

## D-480 · 2026-09-28 · Propuesta: adoptar el desempate por demanda de D-468 en `cv2.8` (`ranking-v3`)
- **Contexto:** H-500…H-503 (agente-ranking-4, rama `feat/ranking-v3-demanda`, commit `7184e3e`): implementación (`load_demand_features`, una consulta por build; `rank_build` con `demand=` solo activo en `ranking-v3`) y medición de solo lectura sobre `cv2.7` (sin repuntuar): el desempate solo puede mover el grupo de empate que cruza el puesto 100 (140 filas, `winner_score_v2 = 3.5201`); mueve 3/100 del top-100 y sube de 4 a 7 los clústeres del top-100 con alguna entrada de inventario privado (rotación > 0 se mantiene en 1: el único caso ya estaba dentro). `ranking-v1`/`v2`/`v2m` no cambian de orden (regresión probada, H-500). Suite completa del worktree: 1,341 passed.
- **Propuesta:** que `cv2.8` (que ya adoptaría `ranking-v3` por D-393/D-405) use también este desempate sin paso adicional — es el mismo `--ranking ranking-v3`, no añade un flag ni cambia bandas/compuerta/entregables, y el efecto medido es pequeño y solo mueve candidatos hacia quienes ya muestran alguna señal de demanda real, nunca al revés. Decide el orquestador.
- **Estado:** propuesta. Actor: agente-ranking-4.
## D-475 · 2026-09-28 · (propuesta) Se implementa la sub-cola `verif:nbr` (D-467 (1)); para el top-100 de `cv2.8` se recomienda `--verif-nbr-visual 3 --verif-nbr-title 3 --verif-per-candidate 18`
- **Contexto:** D-467 (1) (orquestador-noche-27, auditoría de recobrado): sub-cola `verif:nbr` de 3 vecinos por foto + 3 por título bge de otra identidad, sin piso de coseno, para verificar el top-100 antes de entregar la lista del tester. H-495…H-498 (agente-verif-3).
- **Decisión propuesta:** `VerifOptions.nbr_visual`/`nbr_title` (0/0 por defecto, D-455-style, sin cambio de comportamiento) y `--verif-nbr-visual`/`--verif-nbr-title`/`--verif-nbr` en `export_review_pairs.py`. Al activarla para `cv2.8`, usar `--verif-nbr-visual 3 --verif-nbr-title 3 --verif-per-candidate 18` (el 18 evita que `verif:nbr` le quite cupos a `verif:top`/`verif:text` dentro del `--verif-per-candidate` por defecto de 12, H-495). Recobrado medido con K=3 sobre los 26 pares SAME/VARIANT de la auditoría: 53.8 % (H-496); con K=5, 65.4 % pero duplica el costo (H-497: ≈ 3.5 s por consulta, ≈ 12–13 min extra extrapolados para el top-100).
- **Riesgo conocido:** el recobrado no llega al 100 % ni con K grande porque parte de las copias de la auditoría solo aparecían por palabras clave o búsqueda manual (H-481), fuera del alcance de un kNN por foto/título; la lista seguirá diciendo «observado», no «verificado» hasta que se mida sobre catálogo completo, no solo sobre esta sub-cola (D-467 (2)).
- **Evidencia:** [2026-09-28-verif-nbr.md](../evidencia/2026-09-28-verif-nbr.md). Tests: 20 en `test_verif_queue.py` (8 nuevos); suite completa 1345 passed.
- **Estado:** propuesta. Actor: agente-verif-3.

## D-485 · 2026-09-28 · Propuesta: usar `qwen2.5vl:7b` como filtro previo a Claude en `verif:nbr`, no como juez
- **Contexto:** H-505…H-509 (agente-vlm, rama `exp/vlm-judge`): con el prompt ganador (genérico corto, dos imágenes) sobre el 30 % apartado, exactitud 77.5 % [68–85], recobrado del positivo 92.0 % [81–97], pero especificidad en negativos duros solo 40.7 % [25–59] — demasiado bajo para decidir sin revisión (H-507).
- **Propuesta:** integrar el juez visual **antes** de exportar los pares de `verif:nbr` (D-467/D-475) a la cola de Claude, como filtro de descarte, no como fuente de `pair_decisions`. Nunca escribir su salida directamente en `pair_decisions`/`winners_v2`.
- **Estado:** propuesta. Actor: agente-vlm.

## D-486 · 2026-09-28 · Propuesta: umbral de confianza de token 0.6 para descartar solo `DIFFERENT` de alta confianza
- **Contexto:** H-508: la confianza verbalizada del modelo no sirve (siempre 0.8/0.9); la confianza por token (`exp(logprob)` del valor de `label`, H-282) sí separa aciertos de errores. Validado fuera de muestra: umbral 0.6 (elegido en el 70 % train) ahorra 21.3 % del volumen del 30 % apartado perdiendo 4.0 % de los positivos reales, y 24.0 %/3.8 % en el conjunto de auditoría (H-506, las copias con otra foto que motivaron el encargo).
- **Propuesta:** en la sub-cola `verif:nbr`, descartar (no exportar a la cola de Claude) solo los pares donde el juez visual dice `DIFFERENT` con confianza de token ≥ 0.6; todo lo demás (SAME, VARIANT, UNSURE, y `DIFFERENT` con confianza < 0.6) sigue yendo a Claude sin cambios. Requiere exponer `logprobs`/`top_logprobs` en la llamada a Ollama y calcular la confianza de token como en `scripts/exp/vlm_judge_eval.py::label_token_confidence`.
- **Riesgo conocido:** los IC de la pérdida de positivos son anchos (n=26 en el conjunto de auditoría); antes de fijarlo en producción conviene remedir con más pares reales de "otra foto" a medida que `verif:nbr` los vaya encontrando.
- **Estado:** propuesta. Actor: agente-vlm.

## D-487 · 2026-09-28 · Propuesta: NO usar el prompt con título (precisión primero) como filtro por defecto; documentarlo como alternativa
- **Contexto:** H-507: el prompt protocolo+título sube la especificidad en negativos duros a 78–89 % pero baja el recobrado del positivo a 57.6–84.6 %, y en el conjunto de auditoría (el caso real) el recobrado con título (84.6 %) es parecido al del prompt ganador (80.8 %) mientras que la especificidad es peor (62.5 % vs. 79.2 %) — la ventaja de precisión del prompt con título no se sostiene en el conjunto que más importa.
- **Propuesta:** mantener el prompt genérico sin título (D-485) como configuración por defecto del filtro. Si en el futuro se necesita un modo "precisión primero" (por ejemplo, para un segundo paso que si acepte escribir en `pair_decisions` con revisión humana), usar el prompt con título de este experimento (texto en `scripts/exp/vlm_judge_eval.py::PROMPT_C_TMPL`) como punto de partida, no el genérico.
- **Estado:** propuesta. Actor: agente-vlm.

## D-488 · 2026-09-28 · Propuesta: presupuesto de tiempo para verificar el top-500 con `verif:nbr` + juez visual: ≈ 3.7 h de cómputo local
- **Contexto:** H-509: retrieval (`verif:nbr`, H-495…H-498) ≈ 61 min extrapolados para 500 candidatos + juicio visual (este experimento) ≈ 160 min sobre los ≈ 2,200 pares candidatos resultantes (razón medida ≈ 4.4 pares/candidato). Total secuencial ≈ 221 min.
- **Propuesta:** si se decide correr `verif:nbr` + juez visual sobre el top-500 completo, reservar ≈ 4 h de ventana de GPU/CPU local (con margen sobre la extrapolación lineal, no medida directamente a esa escala) y aplicar el filtro de D-486 antes de entregar los pares restantes a Claude. Decide el orquestador si el presupuesto de esa noche lo permite frente a otras tareas que también usan la GPU (D-016).
- **Estado:** propuesta. Actor: agente-vlm.

## D-489 · 2026-09-28 · Propuesta: trabajo futuro no cubierto por el presupuesto de 2 h de GPU de este experimento
- **Contexto:** H-505…H-509 cubrieron 2 modos de imagen (piloto de 50 pares) y 3 prompts (train de 209 pares) dentro de un presupuesto fijo de 2 h de GPU (cumplido: ≈ 68 min de cómputo activo, modelo descargado al terminar).
- **Propuesta de trabajo futuro** (ninguno hecho aquí): (1) modo `composite` con imágenes de mayor resolución por celda (se probó a 320 px; pudo penalizar su recobrado, H-505); (2) más negativos duros por categoría para estrechar el IC de especificidad (hoy 24–27 por split); (3) medir el ahorro real de tokens de Claude corriendo el filtro de D-486 sobre un lote real de `verif:nbr` con llamadas reales a Claude (no hecho: este experimento no llamó a la API de Claude); (4) explorar un prompt few-shot con 2–3 ejemplos de "misma categoría, otro artículo" para subir la especificidad sin el costo de recobrado del prompt con título.
- **Estado:** propuesta. Actor: agente-vlm.

## D-469 · 2026-09-28 · Verificación del top-100 de `cv2.8`: `verif:nbr` con K = 5 y anotación Opus; el juez visual local queda para escalar más allá del top-100
- **Contexto:** D-467, H-495…H-498 (`verif:nbr`: recobrado de las copias de la auditoría 14/26 con K = 3, 17/26 con K = 5, 23/26 con K = 10), H-505…H-509 (qwen2.5vl:7b: recobrado del positivo 92 % fuera de muestra y 81 % en las copias reales, pero especificidad 41 % en negativos difíciles; como filtro previo con confianza por token ≥ 0.6 ahorra 21–24 % de pares perdiendo ≈ 4 % de positivos), D-466 (anotación Opus).
- **Decisión:** para el top-100 de `cv2.8`: `export_review_pairs.py --queues verif --top 100 --verif-nbr-visual 5 --verif-nbr-title 5 --verif-per-candidate 22` + las opciones de D-465 para `verif:top`/`verif:text`, anotado por subagentes Opus. El filtro del juez visual no se integra aún: en el top-100 ahorraría ≈ 0.3 M tokens y añade una pieza nueva al camino crítico; se integrará (D-486) cuando se verifique el top-500 o más, donde el ahorro es de millones de tokens.
- **Estado:** vigente. Actor: orquestador-noche-27 (02:30).

## D-490 · 2026-09-28 · Implementada: el nav de la App ya no fuerza scroll horizontal en móvil
- **Contexto:** H-510 (`.nav` sin `flex-wrap` ni `overflow-x` propio ensanchaba toda la página a 1152 px en un viewport de 390 px, en `/v2/ganadores` y en las demás páginas v2).
- **Decisión:** `@media (max-width: 700px)` en `frontend/src/views/v2/v2.css` da a `.nav` su propio `overflow-x: auto` (scroll horizontal contenido del menú, sin scrollbar visible vía `::-webkit-scrollbar`); `html, body { overflow-x: hidden }` en `styles.css` como cinturón de seguridad adicional. Sin cambios de comportamiento ni de contenido, solo CSS aditivo; verificado también en `/overview` sin regresión.
- **Evidencia:** capturas `04-…antes.jpg` / `12-…despues.jpg`, `docScrollWidth` 1152→375 (`innerWidth` 390) en `docs/evidencia/2026-09-28-ux-explorador.md`. `npm run build` y `npm test` en verde (commit del agente-ux).
- **Estado:** vigente. Actor: agente-ux.

## D-491 · 2026-09-28 · Implementada: la vista por defecto de `/v2/ganadores` traduce `gate_failed` y dice «sin categoría», igual que el explorador sat-v1
- **Contexto:** H-511. `SaturationExplorer.jsx` ya tenía un `GATE_LABEL` (precio bajo (baratija), margen bajo, sin precio sugerido, sin stock, título genérico, sin foto válida, no es producto) que `WinnersV2.jsx::WinnerCard` no usaba, y decía «sin dominio» en vez de «sin categoría».
- **Decisión:** `GATE_LABEL` (+ `margen_absoluto_bajo`: «ganancia baja», código de `ranking-v2m` que faltaba en el mapa original) se mueve a `shared.jsx` como fuente única; `SaturationExplorer.jsx` y `WinnersV2.jsx` lo importan de ahí. `WinnerCard` traduce los códigos con el mismo mapa y cambia «sin dominio» → «sin categoría». Sin cambio de datos ni de la API: mismos códigos (`gate_failed`, `dominio_uso`), solo su traducción visible.
- **Evidencia:** capturas `01-…antes.jpg` / `09-…despues.jpg` y `10-card-detalle-despues.jpg` («excluido: precio bajo (baratija)», «sin categoría»). `npm run build`/`npm test` en verde.
- **Estado:** vigente. Actor: agente-ux.

## D-492 · 2026-09-28 · Implementada: «proveedor(es) visto(s)» y «Proveedores vistos» en la vista por defecto y el panel de detalle, aplicando D-467(2) fuera de la vista sat-v1
- **Contexto:** H-511. D-467(2) (vigente desde el 28 a las 00:32): «la lista no dice ‘1 proveedor verificado’ sino ‘1 proveedor observado’» se había aplicado solo en `ExplorerCard` (proveedor visto/vistos); `WinnerCard` (vista por defecto) y `ClusterDrawer` (panel de detalle, para toda tarjeta) seguían diciendo «1 proveedor» / «Proveedores» a secas, junto a una insignia «verificado» — mensaje que puede leerse como «confirmamos que solo hay 1», cuando el propio panel de detalle muestra debajo posibles duplicados al 90 %+ sin fusionar (captura `06-detalle-antes.jpg`).
- **Decisión:** `WinnerCard` dice «1 proveedor visto» / «N proveedores vistos» (antes «proveedor»/«proveedores», D-467 usa «visto», no el literal «observado», para no crear un tercer sinónimo distinto de sat-v1); `ClusterDrawer` renombra el stat «Proveedores» → «Proveedores vistos». No cambia `n_suppliers`, `verification_status` ni ningún campo de la API: solo la etiqueta.
- **Evidencia:** capturas `09-lista-tester-despues.jpg`, `11-detalle-vistos-despues.jpg`.
- **Estado:** vigente. Actor: agente-ux.

## D-493 · 2026-09-28 · Implementada: el puntaje ★ de la vista por defecto pasa de 2 a 3 decimales
- **Contexto:** H-512: a 2 decimales, los primeros ~20 candidatos de `cv2.7` (rango real 1.0105–1.0138) se veían todos como «★1,01», mientras `ClusterDrawer` ya usa 3 decimales (`num(w.winner_score, 3)`) para el mismo campo.
- **Decisión:** `WinnerCard` usa `num(w.winner_score, 3)`, igualando la precisión del panel de detalle. Puro formato: no cambia `winner_score` ni el orden. El empate genuino de `score_m` en el explorador sat-v1 (H-513) es distinto y **no** se tocó — más decimales no lo resolverían (D-494 (3)).
- **Evidencia:** captura `09-lista-tester-despues.jpg` (★1,014/1,013/1,012/1,012, diferenciadas). `npm test` en verde (sin test que fijara el formato anterior).
- **Estado:** vigente. Actor: agente-ux.

## D-494 · 2026-09-28 · Propuesta: cuatro mejoras que no son un arreglo de frontend de bajo riesgo — se documentan sin implementar
- **Contexto:** H-511 (vista por defecto vs. explorador sat-v1), H-513 (empate genuino de `score_m`), H-514 (fila de prueba y banners promocionales en la cabeza de `cv2.7`).
- **Propuesta (4 puntos independientes, decide el orquestador/dueño):**
  1. Que el explorador sat-v1 (chip «hasta 2», con «solo con margen real» activo) sea la vista **inicial** de `/v2/ganadores` para un dropshipper, no «Lista del tester» — es un cambio de flujo (qué ve un tester habituado al abrir la página), no un texto, así que se deja como propuesta y no se tocó el estado inicial (`maxSup` sigue en `''`).
  2. Excluir del build publicado (o del ranking) las filas de prueba/depuración como «prueba 4 duplicación» (H-514) — requiere una regla del lado de los datos/backend (¿por `listing_kind`? ¿por patrón de título?), no un cambio de frontend.
  3. El empate de `score_m` en la cabeza del explorador sat-v1 (H-513, coherente con H-483/H-501) necesita más granularidad en `winner_score_v2`/`score_m` (modelo de ranking), no un cambio de formato de tarjeta.
  4. Filtrar como foto principal los banners promocionales de tienda (H-514) — el filtro de fotos genéricas actual solo agrupa por pHash **exacto** (limitación ya documentada en `ui-v2.md`); ampliarlo (p. ej. Hamming ≤ 4, ya existe `find_generic_images`) es trabajo de backend/datos.
- **Estado:** propuesta. Actor: agente-ux.

## D-470 · 2026-09-28 · El explorador por proveedores es la vista inicial de `/v2/ganadores` (con «hasta 2» preseleccionado) y las filas de prueba evidentes salen por higiene
- **Contexto:** petición del dueño (filtrar por número de proveedores, puntaje, margen), D-397, D-494 (propuesta del agente-ux; rama `feat/ux-explorador` fusionada a las 02:53), H-514 (el nº 1 de `cv2.7` por puntaje es «prueba 4 duplicación»); SQL de las 02:53: «prueba 2/4/6 duplicación», «PRUEBA NO PEDIR», «Prueba Envió» siguen `PRODUCT` con higiene h2, mientras «PRUEBA DE DIABETES 757» o «prueba Base moisture» son productos reales.
- **Decisión:** (1) la vista inicial es el explorador con el chip «hasta 2 proveedores» (mismo conjunto que la lista del tester, D-397), manteniendo accesible la «Lista del tester»; lo implementa el agente-ux en su rama. (2) higiene h3: `^prueba\s*\d+( duplicaci[oó]n)?$`, «prueba no pedir», «prueba env[ií]o…» → `TEST_OR_PLACEHOLDER`, sin atrapar «prueba de …» de productos reales; lo implementa el agente-higiene-3 y entra en `cv2.8` si llega antes del paso 3.1 final.
- **Estado:** vigente. Actor: orquestador-noche-27 (02:53).

## D-441 · 2026-09-28 · (propuesta) Adoptar las reglas h3 de `listing_kind` («prueba N duplicación», «prueba no pedir», «prueba (de) envío…») e implementar D-470 (2)
- **Contexto:** D-470 (2) (encargo vigente), H-462 (6 de 16 títulos «prueba…» cambian con las reglas nuevas, 0 falsos positivos en los 16 revisados a mano), H-514 (704190 «prueba 4 duplicación» era el nº 1 por puntaje de `cv2.7`).
- **Decisión propuesta:** fusionar `fix/listing-kind-4` a `desarrollo` (tests: 1,362 passed) y, en el mismo refresco `cv2.8` que ya debía correr `normalize_products --only-missing` por D-440, dejar que recalcule también estos 6 (llegan gratis en la misma pasada, `HYGIENE_VERSION` h3). No se implementó una regla para 6 títulos «prueba…» adicionales pero ambiguos («PRUEBA X MULTIBODEGA», «Prueba combo» ×2, «PRUEBA PRODUCTO 3», «prueba Vanessa», «Pruebaaa»): no encajan en ningún patrón que D-470 (2) pidiera y no hay evidencia de que sean placeholders (podrían ser productos reales con nombre inusual); quedan `PRODUCT`, reportados en la evidencia por si alguien quiere revisarlos a mano más adelante.
- **Estado:** propuesta; sin fusionar, sin push. Evidencia: anexo de [`docs/evidencia/2026-09-28-listing-kind-3.md`](../evidencia/2026-09-28-listing-kind-3.md).

## D-471 · 2026-09-28 · Adopción explícita de D-441 (higiene h3) y de D-475 (`verif:nbr`, con K = 5 por D-469)
- **Contexto:** revisión 5 de la bitácora (`docs/evidencia/2026-09-28-revision-bitacora-5.md`): D-441 seguía «propuesta» aunque `fix/listing-kind-4` se fusionó a las 03:05 y la higiene h3 se aplicó a todo el catálogo a las 03:10 (208,882 filas; 74 `TEST_OR_PLACEHOLDER`); D-469 usa `verif:nbr` (D-475) con K = 5 sin citarla.
- **Decisión:** D-441 vigente desde las 03:05 (entra en `cv2.8`). D-475 vigente con los valores de D-469 (K = 5 por foto y por título, `--verif-per-candidate 22`) para el top-100 de `cv2.8`; el defecto K = 3 de la propuesta queda para usos generales.
- **Estado:** vigente. Actor: orquestador-noche-27 (03:21).

## D-472 · 2026-09-28 · Retroalimentación del dueño (08:20): no confiar en el precio sugerido, filtrar por categoría, medir la competencia del tipo de producto y atacar la sobre-partición
- **Contexto:** el dueño vio las capturas de `cv2.7` («hasta 2», ganancia ≥ 20,000) y señaló: (1) los productos son demasiado comunes y típicos: seguramente hay más de un proveedor y, si no, no son «top»; (2) falta filtrar por categoría (salud, belleza, juguetes…); (3) el precio sugerido y el margen del proveedor suelen estar **inflados**: solo es fiable el precio al que venden; (4) el reloj del panel aparece al 90 %+ con muchos otros clústeres: sospecha de clústeres partidos que hacen ver todo como único. Comprobado a las 08:23: el «93 %» del panel es la similitud más fuerte (visual o título), no una probabilidad (`views/v2/evidence.py` `strength`); el filtro de categoría usa `taxonomy_concept`, vacío en los 221,585 activos, mientras que las categorías de Dropi están en `raw_data->categories` para 218,221 (98.5 %). La auditoría H-480 ya medía ≈ 1/3 de «únicos» con copias.
- **Decisión:** (a) el precio sugerido deja de usarse para puntuar o filtrar: valor por **costo** y posición de precio frente a productos del mismo tipo; el sugerido se muestra solo como «del proveedor, no verificado» (`ranking-v4`, agente-precio). (b) Categorías de Dropi limpias por producto y clúster, con filtro y en la tarjeta (agente-categorias). (c) Nueva medida: **competencia del tipo de producto** (identidades de proveedor que venden productos de la misma familia/concepto), como filtro y penalización (agente-competencia-tipo). (d) Sobre-partición: medirla y reducirla en `cv2.9`; el porcentaje del panel pasa a decir «parecido» y deja de parecer probabilidad (agente-fusion). `cv2.8` sigue construyéndose (clústeres ya en curso); (a)–(c) se le aplican después con `--ranking-only`/`--explorer-only` y (d) va en `cv2.9`.
- **Estado:** vigente. Actor: orquestador-noche-27 (08:23).

## D-473 · 2026-09-28 · Producto «de catálogo» frente a producto «héroe»: los modelos intercambiables de un mismo tipo se agrupan
- **Contexto:** aclaración del dueño (≈ 09:00) tras ver el reloj Kairos y sus vecinos (`docs/evidencia/informe-28/04-reloj-kairos-vs-vecinos.png`): son relojes distintos, pero «es como vender camisetas verdes, rojas y azules»: productos de catálogo, no el producto único con el que un dropshipper se casa. Contraejemplo del propio dueño: peluche de oso de juguete ≠ peluche térmico para cólicos (misma palabra, función distinta).
- **Decisión:** el tipo de producto se define por **función para el comprador**; cada tipo se marca «de catálogo / variedad» (muchos modelos intercambiables: relojes de moda, camisetas, colonias, tendidos, bolsos…) o «héroe» (función distintiva). Los productos de tipos de catálogo se **agrupan** bajo su tipo en la lista (tarjeta de grupo con modelos y proveedores) y no ocupan la cabeza como ganadores únicos; los héroe siguen individuales con su competencia de tipo. Lo implementa el agente-competencia-tipo (rama `feat/competencia-tipo`), medido en `cv2.7` y aplicado a `cv2.8` con `--explorer-only`.
- **Estado:** vigente. Actor: orquestador-noche-27 (09:24).
<!-- agente-precio: D-500 … D-504 (rama feat/ranking-v4; propuestas hasta que el orquestador las adopte) -->

## D-500 · 2026-09-28 · (propuesta) `ranking-v4` para `cv2.8`: el valor se mide por el costo y la posición de precio, nunca por el precio sugerido
- **Contexto:** D-472 (a); H-520 (el sugerido no es precio de mercado); H-523 (efecto en `cv2.7`).
- **Decisión propuesta:** fusionar `feat/ranking-v4` y, cuando `cv2.8` esté puntuado, aplicar `score_winners_v2 --build cv2.8 --ranking ranking-v4 --ranking-only` y después `--explorer-only --explorer-gate ranking-v4` (sin repuntuar ni migrar). El sugerido y los márgenes quedan solo como dato secundario «del proveedor, no verificado». No se publica un «precio de mercado estimado»: no se puede derivar sin el sugerido (H-520); en su lugar se muestra la mediana de **costos** de productos parecidos.
- **Estado:** propuesta. Actor: agente-precio. Evidencia: [2026-09-28-ranking-v4.md](../evidencia/2026-09-28-ranking-v4.md) §6.

## D-501 · 2026-09-28 · (propuesta) Compuerta de costo de `ranking-v4`: sin reglas de margen; `costo_desconocido`, `costo_alto` (> 150,000), `baratija` por el costo de un pedido contraentrega y `caro_para_su_tipo` (≥ 2× sus parecidos)
- **Contexto:** H-520, H-521, H-522, H-424 (economía contraentrega, research 06).
- **Decisión propuesta:** `gate.cost` = {`min_known_cop` 1,000; `max_cop` 150,000; `cod_cost_cop` 30,500; `max_markup` 3.2; `demand_exempt_rotation` 50; `comparable_min_ratio` 0.5; `overpriced_ratio` 2.0 con `min_peers_overpriced` 10}. `baratija` = costo + 30,500 > 3.2 × costo de referencia (mediana de los parecidos comparables; si no hay, el propio costo), salvo rotación ≥ 50. Se mantienen `listing_kind`, `sin_stock`, `titulo_generico` y `sin_foto` de v2m. Sensibilidad en H-523 (el número de entregables depende sobre todo de `max_markup` y del costo por pedido).
- **Estado:** propuesta. Actor: agente-precio.

## D-502 · 2026-09-28 · (propuesta) Posición de precio: parecidos = vecinos por título de otras identidades; solo cuentan si son comparables; sin parecidos comparables la posición es neutra
- **Contexto:** H-522, H-523 (el primer diseño premiaba artículos que eran otro producto).
- **Decisión propuesta:** parecidos = vecinos de `candidate_pairs` por `title_knn_bge`, `title_knn_minilm` o `title_core_exact`, vendibles, fuera del clúster y de otra identidad; comparables si son ≥ 5 y el costo es ≥ 0.5 × su mediana. Orden `banda + cubeta_posición/10 + señales/100 + fracción/10⁴` (cubeta 5 = entre el 20 % más barato … 1 = el 20 % más caro; 3 = neutra). Los carriles visuales no cuentan (parecido por foto no es mismo tipo).
- **Estado:** propuesta. Actor: agente-precio.

## D-503 · 2026-09-28 · (propuesta) La demanda del inventario privado entra en `ranking-v4` como quinta señal, desempate y dispensa de `baratija`
- **Contexto:** H-414, H-415, H-521, D-468/D-480 (desempate por demanda en v3).
- **Decisión propuesta:** señal `demand` = rotación ≥ 1 unidad; desempate de D-468 (rotación, usuarios, P(S ≤ 2), `product_id`); rotación ≥ 50 dispensa `baratija` (80 candidatos de `cv2.7` pasan solo por eso; sin la dispensa, 248 de alta rotación en vez de 328). Sigue siendo un indicio de semántica inferida, no ventas confirmadas.
- **Estado:** propuesta. Actor: agente-precio.

## D-504 · 2026-09-28 · (propuesta) La UI del explorador lleva el costo y la posición de precio; la ganancia del proveedor deja de ser filtro por defecto; procesos Django con un hilo de BLAS
- **Contexto:** D-472 (a); H-524.
- **Decisión propuesta:** (1) tarjeta con **Costo**, **Parecidos** (mediana) y «más barato que el N % de M parecidos»; «Sugerido proveedor* — no verificado» y la ganancia en gris; sin filtro de ganancia por defecto (antes ≥ 20,000, D-393); filtro «Precio frente a parecidos» (`max_position`) y órdenes «Más barato frente a parecidos» (`position`) y «Costo más bajo» (`cost`); «solo con valor» en lugar de «solo con margen real». Implementado en `feat/ranking-v4`. (2) Lanzar los `manage.py` de ranking, explorador, informes y la API con `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` (≈ 1 GB menos comprometido por proceso, H-524).
- **Estado:** propuesta (1 implementada en la rama, sin fusionar). Actor: agente-precio.

## D-474 · 2026-09-28 · `cv2.8` se ordena con `ranking-v4` (valor por costo) y el explorador usa su compuerta; `OPENBLAS_NUM_THREADS=1` en los comandos Django
- **Contexto:** D-472 (a), H-520…H-524, D-500…D-504 (agente-precio; rama `feat/ranking-v4` fusionada a las 09:40): el sugerido no es precio de mercado (para el mismo producto la «ganancia» cambia 19,900 COP de mediana según el proveedor); `ranking-v4` no usa el sugerido: compuertas `costo_desconocido`, `costo_alto` (> 150,000), `baratija` (costo + 30,500 > 3.2 × costo de referencia, salvo rotación ≥ 50) y `caro_para_su_tipo`; orden por banda, posición de precio frente a parecidos y señales (con demanda). En `cv2.7`: 29,032 entregables (v3: 20,457), alta rotación 130 → 328. H-524: cada proceso Django compromete ≈ 1.07 GB al arrancar por OpenBLAS; con un hilo, ≈ 0.1 GB.
- **Decisión:** tras puntuar `cv2.8` (fase A), se re-ordena con `--ranking ranking-v4 --ranking-only` y se recalcula el explorador con `--explorer-only --explorer-gate ranking-v4`; luego se aplica la agrupación de catálogo (D-473). En la tarjeta: costo y posición de precio; sugerido y «ganancia» en gris, «no verificado». Todos los comandos Django pesados se lanzan con `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1`.
- **Estado:** vigente. Actor: orquestador-noche-27 (09:40).

## D-515 · 2026-09-28 · Dos productos separados: «Ganadores» (héroe, 1–4 proveedores) y «Catálogo por tipo» (variedad); la lista de ganadores se entrega en cientos, no en un top-20
- **Contexto:** H-535, D-473.
- **Decisión:** (1) la página de ganadores muestra solo productos héroe (concepto único, pocos proveedores), con filtros de categoría y de número de proveedores, en cantidad (cientos) y con la misma exigencia de calidad; (2) los productos de tipos de catálogo van a una **página aparte «Catálogo por tipo»** (p. ej. «Relojes de moda: N modelos únicos, M proveedores»), como herramienta para tiendas de variedad; (3) P(S ≤ 2) < 0.8 se muestra como riesgo alto (lo viral). Implementa (2) el agente-competencia-tipo.
- **Estado:** vigente. Actor: orquestador-noche-27 (09:43).
<!-- agente-refresco-cv28: D-410 … D-419 (build cv2.8). Evidencia: docs/evidencia/2026-09-28-refresco-cv2.8.md -->

## D-410 · 2026-09-28 · `cv2.8` se puntúa con `--q-logit-shift 1.74` (método de D-360 repetido sobre el marco de pares `rv2.3`)
- **Contexto:** encargo del orquestador («recalibra el `--q-logit-shift` con el método de D-360 y dilo; si no hay forma limpia, 1.73»). D-360 ajustó σ(a + logit p) sobre las etiquetas CLAUDE de las colas de muestreo probabilístico (`gray` + `random`) con `p_same` de `ps2` fuera de muestra (`e1-pares-oof.csv`), ponderadas por el tamaño de sus estratos en los pares candidatos entre proveedores.
- **Hecho (08:25, 123 s):** `py scripts/exp/q_recalibration.py --build cv2.8 --pairs-csv docs/evidencia/exp-fusion-psf2/e1-pares-oof.csv` sobre `candidate_pairs` = `rv2.3`: estratos G (visual [0.80, 0.95)) 3,560,466 y R 9,756,935 pares (antes 1,965,873 / 5,621,425); 329 pares con señal en `rv2.3` (64 positivos; 379 en `rv2.1`: 50 pares de la cola `gray` ya no están entre los candidatos y pierden el peso); tasa ponderada 7.76 %. Cambio de prior **a = 1.7443** (Platt 1.7310 / 0.9958); ECE ponderado fuera de fold 0.052 → 0.014. Sobre los 2,706,408 GRAY de `cv2.8`: Σ p 182,047 → 606,580.
- **Decisión:** `--q-logit-shift 1.74`. Es el mismo método con las mismas etiquetas: desde `b03` no hay etiquetas nuevas de muestreo probabilístico (las de `verif`, `rule:*` y `recobrado` no lo son), así que la diferencia con 1.73 (0.015 en logit) está dentro del ruido; lo que cambia es el peso de los estratos en el marco nuevo.
- **Evidencia:** [`refresco-cv2.8/recalibracion-q-cv2.8.md`](../evidencia/refresco-cv2.8/recalibracion-q-cv2.8.md). **Estado:** aplicada en `cv2.8`. Actor: agente-refresco-cv28.

## D-411 · 2026-09-28 · π de `cv2.8` = 215,511 / 244,064 = 0.8830 (N̂ de Schnabel con las 4 ocasiones)
- **Contexto:** D-310/D-360 (π = vendibles del universo del build / N̂). Captura–recaptura de las 05:53 (`refresco-cv2.8/captura-recaptura.md`): Chapman o1×o2 243,202 [241,659–244,745]; con la ocasión o3 (segunda pasada, 141,512 únicos) o1×o3 245,363 y o2×o3 244,099; Schnabel (4 ocasiones) **244,064**. Universo del build: 215,511 listados vendibles cargados hasta T (`build_clusters_v2`).
- **Decisión:** N̂ = 244,064 (Schnabel, usa las cuatro ocasiones; los Chapman con o3 algo mayores sugieren un catálogo que crece entre el 25 y el 28), **π = 0.8830**. Sensibilidad: 0.878 (245,363) – 0.886 (243,202); si se quitan los ≈ 6,000 listados que probablemente ya no están en Dropi (H-431), ≈ 0.858.
- **Estado:** aplicada en `cv2.8`. Actor: agente-refresco-cv28.

## D-495 · 2026-09-28 · Categoría de Dropi limpia (`category_primary`) reemplaza `dominio_uso` como filtro del explorador; ambas columnas conviven
- **Contexto:** D-472 (b) (encargo del dueño: filtrar por categoría). H-515: `taxonomy_concept` 0/221,840, `dominio_uso` (concept-v2, LLM) 5 % de cobertura en `cv2.8`; `raw_data['categories']` de Dropi 98.5 % de cobertura pero solo `name`, sin jerarquía (H-515), con un patrón de relleno del 0.7 % de los listados (H-516).
- **Decisión:** `services/product_categories.py::primary_category()` (5 reglas: trivial, coincidencia de título, más específica por rareza con ≤ 3 categorías, moda del vecindario o «sin categoría» honesta con > 3 sin señal de título; ver el docstring y la evidencia). `products.category_primary`/`category_version` (migración 0026, `manage.py compute_product_categories --only-missing`, dos pasadas) y `clusters_v2.category_primary` (moda del clúster, `manage.py compute_category_rollup --build <version>`). `dominio_uso` **no se quita**: sigue existiendo para quien lo use vía `/api/v2/clusters/`; el explorador (`?categoria=`, `MultiSelect` en la UI) usa la columna nueva porque tiene cobertura real.
- **Evidencia:** [2026-09-28-categorias.md](../evidencia/2026-09-28-categorias.md). Tests: 25 puros (`test_product_categories.py`) + 12 de comando + 3 de API = 40 nuevos; suite completa en el informe de la rama.
- **Estado:** propuesta. Actor: agente-categorias.

## D-496 · 2026-09-28 · El explorador admite elegir varias categorías a la vez (`?categoria=a,b`); la lista del tester sigue con `dominio_uso`
- **Contexto:** D-472 (b) (3): «el filtro admite elegir varias («Salud y belleza» + «Cuidado personal»)». `WinnersV2View` ya tenía el patrón de lista separada por comas para `status`/`tier`/`basis` (`split_param`).
- **Decisión:** `?categoria=` en `/api/v2/winners/` filtra `cluster.category_primary__in` (mismo patrón); entra en `explorer_counts`. `/api/v2/overview/` trae `categorias` (misma forma que `dominios`, con conteos). El `<select>` de un solo valor del explorador (que antes filtraba por `dominio_uso`, casi vacío) se reemplaza por `MultiSelect` (`shared.jsx`, `<details>` con casillas, sin JS de clic-afuera). La lista del tester (`?vista=tester`) no cambia: sigue con el `<select>` de `dominio_uso` — fuera del alcance del encargo, que habla del «filtro de categoría del explorador».
- **Evidencia:** [2026-09-28-categorias.md §5](../evidencia/2026-09-28-categorias.md). `npm run build`/`npm test` en verde.
- **Estado:** propuesta. Actor: agente-categorias.

## D-497 · 2026-09-28 · Umbral de 3 categorías para confiar en la rareza como proxy de especificidad; por encima, solo título o moda del proveedor
- **Contexto:** H-517: con un umbral más alto, `product_id` 1951394 («SET HERRAMIENTAS INFANTIL», 4 categorías, ninguna en el título) daba «Piñateria» (la más rara de las 4) para un set de herramientas de juguete — la rareza sobre una lista con algo de ruido puede ser peor que abstenerse.
- **Decisión:** `SMALL_N_THRESHOLD = 3`. Con ≤ 3 categorías y sin coincidencia de título, la más rara del catálogo (medido: 10/13 aciertos en la muestra, H-517, con fallos documentados y no ocultos). Con > 3, nunca se adivina por rareza: solo coincidencia de título o moda del proveedor; sin ninguna de las dos, «sin categoría».
- **Riesgo conocido:** a `n = 3` todavía queda al menos un caso medido donde la rareza falla (`product_id` 1961443, «LAMPARA DE CRISTAL» → «Jugueteria» en vez de «Hogar»/«Tecnologia», H-517); bajar más el umbral perdería señal real en pares que sí aciertan (p. ej. «Cámara Gps 2k Auto/camioneta» → «Vehículos», correcto). Sin jerarquía real en los datos de Dropi, no hay forma de eliminar este tipo de error con una heurística de frecuencia; documentado como límite conocido, no oculto.
- **Evidencia:** [2026-09-28-categorias.md §3–4](../evidencia/2026-09-28-categorias.md); tests de regresión `test_primary_category_regression_lampara_de_cristal_documents_a_known_small_n_miss` y `test_primary_category_above_threshold_without_title_hint_needs_neighbor_not_frequency`.
- **Estado:** propuesta. Actor: agente-categorias.

## D-498 · 2026-09-28 · Orden de llenado: `compute_product_categories` no depende del build, `compute_category_rollup` espera a que el build esté `ready` y sin escrituras
- **Contexto:** `products.category_primary` es una columna de `products` (una por catálogo, no por build); `clusters_v2.category_primary` es por `build_version` y depende de que `cluster_membership_v2` de ese build ya esté completo. `cv2.8` seguía construyéndose (paso 3.8, tras el juez en vivo terminado a las 08:27) mientras se escribía esta rama: `ALTER TABLE ADD COLUMN` sobre `products`/`clusters_v2` compitió por el lock con las consultas del paso 3.8 (ver §6 de la evidencia para el resultado real de los reintentos).
- **Decisión:** `compute_product_categories --only-missing` puede correr en cualquier momento sobre el catálogo activo, incluso con un build a medio construir (no toca `clusters_v2` ni `cluster_membership_v2`). `compute_category_rollup --build <version>` debe esperar a que ese build esté `ready`/publicado (fila «→ ready» o «→ published» en la cronología) — correrlo mientras `build_clusters_v2` escribe le daría una foto a medias del mismo build.
- **Para `cv2.8`:** cuando el refresco publique el build, correr `py manage.py compute_category_rollup --build cv2.8` (y `compute_product_categories --only-missing` primero, por los productos que hayan llegado con la tercera pasada del scraper). No se agregó al pipeline de `agente-refresco-cv28` automáticamente: el orquestador decide si entra en el runbook estándar (D-499).
- **Estado:** propuesta. Actor: agente-categorias.

## D-499 · 2026-09-28 · Trabajo futuro no cubierto por este encargo
- **Contexto:** alcance de D-472 (b), tiempo del encargo.
- **Propuesta de trabajo futuro** (ninguno hecho aquí): (1) jerarquía real de categorías (Dropi no la expone; requeriría mapear a mano o inferir con un LLM, caro a esta escala); (2) sinónimos/palabras clave por categoría para que la regla 3 (coincidencia de título) dispare más seguido — hoy solo dispara si el nombre exacto de la categoría aparece en el título, y muchos nombres de categoría no son literales (p. ej. «Tecnologia» no aparece en «parlante bluetooth»); (3) agregar `compute_category_rollup --build <version>` al runbook estándar de refresco (`mse-refresco`) como un paso más, para que no haya que acordarse de correrlo a mano en cada build; (4) medir la cobertura y el acierto del rollup por clúster sobre `cv2.8` en cuanto el build lo permita (H-518/H-519, pendientes en la evidencia).
- **Estado:** propuesta. Actor: agente-categorias.
<!-- agente-fusion: D-510 … D-514 (sobre-partición, D-472 (d)). Evidencia: docs/evidencia/2026-09-28-sobreparticion.md -->

## D-510 · 2026-09-28 · (propuesta) `--visual-keep-top` / `--title-keep-top` en `build_candidate_pairs` quedan implementados y apagados; no se usan en `cv2.9`
- **Contexto:** D-461; H-532: en una muestra al azar de clústeres, 2 de 128 vecinos visuales de puesto ≤ 3 que `rv2.3` no recuperó eran el mismo artículo (en los entregables de la auditoría eran más, H-481).
- **Decisión propuesta:** las opciones existen (defecto 0 = `rv2.3`; commit `6718348`, tests) para laboratorio o para una cola de la cabeza, pero el build `cv2.9` no las activa: añadirían ≈ 3 pares por producto con ≈ 2 % de positivos.
- **Estado:** propuesta. Actor: agente-fusion.

## D-511 · 2026-09-28 · (propuesta) `cv2.9` se construye con `--bands bands-v5`: unión de clústeres de 1–2 listados al clúster mayor al que apuntan sus aceptaciones fuertes
- **Contexto:** H-531 (486,248 ACCEPT entre clústeres distintos en `cv2.8`), H-532 (17/21 = 81 % en la zona, 9/10 en los estratos apartados; efecto 142,465 → 132,722 clústeres).
- **Decisión propuesta:** `bands-v5` = `bands-v4pg` + `attach_accepted` (`max_source_size` 2, `min_member_share` 0.5; motivos VISUAL_HIGH, PHASH, TITLE_EXACT, SCORER_ACCEPT, JUDGE_SAME, HUMAN_SAME; destino con más aristas, luego el mayor; respeta vetos y el tope de 200; no encadena). Las bandas de los pares no cambian. Comando: `build_clusters_v2 --build cv2.9 --bands bands-v5 --scorer-version ps2 --supplier-identity sg-v2 --created-before <T> --pairs-build <rv2.x>`. Repetir la medición de sobre-partición sobre `cv2.9` (D-514 (2)).
- **Evidencia:** [2026-09-28-sobreparticion.md §4](../evidencia/2026-09-28-sobreparticion.md).
- **Estado:** propuesta. Actor: agente-fusion.

## D-512 · 2026-09-28 · (propuesta) No se adoptan para el catálogo entero D-462 (`LOW_SIGNAL` de puesto ≤ 3 a GRAY), `TOP_VISUAL` ni un umbral propio del scorer en la zona gris de foto casi igual
- **Contexto:** H-532: 7.6 %, 76 % y 55 % de SAME/VARIANT en sus zonas; D-461…D-463 eran experimentos de laboratorio (D-467 (3)).
- **Decisión propuesta:** `top_visual_accept` y `scorer_region_accept` quedan como opciones de laboratorio apagadas (ninguna configuración con nombre las activa; tests); D-462 no se implementa. Para la cabeza sigue la verificación `verif:nbr` (D-469). D-463 (rasgos de puesto en el scorer) sigue abierta: en clústeres al azar el puesto separa menos que en los entregables.
- **Estado:** propuesta. Actor: agente-fusion.

## D-513 · 2026-09-28 · Implementada: el porcentaje de «Posibles duplicados» dice si es parecido de foto o de título y la probabilidad del scorer va aparte
- **Contexto:** D-472 (d), H-534.
- **Decisión:** la API de detalle de clúster añade `visual_sim`, `title_sim`, `strength_kind` y `decision` (`pair_decisions` del build: banda, motivo, `p_same`, versión del scorer, fuente) a cada `outside_candidates`; el panel muestra «parecido de título 93 % · foto 68 %», una nota de que no es probabilidad, «prob. mismo producto (ps2) < 1 %» y lo que hizo el build. Commit `c1d9174` (tests de API y de `node --test`; `npm run build`).
- **Estado:** implementada en `feat/sobreparticion`, pendiente de fusión. Actor: agente-fusion.

## D-514 · 2026-09-28 · (propuesta) La marca o token raro compartido ordena al juez y a la cola de verificación, no une; y la sobre-partición se mide en cada build
- **Contexto:** H-533 (Ceelike, H-536: 79–86 % en pares etiquetados, ≈ 3/11 en la cabeza por título; 12,444 pares GRAY/REJECT con visual ≥ 0.7 en `cv2.8`).
- **Decisión propuesta:** (1) en `arbiter.prioritize_gray`, los pares GRAY (y, en la cabeza, los `LOW_SIGNAL`) que comparten un token con df ≤ 10 y visual ≥ 0.7 van antes que el orden por `fused` —el juez de texto no llegaba a «CEELIKE PASTA DE DIENTES» (fused 0.56)— y la cola `verif:nbr` los añade con origen `verif:marca`; medir la precisión del juez en esos pares antes de dejarlo por defecto. No es regla de ACCEPT. (2) Repetir esta medición (scripts `sobreparticion/scripts/`, misma semilla) en cada build y publicar «% de clústeres con copia» y «grupos si se unieran» junto a la precisión (como D-464 para el recobrado).
- **Estado:** propuesta, sin implementar. Actor: agente-fusion.

## D-516 · 2026-09-28 · La sobre-partición es el problema nº 1 de calidad: `cv2.9` corrige el enlace del clustering (etiquetas SAME como unión obligatoria) además de `bands-v5`
- **Contexto:** H-530…H-534 (agente-fusion; rama `feat/sobreparticion` fusionada a las 10:12): el 44 % [34–54] de los clústeres de `cv2.8` tiene el mismo artículo en otro clúster (≈ 101.5k grupos reales frente a 142,465); causas: 48 % GRAY, **33 % ACCEPT que el enlace promedio no une** (486,248 de 653,555 ACCEPT de `cv2.8` quedan entre clústeres distintos, incluso con `HUMAN_SAME`), 14 % `LOW_SIGNAL`, 3 % no recuperados. `bands-v5` (81 % de precisión) arregla el 10.5 %. H-536 (Ceelike). 383 pares juzgados a ciegas importados (3,039 etiquetas CLAUDE).
- **Decisión:** (1) `cv2.9` = `bands-v5` + corrección del enlace: las etiquetas SAME/VARIANT (HUMAN y CLAUDE) y `JUDGE_SAME` son **uniones obligatorias** (respetando vetos DIFFERENT y el tope de tamaño), y se mide una variante del enlace promedio que no cuente como 0 las aristas ausentes; lo diseña y mide el agente-enlace (H-545…H-549 / D-525…D-529). (2) La marca rara compartida ordena al juez y a `verif:nbr`, no une (D-514). (3) Se construye `cv2.9` reutilizando `rv2.3` y `ps2` de `cv2.8` y se entrega al dueño el antes/después (número de grupos, «únicos» que dejan de serlo, ejemplos con fotos).
- **Estado:** vigente. Actor: orquestador-noche-27 (10:12).

<!-- agente-competencia-tipo: D-505 … D-509 (propuestas). Evidencia: docs/evidencia/2026-09-28-competencia-tipo.md -->

## D-505 · 2026-09-28 · (propuesta) Medida `tipo-v1` de competencia del tipo: mismo sustantivo principal y coseno bge ≥ 0.62 (o ≥ 0.80), en identidades; baja ≤ 10 / media 11–40 / alta > 40
- **Contexto:** D-472 (c), H-525 (la familia no sirve), H-527 (comparación y revisión de 30 tipos), H-526 (distribución), H-528 (sin sustantivo).
- **Propuesta:** `services/winners_v2/type_competition.py` (`TYPE_V1`) y `score_type_competition --build <b>` escriben solo `winners_v2.type_*` (migración `0026_winner_type_competition`, 7 columnas nulas: `type_suppliers`, `type_listings`, `type_level`, `type_version`, `type_breakdown`, `type_group`, `type_kind`). Nivel NULL («sin determinar») sin sustantivo. Aplicado a `cv2.7` (61,297 filas). No toca v1, ranking ni `sat-v1`; `score_winners_v2 --rebuild` recrea las filas y obliga a volver a medir.
- **Estado:** propuesta; rama sin fusionar ni push. Actor: agente-competencia-tipo.

## D-506 · 2026-09-28 · (propuesta) Criterio de orden `score_type`: dentro de la misma banda de seguridad, menos competencia del tipo primero; opcional, no por defecto
- **Contexto:** D-472 (c) («penalización o criterio en el orden sin romper la regla de ≤ m proveedores del producto exacto»).
- **Propuesta:** `?ordering=score_type` = banda de P(S ≤ m) ↓, nivel del tipo (baja < media = sin determinar < alta), `value_score` ↓. No cambia qué entra en la vista (la regla ≤ m sigue siendo la del producto exacto), solo el orden dentro de cada banda; en `cv2.7` casi todos los k = 1 comparten banda, así que equivale a «baja primero». Además `?type_level=low,mid,high` y `?max_type_suppliers=N` (también en los conteos de los chips) y `ordering=type`. El orden por defecto sigue siendo `score_m`; hacerlo defecto queda para cuando el dueño valide la lista.
- **Estado:** propuesta. Actor: agente-competencia-tipo.

## D-507 · 2026-09-28 · (propuesta) Grupos de tipo «de catálogo» / «héroe» (D-473) y su uso: ganadores solo héroe por defecto y página «Catálogo por tipo» (D-515)
- **Contexto:** D-473, D-515, H-529.
- **Propuesta:** grupo de tipo = mismo sustantivo + UPGMA de centroides de título con corte 0.60; «de catálogo» con ≥ 10 modelos, ≥ 1.6 modelos por proveedor y ≥ 6 proveedores o ≥ 30 modelos (`catalog_kind`). API: `?exclude_catalog=1` (la UI de Ganadores lo manda por defecto; la casilla «incluir tipos de catálogo» los muestra agrupados con `?group_catalog=1`, una tarjeta por grupo con «ver los N»), `?type_group=<id>`, `?type_kind=`; `GET /api/v2/catalog/` lista los tipos de catálogo con sus modelos únicos en las vistas (modelos, con margen real, proveedores del tipo, costo mín–máx, imagen del mejor modelo). UI: ruta `/v2/catalogo` («Catálogo por tipo»: tipos → tarjetas de sus modelos).
- **Estado:** propuesta. Actor: agente-competencia-tipo.

## D-508 · 2026-09-28 · (propuesta) Coordinación: una sola noción de «mismo tipo» para el ranking, las categorías y la fusión
- **Contexto:** `ranking-v4` (fusionado en `desarrollo`, D-500…D-504) toma como «productos del mismo tipo» los vecinos de título de `candidate_pairs` (`PEER_LANES`), que H-527 muestra dominados por palabras de ruido («Dropi Cup»).
- **Propuesta:** (1) que la posición de precio de un `ranking-v5` use los vecinos de `tipo-v1` (mismo sustantivo y coseno ≥ 0.62) o el grupo de tipo; esta rama no toca `ranking.py`. (2) Cuando las categorías limpias de Dropi (agente-categorias) estén en la BD, probarlas como restricción extra del vecindario para los sustantivos ambiguos (consola, reloj, dispensador). (3) Para el agente-fusion: `type_breakdown.nearest_other_sim ≥ 0.95` con otro proveedor señala posibles duplicados sin fusionar (p. ej. «ENTERIZO VENUS» 1.000, «Sellador de bolsas» 1.000).
- **Estado:** propuesta. Actor: agente-competencia-tipo.

## D-509 · 2026-09-28 · (propuesta) Aplicar `tipo-v1` a `cv2.8` después del explorador y mejorar el sustantivo en `tipo-v2`
- **Propuesta:** tras `score_winners_v2 --build cv2.8 … --explorer` (o `--explorer-only`), con la memoria comprometida < 50 GB: `OPENBLAS_NUM_THREADS=4 py manage.py score_type_competition --build cv2.8` (`cv2.7`: 490 s y 1.6 GB de pico; `cv2.8` tiene ≈ 22 % más modelos; la migración 0026 ya está en `mse_dev`). Al fusionar: `desarrollo` ya tiene `0026_product_categories` (también aplicada en `mse_dev`): hace falta `py manage.py makemigrations saturation_engine --merge` (migración de unión vacía) y resolver a mano los conflictos de `WinnersV2.jsx`, `SaturationExplorer.jsx`, `v2.css`, `winners.py`, `builders.py`, `serializers.py`, `models/clustering_v2.py` y `test_api_v2.py` (los cambios de esta rama son aditivos: tomar ambos lados). Para `tipo-v2`: sinónimos y marcas en el sustantivo (smarth → smart, protein → proteína, reebok → tenis), frase de tipo con el LLM para el 9 % sin sustantivo, corte de grupo por sustantivo y dispersión de fotos como señal de catálogo.
- **Estado:** propuesta. Actor: agente-competencia-tipo.

## D-517 · 2026-09-28 · Se adopta la competencia del tipo (`tipo-v1`) y el agrupado de catálogo para `cv2.8`; ganadores = héroe por defecto
- **Contexto:** D-472 (c), D-473, D-515, H-525…H-529, D-505…D-509 (agente-competencia-tipo). Fusionada a las 10:51 mediante un worktree de integración (conflictos en 5 archivos resueltos combinando `ranking-v4`, categorías y tipo; migración de unión `0027` aplicada en `mse_dev`); suite **1,462 passed**, frontend con build y 12 tests en verde. El clasificador le había denegado al agente traer `desarrollo` a su rama («Modify Shared Resources»); el orquestador hizo su integración habitual en `desarrollo`, no esa acción.
- **Medido en `cv2.7`:** de 18,194 entregables «hasta 2 con ganancia ≥ 20,000», 6,030 (33 %) son de catálogo en 669 grupos; quedan 12,164 héroe (12,833 tarjetas agrupando). Acuerdo con los 18 ejemplos del dueño 17/18 (falla la depiladora doble cabezal). Competencia del tipo: baja 49 %, media 27 %, alta 18 %, sin determinar 6 %.
- **Decisión:** tras el explorador de `cv2.8` (con `--explorer-gate ranking-v4`) se corre `score_type_competition --build cv2.8`; la página de ganadores muestra solo héroe por defecto (`exclude_catalog`) y la ruta `/v2/catalogo` los tipos de catálogo. Se registra como mejora pendiente `tipo-v2` (D-509: sustantivo errado con marca inicial o inglés).
- **Estado:** vigente. Actor: orquestador-noche-27 (10:51).

## D-412 · 2026-09-28 · (propuesta) Guardia de memoria comprometida en los builds con juez en vivo y medir `use_mmap` antes de `cv2.9`
- **Contexto:** H-432 (margen de 2.4 GB durante el juez de `cv2.8`, límite de commit fijo en 61.08 GB), H-374, D-341.
- **Propuesta:** (1) mientras corra el juez en vivo, lanzar junto al vigilante de D-341 la guardia de esta evidencia (`refresco-cv2.8/guardia-juez.ps1`: cada 5 s, si el commit libre baja de 1 GB descarga qwen3:8b; registra el mínimo por minuto); (2) medir si `options.use_mmap: true` en `ollama_llm.chat_json` (hoy no se pasa) evita los 6.6 GB privados de `llama-server` con el modelo entero en VRAM; si sí, pasarlo por configuración (`JUDGE_USE_MMAP`) en una rama de código; (3) con ≈ 245k listados, si la carga de fondo no baja (otros agentes con Django: ≈ 1 GB cada uno sin `OPENBLAS_NUM_THREADS=1`, H-524), correr el juez con `--judge-cache-only` o parar procesos ajenos antes (lo decide el orquestador).
- **Estado:** propuesta. Actor: agente-refresco-cv28.

## D-413 · 2026-09-28 · (propuesta) Poner al día la skill `mse-refresco`: `--version sg-v2` en el informe de identidades, la versión de higiene vigente en `foto-bd.sql` y el tiempo real de `score_winners_v2`
- **Contexto:** H-433; tiempos de `cv2.8` (§0 de la evidencia).
- **Propuesta:** en §4, `supplier_identity_report.py --build cv2.N --version sg-v2 --sample 5000 --top 100` (o que el script tome por defecto la versión que contó el build, como hace `verif_queue`); en `foto-bd.sql`, `sin_higiene` = `hygiene_version IS DISTINCT FROM '<vigente>'` (hoy h3); en §3 la tabla de tiempos de `cv2.8` (3.8 tardó 7,437 s con la RAM física agotada frente a 1,383 s en `cv2.7`) y exportar `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1` en `run_step.sh` (H-524).
- **Estado:** propuesta (no se tocó la skill: es código de herramientas, fuera del encargo). Actor: agente-refresco-cv28.

## D-518 · 2026-09-28 · Adopción de la investigación 07: competencia por **concepto** (búsqueda tipo dropshipper) primero; juez de criterios héroe y `hero-v1` después; validación con el dueño
- **Contexto:** research 07 (fusionada a las 11:03; 54 fuentes), H-555…H-559, D-535…D-539. Un falso héroe en la cabeza le cuesta al dropshipper una prueba de 0.5–2 M COP; compiten por concepto (pasta de hidroxiapatita: 13 identidades en 12 clústeres); «demostrable en video» es el único criterio con evidencia experimental; la saturación la miden por anunciantes activos.
- **Decisión:** (1) **D-535 primero**: contar las identidades que venden el concepto con una búsqueda que imita la del dropshipper (términos del concepto con sinónimos y variantes de escritura sobre todo el catálogo), como filtro y penalización fuerte en la cabeza (agente-concepto, H-560…H-564 / D-540…D-544). (2) **D-536** (juez LLM/VLM local de `problema`, `video`, `tienda_fisica`) cuando la GPU y la memoria estén libres tras `cv2.8`, con κ ≥ 0.6 frente a anotadores Opus. (3) **D-537** `hero-v1` como orden después de la compuerta de `ranking-v4`, con pesos provisionales. (4) **D-538**: validación ciega con el dueño (120 productos) cuando él pueda. (5) **D-539** (sonda de anuncios en la Biblioteca de Meta) queda pendiente de la decisión del dueño (fuente externa). Se añade como insignia informativa «producto regulado (INVIMA / Meta +18)» para salud y cosméticos.
- **Estado:** vigente. Actor: orquestador-noche-27 (11:03).
<!-- agente-investigacion-4: D-535 … D-539 (propuestas de research 07; las adopta o no el orquestador) -->

## D-535 · 2026-09-28 · (propuesta) Competencia por concepto con «búsqueda simulada»: cuántas identidades venden lo que un dropshipper buscaría
- **Contexto:** H-556 (1–143 identidades por concepto frente a 1–2 proveedores por clúster en la hoja H-535), H-530 (44 % de sobre-partición), H-018.
- **Decisión propuesta:** para cada candidato de «hasta 4», 2–3 términos de búsqueda (primero por reglas: `title_core` + sustantivo de `tipo-v1` + sinónimos de research 06 §3.2; después, los del juez de D-536); contar identidades `sg-v2` del catálogo local con coincidencia léxica o bge ≥ τ; columna «N proveedores venden este concepto» en la tarjeta y componente `conc` del puntaje (≤ 3 → 1; 4–6 → 0.6; 7–12 → 0.3; > 12 → 0). No une clústeres: cuenta.
- **Experimento:** rama `exp/busqueda-concepto`, build `-lab` solo de columnas. Métrica: conteo automático frente a manual en los 10 conceptos del anexo B y en 50 candidatos de la cabeza de `cv2.8` (anotación Opus). Éxito: ±30 % del manual en ≥ 80 % de los casos; ningún concepto con ≥ 10 identidades en el top-100.
- **Costo:** por reglas, CPU y minutos; con qwen3:8b para los términos, ≈ 2.6 h de GPU para 3,000 candidatos (research 03: ≈ 1,140 ítems/h).
- **Estado:** propuesta. Actor: agente-investigacion-4. Evidencia: [research 07 §3.3, §4.2](../research/07-metodo-dropshipper-producto-heroe-2026-09-28.md).

## D-536 · 2026-09-28 · (propuesta) Juez de concepto héroe (texto + foto) con preguntas cerradas y confianza por token
- **Contexto:** H-557 (título y una foto; 9,706 entregables héroe sin orden de calidad), H-558 (video con evidencia E1; problema, tienda física y público como consenso de práctica), H-508 (la confianza verbalizada no sirve).
- **Decisión propuesta:** `qwen3:8b` (texto) y `qwen2.5vl:7b` (foto), uno a la vez, JSON Schema, temperatura 0: `problema`, `publico`, `video`, `tienda_fisica`, `talla_moda`, `estacional`, `regulado`, `busquedas`; «no sé» si `exp(logprob)` < 0.6. Few-shot: los 8 que le gustaron al dueño, relojes/camisetas/colonias como catálogo (D-473), peluche térmico frente a oso de peluche.
- **Experimento:** rama `exp/juez-heroe`; 200 candidatos (con los 12 de H-535 y los 47 de `06-heroe-lote`) frente a anotadores Opus ciegos (D-466) y 50 del dueño. Éxito: κ ≥ 0.6 en `problema`, `video` y `tienda_fisica`.
- **Costo:** ≈ 25 min de GPU para 200 (≈ 3 s texto + ≈ 4.4 s foto, H-505); ≈ 6 h para 3,000. Solo con la memoria comprometida < 45 GB y Ollama libre (hoy no se corrió por eso).
- **Estado:** propuesta. Actor: agente-investigacion-4. Evidencia: [research 07 §2, §4.4](../research/07-metodo-dropshipper-producto-heroe-2026-09-28.md).

## D-537 · 2026-09-28 · (propuesta) Puntaje `hero-v1` como orden de la página de ganadores héroe, dentro de la compuerta de `ranking-v4`
- **Contexto:** D-515 (ganadores héroe en cientos), D-474 (`ranking-v4`), H-559 (dos ejes), D-535, D-536.
- **Decisión propuesta:** `hero_v1 = 20·problema + 15·video + 10·(1 − tienda_fisica) + 10·tipo_heroe + 15·P(S≤2) + 15·conc + 10·dem + 5·precio` (0–100; `dem` = min(1, log10(1 + rotación)/3); `precio` 1 si costo 15,000–60,000, 0.5 si ≤ 100,000, 0.2 si no). Insignias sin peso al inicio: «muchos dropshippers» (Dropi Cup, kit de marketing, ≥ 5 usuarios de inventario privado, ≥ 6 anunciantes), «regulado», «estacional», «talla». Pesos = priors; con ≥ 150 valoraciones del dueño se reajustan (regresión logística sobre «¿lo probarías?») y se publica `hero-v2`. La compuerta de `ranking-v4` no cambia.
- **Experimento:** `score_winners_v2 --ranking-only` sobre un build `-lab` de `cv2.8`, rama `exp/hero-v1`; prueba de humo con el anexo B (irrigador al fondo; los 8 que le gustaron con `problema` = sí) y validación de D-538 antes de publicarlo.
- **Costo:** CPU, minutos (sin contar el juez).
- **Estado:** propuesta. Actor: agente-investigacion-4. Evidencia: [research 07 §4.3](../research/07-metodo-dropshipper-producto-heroe-2026-09-28.md).

## D-538 · 2026-09-28 · (propuesta) Validación del puntaje: lote ciego de 120 con el dueño y validación temporal con el stock por pasada
- **Contexto:** H-535, H-555 (lo caro es la precisión de la cabeza), H-557 (`product_stock_log` vacío).
- **Decisión propuesta:** (1) lote ciego de 120 = 40 de la cabeza de `hero-v1` + 40 de la cabeza de `ranking-v4` + 40 al azar de «hasta 4», sin puntaje ni proveedores a la vista; preguntas «¿lo probarías con anuncios?», «¿héroe o catálogo?», «¿ya lo has visto viral?». Éxito: precisión@50 de «lo probaría» ≥ 0.6 y ≥ 15 puntos sobre `ranking-v4`; AUC héroe/catálogo ≥ 0.75. (2) Guardar el stock de cada pasada en `product_stock_log` y medir a 2–4 semanas si `hero-v1` de `cv2.8` anticipa rotación y nuevos usuarios de inventario privado (Spearman ≥ 0.2).
- **Costo:** ≈ 40 min del dueño; CPU; el registro de stock añade una escritura por pasada (lo decide quien tenga el scraper/loader).
- **Estado:** propuesta. Actor: agente-investigacion-4. Evidencia: [research 07 §4.5](../research/07-metodo-dropshipper-producto-heroe-2026-09-28.md).

## D-539 · 2026-09-28 · (propuesta) Sonda de anunciantes para la cabeza: Biblioteca de anuncios de Meta y señales de «muchos dropshippers»
- **Contexto:** H-559 (el brasier «viral» tiene 4 identidades: la saturación está en los anuncios), H-558 (umbrales de 5–6 / 15–20 / 30 anunciantes sin método), H-557 («Dropi cup», kit de marketing del proveedor).
- **Decisión propuesta:** para el top-50 de la página de héroes, contar anunciantes distintos con anuncios activos del concepto en la Biblioteca de anuncios de Meta (Colombia) y la fecha de inicio del más antiguo; alerta «viral» con ≥ 6 anunciantes (umbral de Andrey Business, a calibrar con D-538). Añadir las insignias «Dropi Cup» (título) y «kit de marketing» (foto, juez de D-536). La API oficial no sirve para anuncios comerciales fuera de la UE: manual o navegador sin sesión, con el visto bueno del dueño.
- **Experimento:** rama `exp/sonda-anuncios`; los 12 de H-535 y el top-50 de `cv2.8`. Éxito: irrigador y brasier marcados; ≤ 20 % de alertas en los 8 que le gustaron.
- **Costo:** ≈ 2 min por producto a mano (≈ 2 h para 50); sin GPU.
- **Estado:** propuesta. Actor: agente-investigacion-4. Evidencia: [research 07 §3.1, §3.3](../research/07-metodo-dropshipper-producto-heroe-2026-09-28.md).
<!-- agente-lista: D-530 … D-534 (propuestas). Evidencia: docs/evidencia/2026-09-28-lista-completa.md -->

## D-530 · 2026-09-28 · (propuesta) Vista «todos, de menos a más saturados» como vista inicial de ganadores, con 5 niveles derivados sin columnas nuevas
- **Contexto:** pedido del dueño (28 sep, 10:20): sin límite, mejores primero, bajando por saturación hasta los descartables, paginado y organizado. `docs/evidencia/2026-09-28-lista-completa.md`, H-550, H-553.
- **Decisión propuesta:** `GET /api/v2/winners/?scope=todos` sobre **todos** los clústeres PRODUCT del build con fila en `winners_v2` (no solo candidatos), clasificados en `muy_baja` (`gate_passed` True, `sat_view_m` = 1) · `baja` (= 2) · `media` (∈ {3, 4}) · `alta` (`gate_passed` True, `sat_view_m` nulo: pasa la compuerta pero la FDR no lo seleccionó en ninguna vista) · `descartable` (cualquier otro caso: compuerta fallida o nunca evaluado por el explorador). Derivado de columnas que el explorador `sat-v1` ya persiste (`gate_passed`, `sat_view_m`, `explorer_version`): sin migración. `builders.saturation_level` (Python, para la tarjeta) y `winners.py:_level_expr` (SQL, para ordenar/contar) implementan la misma regla; probado que coinciden (`test_saturation_level_python_matches_sql_for_every_branch`).
- **Ajuste sobre lo propuesto en el encargo:** «Alta (5+…)» se redefinió a «probablemente más de 4» porque, medido en `cv2.7`, ningún clúster de ese nivel tiene *k* observado ≥ 5 (esos caen en `descartable`, sin evaluación del explorador) — ver H-550.
- **Estado:** propuesta, implementada en `feat/lista-completa` (backend y frontend), pendiente de fusión. Actor: agente-lista.

## D-531 · 2026-09-28 · (propuesta) `/api/v2/winners/` filtra el build por `winners_v2.build_version` (columna propia), no por `cluster__build_version` (JOIN)
- **Contexto:** H-551 — el filtro por JOIN se resolvía con `Parallel Seq Scan` de `winners_v2` entero (todos los builds); 35 s la página 1 de «todos» en `cv2.7`.
- **Decisión propuesta:** usar la columna propia de `winners_v2` (indexada, `NOT NULL`, ya la escribe `score_build`; 0 discrepancias frente al filtro por JOIN, comprobado) en la consulta base de `WinnersV2View.get` y en `explorer_counts`. Resultado: 1.0 s la página 1, 0.8 s una página profunda. Sin migración ni índice nuevo: el índice ya existía. Afecta a todo el endpoint, no solo a `scope=todos`.
- **Estado:** propuesta, implementada (`a6f1fab`). Actor: agente-lista.

## D-532 · 2026-09-28 · (propuesta) Orden dentro de cada nivel: competencia del tipo primero, después el «puntaje vigente» de la vista propia del clúster
- **Contexto:** D-506 (competencia del tipo tipo-v1, agente-competencia-tipo) ya definía `score_type` para una vista con `m` fijo; la vista «todos» no tiene un `m` único.
- **Decisión propuesta:** `?scope=todos` (con `ordering=nivel`, el valor por defecto) ordena por `level` ascendente, `x_type` ascendente (mismo criterio de `score_type`: baja competencia del tipo primero, no medido como «media»), y `banda(P(S ≤ vista propia)) + value_score` descendente — la vista propia es `sat_view_m` de la fila (P(S ≤ 4) en «alta»). En «descartable», las filas con compuerta evaluada (aunque fallida) van antes que las nunca evaluadas por el explorador, y estas últimas por `n_suppliers` ascendente.
- **Estado:** propuesta, implementada. Actor: agente-lista.

## D-533 · 2026-09-28 · (propuesta) Paginación real de 48/página con `meta.nivel_resumen` para el salto por nivel
- **Contexto:** «una lista con varias páginas… de manera controlada y organizada» (el dueño); `docs/evidencia/2026-09-28-lista-completa.md §3`.
- **Decisión propuesta:** el frontend pide `page_size=48` en la vista «todos» (el resto del endpoint sigue en 24 por defecto, sin cambios). `meta.nivel_resumen` = `[{nivel, etiqueta, n, pagina_inicio}, …]` en el orden de los niveles, con `pagina_inicio = offset // page_size + 1` (según el `page_size` de la petición) o `null` si el nivel no tiene filas con los filtros actuales — una sola consulta extra por respuesta (`GROUP BY` sobre el `level` ya anotado), no por página. `Pager` (`shared.jsx`) gana «ir a la página N» cuando hay más de 5 páginas. Probado con `page_size = 1` (`TodosLevelTests.test_nivel_resumen_counts_and_jump_pages`, `test_pagination_is_stable_across_pages`).
- **Estado:** propuesta, implementada. Actor: agente-lista.

## D-534 · 2026-09-28 · (propuesta) La vista «todos» hereda los filtros de competencia del tipo (D-515): solo héroe por defecto, con interruptor; «ocultar descartables» = `deliverable=1`
- **Contexto:** el orquestador (mensaje del 28 sep, tras fusionar `feat/competencia-tipo`): «por defecto solo héroe (`exclude_catalog`), con un interruptor para incluir catálogo… la ruta `/v2/catalogo` ya existe, no la dupliques». H-554 (31–39 % de los tres mejores niveles es catálogo).
- **Decisión propuesta:** `?scope=todos` combina con `exclude_catalog`, `type_group` y `group_catalog` sin cambios de código (los filtros ya existentes de D-515/D-473 se aplican antes de calcular el nivel); el frontend manda `exclude_catalog=1` por defecto (igual que el explorador «hasta m») con la casilla «incluir tipos de catálogo». No se duplica `/v2/catalogo`: la vista «todos» es la lista completa de productos héroe (y, opcionalmente, tipos de catálogo agrupados), no el catálogo por tipo. `deliverable=1` (ya existente, ahora también disponible con `scope=todos` vía `gate_field = "gate_passed"`) filtra a `gate_passed = True`, que en la práctica oculta todo el nivel «descartable»: el frontend lo expone como «ocultar descartables».
- **Estado:** propuesta, implementada. Actor: agente-lista.

## D-519 · 2026-09-28 · Alcance de la fase 1: solo el catálogo de Dropi; nada de señales externas (Meta, Shopify, Google Trends, TikTok, redes)
- **Contexto:** respuesta del dueño (11:29) a la propuesta D-539 (sonda de la Biblioteca de anuncios de Meta).
- **Decisión:** la fase actual es **únicamente** detectar en el catálogo de Dropi los productos estrella con baja saturación de proveedores, con criterio de oportunidad de dropshipper, usando solo datos del catálogo (títulos, fotos, precios, stock, variaciones, proveedores, inventario privado, fechas) y técnicas propias (análisis de datos, clasificación, modelos locales). **D-539 se rechaza** para esta fase; las fuentes externas (Meta, tiendas Shopify, Google Trends, TikTok, análisis de sentimiento) son fases futuras que abrirá el dueño cuando considere bien resuelta esta. El juez local de criterios héroe (D-536) sigue permitido porque solo mira título y fotos de Dropi.
- **Estado:** vigente. Actor: dueño (vía orquestador-noche-27, 11:29).
## D-525 · 2026-09-28 · (propuesta) `cv2.9` se construye con `--bands bands-v5 --cluster cluster-v2`
- **Contexto:** D-516 (1); H-545 (la dilución la causan sobre todo los GRAY), H-546 (uniones obligatorias: etiquetas P 0.896 → 0.904, R 0.275 → 0.324; 79 % de sus fusiones nuevas son el mismo artículo frente al 60 % de la línea base, H-548), H-547 (las variantes de enlace sobre pares observados no llegan).
- **Decisión propuesta:** `py manage.py build_clusters_v2 --build cv2.9 --bands bands-v5 --cluster cluster-v2 --scorer-version ps2 --supplier-identity sg-v2 --created-before <T> --pairs-build <rv2.x>` (resto como `cv2.8`). El resumen trae `clusters.partition.must_link` (pares, fusiones, bloqueadas por veto y por tamaño) y `options.cluster_version`. Repetir la medición de sobre-partición (D-514 (2)) y la de pureza (D-529) sobre `cv2.9`.
- **Evidencia:** [2026-09-28-enlace-clustering.md §5](../evidencia/2026-09-28-enlace-clustering.md).
- **Estado:** propuesta. Actor: agente-enlace.

## D-526 · 2026-09-28 · Implementada: uniones obligatorias en el clustering PRODUCT (`cluster-v2`)
- **Contexto:** D-516 (1), H-545.
- **Decisión:** `agglomerative.merge_must_links` (union-find por clúster; pares por peso y por nodo; conteo de vetos sumado al fusionar; tope de tamaño) y la clave `must_link` de la configuración de clúster: `mode` `post` (después del enlace, la adoptada) o `pre` (grupos iniciales, con `tighten_keeps_init`); `reasons` = `HUMAN_SAME` (HUMAN y CLAUDE), `HUMAN_VARIANT`, `JUDGE_SAME`; `exclude_from_linkage` opcional. `CLUSTER_V2` = `CLUSTER_V1` + `must_link` post; `build_clusters_v2 --cluster` (defecto `cluster-v1`: los builds anteriores se reproducen). Commits `dc8b6ee`, `e9385f8`; `tests/test_enlace_clustering.py`.
- **Estado:** implementada en `feat/enlace-clustering`, pendiente de fusión. Actor: agente-enlace.

## D-527 · 2026-09-28 · (propuesta) No se adoptan: enlace sobre pares observados, enlace simple con vetos, unión de `bands-v5` para fuentes mayores, uniones obligatorias fuera del enlace o como grupos iniciales
- **Contexto:** H-546, H-547 (B1 no gana recobrado y suma cadenas; B2–B4 ≈ 50 % en sus fusiones nuevas; B0 encadena; C1/C2 68–72 % con etiquetas P 0.84; `exclude_from_linkage` 60 %; `pre` por debajo de `post`).
- **Decisión propuesta:** el código de `denominator="observed"` (`observed_bands`, `min_coverage`) queda como laboratorio con nombre (`--cluster cluster-lab-obs` y `cluster-lab-obs-r75`); `attach_accepted.max_source_size` > 2 no se usa en ninguna configuración con nombre. Se re-evalúan si cambia la zona gris (juez o scorer nuevos).
- **Estado:** propuesta. Actor: agente-enlace.

## D-528 · 2026-09-28 · (propuesta) Importar antes de `cv2.9` las 275 etiquetas ciegas de la revisión del enlace (incluidas las 10 de Ceelike)
- **Contexto:** H-549 (Ceelike solo se une con etiquetas), H-546 (con `cluster-v2` cada SAME une sus dos clústeres y cada DIFFERENT es un veto).
- **Decisión propuesta:** `py scripts/import_claude_labels.py docs/evidencia/enlace-clustering/revision-etiquetas.csv --labeled-by claude-opus-5.5 --dry-run` y luego sin `--dry-run` (275 pares; `origin` = `enlace:<estrato>`). Son pares de fusiones de variantes no adoptadas y de la línea base: sus DIFFERENT también separan mezclas actuales.
- **Estado:** propuesta, no importadas (el agente no escribe en la BD). Actor: agente-enlace.

## D-529 · 2026-09-28 · (propuesta) Medir la pureza además de la sobre-partición; lo que queda partido necesita juez o etiquetas, no otro enlace
- **Contexto:** H-548 (pares al azar de otra identidad dentro de clústeres de `cv2.8`: 60 % mismo artículo; `bands-v5` 55 % a nivel de miembro), H-545 (lo que diluye es la zona gris: 29 %).
- **Decisión propuesta:** (1) en cada build, junto a la medición de sobre-partición (D-514 (2)), una muestra ciega de pares al azar dentro de clústeres de ≥ 2 identidades (`enlace-clustering/scripts/h1_muestra.py --intra 40`) y su pureza por motivo de unión; (2) revisar con esa medida el papel de `VISUAL_TITLE` en el enlace (43 %, H-390) con la `q` recalibrada; (3) la sobre-partición restante está en los GRAY (48 %, H-532): prioridad del juez (D-514 (1)) y etiquetas, no otra regla de enlace.
- **Estado:** propuesta. Actor: agente-enlace.

## D-520 · 2026-09-28 · `cv2.9` = `bands-v5` + `cluster-v2` + las 4,426 etiquetas; el siguiente frente es la zona GRAY (scorer reentrenado)
- **Contexto:** H-545…H-549, D-525…D-529 (agente-enlace; rama fusionada a las 11:49; 1,494 passed en fusión de prueba). `cluster-v2` (uniones obligatorias por etiqueta SAME y juez tras el enlace): P 0.904 / R 0.324 frente a 0.897 / 0.214 de la base, revisión a ciegas 79 % (30/38); Ceelike queda en un grupo de 6 con las 275 etiquetas ciegas importadas a las 11:49 (**4,426 etiquetas CLAUDE**). La mayor parte de la sobre-partición está en pares GRAY que `ps2` no separa (H-530, H-545); H-548: los clústeres de ≥ 2 identidades también mezclan productos (60 % de pares al azar son el mismo artículo).
- **Decisión:** (1) `cv2.9` se construye con `--bands bands-v5 --cluster cluster-v2` reutilizando `rv2.3` y `ps2` (o `ps4` si llega medido) tras publicar `cv2.8`, y se entrega al dueño el antes/después (grupos, «únicos» que dejan de serlo, ejemplos con fotos). (2) Siguiente frente: reentrenar el scorer con las etiquetas acumuladas (4,426, muchas positivas de sobre-partición y verificación) con validación cruzada agrupada, cuando la memoria lo permita (H-335), y medir cuánto GRAY resuelve sin perder precisión. (3) Medir la pureza de los clústeres de ≥ 2 identidades en cada build (D-529).
- **Estado:** vigente. Actor: orquestador-noche-27 (11:49).

<!-- agente-foto: D-545 … D-549 (propuestas; H-537, H-565…H-569). Evidencia: docs/evidencia/2026-09-28-foto-valida.md -->

## D-545 · 2026-09-28 · (propuesta) Foto válida sin descarga: tabla `photo_content`, detector `foto-siglip-lr-v1` (umbral 4) y `mark_photo_content` tras cada pasada del vectorizador
- **Contexto:** H-537, H-565, H-567, H-568. La regla por pHash (D-331/D-332) no ve logos únicos ni capturas.
- **Decisión propuesta:** fusionar `feat/foto-valida` (migración `0028_photo_content`, ya aplicada en `mse_dev`). Correr `py manage.py mark_photo_content` (idempotente; segundos si no hay pendientes, ≈ 2 min la primera vez) después de cada pasada del vectorizador y antes de puntuar un build. Umbral 4: precisión por producto 0.97 en la muestra de `cv2.8`; se prefiere dejar pasar algún logo a sacar un ganador real.
- **Estado:** propuesta, implementada. Actor: agente-foto.

## D-546 · 2026-09-28 · (propuesta) `cv2.8` se ordena con `ranking-v4f` (= `ranking-v4` + `exclude_non_product_photo`) en lugar de `ranking-v4`
- **Contexto:** D-474 (ordenar `cv2.8` con `ranking-v4`, fase B pendiente por memoria), H-569.
- **Decisión propuesta:** en la fase B, `mark_photo_content` y luego `score_winners_v2 --build cv2.8 --ranking ranking-v4f --ranking-only` y `--explorer-only --explorer-gate ranking-v4f`. Nada más cambia respecto de `ranking-v4`; las versiones existentes no leen la clave nueva.
- **Estado:** propuesta. Actor: agente-foto.

## D-547 · 2026-09-28 · (propuesta) Mejorar el detector con los falsos positivos por producto y medir fp32
- **Contexto:** H-568 (juguetes a escala, sobres de semillas, banderas, texturas que son el producto), memoria > 50 GB toda la sesión (torre de texto en bf16).
- **Decisión propuesta:** `foto-siglip-lr-v2` con las etiquetas de §5 de la evidencia y las de la próxima anotación (los anotadores ya describen «foto logo», «captura»), umbral elegido por producto sobre entregables; con memoria libre, comparar los embeddings de texto fp32 con los bf16 (`fit_photo_detector --text-dtype float32`).
- **Estado:** propuesta. Actor: agente-foto.

## D-548 · 2026-09-28 · (propuesta) Volver a vectorizar las imágenes cuya URL cambió después de vectorizarlas
- **Contexto:** H-566 (55 % de los pares con la misma URL de hoy tienen embeddings distintos).
- **Decisión propuesta:** que el loader marque el embedding de una imagen como obsoleto cuando cambia `product_images.url` (o que el vectorizador compare la URL vectorizada) y que se re-vectoricen esas imágenes; después, `mark_photo_content` las re-clasifica solo (mira `processed_at`). Toca el loader y el vectorizador: para el agente del vectorizador o el orquestador, no hecho aquí.
- **Estado:** propuesta. Actor: agente-foto.

<!-- agente-reembed: D-550 … D-554 (propuestas; H-566, H-570…H-574, D-548). Evidencia: docs/evidencia/2026-09-28-reembed.md -->

## D-550 · 2026-09-28 · (propuesta) Cada embedding de imagen guarda la URL que se vectorizó; «misma foto» = misma clave de URL; migración `0029_image_embedding_freshness`
- **Contexto:** H-566, H-570 (no había huella de qué foto describía un embedding), D-548.
- **Decisión propuesta:** fusionar `fix/reembed` (`a0a1b94`): `image_embeddings.source_url` y `stale_since` (NULL, índice parcial), ya aplicada en `mse_dev` (13:06). Una sola regla en `services/image_urls.image_url_key` / `same_image_url` (sin dominio ni codificación: el relleno de D-184 y el CloudFront con la misma clave son la misma foto). Al fusionar con `feat/concepto` (`0028_winner_concept_competition`, también aplicada en `mse_dev`): `py manage.py makemigrations --merge` (sin operaciones).
- **Estado:** propuesta, implementada. Actor: agente-reembed.

## D-551 · 2026-09-28 · (propuesta) El loader marca los embeddings de las filas que cambian de foto y el vectorizador re-vectoriza las marcadas con parte de cada ciclo
- **Contexto:** H-570 (origen en el *upsert* del loader; el vectorizador solo tomaba productos sin centroide).
- **Decisión propuesta:** loader: antes del *upsert* de la galería, `stale_since` en los embeddings cuya URL cambia de clave (en un *savepoint*). Vectorizador: guarda `source_url`, reserva `VECTORIZER_STALE_SHARE` (0.25) del ciclo para productos con imágenes marcadas (todo el ciclo si no hay nuevos), re-vectoriza las marcadas con las elegidas, recalcula el centroide con las elegidas, limpia la marca y escanea `source_url` al arrancar y cada `VECTORIZER_STALE_SCAN_EVERY` (100) ciclos. Sin 0029 ambos funcionan como antes. **Tras fusionar hay que reiniciar el loader y el vectorizador** (el vigilante relanza este último cada 600 ciclos desde el checkout principal).
- **Estado:** propuesta, implementada. Actor: agente-reembed.

## D-552 · 2026-09-28 · (propuesta) Arreglo de datos: `mark_stale_embeddings` con los estratos medidos (`stale:*` y `unknown:before_history|dup`); `|nodup` opcional
- **Contexto:** H-571 (97 % de `dup` y `stale:history` desactualizados, 8 % de `nodup`, 0 % en el resto), H-574.
- **Decisión propuesta:** marcado aplicado en `mse_dev` a las 13:07: 7,091 imágenes de 7,088 productos (`reembed/marcadas.csv`), sin borrar nada. Repetir `py manage.py mark_stale_embeddings --apply` (desde el checkout principal; idempotente, ≈ 30 s) tras cada tanda del scraper hasta que el loader corra con el código nuevo. Añadir `--mark "unknown:before_history|nodup"` (≈ 6,400 productos, ≈ 0.4–0.6 h más de GPU para ≈ 480 fotos) solo si sobra GPU.
- **Estado:** propuesta; marcado por defecto aplicado. Actor: agente-reembed.

## D-553 · 2026-09-28 · (propuesta) Re-vectorización de la cola: la hace el vectorizador nuevo (≈ 0.4–0.7 h de GPU); después `mark_photo_content` y el siguiente build de pares
- **Contexto:** H-571, H-572 (1,077 entregables de `cv2.8`, 11 del top-100).
- **Decisión propuesta:** el orquestador programa la GPU: con la rama fusionada y el vectorizador reiniciado, 7,088 productos / 20,550 descargas ≈ 0.39–0.47 h a 15,000–18,000 productos/h o 0.67 h a 30,500 imágenes/h; `VECTORIZER_STALE_SHARE=1` vacía la cola antes de los nuevos. Al vaciarse: `py manage.py mark_photo_content` (re-clasifica solo lo re-vectorizado) y los pares del siguiente build (`rv…`, `cv2.9`) leen los embeddings nuevos. `cv2.8` no se reconstruye por esto.
- **Estado:** propuesta. Actor: agente-reembed.

## D-554 · 2026-09-28 · (propuesta) Pendiente del mismo origen: invalidar también `image_hashes` en el loader; los lectores no filtran las filas marcadas
- **Contexto:** H-365/H-380 y D-350 (2) (mismo *upsert*, hashes), H-570.
- **Decisión propuesta:** que el loader, en la misma lectura previa al *upsert* que ya hace para marcar embeddings, invalide el `image_hashes` de esas filas (o que `compute_image_hashes` compare una URL guardada), en otra rama con su test. No filtrar `stale_since` en los lectores (recuperación, `photo_content`, pares): la cola dura < 1 h y filtrar cambiaría los candidatos a mitad de un build.
- **Estado:** propuesta. Actor: agente-reembed.

<!-- agente-concepto: D-540 … D-544 (propuestas; las adopta o no el orquestador) -->

## D-540 · 2026-09-28 · (propuesta) Se adopta `concepto-v1` como columnas `concept_*` de `winners_v2`, calculadas en cada refresco tras `score_type_competition`
- **Contexto:** D-518 (1), D-535; H-560…H-564.
- **Decisión propuesta:** migración `0028_winner_concept_competition` (ya aplicada en `mse_dev`) y comando `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py manage.py score_concept_competition --build cv2.N --json-out …` (≈ 10 min, < 1 GB; `--tau-sem 0` apaga la recuperación semántica). Reglas: sustantivo (frase de sinónimos o palabra que abre títulos de ≥ 3 identidades, nunca genérica), colocación ≥ 50 %, gancho (≥ 2 identidades con el sustantivo, ≤ 30 % de las del sustantivo, lift ≥ 0.5, sin materiales/colores/prefijos sueltos), gancho solo si es raro, filtro de accesorios, casi-idénticos bge-m3 ≥ 0.85; todo el catálogo activo de hoy.
- **Estado:** propuesta. Actor: agente-concepto. Evidencia: [../evidencia/2026-09-28-busqueda-concepto.md](../evidencia/2026-09-28-busqueda-concepto.md).

## D-541 · 2026-09-28 · (propuesta) La lista héroe ordena por defecto con `score_concept` y la tarjeta dice «Buscando «…» en Dropi hay N proveedores»
- **Contexto:** D-535 (filtro y penalización fuerte en la cabeza); H-563 (reduce lo saturado del top-100 de ≈ 38 % a ≈ 17 %, no a 0).
- **Decisión propuesta:** `ordering=score_concept` = banda de seguridad → nivel del concepto (≤ 3, 4–6 y «sin determinar», 7–12, > 12) → valor; filtros `concept_level` y `max_concept_suppliers`; en la vista «todos» el concepto desempata antes que la competencia del tipo; bloque `concept_competition` en la API y línea en la tarjeta con la búsqueda y el número de productos en que está repartido.
- **Estado:** propuesta. Actor: agente-concepto.

## D-542 · 2026-09-28 · (propuesta) Niveles de competencia por concepto ≤ 3 / 4–6 / 7–12 / > 12 y «sin determinar» para nombres y combinaciones únicas con ≤ 6
- **Contexto:** D-537 (`conc` de `hero-v1`: 1 / 0.6 / 0.3 / 0); H-528 (lo mismo en `tipo-v1`).
- **Decisión propuesta:** `concept_level` NULL cuando el título es solo un nombre o una marca, o cuando la palabra distintiva no la combina nadie más con un sustantivo de > 12 identidades, salvo que la búsqueda aun así encuentre > 6 identidades (cota inferior). «Sin determinar» no es evidencia de poca competencia: en el orden cuenta como 4–6.
- **Estado:** propuesta. Actor: agente-concepto.

## D-543 · 2026-09-28 · (propuesta) Cómo validar una medida de competencia por concepto: nivel, falsos héroe, sondas de Dropi y la cabeza nueva contada a ciegas
- **Contexto:** H-561 (acuerdo humano 73 % a ±30 %), H-563 (la cabeza reordenada concentra los errores), H-564.
- **Decisión propuesta:** el criterio «±30 % en ≥ 80 %» se sustituye por: (1) falsos héroe (medida ≤ 3 con consenso > 6) = 0 en una muestra al azar; (2) en la **cabeza reordenada** contada a ciegas (un representante por búsqueda distinta del top-100, `concept_head_validate.py`), filas con ≥ 10 identidades ≤ 5 %; (3) sondas del buscador de Dropi cuando haya sesión. El criterio de D-535 («ningún concepto con ≥ 10 en el top-100») se comprueba así, no con la propia medida.
- **Estado:** propuesta. Actor: agente-concepto.

## D-544 · 2026-09-28 · (propuesta) Paso con LLM/VLM para la cabeza: términos de concepto de qwen3:8b (qwen2.5vl:7b con foto para los títulos que son solo un nombre), con la GPU libre
- **Contexto:** H-563 y H-564: los errores que quedan son de conocimiento del mundo (qué marcas se buscan por su nombre, qué producto es «Solo Bar», qué gancho es solo diseño); D-519 permite modelos locales.
- **Decisión propuesta:** `py scripts/analysis/concept_llm_terms.py --build cv2.N --clusters-file <top-300 de score_concept + sin determinar de la cabeza> --out terms.json` (≈ 2–3 s por producto) y `score_concept_competition --llm-terms terms.json`; medir en las 52 + 67 anotadas y en las sondas de Dropi. Se adopta si la cabeza nueva contada a ciegas baja a ≤ 5 % de filas con ≥ 10 identidades sin falsas saturaciones nuevas en la muestra 1. Solo con Ollama vacío, sin el vectorizador en la GPU y memoria comprometida < 50 GB. Hasta entonces el criterio de D-535 **no** se da por cumplido.
- **Estado:** propuesta. Actor: agente-concepto.

## D-414 · 2026-09-28 · (propuesta) Verificar la cabeza de `ranking-v4f` de `cv2.8` (lote `b10`) antes de entregar la lista del tester, y repuntuar con las etiquetas cuando quepa en memoria
- **Contexto:** H-437 (la cabeza de v4f no comparte ningún clúster con la de v3 que verificó `b09`); H-538; memoria comprometida 49–56 GB durante la fase B (la repuntuación completa pide ≈ 12 GB y el límite es 61.08 GB, H-432).
- **Propuesta:** (1) exportar `b10` con los flags de D-469/D-471 (`--queues verif --build cv2.8 --top 100 --verif-max-per-identity 2 --verif-min-title 0.65 --verif-min-visual 0.28 --verif-nbr-visual 5 --verif-nbr-title 5 --verif-per-candidate 22`) sobre el orden v4f y anotarlo con Opus; (2) una sola repuntuación completa (`score_winners_v2 --build cv2.8 --pair-scores-version ps2 --ranking ranking-v4f --explorer --explorer-gate ranking-v4f --pi 0.8830 --q-logit-shift 1.74`) después de importar `b10`, con la memoria comprometida ≤ 48 GB, y luego `score_type_competition` y `score_concept_competition` otra vez; (3) solo entonces la lista del tester y la publicación.
- **Estado:** propuesta. Actor: agente-refresco-cv28.

## D-415 · 2026-09-28 · (propuesta) La lista del tester sigue la vista por defecto de la API (héroe + `score_concept`)
- **Contexto:** H-438; D-515 (héroe por defecto), D-535 (`score_concept` como orden por defecto), D-235 (lista del tester).
- **Propuesta:** `export_winners_for_tester.py --view api-default` (o que sea el defecto): mismos filtros y orden que `GET /api/v2/winners/` sin parámetros (sin tipos de catálogo, `ordering=score_concept`), con el `rank_v2` como columna informativa; la cola `verif` de la cabeza (D-414, `b10`) se exporta sobre ese mismo orden. Hasta entonces, la lista de `docs/evidencia/tester/cv2.8/` es la de `rank_v2`.
- **Estado:** propuesta (no implementada en `fix/tester-export-v4`, que solo cambia textos y columnas). Actor: agente-refresco-cv28.

<!-- orquestador-noche-27: D-521 … D-524 (28 sep tarde) -->

## D-521 · 2026-09-28 · Adopta `feat/concepto` y `fix/reembed` y los añade a `cv2.8`
- Se adoptan las propuestas D-540…D-544 (agente-concepto) y D-550…D-554 (agente-reembed). Fusionadas a las 13:25 y 13:31, con la migración de unión `0030` en `f1a48b7`.
- `score_concept_competition --build cv2.8` entra en la fase B del refresco antes de la lista del tester.
- `cv2.8` no se publica sin cruzar su cabeza con la verificación en Dropi (D-522).
- El loader se reinició con el código de reembed; el vectorizador lo relanza el vigilante.
- Por qué: `concepto-v1` baja lo saturado del top-100 de ≈ 38 % a ≈ 17 % (H-560…H-563), y el reembed corrige ≈ 3 % de embeddings desactualizados (H-570).

## D-522 · 2026-09-28 · Verificación en Dropi de la cabeza por categoría antes de entregar una lista
- Se hace solo cuando hay sesión autorizada ese día.
- Tres búsquedas por candidato: por nombre o marca («Clásica»), por descripción («IA») y por foto.
- Veredictos: único confirmado / único el modelo pero tipo saturado / falso único (≥ 3 identidades con el mismo producto) / sin concluir.
- Ritmo: 7–11 s entre búsquedas. Con el scraper en marcha, nada de cargas del catálogo sin palabra clave (H-542).
- Herramientas: `scripts/exp/dropi_probe_{compare,summary,page}.py`. Guardar el resultado en una tabla `dropi_probe` es una propuesta.
- Por qué: H-540.

## D-523 · 2026-09-28 · Actualización del catálogo sin barridos 24/7 (propuesta al dueño)
- Se deja terminar la pasada 3 y no se lanza una cuarta.
- Plan propuesto:
  1. Un censo por proveedor: lista de proveedores con `products_count` y catálogo filtrado por proveedor.
  2. Un incremental nocturno de 30–60 min: proveedores cuyo conteo cambió y proveedores nuevos.
  3. Precio y stock diarios solo de la cabeza de candidatos.
  4. Baja semanal de lo que no se ve.
  5. Una pasada de control al mes.
- Se implementa en el scraper de DropTools, que el dueño autorizó tocar para el scraper (memoria `feedback-scraping-cadence`).
- Por qué: H-543. El orden «Aleatorio» repite el 25–30 % y nunca da cobertura completa.

## D-524 · 2026-09-28 · Competencia por marca en la base local como señal de saturación (propuesta)
- Cuando el título tiene una marca o nombre propio distintivo (Truly, Rainbow Light, Ceelike, Love Bombed), se cuentan las identidades de `mse_dev` cuyos títulos lo contienen, con tolerancia de escritura.
- Se usa como cota inferior junto a `concept_suppliers`.
- Se valida contra las sondas de Dropi (`sonda-dropi-28/`, 44 consultas «Clásica»).
- Por qué: H-540. La base ya tiene ≈ 90 % de esas publicaciones, y `concepto-v1` falla con las marcas.

## D-555 · 2026-09-28 · Protección de los héroes con forma común (propuesta, encargada al agente-marca)
- La saturación por concepto o por marca no baja de «muy baja»/«baja» un clúster con `n_suppliers` ≤ 2 cuando el uso del producto (gancho) no está en las publicaciones que cuenta. Se marca «concepto concurrido, uso distinto».
- La marca solo cuenta nombres propios o de modelo, nunca palabras de uso.
- Se corrige el sinónimo bolsa ↔ bolso/cartera en contextos térmicos o de agua caliente.
- Casos de prueba fijos: peluche o bolsa térmica para cólicos, faja para piernas hinchadas, DermaMag, vaso snack dúo y filtro silencioso para acuario. Ninguno puede salir saturado.
- Los clústeres con 1 proveedor y concepto alto van a una cola «posibles héroes escondidos», que se verifica con el buscador IA de Dropi antes de darlos por saturados.
- Por qué: H-575.
## D-565 · 2026-09-28 · `last_seen_max` = máximo entre los miembros **activos** del clúster, sin restringir por `listing_kind` (propuesta)
- Alternativa descartada: solo `listing_kind = 'PRODUCT'` vendible (como `n_suppliers`/`ELIGIBLE_LISTING_KINDS`); se
  prefirió cualquier listado activo del clúster porque la señal es «¿el censo pasó por aquí?», no «¿hay algo
  vendible hoy?» — una fila de flete o servicio del mismo clúster también prueba que el scraper la vio.
- Reversible en una línea (`services/winners_v2/vigencia.py`, `_UPDATE_SQL` y `compute`).
- Por qué: H-544.

## D-566 · 2026-09-28 · `vigencia` = `vista` si `last_seen_max ≥` el corte (inclusive), `sin_ver_censo` si es anterior o no hay evidencia (propuesta)
- Corte por defecto `2026-09-25T00:00:00-05:00` (inicio de las pasadas `deep`, H-544); `--cutoff` acepta cualquier
  ISO-8601 con zona, como `--created-before` (D-240).
- Sin ningún miembro activo, o ninguno con `last_seen_at`, cuenta como `sin_ver_censo` (lo más conservador: es el
  caso más parecido a los productos que la muestra por ID ya no encontró, 12 de 20 en H-544).
- Un build sin `mark_vigencia` corrido (`vigencia` NULL) **nunca** se trata como `sin_ver_censo` en ningún filtro
  ni orden: solo se degrada lo medido.
- Por qué: H-544, H-587.

## D-567 · 2026-09-28 · El orden degradado (`sin_ver_censo` después de `vista`) solo se aplica en `scope=todos` (nivel) y en el explorador (`?max_suppliers=m`, cualquier `ordering`); la lista simple (`ordering=score`, sin `max_suppliers`) no se toca (propuesta)
- `x_vig` es el **primer** criterio de desempate dentro del nivel/banda de seguridad, así el orden entre las filas
  `vista` no cambia (dos filas `vista` empatan en `x_vig` y el resto de los criterios decide igual que antes);
  comprobado con un caso de la API que fuerza un `value_score` mejor en la fila `sin_ver_censo` y verifica que
  igual queda después (H-586, `test_vigencia_card_meta_filter_and_order` /
  `test_vigencia_degrades_within_the_same_level_without_reordering_vista_rows`).
- Alcance elegido porque el encargo nombra «scope=todos» y «el explorador» explícitamente; la lista simple es la
  vista más antigua (v1, anterior a `sat-v1`) y no se tocó.
- Por qué: H-544, D-530…D-534 (vista «todos»).

## D-568 · 2026-09-28 · `?vigentes=1` y la lista del tester conservan lo no medido (`vigencia` NULL); solo ocultan/excluyen `sin_ver_censo` (propuesta)
- `vg.keep_q()`: `Q(vigencia__isnull=True) | Q(vigencia="vista")`, reutilizado en `/api/v2/winners/` y en
  `export_winners_for_tester.py`.
- Por qué: nunca hay que «castigar» un build en el que `mark_vigencia` no ha corrido; D-566.

## D-569 · 2026-09-28 · La casilla «ocultar los que no vimos en el último censo» va en la barra de «todos» y del explorador, no en la de la lista del tester de la UI; la etiqueta de la tarjeta sale en los dos tipos de tarjeta (propuesta)
- La «lista del tester» de la UI (`?vista=tester`) usa la lista simple, que no lleva el orden degradado (D-567); su
  equivalente para el dropshipper real es `export_winners_for_tester.py`, que sí excluye `sin_ver_censo` (D-568).
- Por qué: consistencia con D-567.

<!-- agente-censo: D-570 … D-574 (propuestas). Evidencia: docs/evidencia/2026-09-28-censo-proveedor.md -->

## D-570 · 2026-09-28 · (propuesta) El censo por proveedor es el modo `SCRAPER_MODE=census` del scraper de DropTools
- Vive en la rama `feat/scraper-census-supplier` (desde `feat/scraper-catalog-deep`), commits `f365d53c`, `f385aaa7`
  y `5f9dabc7`. Sin fusionar.
- Reutiliza del deep el login, el bootstrap, las esperas, la política de 429/401/403/red y la navegación humana.
- Paso A: lista de proveedores con `products_count`, en `deep_state/suppliers_<UTC>.json`.
- Paso B: `v4/index` con `supplier_id` para cada proveedor.
- Escribe JSONL en el formato del deep (`raw_products_<UTC>_census_q…jsonl`); el loader de MSE no cambia.
- Tiene su propio estado (`census_state.json`) y su cobertura (`census_coverage_<run>.json`). No toca `state.json`
  del deep.
- Por qué: D-523, H-543, H-544 y H-590.

## D-571 · 2026-09-28 · (propuesta) El incremental compara con el conteo con que se censó cada proveedor
- La base es `done[id].expected`, el `products_count` del momento del censo, no la instantánea anterior.
- Sin censo previo, la base es la última instantánea completa o un JSON externo (`SCRAPER_CENSUS_BASELINE`).
- Entran los proveedores nuevos, los de conteo distinto y los fallidos de corridas anteriores.
- Con `SCRAPER_CENSUS_MAX_AGE_DAYS`, entran también los censados hace más de N días: cubren altas y bajas que se
  compensan en el conteo.
- Los proveedores que desaparecen de la lista se informan (`gone_ids`) para la baja semanal de MSE (D-523 (4)); el
  scraper no da de baja nada.

## D-572 · 2026-09-28 · (propuesta) Salvaguardas del censo
- No se manda `order_by`; el orden es el «Aleatorio» de la web (H-590).
- La lista de proveedores usa `result_number = 30`, como la web. Uno mayor lo decide el dueño.
- Si en la primera página de uno de los 3 primeros proveedores el 80 % o más de los ítems son ajenos, aborta con
  `filtro_ignorado`.
- Un 400 o un `isSuccess=false` se reintenta una vez; si repite, el proveedor pasa a `failed` y se sigue. Cinco
  fallidos seguidos abortan.
- Sin enriquecimiento (H-210) y nunca en paralelo con otra pasada (H-542).
- Solo borra sus propios `.partial`.

## D-573 · 2026-09-28 · (propuesta) Orden de puesta en marcha cuando termine la pasada 3b
- (1) Prueba de 3 proveedores (`SCRAPER_CENSUS_LIST_MAX_PAGES=1 SCRAPER_CENSUS_MAX_SUPPLIERS=3 SCRAPER_CENSUS_PICK=spread
  SCRAPER_CENSUS_COUNT=1`). Comprueba el filtro, `products_count`, `api_count`, lo obtenido y el tiempo de respuesta.
- (2) Lista sola (`SCRAPER_CENSUS_LIST_ONLY=1`). Mide los barridos que necesita la lista.
- (3) Censo completo, o «por huecos» (D-574), según (1) y (2).
- (4) Incremental nocturno.
- No se lanza una cuarta pasada deep. Los comandos exactos están en la evidencia (§3).

## D-574 · 2026-09-28 · (propuesta) Si el censo completo pasa de ≈ 20 h, el primero se hace «por huecos» desde `mse_dev`
- Se exporta `{supplier_id: productos activos}` de `mse_dev` (`baseline-mse.sql`) y se lanza el censo en modo
  incremental con `SCRAPER_CENSUS_BASELINE`.
- Así solo se censan los proveedores cuyo `products_count` difiere de lo que MSE ya tiene.
- Riesgo: un proveedor con el mismo número y productos distintos no entra. Se cubre con `MAX_AGE_DAYS` en los
  incrementales siguientes.
- Por qué: H-591.
<!-- agente-marca: D-560 … D-564 (competencia por marca o nombre propio, guarda «uso distinto»). Evidencia: docs/evidencia/2026-09-28-competencia-marca.md -->
## D-560 · 2026-09-28 · (propuesta) `marca-v1`: identidades que venden el producto con el mismo nombre propio o de modelo, con guardas de coherencia, tipo y uso, en las columnas `brand_*` de `winners_v2`
- **Contexto:** D-524, H-540 (falsos únicos por marca), ampliación del dueño (28 sep: la marca solo cuenta si es un nombre propio o de modelo, nunca una palabra de uso o función), H-580, H-581.
- **Opciones descartadas:** palabra de baja frecuencia sin más (8,937 cambios de nivel, H-581); exigir la foto (el fallo de H-540 es justo que la foto cambia); LLM por clúster (GPU compartida con el vectorizador; queda para la cabeza, D-564).
- **Decisión:** nombre = unidad del título que no es español corriente (léxico `es_CO` ∩ catálogo, cognados, compuestos, terminaciones), ni genérica, ni de uso, ni código, con ≥ 4 letras; o par vecino con un nombre. Búsqueda por concatenación de 1–4 palabras (tolerante a guiones y espacios). Cuentan los listados de otras identidades con coseno bge-m3 ≥ 0.65 al representante, del mismo tipo de producto y con el uso del producto. Migración `0032_winner_brand_competition`; comando `score_brand_competition --build cv2.N` (alcance: compuerta aprobada), en cada refresco después de `score_concept_competition`. Versión `marca-v1`.
- **Evidencia:** [§1–§3](../evidencia/2026-09-28-competencia-marca.md); `tests/test_brand_search.py`.
- **Estado:** propuesta. Actor: agente-marca.

## D-561 · 2026-09-28 · (propuesta) En la vista «todos», el nivel es el máximo del de `sat-v1` y el piso de la marca: ≥ 3 identidades con el mismo nombre → al menos «media»; ≥ 5 → al menos «alta»
- **Contexto:** encargo (un clúster con `brand_suppliers` ≥ 3 no puede quedar en «muy baja»/«baja»), D-530, H-580.
- **Decisión:** saturación efectiva = máx(`n_suppliers` del explorador, marca) solo con la compuerta aprobada; «descartable» no cambia. `builders.saturation_level` y `winners._level_expr` (`GREATEST`) implementan la misma regla; la tarjeta dice de qué nivel sube. Las guardas del dueño ya están en `brand_suppliers` (un listado sin el uso o con otro tipo de producto no cuenta), así que la marca nunca saca de «muy baja»/«baja» un clúster por listados que no llevan su uso.
- **Evidencia:** [§3, §5](../evidencia/2026-09-28-competencia-marca.md); `tests/test_api_v2.py::TodosLevelTests::test_brand_floor_raises_the_level_and_python_matches_sql`.
- **Estado:** propuesta. Actor: agente-marca.

## D-562 · 2026-09-28 · (propuesta) La competencia por concepto no mueve el nivel; un concepto concurrido cuyos listados no llevan el uso del producto se marca «concepto concurrido, uso distinto» y cuenta como neutral en el orden (`concepto-v1.1`)
- **Contexto:** pedido del dueño (ningún héroe enterrado por parecerse en concepto a algo saturado; caso del peluche térmico para cólicos), H-583. En las sondas, el concepto ≥ 3 da 9 falsas alarmas en los 28 únicos confirmados (19/28 quedan en ≤ 2, H-580): cuenta competencia del tipo, que el verificador no trata como saturación del producto.
- **Decisión:** (1) el nivel solo lo mueven `sat-v1` y la marca (D-561); (2) `concept_breakdown.use_mismatch` = el concepto cuenta > 3 identidades pero ≤ 3 lo venden con las palabras de uso del título que la búsqueda no pide («para cólicos», `USE_WORDS`); con él, `x_conc` = 1 (como «4–6»), `ordering=concept` usa `use_suppliers` y la tarjeta lo dice; (3) `stem` conserva el género de «bolsa» y «medio» (la bolsa térmica ya no cuenta carteras) y `SYNONYM_VETO` quita los sinónimos cuando el título hace del sustantivo otro producto («reloj de pared», «suero oral», «saco de boxeo»…). Versión `concepto-v1.1`.
- **Evidencia:** [§4](../evidencia/2026-09-28-competencia-marca.md); `tests/test_brand_search.py` (bolsa/bolso, vetos, uso distinto), `tests/test_api_v2.py::TodosLevelTests::test_concept_sold_for_another_use_is_neutral_in_the_order`.
- **Estado:** propuesta. Actor: agente-marca.

## D-563 · 2026-09-28 · (propuesta) `concepto-v1.1` se calcula en cada refresco con `--scope explorer` y se reescribe ya en `cv2.8`
- **Contexto:** H-575 (la bolsa térmica de cólicos buscaba «cartera agua» en el build publicado; tres peluches de cólicos sin medir porque estaban en «alta»), H-583.
- **Decisión:** `score_concept_competition --build cv2.N --scope explorer --identity-version sg-v2` (todos los clústeres con 1 ≤ k ≤ 4, no solo los de alguna vista), después `score_brand_competition --build cv2.N`. Hecho en `cv2.8` a las 16:52–17:04 con el código de `feat/marca` (sin cambios de esquema: el código de `desarrollo` lee las mismas columnas); el volcado previo de `concepto-v1` quedó en el scratchpad del agente. Reversible volviendo a correr el comando con el código de `desarrollo`.
- **Evidencia:** [§4](../evidencia/2026-09-28-competencia-marca.md).
- **Estado:** propuesta. Actor: agente-marca.

## D-564 · 2026-09-28 · (propuesta) Mantenimiento de `marca-v1`: regenerar el léxico y revisar los nombres que más niveles suben en cada refresco; verificación con LLM o en Dropi solo para la cabeza
- **Contexto:** H-581 (las listas de palabras de función y genéricas se revisaron a mano sobre los nombres que más subían), limitaciones de la evidencia §8.
- **Decisión:** (1) `py scripts/analysis/build_brand_lexicon.py` cuando el catálogo crezca (necesita LibreOffice `dict-es`); (2) `py scripts/exp/brand_level_report.py --build cv2.N` tras cada `score_brand_competition` y revisar el top de nombres; (3) para la cabeza de la lista, confirmar que el nombre es propio con `qwen3:8b` (campo `marca`/`nombre_conocido` de `concept_search.LLM_SCHEMA`) o con la sonda «Clásica» de D-522 cuando haya sesión; (4) no admitir pares «español + palabra inglesa genérica» (azúcar glow, colon clean) sin esa verificación.
- **Estado:** propuesta. Actor: agente-marca.

## D-556 · 2026-09-28 · Adopta vigencia (D-565, D-566, D-567, D-568, D-569) y marca (D-560, D-561, D-562, D-563, D-564) en `cv2.8`; el censo por proveedor (D-570…D-574) queda pendiente de la prueba real
- `feat/vigencia` y `feat/marca` fusionadas, con la migración de unión `0033_merge_20260928_1713` aplicada en `mse_dev`. `mark_vigencia` y `score_brand_competition` ya corrieron sobre `cv2.8`, que está publicado.
- La marca pone un piso de nivel en la vista «todos»: ≥ 3 identidades lleva a «media» y ≥ 5 a «alta». El concepto no mueve el nivel (D-562) y la guarda de «uso distinto» cumple D-555.
- El censo por proveedor (rama `feat/scraper-census-supplier` de DropTools, sin fusionar) se prueba con 3 proveedores cuando termine la pasada 3b. Antes de usarlo de forma regular hay que confirmar con el dueño que se puede usar desde esa rama.
- Por qué: validación de marca contra las sondas con 0 falsas alarmas en los 28 únicos y los 8 casos del dueño protegidos (H-580…H-584). Vigencia medida en H-585…H-589.

## D-585 · 2026-09-30 · (propuesta) Cola `dropi` en `export_review_pairs.py`: pares de un CSV `pid_a,pid_b,origin` (`--queues dropi --pairs-csv FILE`)
- **Contexto:** H-540 y H-605. Los pares que el sistema no une se encuentran fuera (sondas de Dropi) y ninguna cola los proponía.
- **Decisión:** el módulo `views/v2/csv_queue.py` lee el CSV y toma todas sus filas en su orden (`--per-queue` no se aplica).
  - Quita las inválidas y repetidas, las que tienen etiqueta HUMAN/CLAUDE, las de otros lotes, las de un lado ausente o no vendible y las de la misma cuenta. Cuenta cada caso en el manifiesto.
  - `origin` = `dropi:cls|sem|img` (va a `pair_labels.origin`). El grupo esperado (positivo o negativo) **no** entra en el lote; se guarda en `docs/evidencia/cola-dropi/estratos-b10.csv` (D-193).
  - La API no ofrece esta cola.
- **Evidencia:** [§3, §9](../evidencia/2026-09-30-cola-dropi.md); `tests/test_csv_queue.py` (6 tests).
- **Estado:** propuesta. Actor: agente-cola-dropi.

## D-586 · 2026-09-30 · (propuesta) Lote `b10`: candidato frente a otra identidad, con la prioridad por modo según el grupo, un listado por identidad rival primero y ≈ 25 % de negativos
- **Contexto:** H-540, H-541, H-577 y H-605.
- **Decisión:** `scripts/exp/dropi_probe_pairs.py` construye el lote así:
  - Falsos únicos (24 y 1085004): Clásica > IA > foto, tope 10.
  - Candidatos sin veredicto: el mismo orden, tope 4.
  - Únicos confirmados (27), héroes rescatados (2) y únicos por modelo en un tipo saturado (5): IA > Clásica > foto, tope 3.
  - Dentro de cada modo, primero el título más parecido (coseno bge; `difflib` sin embedding).
  - Como mucho 2 listados por identidad rival, y el segundo solo si sobran huecos.
  - Orden pseudoaleatorio con la semilla `b10` y 6 partes de 64–65 pares.
  - Resultado: 386 pares.
- **Evidencia:** [§3, §4, §6](../evidencia/2026-09-30-cola-dropi.md).
- **Estado:** propuesta. Actor: agente-cola-dropi.

## D-587 · 2026-09-30 · (propuesta) Qué hacer con las etiquetas de `b10`
- **Contexto:** H-606 y H-607; D-189 y D-362 (3) (capa de etiquetas en los ganadores); H-221 (circularidad).
- **Decisión:**
  1. Las partes se unen con `merge_parts.py` y se importan con `import_claude_labels.py --batch-dir …/b10`.
  2. El acuerdo se mide por grupo y modo cruzando `labels.csv` con `estratos-b10.csv`. Hay que saber qué fracción de los «falsos únicos» por Clásica es SAME/VARIANT, frente a IA y foto, y cuántos negativos resultan positivos.
  3. Los ganadores de `cv2.8` se repuntúan con la capa `wv2.4`, para que un SAME con otra identidad saque de la lista a los falsos únicos.
  4. En el siguiente build, SAME/VARIANT entran como aristas.
  5. Estas etiquetas no se usan para medir un scorer entrenado con ellas.
  6. Las sondas del 30 sep (`sonda-dropi-30/`) pueden ser el lote `b11` con el mismo comando.
- **Estado:** propuesta. Actor: agente-cola-dropi.

## D-595 · 2026-09-30 · (propuesta) Identidad de proveedor `sg-v3`: `sg-v2` + catálogo espejo con apoyo
- **Contexto:** H-615 (gemelas de las sondas que `sg-v2` no une), H-616 y H-453.
- **Decisión:** `GROUPINGS["sg-v3"]` = las reglas de `sg-v2` sin cambios + el enlace `catalog_mirror`.
  - **Listado espejo:**
    - título con Jaccard de palabras ≥ 0.8;
    - precio a ≤ 3 %;
    - sin los listados con espejo en > 4 cuentas.
    - La foto no se exige, solo se informa.
  - **Enlace:** ≥ 3 listados espejo (del lado con menos) y una de estas condiciones:
    - ≥ 30 % del catálogo menor con un apoyo:
      - ≥ 3 stocks iguales informativos (≥ 20 y no múltiplo de 50);
      - ≥ 1 co-subida;
      - un nombre en común (`shared_name`);
      - o la misma persona de contacto;
    - ≥ 10 % con un nombre distintivo en común.
  - `reason` = `catalog_mirror`. `sg-v1` sigue siendo la versión por defecto.
- **Evidencia:** [evidencia](../evidencia/2026-09-30-identidad-3.md); `tests/test_supplier_identity_v3.py` (27) y
  `tests/test_supplier_groups_v3_db.py` (2); commit `f0d941f`.
- **Estado:** propuesta. Actor: agente-identidad-3.

## D-596 · 2026-09-30 · (propuesta) El catálogo espejo sin apoyo no une cuentas
- **Contexto:** H-616. El umbral de ejemplo del encargo (≥ 3 espejos y ≥ 30 %) sin nada más da 2 DIFF de 10 en la
  muestra sin apoyo. En la variante medida, 52 entregables más de `cv2.8` bajarían de k (H-618).
- **Decisión:**
  - el espejo solo enlaza con apoyo (D-595);
  - la persona de contacto común (aunque sea un nombre de pila) apoya solo con ≥ 30 %;
  - las parejas de espejo alto sin apoyo se listan en la §5c del informe para revisarlas, no para unirlas.
- **Estado:** propuesta. Actor: agente-identidad-3.

## D-597 · 2026-09-30 · (propuesta) `sg-v3` no se escribe en `mse_dev` mientras `cv2.8` cuente con `sg-v2`
- **Contexto:** H-619. El encargo pedía escribir `sg-v3` sin tocar `sg-v2`, pero la clave primaria lo impide. Hacer
  que convivan exige una migración (clave `(supplier_id, version)`), que también es escribir en la BD.
- **Decisión:**
  - Queda el dry-run y la asignación completa (`sg-v3-grupos.csv`).
  - Si se adopta, se escribe con `build_supplier_groups --version sg-v3 --replace-version` justo antes del build que
    la use (patrón de D-433).
  - Si hace falta que dos versiones convivan, la migración es una decisión aparte del orquestador.
- **Estado:** propuesta. Actor: agente-identidad-3.

## D-598 · 2026-09-30 · (propuesta) `cv2.9` cuenta identidades con `sg-v3`
- **Contexto:** H-617 y H-618. De los 135 entregables de `cv2.8` que pasarían de k = 2 a k = 1, 123 vienen de uniones
  SAME, 12 de UNSURE y ninguno de DIFF.
- **Decisión:** `build_supplier_groups --version sg-v3 --replace-version` antes de `build_clusters_v2 …
  --supplier-identity sg-v3`.
- **Riesgos a revisar en la lista del tester:**
  - los 12 entregables de 768955 «Natural Health» y TULASTORE / TAHIMA;
  - los grupos de 5 cuentas (red IMPORTACIONES, familia ···0259).
- **Estado:** propuesta. Actor: agente-identidad-3.

## D-599 · 2026-09-30 · (propuesta) Siguiente paso: el SKU privado como apoyo del espejo (`sg-v3.1`), medido en una muestra nueva
- **Contexto:** H-619. Los SKU privados iguales marcan a 4 de las 5 SAME sin apoyo, pero los EAN y los códigos de
  mayorista no identifican al vendedor.
- **Decisión:** probar como apoyo:
  - ≥ 2 listados espejo con el mismo SKU;
  - el SKU no puede ser solo palabras del título, ni un GTIN/EAN de 8, 12, 13 o 14 dígitos, ni un código que usen más
    de 4 cuentas.
- **Medición:** con una muestra que no sea la de H-616, para no medir con los mismos ojos.
- **Estado:** propuesta. Actor: agente-identidad-3.

## D-575 · 2026-09-30 · Receta de `cv2.9`: adopta D-511, D-525, D-528, D-595, D-596, D-598 y el lote `b10`
- `cv2.9` se construye con los datos que queden cargados al terminar la pasada 3, usando `--created-before` en el corte.
- Identidad `sg-v3` (D-595, D-596, D-598), escrita con `--replace-version` justo antes del build.
- `--bands bands-v5 --cluster cluster-v2` (D-511, D-525), con las etiquetas CLAUDE vigentes (4,812, `b10` incluido). Antes se importan las 275 etiquetas ciegas del enlace si aún no están (D-528).
- Scorer `ps2` y `ranking-v4f` con el explorador `sat-v1` y su compuerta.
- Después se aplican tipo, concepto, marca, vigencia y foto.
- No se publica sin comparar la cabeza con `cv2.8` y sin que el orquestador la cruce con Dropi (D-522).
- Por qué: H-545…H-549 (sobre-partición), H-595 (`b10`) y H-615…H-619 (cuentas gemelas).
<!-- agente-catalogo-2: D-590 … D-594 (tipo-v2; propuestas hasta que el orquestador las adopte). Evidencia: docs/evidencia/2026-09-30-catalogo-2.md -->

## D-590 · 2026-09-30 · (propuesta) `tipo-v2`: familias de variedad, líneas y surtidos de un proveedor, e insumos, aplicados encima de `tipo-v1`
- **Contexto:** H-610, H-613; D-473, D-507 y D-517.
- **Decisión:** `services/winners_v2/variety.py` decide por clúster, en este orden. Una clase vale si la tiene ≥ 50 %
  de los miembros vendibles.
  1. **Insumo:** repuestos de máquina y de moto o carro por modelo, agro y veterinarios (con los proveedores
     agro-veterinarios: ≥ 10 listados y ≥ 25 %), granel y empaques, componentes eléctricos.
  2. **Familia de variedad:** 14 familias con nombre legible (fundas por modelo, vinilos, llaveros, individuales,
     cuadros, libros, ropa estampada, cuadernos, mugs, fragancias, ropa de cama, peluches, bisutería, decoración).
  3. **Línea de un proveedor:** ≥ 5 títulos con la misma plantilla y ≥ 3 variantes de modelo, diseño, personaje, letra
     o código, con ≥ 2 palabras de producto. También el **surtido**: ≥ 8 títulos del mismo sustantivo de moda,
     bisutería, decoración o juguete.
  4. **Protección de héroes** (D-592).
  5. Si no, `tipo-v1`.
- `TYPE_V2` guarda los parámetros. Los conteos de competencia del tipo no cambian.
- **Por qué reglas y no embeddings:** H-613.
- **Evidencia:** [§1, §3](../evidencia/2026-09-30-catalogo-2.md); 86 tests en `tests/test_type_variety.py`.
- **Estado:** propuesta. Actor: agente-catalogo-2.

## D-591 · 2026-09-30 · (propuesta) `type_kind = 'insumo'`: fuera de la vista por defecto como el catálogo, visible con un filtro
- **Contexto:** H-610 (cabeza de Herramientas) y H-612.
- **Decisión:**
  - API:
    - `exclude_catalog=1` saca `catalog` e `insumo`;
    - `include_insumo=1` los deja;
    - `exclude_insumo=1` saca solo los insumos;
    - `type_kind=insumo` los lista;
    - `meta.excluded_kinds` y `type_counts.kind_insumo`;
    - `/api/v2/catalog/?kind=insumo` da los grupos.
  - UI: casilla «incluir insumos y repuestos (N fuera)».
  - Sin migración: `type_kind` es `varchar(8)`. Los ids de grupo de `tipo-v2` empiezan en 1,000,000 (familias),
    1,100,000 (insumo) y 2,000,000 (líneas); el nombre va en `type_breakdown.group.label`.
- **Evidencia:** [§6](../evidencia/2026-09-30-catalogo-2.md); `test_insumo_kind_out_of_the_default_list_and_filter`.
- **Estado:** propuesta. Actor: agente-catalogo-2.

## D-592 · 2026-09-30 · (propuesta) Protección de héroes en `tipo-v2`: el uso propio impide la variedad y devuelve a héroe un catálogo de `tipo-v1`; la forma rara también
- **Contexto:** D-555 y H-575. DermaMag estaba oculto como catálogo (H-610).
- **Decisión:**
  1. Un título con uso propio no entra en familias ni en líneas. Cuenta como uso propio:
     - una condición o plaga;
     - un «anti…» de salud;
     - una parte del cuerpo después de «para / de / dolor / soporte…», salvo un corte de prenda como «cuello alto»;
     - un gancho (térmico, rastreador, mágico, sensorial, moldeador, ortopédico, masajeador, silencioso…).
  2. Un catálogo de `tipo-v1` con uso propio vuelve a héroe: 128 entregables.
  3. También vuelve a héroe un consumible de Salud, Bienestar, Belleza o Natural Home que no es combo, si su forma
     (spray, parche, gotas, gomitas, roll-on, efervescente) la tiene ≤ 15 % de su grupo de `tipo-v1` (≥ 10 filas):
     9 entregables, entre ellos DermaMag.
  4. Los seis casos fijos (1941117, 1891878, 2023726, 1944096, 1829898, 494596) son tests.
- **Evidencia:** [§3.5](../evidencia/2026-09-30-catalogo-2.md).
- **Estado:** propuesta. Actor: agente-catalogo-2.

## D-593 · 2026-09-30 · (propuesta) Se aplica con `score_type_competition --type-version tipo-v2`, después de `tipo-v1`, en cada build; ya aplicado a `cv2.8`
- **Contexto:** H-612 y H-614.
- **Decisión:**
  - El orden de un build es `score_type_competition --build <b>` (tipo-v1) y luego `--type-version tipo-v2`. Si el
    build no tiene `tipo-v1`, el comando lo mide primero.
  - Es idempotente: `type_breakdown.v1` guarda lo de `tipo-v1`. `--dry-run` no escribe; `--undo` restaura `tipo-v1`.
  - Un `score_winners_v2 --rebuild` o un `tipo-v1` nuevo borran `tipo-v2`, y hay que volver a correrlo. Tarda ≈ 100 s
    y ≈ 0.2 GB.
  - `cv2.8` ya tiene `tipo-v2` (14:54). **Efecto en :8013 hasta la fusión:** esa API corre el código de `desarrollo`,
    cuyo `exclude_catalog` solo saca `catalog`. Ya oculta los 6,886 entregables nuevos de catálogo, pero **vuelve a
    mostrar los 422 que pasaron de catálogo a insumo** (397 en muy baja o baja; casi todos repuestos de moto) y sigue
    mostrando los 672 insumos que antes eran héroe o no se medían.
  - Para quitarlos: fusionar `feat/tipo-v2` y reiniciar :8013/:5187, o `--undo` si la fusión se retrasa.
- **Evidencia:** [§4](../evidencia/2026-09-30-catalogo-2.md); `test_command_tipo_v2_is_idempotent_and_reversible`.
- **Estado:** propuesta; los datos de `cv2.8` ya están escritos. Actor: agente-catalogo-2.

## D-594 · 2026-09-30 · (propuesta) Pendientes de `tipo-v2`, que el dueño debe validar antes de ampliar las reglas
- **Contexto:** H-611 (errores que quedan) y la auditoría de §3.4.
- **Propuesta:**
  1. Que el dueño valide las clases dudosas:
     - ¿los repuestos de moto por modelo son insumo o catálogo?
     - ¿las fragancias y la bisutería van todas a catálogo?
     - ¿son insumo la bota pantanera, el balde agrícola y la careta?
  2. Los falsos catálogos de `tipo-v1` sin uso ni forma propios (moringa, gata botella, robot musical, comedero) piden
     separar «tipo concurrido» de «catálogo»: la competencia del tipo ya los penaliza en el orden. Queda para
     `tipo-v3`.
  3. Faltan las líneas cuyo diseño es una palabra común sin marcador: móvil artesanal, sombrillas con motivos.
     Candidatos: la foto de plantilla dentro de una misma identidad, o un LLM que diga qué palabra cambia.
  4. Los tonos de maquillaje por código («base stay mate 420/525/535») salen como línea; son variantes.
  5. Tras `sg-v3` (agente-identidad-3) hay que volver a correr `tipo-v2`: las líneas dependen de la identidad.
- **Estado:** propuesta. Actor: agente-catalogo-2.

## D-576 · 2026-09-30 · Adopta `tipo-v2` (D-590, D-591, D-592, D-593) en `cv2.8` y `cv2.9`; las preguntas de D-594 quedan para el dueño
- `feat/tipo-v2` fusionada. `score_type_competition --type-version tipo-v2` ya se corrió sobre `cv2.8` y se correrá sobre `cv2.9` justo después de `tipo-v1`.
- En la vista por defecto, `exclude_catalog=1` saca también los insumos y repuestos (`type_kind='insumo'`).
- Por qué: con el control a ciegas, la precisión de «fuera de héroes» pasa de 11/14 a 18/22 y el recobrado de 11/36 a 18/36. Los seis casos fijos del dueño siguen como héroe y DermaMag vuelve a la vista (H-610…H-614).

<!-- agente-investigacion-anuncios: D-625 … D-629 (propuestas de research 08; las adopta o no el orquestador). Evidencia: docs/research/08-senales-externas-anuncios.md -->

## D-625 · 2026-09-30 · (propuesta) Piloto manual de la sonda de pauta en Meta: 50 conceptos consultados por una persona, con protocolo fijo
- **Contexto:** H-645 (la API no cubre Colombia), H-646 (automatizar contradice los términos de Meta), H-559 (el
  brasier «viral» tiene 4 identidades), D-539 (reabierta por el dueño el 30 sep a las 16:09).
- **Decisión propuesta:**
  - Una persona (el dueño o un ayudante; **nunca un agente de IA**) consulta 50 conceptos en la Biblioteca de anuncios:
    los 12 de H-535 y los 38 primeros héroe de `cv2.9`.
  - Filtros: país CO, anuncios activos, frase exacta del término de D-535/D-540 y un término amplio.
  - Por concepto se anotan: la cabecera «~N resultados»; y, de las ≤ 30 primeras tarjetas relevantes, página, fecha de
    inicio, versiones, destino, precio en COP y 1–3 ángulos (protocolo de research 08 §2.2). Límite: 5 min.
  - Otra persona repite 20 conceptos a ciegas.
- **Experimento:** rama `exp/sonda-anuncios` (plantilla y `scripts/exp/ad_probe_summary.py`).
  - Éxito: irrigador y brasier con pauta alta (≥ 6 páginas); ≤ 20 % de alertas en los 8 que le gustaron al dueño;
    acuerdo de nivel (0 / 1–2 / 3–5 / ≥ 6) ≥ 80 % en los 20 repetidos; ≤ 4 min por concepto.
  - Se informa la **tasa de falsos héroes por pauta**: cuántos «1–2 proveedores» de la cabeza tienen pauta alta.
- **Costo:** 0 USD; sin GPU; ≈ 4 h humanas: 50 conceptos a 3–4 min más 20 repetidos (estimación que el piloto mide).
- **Estado:** propuesta. Actor: agente-investigacion-anuncios. Evidencia:
  [research 08 §2.2, §5.1](../research/08-senales-externas-anuncios.md).

## D-626 · 2026-09-30 · (propuesta) Sonda asistida en el explorador: URL armada, formulario y tabla `ad_probe`, sin peticiones desde el servidor
- **Contexto:** D-625; H-646 (la petición debe hacerla el navegador de una persona).
- **Decisión propuesta:**
  - En `/v2/ganadores`, un botón «Ver en la Biblioteca (CO)» abre en el navegador de la persona la URL con los
    términos del concepto.
  - Un formulario guarda en `ad_probe` estos campos: concepto, términos, fecha y persona, `R_c`, `P_c`, `P30_c`,
    `Pnew_c`, `edad_max_c`, `ver_max_c`, `precio_pub_c`, destino, ángulos y `fuente` (`meta` o `ml`, D-628).
  - Opcional: «pegar el texto visible» y un analizador local que extrae páginas y fechas.
  - **Prohibido** que el servidor o un agente pida páginas a Meta.
  - Ángulos opcionales con qwen3:8b local sobre el texto pegado.
- **Experimento:** rama `feat/sonda-anuncios`, después del piloto. Éxito: ≤ 2.5 min por concepto y los mismos niveles
  que la hoja del piloto en 20 conceptos repetidos.
- **Costo:** ≈ 1 día de desarrollo; sin GPU. Ángulos: 1,500 textos ≈ 1.3 h de GPU (cálculo a ≈ 1,140 ítems/h).
- **Estado:** propuesta. Actor: agente-investigacion-anuncios. Evidencia:
  [research 08 §5.1](../research/08-senales-externas-anuncios.md).

## D-627 · 2026-09-30 · (propuesta) Tabla oferta en Dropi × pauta en Meta: insignia informativa, cola de revisión contra H-018 y penalización solo tras validar
- **Contexto:** H-018, H-556, H-559, H-560, H-649 (la pauta es una cota inferior y la edad es regla de práctica).
- **Decisión propuesta:**
  - **Niveles de pauta:** 0 / baja (1–2 páginas) / media (3–5) / alta (≥ 6; umbral de Andrey, E3, a calibrar).
  - **Estados** (oferta S por concepto, D-535):
    - «sin validar»: S ≤ 3 y pauta 0;
    - «oportunidad»: S ≤ 3, pauta baja o media y `P30` ≥ 1;
    - «saturado en pauta»: S ≤ 3 y pauta alta;
    - «sobreoferta sin pauta»: S > 3 y pauta 0;
    - «saturado en todo»: S > 12 y pauta alta.
  - Primero, solo insignia en la ficha.
  - Los «S ≤ 3 con pauta alta» van a una cola de revisión: con los nombres y las fotos de los anuncios se buscan copias
    no fusionadas; los pares encontrados van a un lote de etiquetas.
  - Se penaliza el orden solo si AUC ≥ 0.75 de `P_c` frente al voto «ya lo vi anunciado o viral» del «Tinder»
    (D-615…D-619), con ≥ 100 conceptos.
- **Experimento:** build `-lab` de `cv2.9` con `score_winners_v2 --ranking-only`, cuando haya ≥ 100 conceptos
  consultados.
- **Costo:** CPU, minutos.
- **Estado:** propuesta. Actor: agente-investigacion-anuncios. Evidencia:
  [research 08 §2.3–§2.6](../research/08-senales-externas-anuncios.md).

## D-628 · 2026-09-30 · (propuesta) Mercado Libre enfocado: una consulta manual por candidato con 6 campos; la API solo con autorización escrita y solo para tendencias por categoría
- **Contexto:** H-647 (la búsqueda por palabra clave ya no existe en la API; los términos 5.4 y 7.6; el `robots.txt`
  excluye a los agentes de IA).
- **Decisión propuesta:**
  - Para los mismos candidatos que la sonda de Meta, una persona busca el término principal en `mercadolibre.com.co` y
    anota seis campos:
    1. si existe el mismo producto (y con qué nombres);
    2. el número de resultados;
    3. el precio mínimo, mediano y máximo de los 10 primeros relevantes;
    4. el mayor «+N vendidos» y cuántos vendedores tienen ≥ «+100»;
    5. las estrellas y las 2–3 quejas más repetidas;
    6. el envío (Full, gratis o internacional).
  - Los datos se usan solo dentro de MSE; se guardan en `ad_probe` con `fuente='ml'`.
  - **API:** solo si el dueño crea una app **y** Mercado Libre autoriza por escrito el uso de 5.4. En ese caso,
    `/trends/MCO/<categoría>` y `/highlights` semanales como señal de necesidad por categoría. Nunca para buscar por
    candidato ni para raspar.
- **Experimento:** los 50 del piloto (D-625), en la misma sesión.
  - Se informa la razón precio mediano de ML / costo en Dropi frente al precio sugerido del proveedor.
  - Se informa cuántos «héroes» existen en ML con ≥ «+500 vendidos» en ≥ 3 vendedores.
  - Éxito: ≤ 3 min por candidato y los 6 campos completos en ≥ 90 %.
- **Costo:** 0 USD; ≈ 2.5 h humanas para los 50 (estimación).
- **Estado:** propuesta. Actor: agente-investigacion-anuncios. Evidencia:
  [research 08 §3.4, §5.2](../research/08-senales-externas-anuncios.md).

## D-629 · 2026-09-30 · (propuesta) Qué no se hace y qué queda condicionado: sin API `ads_archive`, sin scraping propio ni por encargo, sin API de YouTube; herramienta de pago solo si el piloto no escala
- **Contexto:** H-645, H-646, H-648, H-649.
- **Decisión propuesta:**
  1. **Se descartan:** la API `ads_archive` para CO (solo anuncios políticos); el scraping propio de la Biblioteca o de
     Mercado Libre; los proveedores que raspan por encargo (SearchAPI, Apify); la API de YouTube para medir sentimiento
     (sus políticas prohíben métricas derivadas).
  2. **Herramienta de pago, condicionada:** un mes de Dropkiller (13.25–24.99 USD) o de Minea Starter (49) si el piloto
     no escala o si el dueño quiere likes y comentarios. Se contrasta con las hojas manuales de D-625. Se adopta si
     encuentra ≥ 80 % de los anunciantes vistos a mano y trae interacciones.
  3. **Planificador de palabras clave de Google** (volumen absoluto por país) solo si el dueño abre una cuenta de
     Google Ads.
  4. Todo lo que exige cuenta, pago o riesgo contractual lo decide el dueño (research 08 §6).
- **Estado:** propuesta. Actor: agente-investigacion-anuncios. Evidencia:
  [research 08 §1.5, §4, §6](../research/08-senales-externas-anuncios.md).
## D-610 · 2026-09-30 · (propuesta) `vend-v1` implementa 4 de las 5 señales de vendibilidad; la presentación del proveedor no
- **Contexto:** H-630…H-634. El dueño aprobó medir las cinco señales antes de implementarlas (cronología 16:09).
- **Propuesta:**
  - Se implementan en `winners_v2` (migración `0034`):
    - rotación de stock entre pasadas (`sellability_stock`);
    - inventario privado (`sellability_private`);
    - banda de costo (`sellability_price`);
    - afinidad medida de la categoría con el factor de público B2B (`sellability_category`);
    - la puntuación combinada (`sellability_score`).
  - La presentación no se implementa: no hay dato con cobertura (H-633). «Dropi Cup» queda solo como dato en
    `sellability_breakdown.info`.
- **Estado:** propuesta; `cv2.8` ya está medido (16:37). Actor: agente-senales.

## D-611 · 2026-09-30 · (propuesta) Reglas y fórmula de `vend-v1`
- **Rotación:**
  - Pares de observaciones del mismo listado separados ≥ 6 h. Sin pares con relleno (≥ 10,000 o 999/1000/9999).
  - Una caída a 0 desde > 20 no cuenta como venta.
  - Suma por clúster de sus listados vendibles activos → `min(1, log10(1+u)/2)`.
- **Inventario privado:** `min(1, log10(1+rot)/3)`, con piso 0.2 si hay algún usuario.
- **Precio:** 15–60k → 1; 10–15k y 60–100k → 0.6; 5–10k y 100–150k → 0.3; resto → 0.1.
- **Categoría:** `clip((afinidad × factor − 0.5)/1.0, 0, 1)`. Tabla en
  `services/sellability_params/vend-v1.json`, generada por `afinidad_categoria.py`.
- **Puntuación:** `100·(0.45·demanda + 0.30·categoría + 0.25·precio)`, con demanda = 1 − (1 − stock)(1 − privado).
  - Una señal de demanda sin medir cuenta como 0, y el desglose lo dice.
  - Los pesos son **prior**, no ajustados a la validación.
- **Estado:** propuesta. Actor: agente-senales.

## D-612 · 2026-09-30 · (propuesta) `vend-v1` solo se expone; el orden y los filtros de la API no cambian; cómo correrlo en cada build
- `sellability` va en la tarjeta y en `winner_detail`; no hay ni orden ni filtro nuevos. El test lo comprueba.
- Cada build: `score_sellability --build <b>` después de `score_winners_v2`, sat-v1 y `tipo-v2`, desde el checkout
  principal. Necesita `raw_data/processed`; sin esa carpeta deja el stock en NULL.
  - Tarda ≈ 1 min.
  - Idempotente: huella md5 igual en dos corridas.
  - Un `score_winners_v2 --rebuild` borra las columnas.
- **Pendiente:** `cv2.9` (lo corre quien cierre ese refresco, o el orquestador tras fusionar).
- **Estado:** propuesta. Actor: agente-senales.

## D-613 · 2026-09-30 · (propuesta) Recalibrar los pesos y el piso de precio con los votos humanos, no con las 72 cabezas
- **Contexto:** H-632 (el precio separa al revés en las cabezas) y H-634 (Herramientas arriba).
- **Propuesta:**
  - Con ≥ 150 votos del «Tinder de productos» (agente-muestra-votos), ajustar una regresión logística de «¿lo
    probarías?» sobre las cuatro señales (y `type_kind`).
  - Publicarla como `vend-v2`.
  - Hasta entonces no se tocan los pesos: con 72 casos etiquetados por el agente se sobreajustaría.
- **Estado:** propuesta. Actor: agente-senales.

## D-614 · 2026-09-30 · (propuesta) Siguientes pasos de las señales
1. Guardar el stock de cada pasada (o del censo diario por proveedor, D-523) en una tabla propia, para que la rotación
   no dependa de leer los JSONL archivados y la ventana pase de 5 días a semanas. El recobrado de la señal 1 depende
   de eso.
2. Que el dueño diga si balde recolector, careta de esmerilar, cautín y sonda pasacables son insumo (misma pregunta
   que D-594 (1)). Si lo son, `tipo-v2` los marca y `vend-v1` los baja sin cambiar la afinidad de Herramientas, que
   los datos respaldan (H-634).
3. Presentación: medirla solo si se obtiene el detalle del producto (galería, video, descripción) o la búsqueda IA
   (`image_ia`).
- **Estado:** propuesta. Actor: agente-senales.
<!-- agente-muestra-votos: D-615 … D-619 (muestra de 200 para el «Tinder de productos» y análisis de los votos). Evidencia: docs/evidencia/2026-09-30-muestra-votos.md -->

## D-615 · 2026-09-30 · (propuesta) La muestra de votos queda congelada: `muestra-200.json` (cv2.8, semilla 20260930) y el mapa `pagina-ids.json` de la página
- **Contexto:** H-635 y H-636. El orquestador publicó la página a las 16:55 con los 200 productos del JSON de las
  16:30 y pidió no cambiar su composición.
- **Decisión:**
  - Los votos se cruzan con `product_id` a través de `pagina-ids.json`, copia sin editar de `productos.json` de la
    página. Hoy coincide 200/200 con los `id` de la muestra.
  - `votos_muestra.py` no se vuelve a correr sobre `muestra-200.json`. Reproduce la muestra con la misma semilla
    solo sobre el mismo estado de la BD; una muestra nueva va a otro archivo.
  - La tarjeta no muestra `estrato` ni `senales`.
  - `cluster_id` es de `cv2.8`; para cruzar con `cv2.9` se usa `product_id`.
- **Por qué:** comparar criterios exige que todos voten exactamente los mismos productos.
- Evidencia: [§2, §5](../evidencia/2026-09-30-muestra-votos.md).

## D-616 · 2026-09-30 · (propuesta) Etiqueta y lectura de los votos
- **Contexto:** H-637.
- **Decisión:**
  - **Etiqueta de producto:** signo de (sí − no). Los empates y los productos con solo «duda» quedan fuera. En el κ
    de sí/no la duda es un hueco.
  - **Criterio compartido:** con κ de Fleiss sí/no < 0.4 no hay un criterio común para un solo modelo. Entonces se
    entrena por rol o por votante (`--roles`).
  - **Votantes sin criterio:** uno con κ ≈ 0 frente a la mayoría de los demás no entra en la etiqueta común.
  - **«Ya lo vio anunciado»:** se informa como señal declarada de saturación, contrastada con el nivel del build.
    No es rasgo del modelo, porque no existe para un producto nuevo.
  - **Controles:** `dueno_bueno` y `variedades` se leen aparte. Para el dueño no son a ciegas.
- Evidencia: [§5, §6](../evidencia/2026-09-30-muestra-votos.md).

## D-617 · 2026-09-30 · (propuesta) Evaluación honesta del modelo de votos antes de usarlo en el orden
- **Contexto:** H-637. Con ≈ 180 productos etiquetados, la AUC de una sola partición varía ± 0.05–0.11.
- **Decisión:**
  - **Modelo y validación:** regresión logística L2 sobre estratos, centroide SigLIP y título bge-m3, y sus
    combinaciones (cada bloque pesa 1/√dim). Validación estratificada 5 × 10, con C elegida dentro de cada pliegue.
  - **Prueba de permutación:** 100 barajados; en cada uno cuenta la AUC **máxima** de los cinco conjuntos.
  - **Rasgos:** los p van con Holm.
  - **Umbral para usarlo** en el orden del explorador: AUC p5 ≥ 0.65 entre repeticiones y permutación p < 0.05.
  - **Si no llega:** el modelo no se usa y se piden más votos o más votantes.
- Evidencia: [§6](../evidencia/2026-09-30-muestra-votos.md), `scripts/analysis/votos_analisis.py`.

## D-618 · 2026-09-30 · (propuesta) Qué no entra en una página de votos compartida
- **Contexto:** H-635 y H-636.
- **Decisión:**
  - Fuera el contenido adulto: las categorías Sex Shop, Cosmetología erótica y Bienestar sexual, y los títulos con
    erótico, sexual, vibrador, lubricante íntimo, etc.
  - Fuera los precios de relleno: costo del proveedor < 1,000 COP.
  - Fuera las fotos que no muestran el producto, aunque el detector las acepte. Hay que revisarlas a ojo en hojas
    de contacto (`REVISION_VISUAL`).
  - Lo que se pierde es que el modelo no aprende nada de las categorías adultas.
- Evidencia: [§2](../evidencia/2026-09-30-muestra-votos.md).
<!-- agente-hotfix-vigilante: D-630 … D-632 (propuestas, 2026-10-02). Evidencia: docs/evidencia/2026-10-02-vigilante.md -->

## D-630 · 2026-10-02 · (propuesta) El vigilante para el vectorizador ante cualquier paso pesado; la regla es por exclusión
- **Contexto:** H-650.
- **Decisión propuesta:**
  - Paso pesado = proceso `python`/`py` con `manage.py <cmd>` salvo `unified_product_winner --stage loader|vectorizer`
    y `runserver`; o cualquier `scripts/**/*.py` salvo `vectorizer_memory_probe`.
  - Con un paso pesado vivo el vigilante para el vectorizador (aunque la memoria esté bien) y no lo arranca.
  - Excluye su propio PowerShell; el log dice por qué para o arranca y qué proceso vio.
  - La decisión es una función pura (`scripts/ops/vectorizer_watch_lib.ps1`) con pruebas
    (`vectorizer_watch.tests.ps1 -Smoke`).
- **Costo conocido:** un `manage.py` ligero y largo (p. ej. un `fetch_trends`) también para el vectorizador; es la
  opción segura. Se afina añadiendo la excepción a la regla, no un nombre a una lista.

## D-631 · 2026-10-02 · (propuesta) `embed_titles` falla (CommandError, rc 1) si Ollama no responde o no escribió nada habiendo pendientes
- **Contexto:** H-651.
- **Decisión propuesta:** lo ya escrito (MiniLM, lotes bge previos) se conserva; se relanza con `--only-missing`.

## D-632 · 2026-10-02 · (propuesta) Pruebas de scripts PowerShell: script plano `*.tests.ps1` con PASS/FAIL mientras Pester sea 3.4
- **Contexto:** H-652.


## D-633 · 2026-10-02 · Se publica `cv2.9`
- **Contexto:** `cv2.9` (corte T 2026-09-30 15:25, pasada 3 completa) terminó la cadena a las 15:08. Con categorías, tipo-v2 y vend-v1 repetidos (H-655), la cabeza cruzada con Dropi no retrocede frente a `cv2.8` (H-654). Los tests de la API pasan (88).
- **Decisión:** `publish_build --build cv2.9` (20:33 UTC); se mantiene π = 0.9545, propuesto por el agente-refresco-cv29. `cv2.8` queda `ready`; para volver: `publish_build --build cv2.8`.
- **Pendiente:**
  - insumos de Herramientas que tipo-v2 no detecta (disco de lija, placa base, pala) y líneas de letras;
  - aviso de precio anómalo, p. ej. un celular a 60,000 COP;
  - los IDs reservados del agente-refresco-cv29 (H-620…629, D-600…609) siguen sin escribir; su evidencia es `docs/evidencia/2026-09-30-refresco-cv2.9.md`.
- **Estado:** vigente. Actor: orquestador-02oct.

<!-- agente-tendencias-2: D-620 … D-622 (propuestas de la medición de Trends del 2 oct; las adopta o no el orquestador). Evidencia: docs/evidencia/tendencias/comparacion.md -->

## D-620 · 2026-10-02 · (propuesta) Trends es dato informativo en la tarjeta, no señal del orden ni filtro de la lista
- **Contexto:** H-640 (6 de 60 con serie útil, 10 %), H-642, H-643 (26 de las 32 series con datos son escasas).
- **Decisión propuesta:**
  - Mantener el bloque `trends` y la línea de la tarjeta como están (no cambia el orden; ya probado).
  - **No** usar Trends para subir ni bajar candidatos: para el 90 % no hay serie útil, y la ausencia no significa
    «nadie lo busca», significa «marca blanca sin nombre propio».
  - Cuando haya serie útil, mostrarla: es información para el dueño al decidir.
- **Costo:** 0. **Estado:** propuesta. Actor: agente-tendencias-2.

## D-621 · 2026-10-02 · (propuesta) Segunda consulta natural por candidato: el nombre genérico que la gente escribiría
- **Contexto:** H-642 (solo 3 útiles en ambas; unión con volumen 47 de 60 frente a 32).
- **Decisión propuesta:** la segunda consulta no es el sustantivo suelto (H-642 del 30 sep) sino una frase natural
  corta con el nombre del ingrediente o del producto genérico («glicinato de magnesio», «crocs»). Escribirla a mano
  para los ≈ 40 héroes; no con un LLM sin revisar.
- **Experimento:** repetir con los héroes de `cv2.9`; éxito: ≥ 40 % con serie útil y ≥ 80 % de las consultas revisadas
  como «el producto, no otra cosa».
- **Costo:** ≈ 5 peticiones por héroe, ≈ 1 h con pausa de 10–16 s. **Estado:** propuesta.

## D-622 · 2026-10-02 · (propuesta) Ritmo de Trends: tandas de ≤ 60 conceptos, pausa de 10–16 s y parada tras dos 429 seguidos
- **Contexto:** H-641.
- **Decisión propuesta:** una tanda de ≤ 60 conceptos cada 7 días (la caché lo permite), sin acelerar la pausa, y que
  `fetch_trends` pare solo tras dos 429 seguidos con espera 2/3 en vez de seguir con el candidato siguiente (cambio de
  código pequeño pendiente). La API oficial de Trends (alfa, solicitud del dueño) o SerpApi quedan como alternativa
  si se quiere volumen.
- **Costo:** 0. **Estado:** propuesta.

<!-- agente-insumos-2: D-650 … D-654 (propuestas, 5 oct; las adopta o no el orquestador). Evidencia: docs/evidencia/2026-10-05-insumos-2.md -->

## D-650 · 2026-10-05 · (propuesta) La ferretería y herramientas de oficio son una clase de insumo (`oficio`) en las categorías de ferretería, fuera de la vista por defecto
- **Contexto:** H-670, H-671 y el dueño (cabeza de Herramientas = ferretería de tienda de variedades, no sirve para dropshipping).
- **Decisión propuesta:** `tipo-v2.1` = `tipo-v2` + clase `insumo/oficio` por el primer sustantivo del título, solo en
  `Herramientas` y `Ferretería y Cacharro`; visible con `include_insumo=1`. Escrita en `cv2.9` (331 entregables, FP ≈ 5 %).
- **Alternativas descartadas:** sin puerta de categoría (toca Belleza, Hogar, Sex Shop, Cocina); incluir juegos de herramientas de
  mano (el dueño votó «sí» a taladros y niveles láser).
- **Costo:** 0. **Estado:** propuesta, aplicada a `cv2.9` con `--undo` disponible.

## D-651 · 2026-10-05 · (propuesta) Los productos de reparación del hogar con anuncio y los gadgets de consumo quedan protegidos de la clase `oficio`
- **Contexto:** H-671.
- **Decisión propuesta:** lista de palabras de protección (`OFICIO_PROTECT`) y `has_hero_hook`; un título canónico protegido no
  cambia por el voto de los miembros del clúster. Se amplía con las muestras que el dueño rechace.
- **Costo:** 0. **Estado:** propuesta.

## D-652 · 2026-10-05 · (propuesta) Aviso de precio anómalo en la tarjeta: piso de gama alta por clase de dispositivo; no se usa la razón contra la mediana de parecidos
- **Contexto:** H-672, H-673.
- **Decisión propuesta:** bloque `price_anomaly` (`precio-v1`) en la tarjeta y chip pequeño en `/v2/ganadores`; solo informa, no
  ordena ni filtra. Pisos: celular 150,000, portátil 400,000, tableta 200,000, consola 400,000, TV 200,000, dron/GoPro 400,000.
- **Alternativas descartadas:** «costo < 0.2 × mediana» (152 disparos, 0 de 40 buenos).
- **Costo:** 0. **Estado:** propuesta, activa en la API de esta rama.

## D-653 · 2026-10-05 · (propuesta) El refresco usa `--type-version tipo-v2.1` y vuelve a puntuar la vendibilidad
- **Contexto:** H-674.
- **Decisión propuesta:** sustituir `tipo-v2` por `tipo-v2.1` en el procedimiento del refresco y correr `score_sellability
  --version vend-v1` después, porque la vendibilidad usa `type_kind`.
- **Costo:** 0. **Estado:** propuesta.

## D-654 · 2026-10-05 · (propuesta) Ampliar `OFICIO_HEADS` solo con lo que el dueño rechace en la cabeza de Herramientas
- **Contexto:** quedan en la cabeza extractores, pinzas, prensa de banco, candado, tijera de ramas altas y tubo de guadaña.
- **Decisión propuesta:** no añadirlos sin voto del dueño: son herramientas de mano que también se venden por anuncio. Mostrar
  la cabeza nueva en el Tinder y ampliar según sus «no».
- **Costo:** 0. **Estado:** propuesta.
<!-- agente-exito: D-645 … D-649 (orden «éxito» exito-v0). Evidencia: docs/evidencia/2026-10-05-exito.md -->

## D-645 · 2026-10-05 · (propuesta) La etiqueta del orden «éxito» es el voto del dueño; el del comprador solo se reporta
- **Contexto:** H-665, H-666 (criterios opuestos; el modelo del dueño no predice al comprador).
- **Decisión propuesta:** ajustar solo con el voto del dueño (sí = 1, no = 0, duda fuera). El comprador queda como
  comprobación en el informe (tasa de sí y AUC fuera de pliegue), sin mezclarlo en la etiqueta. Cuando vote el
  dropshipper, medir con quién coincide antes de decidir si entra.
- **Costo:** 0. **Estado:** propuesta. Actor: agente-exito.

## D-646 · 2026-10-05 · (propuesta) `exito-v0` = reglas transparentes y `?orden=exito` opcional, solo dentro de los filtros
- **Contexto:** H-665 (las reglas pasan D-617 con la mayor AUC y el mejor Brier), H-667.
- **Decisión propuesta:**
  - Puntaje = P(sí del dueño) por reglas: tasa de la categoría suavizada (m = 10) × razón de odds del tercil de
    vend-v1 × razón de odds de `type_kind` (`services/exito_params/exito-v0.json`, `score_exito`, columnas `exito_*`
    de la migración 0036).
  - `/api/v2/winners/?orden=exito` y la opción «Orden: éxito» de `/v2/ganadores`. Restricción dura: compuerta de
    valor aprobada y 1–4 proveedores vistos; sin catálogo ni insumos salvo que se pidan. El orden por defecto no
    cambia (test).
  - Añadir `score_exito --build <b>` a la cadena de refresco, después de vend-v1 (paso nuevo de la skill
    `mse-refresco`, que este agente no editó).
- **Costo:** 10–25 s por build. **Estado:** propuesta.
- **Adenda 16:13 (exito-v1, propuesta):** `exito-v1` = reglas sobre la etiqueta graduada (0.75·dueño +
  0.25·dropshipper; el comprador fuera) × INVIMA de `exito-v0.1` × concepto (alto ×0.9, saturado ×0.8), el factor más
  fuerte de la rejilla que empata con v0.1 en los votos (AUC dueño 0.751, p5 0.734; C graduada 0.715; permutación
  p = 0.005) con menos conceptos llenos en la cabeza (1 de 48 frente a 5). Escrito en `cv2.9`; es la versión por
  defecto de `score_exito` y lo que lee `?orden=exito`. Antes de darlo por mejor: sondear en Dropi los 11 recién
  llegados a los 20 primeros (casi todos por INVIMA declarado). Evidencia:
  [2026-10-05-exito-v1](../evidencia/2026-10-05-exito-v1.md).

## D-647 · 2026-10-05 · (propuesta) Mezcla por categoría en el orden «éxito»: `exito_score / √k`
- **Contexto:** H-668 (2,376 empates de Bienestar al frente del orden puro).
- **Decisión propuesta:** `?orden=exito` ordena por `exito_score / √k`, con k el puesto dentro del grupo de categoría
  en el orden puro; dentro de una categoría nada cambia. `?orden=exito_puro` deja el orden por probabilidad. Es una
  regla de presentación sin validar con votos: se valida con D-649.
- **Costo:** ≈ 1 s más por página. **Estado:** propuesta.

## D-648 · 2026-10-05 · (propuesta) Categorías sin votos (adultas) toman la tasa global; el dueño decide si salen del orden «éxito»
- **Contexto:** H-668 (#8 de la cabeza es de Sex Shop). La muestra excluyó Sex Shop, Cosmetología erótica y Bienestar
  sexual.
- **Decisión propuesta:** grupo «adulto» con la tasa global (24 %) y el «por qué» lo dice («sin votos en la
  categoría»). Pregunta al dueño: ¿se quitan del orden «éxito» por defecto?
- **Costo:** 0. **Estado:** propuesta; pendiente del dueño.

## D-649 · 2026-10-05 · (propuesta) Validar el orden «éxito» con una ronda ciega de votos sobre las dos cabezas
- **Contexto:** H-665 se mide con productos de una muestra estratificada, no con la cabeza que el orden produce.
- **Decisión propuesta:** una ronda nueva del Tinder con 48 productos de la cabeza de `orden=exito` y 48 del orden
  por defecto, barajados y sin decir de cuál lista vienen; votan el dueño y, si se puede, un dropshipper. Éxito: tasa
  de sí del dueño en la cabeza «éxito» ≥ la del defecto + 15 puntos. Con los votos nuevos, volver a correr
  `exito_modelo.py` (exito-v1) con el mismo umbral de D-617.
- **Costo:** ≈ 15 min de votos por persona; 5 min de ajuste. **Estado:** propuesta.

## D-675 · 2026-10-05 · (propuesta) La señal INVIMA se guarda en columnas `invima_*` de `winners_v2` y se llena con `mark_invima`
- **Contexto:** H-695. El dueño quiere priorizar Belleza, Salud y Bienestar con registro o notificación.
- **Decisión propuesta:** migración 0037 (7 columnas nulas), comando idempotente, bloque `invima` en la tarjeta y chip; informativa, sin filtros ni orden propio.
  Añadir `mark_invima` al refresco después de `score_sellability` y antes de `score_exito`.
- **Costo:** 40–90 s por build y 1 petición a datos.gov.co. **Estado:** propuesta. Actor: agente-invima.

## D-676 · 2026-10-05 · (propuesta) Niveles verificado / vencido / probable / declarado; «verificado» solo por número en datos abiertos
- **Contexto:** H-695, H-696. **Decisión propuesta:** «INVIMA ✓» solo con número vigente hallado; la marca con registro vigente es «probable»; «con INVIMA» sin número es «declarado»
  (punteado), no verificable. Comunicar que el registro es el del producto original.
- **Estado:** propuesta. Actor: agente-invima.

## D-677 · 2026-10-05 · (propuesta) `exito-v0.1` = `exito-v0` por factor INVIMA, opt-in; el valor por defecto sigue `exito-v0`
- **Contexto:** H-697. **Decisión propuesta:** factores a priori verificado x1.5, probable x1.25, declarado x1.15, vencido x0.8, solo Belleza, Salud y Bienestar.
  No escribir `exito-v0.1` en `cv2.9` hasta que el dueño elija la magnitud; con menos salto, «declarado» x1.05.
- **Estado:** propuesta. Actor: agente-invima.

## D-678 · 2026-10-05 · (propuesta) Subir la cobertura con la etiqueta de la foto o el campo del proveedor, no con más texto
- **Contexto:** H-695 (0.5 % declara). **Decisión propuesta:** evaluar OCR de la etiqueta (GPU: fuera de este turno) o consultar en Dropi el campo de registro de los entregables de estas categorías.
- **Estado:** propuesta. Actor: agente-invima.

## D-679 · 2026-10-05 · (propuesta) Migración de fusión entre `0037_ad_probes` y `0037_winner_invima`
- **Contexto:** H-698. **Decisión propuesta:** el orquestador añade una migración de fusión al integrar `feat/invima` y la rama meta.
- **Estado:** propuesta. Actor: orquestador.
<!-- agente-meta-2: D-670 … D-674 (propuestas). Evidencia: docs/evidencia/2026-10-05-meta.md -->

## D-670 · 2026-10-05 · (propuesta) `meta-v0`: sonda de pauta anotada a mano, tabla `ad_probes` y bloque `meta` en la tarjeta
- **Contexto:** D-626 (research 08), H-646: MSE no puede consultar a Meta; el dueño pidió usar la Biblioteca como señal «sí o sí».
- **Decisión propuesta:** la tarjeta de `/v2/ganadores` trae el botón «Ver en Meta» (URL armada: CO, activos, frase exacta de la consulta de Google Trends: concepto o título limpio) y un mini formulario (anuncios activos aprox., anunciantes distintos, fecha del anuncio más antiguo, ¿video?, notas, quién). Cada envío es una fila de `ad_probes` (migración `0037`), con `cluster_id` y build de origen; se guardan todas y la tarjeta muestra la más reciente. API: `POST` y `GET /api/v2/meta/probes/`; bloque `meta` en tarjeta y detalle.
- **Nivel de pauta mostrado** (a calibrar, D-627): anunciantes 0 ninguna, 1–2 baja, 3–5 media, ≥ 6 alta.
- **Estado:** propuesta; implementada en `feat/meta`, sin fusionar. Evidencia: [evidencia](../evidencia/2026-10-05-meta.md).

## D-671 · 2026-10-05 · (propuesta) Cola diaria automática (`meta_queue`, `ad_probe_queue`, «Abrir siguiente») y lista de trabajo por tandas
- **Pedido del dueño (5 oct):** que el sistema arme y mantenga solo la cola, no sobre todo el catálogo. Meta no se puede automatizar, así que lo automático es la **cola**; la consulta sigue siendo humana.
- **Cola:** `py manage.py meta_queue [--n 20]` (una vez al día: programador de tareas o último paso del refresco) lee `?orden=exito` **dentro del proceso** con `concept_level=low,mid,high,unknown` (todo menos saturado), salta lo que ya tiene sonda o ya está en la cola y deja `n` filas `pendiente` en `ad_probe_queue` (migración `0038`) con la URL armada. Anotar una sonda cierra la fila (`hecha`); «saltar» no vuelve solo. API `GET/POST /api/v2/meta/queue/`. En `/v2/ganadores` (vista todos y explorador): «Cola de Meta», **Abrir siguiente** (abre la Biblioteca en otra pestaña con un clic de la persona y muestra el formulario), «Saltar y abrir otra» y la lista.
- **Lista por tandas:** `py manage.py meta_worklist --api <url> --n 20 --tanda K --csv lista.csv` lee `?orden=exito` (vista por defecto del explorador), salta lo que ya tiene sonda y lo repetido, y escribe el CSV con la URL y columnas vacías. El dueño o un ayudante hace una tanda por sesión (≈ 50–80 min, H-693). La primera tanda sirve para **medir** el tiempo por consulta.
- **Estado:** propuesta; implementada.

## D-672 · 2026-10-05 · (propuesta) La señal de Meta es informativa: no entra en el orden, los filtros ni el nivel
- **Decisión propuesta:** igual que Google Trends (D-623). Un test fija que anotar sondas no cambia ids ni conteos en siete vistas. Entra en el puntaje solo después de validarla (D-674).
- **Estado:** propuesta; implementada y con test.

## D-673 · 2026-10-05 · (propuesta) Ningún agente ni el servidor abre ni raspa la Biblioteca; las herramientas de pago (Dropkiller, Minea) siguen condicionadas
- **Decisión propuesta:** se mantiene D-629. La comprobación de la URL la hace una persona con un clic; la sonda manual se evalúa con la primera tanda y, si no escala (más de ≈ 4 min por consulta o desacuerdo entre dos personas), se prueba un mes de Dropkiller (13–25 USD) o Minea (49 USD) contra las hojas manuales.
- **Estado:** propuesta.

## D-674 · 2026-10-05 · (propuesta) Cómo combinar después Meta, Google Trends, competencia en Shopify y el orden «éxito» (no implementado)
Ver el detalle en [evidencia §5](../evidencia/2026-10-05-meta.md). Resumen: cuatro señales con papeles distintos, no un promedio.
1. **El orden «éxito» sigue siendo la base** (probabilidad del «sí» del dueño, AUC 0.764). Las señales externas lo ajustan en la escala logit, con un coeficiente por señal, **ajustado con una ronda nueva de votos** (D-649) y limitado en tamaño; sin dato = efecto 0 (nunca penaliza lo no medido).
2. **Meta mide demanda y validación** (anunciantes, edad del anuncio más antiguo): pauta ≥ 3 anunciantes con un anuncio de ≥ 30 días suma; pauta nula con 1–4 proveedores en Dropi es «sin validar», no resta.
3. **Shopify mide competencia real** (tiendas distintas que lo venden y su precio): muchas tiendas restan, y combinado con Meta alta da «saturado en todo».
4. **Trends solo desempata** (pendiente y `recent_yoy`; series escasas): no entra en el puntaje por su ruido (H-641).
5. **Tabla de estados** (oferta Dropi × pauta Meta × tiendas Shopify) como insignia, antes que como número.
6. **Píxeles de Meta y de TikTok detectados por el agente-competencia en las tiendas Shopify rivales (señal automática):**
   - Es un **proxy** de pauta: la tienda instaló el píxel, no prueba que haya anuncios activos hoy ni de este producto. Se guarda por concepto: `n_tiendas`, `n_con_pixel_meta`, `n_con_pixel_tiktok` y `share_pixel`.
   - **Cuando no hay sonda manual**, `share_pixel` llena el hueco de «pauta» con un nivel propio y marcado como `auto` (≥ 2 tiendas con píxel Meta o TikTok = «hay pauta probable»; 0 de ≥ 3 tiendas = «sin pauta probable»). Con muestra de ≤ 2 tiendas queda NULL.
   - **Cuando hay sonda manual, manda la manual** (anunciantes y edad en la Biblioteca); el píxel solo sirve para auditarla: píxel alto con 0 anunciantes en la Biblioteca (o al revés) va a una cola de revisión (¿consulta mal escrita, nombre comercial distinto, anuncios por WhatsApp?).
   - **Calibración:** con las primeras 50 sondas manuales, Spearman entre `share_pixel` y anunciantes. Si ρ < 0.3, el píxel no se usa como sustituto, solo como insignia. TikTok va aparte (la Biblioteca de Meta no lo ve): su píxel mide un canal distinto, no corrobora a Meta.
   - Ambas entran al mismo ajuste logit de la regla 1, con un coeficiente por canal y el mismo tope; la señal automática pesa menos que la manual (coeficiente fijado en la ronda de votos, D-649).
- **Criterio de adopción:** AUC ≥ +0.03 sobre `exito-v0` en una ronda ciega, sin empeorar la mezcla de categorías de la cabeza. **Estado:** propuesta, sin código.
## D-660 · 2026-10-05 · (propuesta) Buscador de `comp-v0`: Brave Search API con la clave del dueño; DuckDuckGo solo como respaldo con alto automático
- **Contexto:** H-680, H-681.
- **Decisión propuesta:** `fetch_competitors --engine brave` lee `BRAVE_SEARCH_API_KEY` del `.env` (`country=CO`,
  `search_lang=es`, 8–12 s entre consultas). DuckDuckGo HTML (`--engine ddg`) queda con User-Agent honesto y alto tras
  2 bloqueos seguidos. `--engine file` importa resultados de otro medio.
- **Costo:** ≈ 10 USD/mes a 100 consultas diarias. **Estado:** propuesta; **pendiente del dueño** (clave). Actor:
  agente-competencia.

## D-661 · 2026-10-05 · (propuesta) Tablas `market_scans` / `market_competitors` (0037) por producto representativo y bloque `market` informativo
- **Decisión propuesta:** una búsqueda por producto representativo del clúster (sirve a todos los builds) y versión; los
  competidores guardan URL, plataforma, país, moneda, precio, píxeles, coseno, pHash y clase. La tarjeta y el detalle
  llevan `market`; **no cambia el orden ni los filtros**. Choque de numeración con `0037_winner_invima` y
  `0037_ad_probes`: migración de unión al fusionar.
- **Estado:** propuesta.

## D-662 · 2026-10-05 · (propuesta) Dos consultas por producto: «título corto + contra entrega colombia» y «concepto + envio gratis colombia»
- **Contexto:** H-687. Título corto: hasta 6 palabras sin medidas, cantidades, códigos ni «3 en 1».
- **Estado:** propuesta; medir la 2.ª con Brave.

## D-663 · 2026-10-05 · (propuesta) Mismo producto = coseno bge-m3 ≥ 0.80, o ≥ 0.55 con la misma foto (pHash ≤ 12) o con la marca de marca-v1 en el título
- **Contexto:** H-685. Desde 0.68 sin confirmación: «parecido» (se cuenta aparte, no entra al precio).
- **Siguiente:** comparar la foto con SigLIP (ya en el pipeline) en vez de pHash para no perder fotos recortadas.
- **Estado:** propuesta.

## D-664 · 2026-10-05 · (propuesta) Precio sugerido con margen real `econ-v0`
- **Contexto:** H-686; supuestos y fuentes en la evidencia §3 (flete 14,000, CPA 20,000, entrega 75 %, devolución
  14,000, plataforma 5 %, recaudo 4 %, confirmación 85 % y 2,000, margen 20 %).
- **Decisión propuesta:** sugerido = precio …900 más alto ≤ la mediana de la competencia si deja ≥ 20 %; si no, el
  piso del 20 % con `margen_bajo` (a la mediana aún gana) o `no_rentable` (a la mediana pierde); sin competencia, el
  piso con `sin_competidores`. Se informa el margen y el CPA de equilibrio al sugerido y a la mediana. La API aplica la
  economía al leer: cambiar un supuesto no obliga a buscar de nuevo. El sugerido del proveedor no se usa (D-472 (a)).
- **Estado:** propuesta; el dueño puede corregir los supuestos (sobre todo el CPA).

## D-665 · 2026-10-05 · (propuesta) Cola por defecto: los 50 primeros de `?orden=exito` con concepto no saturado, una vez al día
- **Contexto:** pedido del dueño (5 oct). `--concept-levels low,mid,high,unknown`; lo buscado en los últimos 14 días se
  salta, así que relanzarlo cada día busca solo los candidatos nuevos.
- **Estado:** propuesta.

## D-666 · 2026-10-05 · (propuesta) Las tiendas cerradas (402) o sin DNS se cuentan aparte
- **Contexto:** H-683. No suman competidores ni precio; `n_closed_stores` en `market`.
- **Estado:** propuesta.

## D-667 · 2026-10-05 · (propuesta) Señal automática de pauta: píxel de Meta y de TikTok en el HTML público de cada competidor
- **Contexto:** H-682; pedido del dueño. Meta: `fbq(`, `fbevents.js` o `facebook_pixel` de Shopify; TikTok:
  `analytics.tiktok.com`, `ttq.load(`, `pixelCode`. Por competidor y sumado en `market` (`n_meta_pixel`,
  `n_tiktok_pixel`); los ids se guardan para agrupar tiendas de un dueño. La Biblioteca de anuncios de Meta no se
  automatiza.
- **Estado:** propuesta.

## D-668 · 2026-10-05 · (propuesta) «Sin competidores» solo cuando alguna consulta respondió
- **Contexto:** H-689. Si ninguna consulta responde, el producto queda `fallido` y la tarjeta no muestra bloque.
- **Estado:** propuesta.

## D-669 · 2026-10-05 · (propuesta) `market` no entra al orden «éxito» hasta medirlo contra los votos del dueño
- **Contexto:** H-684 (cobertura 12 %, cota inferior), H-686.
- **Decisión propuesta:** con Brave y ≥ 200 productos medidos, probar si «sin competidores» / «competitivo» / píxel
  predicen el «sí» del dueño fuera de pliegue (como D-617) antes de usarlo para ordenar.
- **Estado:** propuesta.

<!-- agente-votos-2: D-695 … D-699 (ronda 2 del Tinder). Evidencia: docs/evidencia/2026-10-15-votos-ronda2.md -->

## D-695 · 2026-10-15 · La ronda 2 muestrea 200 productos de `cv2.9` por estratos activos: 50 apuestas, 70 de duda, 40 parecidos, 25 probables «no», 15 controles
- **Contexto:** el dueño aprobó el reparto el 2026-10-15 07:28; H-716, H-717, H-718.
- **Decisión:** apuestas = primeros del orden `?orden=exito` mezclado fuera de la ronda 1, uno por grupo de tipo y sin concepto repetido (título bge-m3 ≥ 0.80 u ≥ 2/3 de raíces); duda = P(sí) más cercana a la frontera 0.224 de la regresión logística de H-716, repartida por categoría (raíz del tamaño) y diversificada en costo, saturación, demanda y tipo entre los 280 más inciertos; parecidos = 5 vecinos (imagen SigLIP + título bge-m3) de cada uno de los 8 ganadores; probables «no» = cuartil inferior de `exito_score`, diversos; controles = 7 sí, 7 no y 1 duda del dueño de la ronda 1. Semilla 20261015.
- **Evidencia:** `scripts/analysis/votos_muestra_r2.py`, `tests/test_votos_muestra_r2.py`, `docs/evidencia/votos-ronda2/`.
- **Estado:** propuesta.

## D-696 · 2026-10-15 · «El mismo producto en otra cuenta» de un parecido se descarta por clúster, `title_core`, foto (SigLIP ≥ 0.93) o título (bge-m3 ≥ 0.95); no por tener otra identidad `sg-v3`
- **Contexto:** el encargo decía «otra identidad `sg-v3` o mismo clúster = descartar». Descartar todo vecino de otra identidad dejaría solo los de la misma cuenta del ganador, que es lo contrario de lo que se quiere.
- **Decisión:** se lee como «descartar al que es el mismo producto vendido por otra cuenta» y se detecta con las cuatro reglas. Pendiente de que el dueño confirme la lectura; si quiere solo vecinos de otras familias, hay que subir el umbral de familia.
- **Estado:** propuesta.

## D-697 · 2026-10-15 · Los controles y los estratos van solo en `estrato` y en el log; la página no debe mostrarlos ni `exito_*`/`prob_si`
- **Decisión:** ids `w001…w200` barajados con la semilla + 1; la tarjeta muestra foto, título, categoría y costo; `estrato.control` guarda el id de la ronda 1 y los votos de la ronda 1 de cada control para medir consistencia (voto repetido del mismo votante). `pagina-ids.json` tiene el formato de la ronda 1.
- **Estado:** propuesta.

## D-698 · 2026-10-15 · Ocho motivos para el botón «¿por qué no?»
- **Decisión:** `votos-ronda2/motivos.json`: concepto lleno, precio o margen, no lo compraría nadie, difícil de enviar o frágil, requiere registro o delicado, moda o talla, igual a otro de la lista, otro (texto libre). Salen de H-675, H-667, H-695 y de los «no» sin explicación de la ronda 1 (los votos no traen motivos).
- **Estado:** propuesta.

## D-699 · 2026-10-15 · Un muestreo que lee `exito` y `concept_*` de una BD que otro agente reescribe lee todo en una transacción `REPEATABLE READ` y guarda la versión leída
- **Contexto:** concepto-v2 puede reescribir `cv2.9` durante el día; H-715 obliga a usar `psycopg2`.
- **Decisión:** una sola conexión de solo lectura con instantánea fija, `exito` en la primera consulta, `exito_version` y `exito_score` guardados por producto y `max_parallel_workers_per_gather = 0` (H-676).
<!-- agente-concepto-v2: D-685 … D-694 (competencia de concepto por función). Evidencia: docs/evidencia/2026-10-15-concepto-v2.md -->
## D-685 · 2026-10-15 · (propuesta) `concepto-v2`: búsquedas por función del LLM + juez de sustitutos, con los cortes de v1
- **Contexto:** H-675/H-676 (v1.1 no ve los conceptos llenos), H-706 (los vecinos bge-m3 no sirven), H-707 (el juez cambia con el orden).
- **Opciones descartadas:** vecinos bge-m3 de título (H-706); juez sí/no, por trozos, por pares o con `think` (H-707: menos preciso o 6–7× más lento); fichas de `product_concepts` (solo 19k de 243k productos).
- **Decisión:** `services/winners_v2/concept_v2.py`, versión `concepto-v2`:
  1. qwen3:8b (`think:false`) da producto, función y 4–6 búsquedas cortas por función (genérico, sinónimos, principio activo, inglés; sin marca).
  2. Candidatos: listados del índice de v1.1 que casan con alguna búsqueda (palabras genéricas opcionales; si una frase encuentra < 3 identidades, cada palabra específica sola), una fila por identidad, las 30 más cercanas al clúster; más hasta 10 identidades de los vecinos bge-m3 de título con coseno ≥ 0.70.
  3. Juez: la lista entera, dos veces (adelante y al revés), etiquetas «mismo / parecido / otro».
  4. Conteo = media de los dos órdenes de (propias + «mismo» + ½ «parecido»); niveles con los cortes de v1 (≤ 3 / 4–6 / 7–12 / > 12). `use_mismatch` = falso (el juez ya mira el uso).
- **Coste:** ≈ 12 s por clúster con la GPU libre; por eso se mide en una lista (cabeza de `?orden=exito`), no en todo el build.
- **Evidencia:** H-708; `tests/test_concept_v2.py` (16) + `test_concept_search` + `test_api_v2`: 123 passed.
- **Estado:** propuesta.

## D-686 · 2026-10-15 · (propuesta, ya aplicada en `cv2.9`) `concepto-v2` se escribe solo donde dice lleno («raise»), en la cabeza de `?orden=exito`
- **Contexto:** H-708 (en H-675: 7/8 llenos frente a 0/8, 7/7 fuertes); H-711 (escribir también los `low`/`mid` de v2 enterró a tres fuertes por los empates).
- **Decisión:** `score_concept_competition --version concepto-v2 --write-rule raise` (valor por defecto): de los clústeres medidos se escriben con `concept_version = "concepto-v2"` solo los que v2 da `high`/`saturated`; los demás conservan v1.1. En `cv2.9`: 300 primeros de `?orden=exito` + 71 de verdad y validación → 349 medidos, 150 escritos; después `score_exito --build cv2.9` (exito-v1).
- **Volver a v1.1:** `score_concept_competition --build cv2.9 --scope explorer --clusters docs/evidencia/concepto-v2/clusters-medidos-v2.json` y `score_exito --build cv2.9` (≈ 3 min; las demás filas no se tocan).
- **Evidencia:** [§5–§6](../evidencia/2026-10-15-concepto-v2.md); H-712.
- **Estado:** propuesta del agente; escrita en `cv2.9` porque cumplía el criterio del encargo. El orquestador la adopta o la deshace.

## D-687 · 2026-10-15 · (propuesta) Pasos siguientes de concepto-v2
- **Contexto:** H-707 (juez ruidoso), H-710 (títulos de solo marca), H-711 (empates del orden), H-709 (Glizen).
- **Propuestas:**
  1. Desempate de `?orden=exito`: tratar `low` y `mid` igual en `x_conc` (solo `high`/`saturated` cuentan); la frontera low/mid no está validada con nada.
  2. Refresco (`mse-refresco`): tras `score_exito`, `concepto-v2 --top-exito 300` y otra vez `score_exito` (≈ 70 min de GPU).
  3. Validación con personas: que el dueño o el dropshipper marquen «concepto lleno» en 30–50 productos de la cabeza nueva (las etiquetas de esta evidencia son del orquestador y de Claude).
  4. Si se quiere v2 en todo el build: un juez más fuerte o más barato (no hay en local; ≈ 9 días de GPU con qwen3:8b para 63,604 clústeres).
  5. Arreglar el bloqueo de psycopg 3 (H-705) o pasar `fetch_vectors` a psycopg2.
- **Estado:** propuesta.

## D-680 — Se adopta concepto-v2 con la regla «raise» en `cv2.9` (2026-10-15, orquestador-15oct)

- **Adopta D-685 y D-686** (agente-concepto-v2): v2 se escribe solo donde dice que el concepto está lleno (`high` o `saturated`); en el resto queda v1.1. Fuente: H-711, H-712 y [`2026-10-15-concepto-v2.md`](../evidencia/2026-10-15-concepto-v2.md).
- **Por qué:** en el conjunto de H-675 v2 ve 7 de 8 conceptos llenos (v1.1: 0) y no mueve a ningún candidato fuerte. Con la regla «all», la frontera low/mid de v2, la menos fiable, hundía a 3 fuertes por los empates del orden (H-711).
- **No se adopta todavía:** el cambio de desempate low = mid de D-687. Con «raise», v2 no escribe `mid`, así que hoy no hace falta. Se revisa si v2 pasa a «all».
- **Se mantiene como pendiente del dueño:** marcar «concepto lleno» en 30–50 productos de la cabeza nueva. Las etiquetas de este trabajo son del orquestador o de Claude, no del dueño.
- **Vuelta atrás:** los dos comandos de §5 de la evidencia (≈ 3 min).

<!-- agente-hotfix-psycopg: D-700 … D-704 (psycopg 3 bloqueado). Evidencia: docs/evidencia/2026-10-15-hotfix-psycopg.md -->

## D-700 · 2026-10-15 · El bloqueo de la DLL de psycopg 3 es del sistema: se deja como acción del dueño y el código no depende de él
- **Contexto:** H-720. El `.pyd` de `psycopg_binary` no está firmado; Smart App Control lo bloquea por reputación, a veces.
- **Opciones:** (a) tocar la política de Windows / Smart App Control o instalar paquetes globales: fuera del encargo; (b) psycopg 3 en modo `python` con la libpq de psycopg2: no viable (H-720); (c) código que acepte los dos drivers: D-701.
- **Decisión:** no se cambia nada del sistema. Acción del dueño, solo si quiere psycopg 3 estable: añadir una excepción para `C:\Users\guerr\AppData\Local\Python\pythoncore-3.14-64\Lib\site-packages\psycopg_binary\` en la política de control de aplicaciones (o esperar a que Smart App Control asiente la reputación); no hace falta para que el pipeline funcione.
- **Evidencia:** §1 de la evidencia. **Estado:** propuesta.

## D-701 · 2026-10-15 · Un único módulo, `services/pg_compat.py`, para las lecturas y COPY masivos: psycopg 3 si carga y psycopg2 si no, con el mismo resultado
- **Contexto:** H-721 (35 tests de BD fallan con el bloqueo), H-705 (arreglo solo para `concept_search`).
- **Decisión:** `pg_compat` ofrece `fetch_vectors` (psycopg 3: binario; psycopg2: `vector_send(c::vector)` sobre un cursor con nombre, mismo payload float4), `iter_batches` (`fetchmany` con cursor de cliente o con nombre, vale para ambos drivers), `copy_rows` (psycopg 3 `cur.copy`; si no, formato texto de COPY con `copy_expert`; vectores como literales pgvector, `dict`/`list` como JSON), `parse_pgvector_send` y `parse_halfvec` (movido desde `concept_search`, que lo reexporta). `MSE_FORCE_PSYCOPG2=1` fuerza la rama psycopg2 (pruebas). Lo usan `retrieval` (`fetch_vectors`, `_raw_connection`, `write_candidate_pairs`, `update_pair_column`), `clustering_v2.data` (`load_pair_table`, `load_pair_scores`), `clustering_v2.persist` (`_copy`), `pair_scorer.features.load_pair_frame`, `pair_scorer.predict.write_pair_scores`, `title_embeddings._copy_upsert` y `concept_search.load_vectors` (una sola ruta, sin su rama `halfvec_send`).
- **Evidencia:** commit `70abccb`; `tests/test_pg_compat.py`; H-722. **Estado:** propuesta.

## D-702 · 2026-10-15 · El bloqueo se ensaya con un `psycopg.py` que falla en `PYTHONPATH`, no con cambios en el equipo
- **Decisión:** `PYTHONPATH=<carpeta con un psycopg.py que hace raise ImportError(...)> py -m pytest ...`; Django cae a psycopg2 igual que el día del bloqueo. `tests/test_pg_compat.py` cubre además la rama psycopg2 con una conexión psycopg2 real y con `MSE_FORCE_PSYCOPG2`.
- **Evidencia:** H-721, H-722. **Estado:** propuesta.

## D-703 · 2026-10-15 · Los scripts con `psycopg.connect(...)` propio no se migran ahora
- **Contexto:** H-723. Abren su propia conexión; son de un solo uso.
- **Decisión:** se dejan; con el bloqueo activo se corren con psycopg2 (patrón de `votos_muestra_r2.py`). Los que usaban `psycopg.Cursor(connection.connection)` pasan a `connection.connection.cursor()`.
- **Estado:** propuesta.

## D-704 · 2026-10-15 · Qué reiniciar tras fusionar
- **Decisión:** el scraper, el loader y el daemon del vectorizador (`workers/`) no importan estos módulos (grep): no hay que reiniciarlos. Hay que reiniciar solo procesos de Django ya levantados que sirvan la API v2 o lancen comandos largos que usen `fetch_vectors`/COPY (`build_candidate_pairs`, `embed_titles`, `score_candidate_pairs`, `build_clusters_v2`, `score_concept_competition`): leen el código al arrancar, así que los que estén en curso siguen con el viejo hasta su próxima ejecución.
- **Estado:** propuesta.
