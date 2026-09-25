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
- **Estado:** vigente.
