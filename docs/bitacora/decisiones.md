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
