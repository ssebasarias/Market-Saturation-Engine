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

## D-110 · 2026-09-25 · API v2 como paquete aparte bajo `/api/v2/`, solo lectura salvo etiquetas
- **Contexto:** fase 5 del plan v2; la API v1 lee `unique_product_clusters` y no se toca.
- **Decisión:** paquete `saturation_engine/views/v2/` montado en `/api/v2/` (overview, winners, clusters/{id}, families, review/pairs GET/POST, review/stats); serializers DRF con campos explícitos; paginación de 24; `IsAdminRole` en todo v2 (superficie del dueño; exponerlo a clientes se decide después); errores de parámetros → 400 por parámetro.
- **Evidencia:** [evidencia](../evidencia/2026-09-25-ui-v2.md) §3, `tests/test_api_v2.py`.
- **Estado:** vigente.

## D-111 · 2026-09-25 · Build por defecto = el más reciente que no sea `demo`
- **Decisión:** la API muestra un build a la vez: `?build=` si se pide; si no, el de `created_at` más reciente distinto de `demo`; el demo solo si no hay otro. Así el demo puede quedarse en la BD y el build real del clusterizador v2 lo reemplaza en la UI sin tocar nada.
- **Evidencia:** test `test_counts_and_default_build_prefers_non_demo`.
- **Estado:** vigente.

## D-112 · 2026-09-25 · Tablas de otras ramas: SQL crudo tras `to_regclass` + lista blanca de columnas, por petición
- **Contexto:** `candidate_pairs`, `pair_judgments`, `product_concepts`, `concepts` no están en `desarrollo` y cambian en caliente (H-117).
- **Decisión:** `OptionalTables` comprueba existencia y columnas en cada petición; los SELECT se arman solo con columnas de una lista blanca fija (`NULL AS col` si falta); si falta la tabla, los campos salen vacíos y un bloque `available` lo indica; la cola de revisión cae a pares de `title_core` idéntico.
- **Evidencia:** tests `test_optional_tables_missing_degrade`, `test_evidence_with_partial_candidate_pairs_columns`, `test_fallback_title_core_when_candidate_pairs_missing`.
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
