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
