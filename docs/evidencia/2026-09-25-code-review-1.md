# Revisión de código 1 — lo fusionado en `desarrollo` esta noche (`2dcfa1e..9353811`)

- **Autor:** agente-revision · rama `fix/review-1` (worktree `../mse-wt-review`, desde `desarrollo@9353811`).
- **Alcance:** 152 archivos (+36,389 líneas). Se revisaron:
  - servicios de higiene, retrieval, hashes, juez y Ollama;
  - modelos v2 y migraciones 0003…0013;
  - los 7 comandos nuevos;
  - la API v2 (`views/v2/*`, `config/urls.py`) y la UI v2 (`frontend/src/views/v2/*`, `api.js`);
  - los 4 scripts de evidencia y `import_droptools_dataset.sh`;
  - los tests.

  Quedan fuera las ramas en curso: `clustering_v2/`, `winners_v2/`, `concept_*`.
- **Método:**
  - lectura completa de los módulos de mayor riesgo;
  - consultas de solo lectura sobre `mse_dev`: `EXPLAIN ANALYZE` de las consultas pesadas de la API y conteos;
  - una prueba que falla antes de cada corrección y pasa después, con `git stash` del código corregido;
  - dos subagentes de solo lectura (frontend y scripts), cuyos hallazgos se verificaron antes de incorporarlos.
- **Números de línea:** son los de `desarrollo@9353811`, antes de las correcciones.
- **Resultado:**
  - 15 hallazgos corregidos en 12 commits;
  - 5 hallazgos más quedan como recomendación;
  - no hay ningún hallazgo **Crítico**;
  - `py -m pytest -q`: **458 passed** (antes 431; +27 pruebas).
  - La migración `0014_review_backfill_label_origin` **no** se aplicó en `mse_dev` (solo lectura); se aplica con `py manage.py migrate` al fusionar.

## Resumen por severidad

| ID | Sev. | Área | Hallazgo | Estado |
|---|---|---|---|---|
| H-120 | Alto | retrieval | `enrich_candidate_pairs` actualiza por `id`; un `--rebuild` concurrente (`RESTART IDENTITY`) reasigna los ids y los valores caen en **otros pares** | corregido (`3ef1d50`) |
| H-124 | Alto | comandos/scripts | con la salida redirigida (cp1252 en Windows) `compute_image_hashes`, `image_duplicates_report`, `judge_benchmark` y `retrieval_report` mueren con `UnicodeEncodeError` a mitad de corrida | corregido (`6d4624a`) |
| H-131 | Alto | similarity_study | `--refresh` recarga la BD pero reutiliza la caché kNN vieja (índices de fila de otra instantánea) | corregido (`db21d07`) |
| H-134 | Alto | UI/API | con una sesión Django el POST de etiquetas da 403: falta `X-CSRFToken` y el origen de Vite no es de confianza | corregido (`c972c53`) |
| H-121 | Medio | juez | modo lista: si el modelo numera `n = 0..k-1`, cada veredicto se asigna a la candidata siguiente, sin error | corregido (`97831f8`) |
| H-122 | Medio | API/seguridad | con `DEMO_OPEN_API=1` un `<form>` de otro sitio puede escribir etiquetas (no hay sesión, así que no hay CSRF) | corregido (`a8aa877`) |
| H-123 | Medio | API/docs | `PairLabel.origin` (migración 0011) nunca se escribe; los docs siguen diciendo «hasta que exista la columna» | corregido (`a8aa877`) |
| H-126 | Medio | API | la cola `winners` ofrece pares intra-clúster con listados inactivos o no vendibles (los docs prometen excluirlos) | corregido (`a8aa877`) |
| H-127 | Medio | API | `outside_candidates` presenta listados inactivos o `SHIPPING_FEE` como «posibles duplicados» de un ganador | corregido (`a8aa877`) |
| H-130 | Medio | tests | nombre fijo y dependiente del orden de la BD de pruebas: dos worktrees con `pytest` a la vez se borran la BD entre sí | corregido (`a5d0b66`) |
| H-133 | Medio | UI | mantener pulsada 1–4, o Espacio/Enter tras un clic, etiqueta pares que el dueño no vio | corregido (`4955d22`) |
| H-125 | Bajo | higiene | un precio `NaN` hace caer `normalize_products`; un peso `NaN` se guardaría como `NaN` | corregido (`4b003ef`) |
| H-128 | Bajo | API | `?skip=` con ids fuera de `bigint` → 500 | corregido (`a8aa877`) |
| H-129 | Bajo | retrieval | `build_candidate_pairs` calcula todo antes de negarse a escribir; en `row_cosines` el índice -1 se envuelve al último ítem | corregido (`a3e260e`) |
| H-132 | Bajo | tests | vectores de prueba sembrados con `hash()`, que es aleatorio por proceso | corregido (`c8e6475`) |
| H-135 | Medio | retrieval/API | `TRUNCATE` + `COPY` bloquea las lecturas de la API durante el rebuild; `latest_build()` puede elegir un build a medio escribir | recomendación |
| H-136 | Medio | modelo | `pair_labels` no tiene `CHECK (pid_a < pid_b)`; `bulk_create`/`update()` saltan el `save()` que ordena, y las colas suponen orden | recomendación |
| H-137 | Medio | seguridad | `DEMO_OPEN_API` + `ALLOWED_HOSTS='*'` + `DEBUG` por defecto + `runserver 0.0.0.0` en los docs abren la API (incluido v1 con escrituras) a la LAN | recomendación |
| H-138 | Medio | UI | cola oculta con atajos activos, «No quedan pares» falso, respuestas viejas que pisan a las nuevas, `verification_log` con `null` | recomendación |
| H-139 | Medio/Bajo | scripts y varios | reanudación de `judge_benchmark` por `pair_id`; sesgo de selección e IC del estudio de similitud; notas de rendimiento y consistencia | recomendación |

## Corregidos en `fix/review-1`

### H-120 · Alto · `enrich` escribe señales en pares equivocados si corre junto a un `--rebuild`
- **Dónde:**
  - `saturation_engine/services/retrieval.py:934`: `TRUNCATE candidate_pairs RESTART IDENTITY`.
  - `:947-965`: `update_pair_column`, con `UPDATE … WHERE c.id = u.id`.
  - `:985/:1008`: `load_pairs` lee `(id, pid_a, pid_b)` y el cálculo tarda ~40 s.
- **Escenario:**
  1. `enrich_candidate_pairs` carga los ids y calcula.
  2. Mientras tanto, otro agente corre `build_candidate_pairs --rebuild`, que confirma los ids 1..N para **otros** pares.
  3. El `UPDATE` por id escribe `visual_max_img` / `phash_min_hamming` en esos otros pares.
  4. No hay error y la corrupción no se ve.
- **Evidencia:**
  - La prueba `test_update_pair_column_skips_ids_reissued_by_a_rebuild` simula el rebuild intermedio.
  - Con el código viejo escribe 3 filas, 2 de ellas en pares ajenos (`assert 3 == 1`).
  - Con la corrección, solo actualiza la fila cuyo id sigue nombrando el mismo par.
- **Corrección:** `update_pair_column` recibe `pid_a` y `pid_b`, y el `UPDATE` también exige `c.pid_a = u.pid_a AND c.pid_b = u.pid_b` (D-120).

### H-124 · Alto · Comandos y scripts caen con `UnicodeEncodeError` cuando la salida va a un archivo o tubería
- **Evidencia del entorno:** `py -c "import sys; print(sys.stdout.encoding)" | cat` imprime `cp1252`. Es el caso de toda tarea en segundo plano de los agentes.
- **Dónde:**
  - `compute_image_hashes.py:187` imprime `⚠` justo cuando el CDN limita: la corrida de horas muere en ese punto.
  - `image_duplicates_report.py:80` hace `w = self.stdout.write` con todo el reporte Markdown (`≥ → ↔ −` y títulos de producto con emojis).
  - `scripts/judge_benchmark.py:295`: en `sample`, `cos≥0.80` se imprime **antes** de escribir `pairs.csv`.
  - `scripts/judge_benchmark.py:557`: `× ≤8` aborta el experimento de lista.
  - `scripts/retrieval_report.py:489`: en el modo stdout.
- **Prueba:**
  - `tests/test_console_encoding.py` corre `manage.py shell -c "print('≥ → ⚠ 🚀 ñ')"` con la salida capturada.
  - Antes: `UnicodeEncodeError: 'charmap' codec can't encode character '≥'`. Después: pasa.
- **Corrección:**
  - `manage.py` reconfigura stdout/stderr a UTF-8 cuando no lo son.
  - `judge_benchmark.py` y `retrieval_report.py` hacen lo mismo, como ya hacían `dataset_report.py:683` y `similarity_study.py:1043` (D-124).

### H-131 · Alto · `similarity_study.py`: la caché kNN sobrevive a `--refresh`
- **Dónde:**
  - `scripts/similarity_study.py:403-411`: el nombre del archivo es `knn_{name}_{tag}.npz`, con `tag = "full"` o `s{N}_seed{S}`.
  - `:234`: `--refresh` solo invalida `db_snapshot.pkl`.
- **Escenario:**
  1. Tras cambios en `products` se corre `--refresh`.
  2. `nbr/pi/pj/rows` son posiciones de fila de la instantánea anterior y apuntan a otros productos.
  3. El conjunto C, los negativos, los AUC y `review_pairs.csv` salen corruptos sin aviso.
- **Evidencia:**
  - Hallazgo del subagente de scripts, verificado leyendo el código.
  - `tests/test_similarity_study_cache.py` falla con el código viejo: la caché se reutiliza con otro `pid`.
- **Corrección:** el nombre de la caché incluye un SHA-1 de `pid`, `sup`, `rows`, la matriz, `K` y el piso. Con la misma instantánea no cambia ningún resultado; solo se recalcula una vez.

### H-134 · Alto · El POST de etiquetas falla con 403 si hay una sesión de Django
- **Dónde:**
  - `frontend/src/api.js:10-15`: sin `X-CSRFToken` ni `credentials`.
  - `config/settings.py:94-103`: `SessionAuthentication`, sin `CSRF_TRUSTED_ORIGINS`.
  - `frontend/vite.config.js`: el proxy usa `changeOrigin: true`.
- **Escenario:**
  - Sin `DEMO_OPEN_API`, la API exige una sesión de staff, así que **todo** POST de la UI da 403 «CSRF token missing».
  - Con `DEMO_OPEN_API=1`, basta haber entrado alguna vez a `/admin` en `localhost` (las cookies ignoran el puerto) para que DRF autentique por sesión y exija CSRF.
  - Aunque la UI mandara el token, el proxy deja `Origin: http://localhost:5174` con `Host: localhost:8011`, y Django 5 rechaza ese origen.
- **Evidencia:** la prueba `CsrfSessionTests`, con `enforce_csrf_checks=True`, sin el cambio en settings devuelve `403 … Origin checking failed - http://localhost:5174 does not match any trusted origins`.
- **Corrección** (D-122):
  - `api.js` envía la cookie `csrftoken` como `X-CSRFToken`, con `credentials: 'same-origin'`.
  - `CSRF_TRUSTED_ORIGINS`, configurable por entorno, incluye por defecto los orígenes de Vite 5173 y 5174.
  - Se verificó la sintaxis con esbuild.

### H-121 · Medio · Juez en modo lista: los veredictos se desplazan de candidata
- **Dónde:** `saturation_engine/services/pair_judge.py:941-951`, con `by_n.setdefault(int(e.get("n", pos)), e)`.
- **Causa:** el esquema fija la cantidad y el orden de las entradas (`minItems = maxItems = k`), pero no el valor de `n`.
- **Efecto:**
  - Con `n = 0..k-1`, la candidata 1 recibe el veredicto de la 2, y así sucesivamente. La última queda `falta_candidata`.
  - Con `n` repetidos se pierden candidatas.
  - Las filas se guardan en `pair_judgments` con `json_ok = true`.
- **Corrección:** `_entries_by_candidate()`.
  - Se confía en `n` solo si es una numeración única dentro de 1..k.
  - Una numeración 0..k-1 se desplaza en uno.
  - En cualquier otro caso se usa la posición.
- **Pruebas:** 3 nuevas. Con el código viejo fallan 2.
- **Impacto:** el benchmark archivado no tiene resultados de modo lista, así que no hubo daño observado.

### H-122 · Medio · Escritura de etiquetas desde otro sitio con `DEMO_OPEN_API=1`
- **Dónde:** `views/v2/review.py:321-398`. Usa los parsers por defecto de DRF: JSON, formulario y multipart. `_compat/permissions.py:24-25`.
- **Escenario:**
  - Sin sesión, DRF no aplica CSRF.
  - Un `<form method=post>` de cualquier página que abra el dueño (o un equipo de la LAN, ver H-137) crea etiquetas `HUMAN` que envenenan el conjunto de evaluación.
- **Corrección:**
  - `parser_classes = [JSONParser]`. Un cuerpo JSON de otro origen necesita preflight CORS, y `CORS_ALLOWED_ORIGINS` lo rechaza.
  - La UI ya enviaba `application/json` (lo verificó el subagente de frontend).
- **Prueba:** un POST urlencoded o multipart devuelve **415** y no crea filas.

### H-123 · Medio · `PairLabel.origin` existe pero nadie la escribe
- **Dónde:**
  - `models/clustering_v2.py:156` y migración `0011`.
  - `views/v2/serializers.py:226-244`: guarda la cola solo en `notes`.
  - `review.py:390-396, 414-418`.
  - `docs/ui-v2.md:106-107, 162`: los docs dicen que «no hay columna».
- **Efecto:** la columna indexada que la fase 6 necesita para ponderar las métricas por cola (`random` = sin sesgo) queda siempre NULL.
- **Corrección:**
  - El POST llena `origin`. Si se reetiqueta sin `origin`, se conserva el anterior.
  - `review/stats` lee la columna y usa el prefijo como respaldo.
  - La salida incluye `origin`.
  - La migración `0014_review_backfill_label_origin` (solo `UPDATE`, idempotente) copia la cola de las etiquetas anteriores. En `mse_dev` hay 0 filas hoy.
  - Se actualizaron los docs (D-123).

### H-126 / H-127 · Medio · Listados no vendibles en la cola `winners` y en «posibles duplicados»
- **Dónde:**
  - `views/v2/review.py:190-199`: los pares intra-clúster no filtran vendibles.
  - `views/v2/evidence.py:137-160`: `outside_candidates` no filtra el listado de afuera.
- **Por qué importa:**
  - D-013: solo cuentan los listados activos de tipo `PRODUCT`.
  - `docs/ui-v2.md` promete «Siempre se excluyen … listados no vendibles».
  - Un listado inactivo o un «ENVIO PRIORITARIO» mostrado como duplicado no encontrado de un ganador induce una etiqueta o un rechazo equivocados.
- **Impacto hoy:** 0 pares, porque en `mse_dev` todos los listados están activos y `candidate_pairs` usa el universo vendible. Aparece en cuanto el loader desactive listados o la higiene reclasifique.
- **Corrección:** se filtran los vendibles del lado relevante. 2 pruebas.

### H-130 · Medio · La BD de pruebas se comparte entre worktrees
- **Dónde:**
  - `tests/hashes/conftest.py:18-22` sobrescribía `django_db_modify_db_settings` con `test_mse_hashes`.
  - Esa sobrescritura solo aplica si el **primer** test de BD recogido es de `tests/hashes`. Por eso la suite completa usaba `test_mse_hashes` y una suite parcial usaba `test_mse_dev`.
- **Efecto:**
  - pytest-django borra y recrea la BD al empezar la sesión.
  - Dos agentes en worktrees distintos contra el mismo servidor se borran la BD mutuamente, o fallan con «being accessed by other users».
  - Son fallos intermitentes que no dependen del código.
- **Corrección** (D-121):
  - `tests/conftest.py` fija `test_mse_<sha1 de la ruta del checkout>`; `MSE_TEST_DB_NAME` lo sobrescribe.
  - Se quitó la sobrescritura de `tests/hashes/conftest.py` y se actualizó `docs/hygiene.md`.
- **Prueba:** `tests/test_test_database.py`. Tras la suite no quedan BD `test_*` en el servidor.

### H-133 · Medio · Revisión de pares: etiquetas «a ciegas»
- **Dónde:** `frontend/src/views/v2/PairReview.jsx:180-188` (no revisa `e.repeat`), `:243, :247` (el botón conserva el foco tras el clic).
- **Efecto:**
  - Mantener pulsada una tecla etiqueta varios pares seguidos.
  - Tras un clic, Espacio o Enter etiquetan el par siguiente con la misma respuesta.
- **Corrección:** se ignora `e.repeat` y los botones pierden el foco al hacer clic. Sintaxis verificada con esbuild; la UI no se ejecutó.

### H-125 · Bajo · `NaN` en precios y medidas
- **Dónde:** `listing_filter.py:223-229` (`Decimal('NaN') <= 100` lanza `InvalidOperation`) y `physical_normalizer.py:76-86` (`NaN` pasa todas las comparaciones).
- **Evidencia:**
  - `classify_listing('Producto', None, float('nan'), None)` → `CRASH InvalidOperation`.
  - PostgreSQL `numeric` admite `'NaN'`. `mse_dev` tiene 0 filas así hoy.
- **Corrección:** los valores no finitos cuentan como desconocidos. 9 casos de prueba.

### H-128 · Bajo · `?skip=` con ids fuera de rango → 500
- **Dónde:** `review.py:72-81` pasa enteros de Python sin cota a `%s::bigint[]`. Resultado: `DataError` y un 500, con traceback si `DEBUG`.
- **Corrección:** se ignoran los tokens fuera de [1, 2⁶³−1]. 1 prueba.

### H-129 · Bajo · Retrieval: se niega tarde; -1 se envuelve
- **Negativa tardía:**
  - `build_candidate_pairs.py:50-69` calcula todo el build (72 s hoy; más con k o límites mayores) y solo después `write_candidate_pairs` se niega a escribir sobre una tabla con filas.
  - Ahora lo comprueba antes; la comprobación dentro de la transacción se mantiene.
- **Índice -1:**
  - `row_cosines` y `group_reduce_pairs` indexaban con `-1`, que numpy envuelve al **último** ítem.
  - El servicio nunca pasa -1, pero `scripts/retrieval_report.py:452-462` sí, con positivos plata que dejaron de ser vendibles, y obtenía el coseno de otro producto.
  - Ahora da `NaN`.
- **Pruebas:** 3.

### H-132 · Bajo · Pruebas no reproducibles
- **Dónde:** `tests/test_retrieval_db.py:52-55` sembraba numpy con `hash(text)`, que depende de `PYTHONHASHSEED`: cada corrida usaba vectores distintos.
- **Corrección:** ahora usa `zlib.crc32`.

### Prueba de regresión añadida (sin hallazgo)
- `QueryCountTests`: winners, families, overview y la cola `winners` emiten el mismo número de consultas SQL con 3 o 7 ganadores y con 2 o 6 familias. No hay N+1.

## Recomendaciones (no corregidas: cambios de diseño o de otras ramas)

### H-135 · Medio · Publicación no atómica de builds
- **Rebuild de `candidate_pairs`:**
  - `retrieval.py:928-944`: `TRUNCATE` toma `ACCESS EXCLUSIVE` dentro de la misma transacción que el `COPY` (13 s hoy).
  - Toda consulta de la API sobre `candidate_pairs` (cola, detalle, overview) queda **bloqueada** hasta el commit.
  - Recomendación: construir en `candidate_pairs_new` y hacer `ALTER TABLE … RENAME` en una transacción corta, o mantener `build_version` + vista.
- **Builds del clusterizador:**
  - `views/v2/common.py:229-247`: `latest_build()` elige el build con el `created_at` más reciente.
  - Si el clusterizador v2 escribe en varias transacciones, la API mostrará un build **parcial** mientras se escribe.
  - Recomendación: una tabla de builds con `status = COMPLETE` y la API filtrando por ella (D-125, propuesta). Es trabajo de `feat/cluster-v2`.

### H-136 · Medio · `pair_labels` sin `CHECK (pid_a < pid_b)`
- **Dónde:** `models/clustering_v2.py:161-172`. El orden depende de `save()`, que `bulk_create`, `update()` y el SQL crudo se saltan.
- **Consecuencia:** `review.py:50-54` compara `l.pid_a = LEAST(...)`. Una etiqueta LLM guardada desordenada por otra rama no excluiría el par de la cola y rompería la unicidad lógica.
- **Recomendación:** añadir el `CheckConstraint` (como en `candidate_pairs` y `pair_judgments`) cuando las ramas que escriben `PairLabel` confirmen el orden. No se añadió esta noche para no romper a otros agentes en plena corrida.

### H-137 · Medio · Superficie abierta en modo demo
- **Factores:**
  - `settings.py:27-28`: `DEBUG` es `True` y `ALLOWED_HOSTS` es `*` por defecto.
  - `docs/ui-v2.md:18`: los docs dicen `runserver 0.0.0.0:8011`.
  - `docker-compose.yml:46` y `.env` activan `DEMO_OPEN_API=1`.
- **Efecto:**
  - Cualquier equipo de la LAN lee toda la API y escribe etiquetas por JSON.
  - También alcanza los POST v1 (`winner-pipeline/start|pause`, `cluster-audit/decide`), que usan el mismo `IsAdminRole`.
- **Recomendación:** en la demo local, `runserver 127.0.0.1:8011`; `DEBUG = False` por defecto; y con `DEMO_OPEN_API`, abrir solo los métodos seguros salvo que se defina un token local.

### H-138 · Medio · Robustez de la UI de revisión y del resto de v2 (subagente de frontend, verificado leyendo el código)
- **Cola oculta:** `PairReview.jsx:140, 223`. Si falla un rellenado con ≤ 3 pares en cola, el error reemplaza la vista, pero 1–4 y → siguen actuando sobre `queueRef.current[0]`, que ya no se ve.
- **«No quedan pares» falso:** `PairReview.jsx:17, 127-138`. `SKIP_CAP = 300` incluye pares ya etiquetados. Cuando los viejos salen de la lista, `gray` (orden md5) los vuelve a servir primero, el cliente los descarta y marca la cola como agotada.
- **Respuestas viejas pisan a las nuevas:** `WinnersV2.jsx:69-76`, `Families.jsx:100-103` y `ClusterDrawer.jsx:51-55` no usan `AbortController`. Además, cambiar un filtro en la página N > 1 pide primero la página vieja, que puede dar 404.
- **Pantalla en blanco:** `ClusterDrawer.jsx:27-31, 215`. Un `null` en `verification_log` rompe `LogEntry`, y no hay ErrorBoundary.
- **Deriva UI ↔ docs:**
  - La UI no ofrece el orden `price`, el prefijo `-`, `min_p`, multiselección, `NONE` ni un selector de build.
  - `skip` tiene tope 300 en la UI y 500 en los docs.
  - En `ClusterDrawer.jsx:151`, un `strength` ausente se muestra como «0 %».

### H-139 · Medio/Bajo · Scripts de evidencia y observaciones menores
- **`judge_benchmark.py:622, 638`:** la reanudación usa `(pair_id, config)` e ignora `prompt_version` y los pids.
  - Tras un nuevo `sample`, que sobrescribe `pairs.csv` pero no `results.csv`, o tras un cambio a `pj-v2`, los veredictos viejos cuentan como hechos y se unen a otros pares.
  - En `:665`, `sample_run` toma el **primer** sample.
  - La evidencia actual es consistente: 0 desajustes de pids en 360 filas, solo `pj-v1`.
  - Recomendación: clave `(pid_a, pid_b, config, prompt_version)` y que `sample` archive los resultados anteriores.
- **`similarity_study.py`:**
  - `:795-850, 1356-1370`: las métricas de las reglas se miden sobre los mismos pares con que se eligieron. Son optimistas.
  - `:752-766`: el IC de Hanley–McNeil supone pares independientes, pero los pares comparten productos. Hace falta un holdout por proveedor y un bootstrap agrupado.
  - `:372, 389-390`: `np.histogram` sobre `[-1, 1]` descarta cosenos > 1.0 por redondeo float32, unos 20 duplicados exactos. Usar `np.clip`.
- **`retrieval_report.py`:**
  - Los «positivos plata» se definen con `visual_cos ≥ 0.953`, lo que hace circular el recall del carril visual.
  - `:94` usa `count(*)` en lugar de `count(emb_minilm)`.
- **`import_droptools_dataset.sh`:**
  - No es transaccional: una corrida parcial deja proveedores cargados y la re-ejecución choca.
  - `information_schema` sin `table_schema`.
  - No hace `setval` de las secuencias tras copiar ids explícitos.
- **Rendimiento (EXPLAIN en `mse_dev`, 747k pares, 414 MB de heap):**

  | Consulta | Plan | Tiempo |
  |---|---|---|
  | cola `gray` | seq scan paralelo (52k buffers) + sort de 125k md5 | 150–340 ms |
  | cola `random` | `TABLESAMPLE` | 81 ms |
  | vecinos / `outside_candidates` | BitmapOr sobre `pid_a` y `pid_b` | 13 ms |
  | `signals_for_pairs` | índice único | 7 ms |
  | respaldo `title_core` | — | 34 ms |
  | `COUNT(*)` del overview | index-only | 29–40 ms en caliente (308 ms en frío) |

  - **No falta ningún índice** a esta escala: la banda gris cubre el 17 % de la tabla. Por eso `0014` no añade índices.
  - Con más de 1M de pares conviene precalcular el orden de revisión.
  - `candidate_pairs_pid_a_*` (11 MB) es redundante con el único `(pid_a, pid_b)`.
- **Consistencia menor:**
  - `retrieval.py:122`: en modo `auto` con CUDA, el kNN usa fp16. Los umbrales 0.78 y 0.70 se aplican sobre similitudes con unos 3 decimales, así que la pertenencia al carril cerca del umbral depende de la máquina.
  - `retrieval.py:140-141, 146-168`: los productos sin proveedor (`-1`) forman un único «grupo»; hay 0 hoy.
  - `docs/retrieval-v2.md:135-136`: la memoria pico real es unas 2.5 veces la estimada (`sims`, `-sims` y la máscara de grupo).
  - `docs/retrieval-v2.md:98`: dice «índices en cada columna», pero solo `pid_a`, `pid_b` y `same_supplier` están indexadas.
  - `clusters.py:104-124, 201-207`: `n_listings` y el rango de precios de las familias incluyen listados inactivos y no-PRODUCT, y `or` convierte un 0 real en el valor almacenado.
  - `common.py:368-395`: `supplier_names` incluye proveedores de listados inactivos.
  - `seed_v2_demo.py:204`: `n_suppliers` se cuenta sobre ≤ 6 miembros (`MAX_MEMBERS`) y subcuenta los grupos reales.
  - `image_duplicates.py:174-182`: `title_coherence` materializa O(n²) pares antes de muestrear.
  - `pair_judge.py:672-687`: la descarga de imágenes no tiene tope de tamaño.
  - `title_embeddings.py:132`: un 404 (modelo ausente) se reintenta 62 s y se reporta como «no disponible»; `IncompleteRead` no se captura.
  - `pair_judge.py:758`: un re-juicio conserva el `created_at` viejo.
  - `retrieval.py:959-960`: `enrich --all` no limpia valores que ahora serían `NULL`.

## Verificaciones sin hallazgo
- **Orden de pares:**
  - `candidate_pairs` y `pair_judgments` tienen `CHECK pid_a < pid_b`.
  - Los carriles canonizan con `min/max`.
  - El juez presenta primero el pid menor y reorienta; la caché del modo lista voltea correctamente.
- **Rangos kNN:** son 1-based y excluyen el propio ítem (`knn_edges`, con pruebas); el rango mutuo usa ambas direcciones después del umbral.
- **Cosenos:** todas las matrices pasan por `l2_normalize`/`vector_space`; `visual_max_img` usa embeddings por imagen normalizados.
- **NULL frente a 0:**
  - `iter_rows` convierte `NaN` en `NULL` en todas las señales.
  - `strength_expr` usa `COALESCE(…, 0)` solo para ordenar.
  - `Signals` en la UI oculta los `null`.
- **Conteo de proveedores:** `saturation_metrics` y `_family_supplier_stats` cuentan `COUNT(DISTINCT supplier_id)` sobre listados activos de tipo `PRODUCT` con proveedor no nulo.
- **SQL:**
  - Todas las entradas de usuario van parametrizadas: `band`, `limit`, `skip`, `q` (el `%` en `ILIKE` es inocuo), `build`, `dominio`, `status` y `tier`.
  - `ordering` y `strategy` están en listas blancas.
  - Las columnas interpoladas salen de tuplas fijas (`SIGNAL_COLUMNS`, `JUDGMENT_COLUMNS`), `quote_name` o `assert`.
  - La UI no usa `dangerouslySetInnerHTML`, y `resolve_image` solo deja pasar `http(s)`.
- **`tests/optional_tables.py`:** `tables_hidden` y `ad_hoc_table` restauran en un `finally`; el savepoint interno evita que un error deje la transacción abortada; todo corre dentro de la transacción del test.
- **Tests:** todas las funciones `test_*` tienen aserciones (verificado con AST). Ninguna prueba usa la red: el descargador se prueba contra un servidor aiohttp local.
- **Transacciones e idempotencia:**
  - COPY en una sola transacción.
  - `normalize_products` y `compute_image_hashes` confirman por lote y hacen upsert.
  - `--only-missing` detecta texto obsoleto en `embed_titles` y versiones viejas en la higiene.
  - `seed_v2_demo` solo toca `build_version = 'demo'`.

## Commits

```
3ef1d50 fix(review): enrich updates candidate_pairs only if the id still names the same pair
97831f8 fix(review): listwise judge maps answers to candidates robustly
a8aa877 fix(review): v2 review API — JSON-only label POST, origin column, sellable filters
6d4624a fix(review): UTF-8 stdout/stderr for manage.py and the report scripts
4b003ef fix(review): non-finite prices and measures are unknown, not a crash or NaN
a3e260e fix(review): retrieval — refuse a non-empty table before computing; -1 rows are NaN
a5d0b66 fix(review): one pytest database per checkout
db21d07 fix(review): similarity_study kNN cache keyed by a data fingerprint
c8e6475 test(review): deterministic title vectors in the retrieval DB tests
4955d22 fix(review): pair review ignores key auto-repeat and blurs label buttons
16329c8 test(review): v2 list endpoints keep a constant number of queries
c972c53 fix(review): label POST works with a Django session (CSRF token + trusted origins)
```

## Cómo reproducir

```bash
git switch fix/review-1
py -m pytest -q                        # 458 passed
py manage.py migrate saturation_engine # aplica 0014 (solo UPDATE de pair_labels.origin)
# Evidencia de los fallos previos: git stash del archivo de código corregido + la prueba nombrada en cada hallazgo
```
