# Revisión de código 2 — lo fusionado en `desarrollo` después de `9353811`

- **Autor:** agente-revision2 · rama `fix/review-2` (worktree `../mse-wt-review2`, desde `desarrollo@e66edc3`; a las
  04:56 se fusionó `desarrollo@1805338`, con la integración del scorer en clustering y ganadores, `cv2.2`).
- **Alcance:** 92 commits de `9353811..e66edc3` más la fusión `9581b67`. Se revisó:
  - concepto v2: `concept_*`, `models/concept.py` y los comandos `extract_concepts`, `canonicalize_concepts`,
    `propagate_concepts` y `compare_concepts`;
  - scorer por pares: `services/pair_scorer/*`, `pair_scores` (migración 0018), `train_pair_scorer`,
    `score_candidate_pairs` y `pair_scorer_report.py`;
  - ganadores v2: `winners_v2/{stats,scoring,config,evidence}`, `score_winners_v2` y `winners_report.py`;
  - clustering v2 (`clustering_v2/*`), en solo lectura hasta que el orquestador lo liberó a las 04:56;
  - API y UI v2 (`views/v2/*`, `frontend/src/views/v2/*`, `api.js`) y la migración 0019;
  - cadena de migraciones 0014…0021, pruebas y documentación.

  No se repiten los hallazgos de la [revisión 1](2026-09-25-code-review-1.md).
- **Método:**
  - lectura completa de los módulos de mayor riesgo (scorer, estadística y puntuación de ganadores, cola de revisión);
  - tres subagentes de solo lectura (concepto, clustering + `evidence.py`, frontend + contrato API). Sus hallazgos
    se verificaron leyendo el código, o con una consulta de solo lectura, antes de incorporarlos;
  - consultas de solo lectura sobre `mse_dev`: conteos, `EXPLAIN` y llamadas en proceso a las vistas con
    `CaptureQueriesContext`. No se escribió en `product_concepts`/`concepts` y no se usó la GPU;
  - análisis de sensibilidad sin escribir: `load_build` hace solo SELECT y `score_build` es puro;
  - cada corrección tiene una prueba que falla antes y pasa después. Frontend: no hay runner de pruebas, así que se
    comprobó con `esbuild` (sintaxis y bundle completo).
- **Números de línea:** los de `desarrollo@e66edc3`. Para `clustering_v2/data.py`, `products.py` y `persist.py`,
  los de `desarrollo@9581b67`.
- **Resultado:**
  - 20 hallazgos, H-180…H-199: 2 **Altos**, 13 **Medios** y 5 **Bajos**. Ninguno es **Crítico**;
  - 12 hallazgos corregidos en 12 commits (11 de código y 1 de docs); H-190 se corrigió en parte (docs);
  - la tarea D-149 (1) está implementada en 1 commit;
  - 8 hallazgos quedan como recomendación;
  - `py -m pytest -q`: **789 passed**. La base eran 740, y hay 49 pruebas más: 24 de esta revisión y 25 de la
    integración `cv2.2` fusionada;
  - `makemigrations --check`: sin cambios. Esta revisión no añade migraciones.

## Resumen por severidad

| ID | Sev. | Área | Hallazgo | Estado |
|---|---|---|---|---|
| H-182 | Alto | clustering/concepto | el marcador «sin identificar» se trata como un concepto real y fuerza familias de productos sin relación: `cv2.2` tiene 12, la mayor con 23 listados | corregido (`21a4997`) |
| H-199 | Alto | docs | dos comandos documentados destruyen datos: `migrate saturation_engine 0018` desaplica 0021 (3 columnas de `pair_decisions`) y `DELETE FROM product_concepts;` borra 4,066 fichas | corregido (`8b99855`) |
| H-180 | Medio | comandos | en segundo plano el log queda vacío hasta que termina el proceso: la salida redirigida va con búfer por bloques | corregido (`3fa38eb`) |
| H-183 | Medio | concepto | extracción por lotes: con `n = 0..k-1` cada producto recibe la ficha del siguiente, sin ningún error | corregido (`cada24a`) |
| H-184 | Medio | concepto | `propagate_concepts` reemplaza con una copia kNN una ficha LLM que se guardó mientras corría | corregido (`55065e4`) |
| H-185 | Medio | concepto | caché de embeddings: dos escrituras intercaladas sirven el vector de otro texto; además ignora el modelo | corregido (`05b6b6a`) |
| H-187 | Medio | UI | los atajos 1–4 y → etiquetan un par oculto tras la vista de error (resto de H-138) | corregido (`746e155`) |
| H-192 | Medio | clustering | el paso de variantes puede meter en un mismo clúster un par vetado por el juez o un humano | corregido (`2d10ae2`) |
| H-194 | Medio | clustering | `--rebuild` borra en cascada los `winners_v2` del build sin avisar, y los cuenta como «clusters» | corregido (`a06dc1c`) |
| H-188 | Medio | ganadores | la `q` por tramo sale de veredictos que D-015/ARBITER_V1 no aceptan: DIFFERENT débiles, gemma3, visión y pj-v1. En `cv2.1` da 13,427 candidatos frente a 10,995 | recomendación (D-163) |
| H-190 | Medio | scorer | `pair_scores` no registra de qué build de pares ni de qué modelo salió: tras un rebuild o `--force` queda vieja sin que se note | docs corregidos; recomendación (D-164) |
| H-191 | Medio | clustering | `n_suppliers_verified` (D-067) ignora los pares ACCEPT sin fusionar, que ganadores sí cuenta como pendientes | recomendación |
| H-193 | Medio | clustering | los veredictos cacheados del juez se reutilizan sin comprobar `input_hash` | recomendación |
| H-195 | Medio | UI | restos de H-138: respuestas viejas pisan a las nuevas, «No quedan pares» falso, conteos por dominio | recomendación |
| H-196 | Medio | concepto | las claves canónicas cambian cuando cambian las frecuencias: `canonicalize` no es estable entre corridas | recomendación |
| H-181 | Bajo | scripts | `cluster_v2_sweep`, `cluster_v2_report` (sin `--out`) y `concept_v2_score` mueren con cp1252 | corregido (`781679c`) |
| H-186 | Bajo | API | un estado desconocido da 500 en el overview; `%` y `_` actúan como comodines; una entrada `null` del log deja la UI en blanco; los hijos se recortan antes de ordenarse | corregido (`f272fee`) |
| H-189 | Bajo | ganadores | sin `pair_decisions` propias, se usan en silencio las del último build | corregido (`1ce9473`) |
| H-197 | Bajo | concepto | robustez menor: `--only-missing` con fichas viejas, `n_products` desactualizado, coerción de dominio, `--unload-others`, abortos lentos, orden no determinista… | recomendación |
| H-198 | Bajo | varios | rendimiento, memoria e índices redundantes; defectos latentes menores del clustering; deriva de docstrings y documentos | recomendación |

Tarea adicional del orquestador, **D-149 (1)**: el campo `verification_basis` (juez / scorer) está implementado en
la API y la UI, con filtro y pruebas (`550b502`). Ver [§ D-149 (1)](#tarea-adicional-d-149-1-verificado-por-el-juez-o-por-el-scorer).

## Corregidos en `fix/review-2`

### H-182 · Alto · «sin identificar» agrupa familias de productos sin relación
- **Dónde:**
  - `services/clustering_v2/data.py:286-315` (`load_concepts`). Cuando la ficha no tiene `concept_key`, la clave es
    `f"{dom}:{name}"` (`:310`).
  - `families.py:85`: «same concept -> same group».
- **Causa:**
  - `canonicalize_concepts.py:94-96` deja sin `concept_key` las fichas «sin identificar» y las del dominio de
    respaldo, a propósito.
  - `load_concepts` les reconstruye una clave común (`belleza_cuidado_personal:sin identificar`).
  - `build_families` pone en el mismo grupo inicial todo lo que comparte esa clave.
- **Evidencia (`mse_dev`, solo lectura):**
  - fichas «sin identificar» por dominio: belleza 23, ropa 16, alimentos 10, hogar 7…;
  - `clusters_v2` de `cv2.2` tiene **12 familias** con título «sin identificar». La mayor, #146192, junta 23 listados
    de 23 proveedores: «TOBILLERA LC-011», «DEPORTIVO AMPARO», «PUMA», «Calzado Pro»…;
  - ese `n_suppliers` de familia es el que ganadores muestra en `breakdown.family` y la UI en Familias.
- **Prueba:** `test_placeholder_concepts_never_group_families`. Antes devolvía las 5 fichas; ahora solo las dos con
  concepto real.
- **Corrección:** esas filas no tienen concepto, igual que un producto sin ficha (D-165). `cv2.2` solo cambia si se
  reconstruye.

### H-199 · Alto · Comandos destructivos en la documentación
- **`docs/pair-scorer-v2.md:18`:** `py manage.py migrate saturation_engine 0018 # tabla pair_scores (una vez)`.
  - Sobre la BD actual, `migrate saturation_engine 0018 --plan` responde:
    `0021_pair_decisions_scorer: Undo Add field band_source / p_same / scorer_version` y `0020_merge`.
  - Es decir, quien siga el documento **borra tres columnas de `pair_decisions`**: 1.5 M filas, entre ellas las
    decisiones del scorer de `cv2.2`.
- **`docs/concept-v2.md:164`:** «Para reiniciar la muestra… `DELETE FROM product_concepts;`». Hoy la tabla guarda
  4,066 fichas, de horas de GPU.
- **Corrección (docs):**
  - `pair-scorer-v2.md` usa `migrate` sin destino;
  - `concept-v2.md` advierte y propone borrar solo los ids de la muestra, o usar `--csv-out`;
  - la cadena de migraciones se completó hasta `0021` en `architecture-v2.md` §6, el README y el runbook, que decían
    `0017`.

### H-180 · Medio · Los comandos en segundo plano no muestran progreso hasta terminar
- **Dónde:** `manage.py:7-21` configuraba UTF-8 pero no el búfer. `self.stdout.write` de Django no hace `flush`, y
  una salida redirigida usa búfer por bloques de 8 KB.
- **Evidencia:**
  - el job de conceptos en curso (`--progress-every 50`, lanzado a las 02:49) tenía `concept_night_run.log` en
    **0 bytes** a las 04:33, mientras la BD seguía recibiendo filas (lo comprobó el subagente de concepto);
  - la prueba nueva lanza `manage.py shell -c "print('ready'); sys.stdin.readline()"` con la salida en una tubería:
    antes no llegaba nada en 90 s; ahora llega de inmediato.
- **Corrección:** `utf8_stdio()` pasa los flujos no interactivos a búfer por líneas (D-160). Se movió a
  `saturation_engine/console.py` para compartirlo con los scripts (H-181).
- **Nota:** el job en curso usa el código viejo. Para próximos lanzamientos basta este cambio, o
  `PYTHONUNBUFFERED=1`.

### H-183 · Medio · Extracción de concepto por lotes: respuestas desplazadas
- **Dónde:** `services/concept_extractor.py:684-700`. `by_n` confiaba en cualquier `n` distinto, y la posición
  solo se usaba si había `n` repetidos.
- **Efecto:**
  - si el modelo numera 0..k-1, el producto 1 recibe la ficha del 2, el 2 la del 3, y el último cae al camino
    individual;
  - `batch_fallback` queda en `False`: no hay ningún rastro;
  - es el mismo defecto que H-121 en el juez por lista.
- **Prueba:** `test_extract_batch_never_shifts_answers_between_products`, con 4 numeraciones. Antes fallaban
  `(0,1,2)` y `(7,8,9)`; la segunda, con llamadas extra.
- **Corrección:** `items_by_position()` usa la misma regla que `_entries_by_candidate` (D-162).

### H-184 · Medio · `propagate_concepts` pisa fichas LLM escritas durante la corrida
- **Dónde:** `management/commands/propagate_concepts.py:111-125`. Los objetivos se eligen y luego se embeben
  (minutos para 26 k títulos). Después, `_write` (`:160-190`) hace `update_or_create` sin mirar la fuente.
- **Escenario:** `extract_concepts` guarda una ficha LLM de un objetivo mientras propagate embebe, y propagate la
  reemplaza por `PROPAGATED_KNN`. Si propagate es el último paso de la cadena, la pérdida queda.
- **Prueba:** `test_propagate_never_overwrites_a_card_written_while_it_ran`. Un embebedor inserta la ficha LLM a
  mitad de la corrida; antes quedaba `PROPAGATED_KNN`.
- **Corrección:** un `UPDATE` condicionado a `source = PROPAGATED_KNN` o un `INSERT … ON CONFLICT DO NOTHING`. Las
  fichas que no son kNN se conservan y se cuentan (D-161).

### H-185 · Medio · Caché de embeddings: vectores ajenos y modelo ignorado
- **Dónde:** `services/concept_embeddings.py:101-106` (carga) y `:129-135` (guarda). `.npy` y `.keys.json` se
  escriben por separado y solo se comprueba que midan lo mismo; la clave es `sha1(texto)`, sin el modelo.
- **Escenario:**
  - `canonicalize` y `compare` comparten `concept_bge_m3.npy`;
  - si dos corridas guardan a la vez, puede quedar la matriz de una con las claves de la otra, del mismo largo;
  - al recargar, un texto recibe el vector de otro;
  - con `--embed-model X` se reutilizan vectores de bge-m3.
- **Prueba:** 3 pruebas nuevas.
  - Intercalado simulado: antes, «peluche de juguete» devolvía el vector de «lámpara».
  - Cambio de modelo: la caché se descarta.
  - Formato antiguo: se sigue leyendo.
- **Corrección** (D-161):
  - ambos archivos se reemplazan con `os.replace`;
  - `.keys.json` guarda `{"model", "matrix_sha1", "keys"}`;
  - si algo no cuadra, la caché se descarta, a costa de recalcular.

### H-187 · Medio · Revisión de pares: atajos sobre una cola oculta
- **Dónde:** `frontend/src/views/v2/PairReview.jsx`. `onKey` (`:201-212`), `label`/`skip` (`:176-199`) y la vista
  de error, que reemplaza a la del par (`:252-253`).
- **Escenario:** quedan 1–3 pares y falla un rellenado en segundo plano. La vista de error oculta el par, pero 1–4
  y → siguen etiquetando `queue[0]`, que el dueño no ve. Es la clase de H-133 y el primer punto pendiente de H-138.
- **Corrección:** `errRef`. Con un error visible, los atajos y los botones no hacen nada. Comprobado con esbuild; no
  hay runner de pruebas de frontend.

### H-192 · Medio · El paso de variantes puede juntar un par vetado
- **Dónde:** `services/clustering_v2/agglomerative.py:272-295`. El veto se comprobaba contra los miembros previos
  al paso; `members_of` no se actualizaba tras cada `attach`.
- **Escenario:** el clúster {0 (s1), 1 (s2)} y los singletons 2 (s1) y 3 (s2), casi duplicados de 0 y 1, con un veto
  2–3. Ambos se unían y el par vetado quedaba dentro, en contra de `docs/cluster-v2.md` §4.
- **Evidencia:** en `cv2.1` y `cv2.2` hay 0 pares vetados dentro de un clúster (subagente, consulta de solo
  lectura), así que ningún build persistido cambia.
- **Prueba:** `test_variant_attach_never_co_clusters_two_attached_nodes_with_a_veto`.

### H-194 · Medio · `build_clusters_v2 --rebuild` borra ganadores en silencio
- **Dónde:** `services/clustering_v2/persist.py:43-58` y `models/clustering_v2.py:110` (`WinnerV2.cluster` en
  CASCADE).
- **Evidencia:**
  - un `Collector.collect` en seco sobre `cv2.1-nj` lista 21,470 filas `winners_v2`;
  - `delete()[0]` las sumaba a «clusters»;
  - `build_rows_exist` no las mencionaba.

  El runbook lo documenta (D-079), pero el comando no avisaba.
- **Corrección:** `delete_build` las borra y las cuenta aparte (`winners_v2`), la comprobación previa las lista, y
  la corrida imprime «vuelva a correr score_winners_v2».
- **Prueba:** `test_rebuild_reports_the_winners_it_cascades`.

### H-181 · Bajo · Scripts de evidencia con cp1252
- **Dónde:**
  - `scripts/cluster_v2_sweep.py:42`: imprime «≥»;
  - `cluster_v2_report.py:445`: sin `--out`, imprime «≥ ↔ →»;
  - `concept_v2_score.py:86-94`: imprime títulos, que pueden llevar emojis.

  Ninguno pasa por `manage.py`.
- **Prueba:**
  - `concept_v2_score.py` se ejecuta con un título «Labial mate 💄 ≥ 24h» y la salida redirigida. Antes daba
    `UnicodeEncodeError: 'charmap'`;
  - para los dos scripts de clustering, que necesitan la BD, una prueba AST exige que `main()` empiece con
    `utf8_stdio()`.

### H-186 · Bajo · Robustez de la API v2
Hallazgos del subagente de frontend, verificados. Una prueba por punto:
- `overview.py:48-52`: `by_status[x] += n` lanza `KeyError` (500) con un estado fuera de `STATUS_CHOICES`. La
  prueba usa `LEGACY`.
- `common.py:242-248`: `concept_keys_matching` no escapaba `%` ni `_`. `q="_"` encontraba todos los conceptos y
  añadía con OR hasta 500 claves ajenas a los resultados. Ahora usa `prep_for_like_query`.
- `builders.py:94`: `[w.verification_log]` convertía un `null` en `[null]`, y `LogEntry` (`ClusterDrawer.jsx:226`)
  lanzaba `TypeError` sin ErrorBoundary, con la pantalla en blanco. Ahora se filtran las entradas que no son objetos.
- `clusters.py:69-73`: `children_qs[:200]` recortaba antes de ordenar, así que un candidato de una familia grande
  podía faltar. Ahora se ordena en SQL como `_children_order`. Es latente: la familia más grande tiene 23 hijos.

### H-189 · Bajo · Ganadores con decisiones de otro build, sin aviso
- **Dónde:** `services/winners_v2/scoring.py:242-251`. Si el build puntuado no tiene `pair_decisions`, se usan las
  del build más reciente (`:401`).
- **Escenario:** si `build_clusters_v2` cae entre escribir los clústeres y las decisiones, los ganadores se puntúan
  con bandas y veredictos de otro build.
- **Corrección:** un `WARNING` con ambos nombres, salvo que se pase `--decisions-build`.
- **Prueba:** `test_decisions_of_another_build_are_used_only_with_a_warning`.

## Tarea adicional D-149 (1): «verificado por el juez» o «por el scorer»

Encargo del orquestador (04:56). En `cv2.2`, 1,455 candidatos son VERIFIED **solo** porque ps1 rechazó sus pares
grises (H-175).

- **API:** `verification_basis` ∈ {`judge`, `scorer`, `mixed`, `none`}, derivado de `breakdown.pending.gray_judged`
  (veredicto del juez o de un humano) y de `gray_scored` (decisión `SCORER_*`). Las claves ausentes, de builds
  anteriores a `wv2.3`, cuentan como 0. `verification_status` no cambia.
  - `GET /api/v2/winners/`: en cada tarjeta y en el filtro `?basis=` (lista separada por comas, sin distinguir
    mayúsculas; un valor inválido da 400). El filtro lee las mismas dos claves en SQL
    (`Cast(KeyTextTransform)` + `Coalesce`).
  - `GET /api/v2/clusters/{id}/`: en `winner_detail` y en `winner` de padre e hijos.
- **UI:**
  - insignia «verificado (juez)», «verificado (scorer)» (borde ámbar discontinuo, porque es más débil), «(juez +
    scorer)» o «(sin pares dudosos)»; `title` con la explicación;
  - la misma etiqueta en el subtítulo «Proveedores» del detalle;
  - filtro «Resueltos por» en Ganadores.
- **Verificación sobre `cv2.2`** (en proceso, solo lectura), candidatos VERIFIED:

  | base | candidatos |
  |---|---|
  | `judge` | 1 |
  | `scorer` | **1,455** |
  | `mixed` | 0 |
  | `none` | 4,321 |

  Coincide con H-175. El filtro tarda 0.06–0.66 s y la lista sin filtro, 0.13 s.
- **Pruebas:** `VerificationBasisTests` (tarjetas, filtro, 400, detalle e hijos).
- **Docs:** `ui-v2.md` (`GET /api/v2/winners/`) y `winners-v2.md` §3; D-149 (1) queda marcado como implementado.

## Recomendaciones (sin corregir: decisiones de diseño o cambios mayores)

### H-188 · Medio · La `q` de ganadores no sigue la política de confianza del juez
- **Dónde:** `winners_v2/scoring.py`:
  - `:433-441`: `judged` toma todo `pair_decisions.judge_relation`. `verdict_from_relation` convierte en DIFFERENT
    también los 125 `JUDGE_WEAK_DIFFERENT` de `cv2.1`, que el clusterizador deja GRAY.
  - `:446-459`: añade `pair_judgments` de **cualquier** modelo y prompt (gemma3:4b pj-v1, qwen2.5vl visión, qwen3
    pj-v1/pjl-v1) sobre pares que el juez del build no vio.
  - `:262-285`: la mayoría entre modelos resuelve el empate como SAME.

  ARBITER_V1 y D-015 excluyen justo esos veredictos («gemma nunca decide», «pj-v1 sesgado no se reutiliza»).
- **Sensibilidad** (`load_build` solo lectura + `score_build` puro, mismo prior):

  | `judged` usados para `q` | `q` por tramo | candidatos `cv2.1` (wv2.2) | candidatos `cv2.2` (wv2.3) |
  |---|---|---|---|
  | actual (336: build + `pair_judgments` de todo modelo) | 0.153 / 0.038 / 0.100 | **13,427** | 16,961 |
  | solo los del build, con los DIFFERENT débiles (219) | 0.155 / 0.074 / 0.103 | 12,533 | 16,961 |
  | solo decisivos, `JUDGE_SAME`/`JUDGE_DIFFERENT` (94) | 0.323 / 0.091 / 0.154 | 10,995 | 16,961 |

- **Lectura:**
  - con `wv2.3`, `q = p_same` sustituye a la `q` por tramo en casi todo par pendiente, así que **`cv2.2` no cambia**;
  - `cv2.1`, cualquier build puntuado con `--no-pair-scores` y los pares sin puntuación dependen de esta elección
    en hasta un 18 %;
  - incluir los DIFFERENT débiles es defendible, porque la corrección de sensibilidad de D-074 ya supone que el juez
    se pierde duplicados. Mezclar modelos que D-015 descarta, no.
- **Recomendación:** D-163 (propuesta). Filtrar por `trusted_models`/`trusted_prompt_versions` de ARBITER_V1 y
  documentar la decisión sobre los DIFFERENT débiles.
  - **Relacionado:** `_judged_keys` de la cola `winners` (`views/v2/review.py:177-187`) también excluye pares por
    veredictos de gemma3 y de visión con confianza ≥ 0.8.

### H-190 · Medio · Procedencia de `pair_scores`
- **Dónde:**
  - `models/pair_score.py`: guarda `model_version` y `features_version`, pero no el build de `candidate_pairs` ni
    una huella del modelo;
  - `train_pair_scorer --force` sobrescribe `models/pair_scorer/ps1/` y deja las filas `ps1` del modelo anterior;
  - el runbook no mencionaba el scorer.
- **Riesgo:** tras `build_candidate_pairs --rebuild` o un reentrenamiento, `cv2.x` y ganadores leen `p_same` viejas o
  de otros pares. `features_version` es lo único que se comprueba (D-145 (5)).
- **Hecho:** el runbook añade el paso 5b y el re-puntuado tras cada rebuild; `pair-scorer-v2.md` lo advierte.
- **Recomendación (D-164, requiere migración):** columnas `pairs_build` y `model_sha1` (el SHA-1 de `model.txt` +
  `scoring.json`), y que `load_pair_scores` rechace filas de otro build o de otro modelo.
- **Menores:**
  - la isotónica se ajusta sobre las puntuaciones OOF y se aplica al modelo final entrenado con todo: es la práctica
    de `CalibratedClassifierCV(ensemble=False)`, pero los pares etiquetados reciben `p_same` dentro de la muestra;
  - `judge_agreement` (`train.py:617-627`) recalcula `keys[order]` (750 k) por cada veredicto;
  - `load_judgments` no tiene `ORDER BY`, así que un empate de `(prompt_rank, created_ts)` depende del orden físico.

### H-191 · Medio · D-067 ignora los ACCEPT sin fusionar
- **Dónde:** `clustering_v2/products.py:185`: solo `band == GRAY` cuenta como pendiente para `n_suppliers_verified`
  (`:210`).
- **Efecto:** en `cv2.2`, #152897 queda «verificado = 2» con un ACCEPT TEXT_ONLY (fused 0.961) a otro clúster de un
  proveedor nuevo. #164256 tiene tres ACCEPT VISUAL_TITLE. Ganadores los trata como pendientes (p_low 0.50 y 0.25).
- **Recomendación:** contar como pendientes los ACCEPT con `la ≠ lb` y proveedor nuevo. Cambia la definición
  literal de D-067, así que la decide el orquestador.

### H-193 · Medio · Caché del juez sin `input_hash`
- **Dónde:** `clustering_v2/data.py:252-275` (`load_judgment_rows`) no lee `input_hash`, y `arbiter.py:279`
  (`best_cached`) aplica el veredicto tal cual. `pair_judge._cache_get` (`:917`) sí invalida por hash.
- **Riesgo:** un título, una imagen o un `visual_cos` cambiados (el prompt pj-v2 incluye las señales) mantienen un
  veredicto decisivo, incluido un veto, y el par nunca se vuelve a preguntar. Hoy es latente: 0 productos
  actualizados después de su juicio.
- **Recomendación:** leer `input_hash` y recalcularlo, o delegar en `_cache_get`.

### H-195 · Medio · UI: restos de H-138 y detalles
Informe del subagente de frontend, verificado:
- **Respuestas viejas:** `WinnersV2.jsx:72-79`, `Families.jsx:103-106` y `ClusterDrawer.jsx:51-55` no usan
  `AbortController`; solo `fetchReviewPairs` admite `signal`.
  - Una búsqueda más lenta puede pisar el resultado nuevo.
  - Cambiar un filtro en la página N > 1 dispara la petición de la página N con los filtros nuevos, que puede dar 404
    y reemplazar resultados válidos por el error.
  - En el panel, el detalle de A puede aparecer bajo B.
- **«No quedan pares» falso:** `PairReview.jsx:17, 143-155`.
  - `skip` guarda los últimos 300 pares hechos, etiquetados u omitidos. Los omitidos que salen de esa ventana
    vuelven primero, el cliente los descarta y marca la cola como agotada.
  - La simulación del subagente llega a «agotada» en el paso 317, con 4,683 pares disponibles.
  - Los docs dicen 500.
  - **Recomendación:** mandar en `skip` solo los omitidos y los que esperan su POST (los etiquetados ya se excluyen en
    el servidor), y marcar agotada solo con `d.pairs.length === 0`.
- **Menores:**
  - aviso breve de cola vacía durante un rellenado (`:169`, `:254-260`);
  - doble clic etiqueta dos pares (`:272`);
  - los conteos por dominio no siguen «ver todos» (`WinnersV2.jsx:113`);
  - el subtítulo del detalle muestra el estado en clústeres de ≥ 3 proveedores (`ClusterDrawer.jsx:67-70`);
  - `plural` se importa sin usar, y quedan números sin `fmtN`;
  - `_not_labeled` vuelve a ser un NOT EXISTS: conviene repetir el EXPLAIN con cientos de etiquetas.

### H-196 · Medio · Claves canónicas inestables
- **Dónde:** `services/concept_canonical.py:63-65, 86`. El nombre canónico es el más frecuente del grupo, y la clave
  es su slug.
- **Evidencia (subagente):** con dos fichas «peluche juguete» más, la clave pasa de
  `juguetes_juegos|peluche-de-juguete` a `…|peluche-juguete`. El concepto viejo queda huérfano, con
  `n_products = 0`.
- **Por qué importa:**
  - `clusters_v2.concept_key` es una copia en texto, no una FK: tras `--prune` apunta a nada y la UI no encuentra el
    nombre;
  - los docs dicen «idempotente»;
  - `Concept.aliases` («for stable re-assignment») no se usa para eso.
- **Recomendación:** conservar la clave existente cuando su nombre o sus alias caen en el grupo nuevo, y renombrar
  solo con un flag.

### H-197 · Bajo · Robustez menor del pipeline de concepto
Informe del subagente de concepto; cada punto con su archivo:
- `--only-missing` nunca rehace fichas con otro `prompt_version` o modelo (`extract_concepts.py:225-230`). Hoy es
  latente: todas son concept-v2.4/qwen3:8b.
- `Concept.n_products` solo se recuenta para las etiquetas nuevas (`propagate_concepts.py:194-201`).
- La coerción de dominio adivina por la primera palabra y por alias arriesgados (`concept_taxonomy.py:113, 129,
  182-186`): «Bienestar emocional» → `bienestar_sexual`. Los docs dicen «nunca se adivina».
- `--unload-others` también descarga bge-m3 y modelos de otros jobs, no mira el código HTTP y compara nombres
  exactos (`concept_extractor.py:599-622`).
- Abortos lentos:
  - un Ollama colgado cuesta unos 9 min por grupo (3 × 180 s), unos 27 min antes de abortar;
  - solo cuentan los fallos seguidos;
  - un 5xx fijo se reintenta en cada corrida (`extract_concepts.py:322-359`).
- `get_matrix` embebe todo antes de guardar: un fallo pierde los lotes previos (`concept_embeddings.py:119`).
- Orden no determinista:
  - `--order random --seed` baraja una lista sin `ORDER BY` (`extract_concepts.py:118-127, 249-250`);
  - las semillas de propagate llegan sin orden y `argsort` no es estable (`concept_propagation.py:68`).
- Otros:
  - `--ids-file` agrupa solo los ids listados;
  - `parse_json_text` falla con prosa final que lleva una llave;
  - nombres no latinos colapsan en `dom|sin-nombre`;
  - basta un solo vecino para asignar por kNN;
  - una línea CSV a medias tras un kill;
  - `compare_concepts --a db` mezcla fichas kNN y fallidas.

### H-198 · Bajo · Rendimiento, memoria, índices y deriva menor
- **Memoria:** `clustering_v2/data.py:145` y `:210`, y `pair_scorer/features.load_pair_frame`, usan un
  `psycopg.Cursor` de cliente, así que `fetchmany` no transmite por partes: pico medido de 513 MB para 60 MB de
  arreglos. Se arregla con un cursor con nombre, del lado del servidor.
- **Consulta lenta de ganadores:** `winners_v2/scoring.py:419-426` filtra con `pid = ANY(<26 k miembros>)`, un filtro
  redundante porque los clústeres cubren el universo. El EXPLAIN ANALYZE del subagente: 5.3 s, con un BitmapOr sobre
  2.24 M filas de todos los builds. Basta el filtro por build.
- **Índices redundantes:**
  - `pair_decisions`: `build_version` + `_like` (27 MB cada uno) duplican `pair_dec_build_band_idx`, y `pid_a` duplica
    el único `(pid_a, pid_b, build)`;
  - `pair_scores`: `pid_a` duplica el único `(pid_a, pid_b, model_version)`.

  No se tocaron: esta revisión no añade migraciones.
- **Juez en clustering:**
  - `arbiter.py:256` no pasa timeout, así que son 180 s × 3 intentos por llamada;
  - el presupuesto solo se revisa entre llamadas;
  - el progreso sale cada 10 lotes.
- **Latentes del clustering:**
  - `_tighten` (`agglomerative.py:173-207`) parte un concepto de más de `max_size` en varias familias;
  - el largo de `--build` (máx. 32) se valida al persistir, tras todo el juez;
  - la política de veredictos está duplicada (`bands.VERDICT_POLICY_D015` sin `reject_requires_conflict`);
  - la guarda de gemma en `build_clusters_v2.py:85` es código muerto.
- **Bandas de respaldo:** `winners_v2/evidence.py:48-98` no son espejo de BANDS_V1, pese al comentario.
  `{}` → GRAY frente a REJECT, Jaccard 0.6 sin foto → REJECT frente a GRAY. Solo se usan sin `pair_decisions`.
- **Docstrings desfasados:**
  - `arbiter.py:1-22` describe gemma en modo lista con visión;
  - `bands.py:8` dice que DIFFERENT es un veto;
  - `pair_decision.py:12` describe GRAY solo como «no visto o UNSURE»;
  - `concept_extractor.py:55` dice 8 ejemplos y son 10.
- **Docs:**
  - `cluster-v2.md` §4 (garantía del veto; corregida en código por H-192), §5 (`max_size`) y §6 (ganadores también
    usan ACCEPT sin fusionar);
  - `concept-v2.md` §5/§6 (métricas por grupo; se embebe solo `concepto`).
- **Tiempos de la API** (en proceso, `mse_dev`, en caliente):

  | endpoint | tiempo |
  |---|---|
  | cola `winners` | 0.32–0.72 s (27 consultas; 0.08 s con `include_judged=1`) |
  | cola `gray` | 0.16–0.26 s (seq scan conocido, H-139) |
  | `/winners/?candidate=1` | 0.11–0.18 s |
  | `?q=` | 0.06–0.09 s |
  | overview | 0.59 s en frío |

  No hace falta ningún índice nuevo a esta escala.

## Verificaciones sin hallazgo
- **Scorer, integridad de la CV:**
  - `GroupKFold` sobre componentes conexas del grafo de pares etiquetados;
  - `fold_integrity` falla si un producto cae en dos folds (manifiesto `ps1`: 0 de 5,731);
  - las copias sin foto conservan el fold y nunca entran en las métricas;
  - `oof` solo se llena con filas reales.
- **Scorer, calibración:**
  - la isotónica se ajusta solo sobre puntuaciones fuera de fold, y `crossfit_calibrate` evalúa cada fold con una
    isotónica de los demás;
  - las bandas se eligen sobre `p` cruzada.
  - Umbrales:
    - `reject_threshold_for_fnr` devuelve el mayor `t` con ≤ k positivas estrictamente debajo, coherente con
      `band_of` (`p < t`);
    - `choose_accept_threshold` es monótono en la FPR.
- **Scorer, anti-fuga:**
  - enmascarado por patrón por estrato (H-161);
  - `neg_clear` se define con umbrales de las propias features: es trivialmente separable, pero se reporta aparte
    (`roc_auc_hard` 0.934);
  - `pos_phash` conserva `visual_cos`, que es casi determinista con pHash ≤ 2: es el diseño E2, no una fuga hacia la
    producción.
- **Scorer, determinismo y NaN:**
  - 6 ajustes idénticos de LightGBM (`n_jobs=4`, semilla fija; hash de las predicciones);
  - muestreos con semilla y `ORDER BY pid_a, pid_b`;
  - `write_pair_scores` rechaza NaN/inf y `pid_a ≥ pid_b`, y reemplaza por versión en una transacción;
  - el placeholder de precio < 1,000 COP da NaN en `price_ratio`.
- **Ganadores, estadística:**
  - en `bayes_fdr_select` la media acumulada es no decreciente, el tope local recorta el mismo prefijo y los NaN
    quedan al final y nunca se seleccionan;
  - `winner_score` es monótono y tolera NaN;
  - el desempate por `(−score, −p_low, cluster_id)` con pasos de 1e-9 da un orden estrictamente decreciente;
  - `fit_prior`: Nelder–Mead en espacio log, con recorte, tres arranques y soporte hasta 3,000;
  - `_single_posterior` no divide por cero (masa en `kt`);
  - `persist` corre en una transacción y solo toca los clústeres del build;
  - la documentación de la FDR (§4) coincide con el código.
- **Seguridad:**
  - toda entrada de usuario va parametrizada: la cola `winners` (solo interpola constantes, columnas de lista blanca
    y los alias `{a}/{b}`), `winners_report`, `pair_scorer_report` y los cargadores del scorer;
  - `include_judged` es un booleano;
  - el POST sigue siendo solo JSON, con CSRF cuando hay sesión;
  - `SET LOCAL jit = off` corre dentro de `atomic()`, así que no se filtra a otras peticiones (`CONN_MAX_AGE = 0`, sin
    `ATOMIC_REQUESTS`).
- **Migraciones:**
  - `makemigrations --check`: sin cambios;
  - `showmigrations`: 0001…0021 aplicadas en `mse_dev`;
  - 0019 no es atómica (`CREATE INDEX CONCURRENTLY`) y la fusión 0020 es correcta.
- **Concepto:**
  - umbrales de propagación como en los docs (0.92, 0.67, piso 0.80, k = 10, veto del vecino más cercano);
  - sin cadenas kNN→kNN;
  - `canonicalize` es determinista con los mismos datos;
  - los fallos de red no escriben filas y los de parseo se guardan como `no_clasificado` reintentable;
  - la reanudación es segura: una transacción por grupo y la PK es el producto;
  - todo `open` lleva `encoding`.
- **Pruebas:**
  - sin red y con `sleep` parcheado;
  - las de BD corren en la BD por checkout (D-121) y con rollback;
  - la prueba nueva de consola lanza `manage.py shell` sin tocar la BD.

## Commits

```
3fa38eb fix(review2): manage.py line-buffers redirected stdout so background logs show progress (H-180)
f272fee fix(review2): v2 API robustness — unknown status, literal LIKE search, object-only log, children ordered before slicing (H-186)
55065e4 fix(review2): propagate_concepts never replaces an LLM/title card stored while it ran (H-184)
cada24a fix(review2): batch concept extraction maps answers to products robustly (H-183)
05b6b6a fix(review2): concept embedding cache is atomic, checksummed and per model (H-185)
746e155 fix(review2): pair review shortcuts do nothing while the error view hides the pair (H-187)
781679c fix(review2): standalone report scripts write UTF-8 when redirected (H-181)
1ce9473 fix(review2): score_winners_v2 warns when it borrows another build's pair_decisions (H-189)
be4b831 Merge branch 'desarrollo' into fix/review-2
550b502 feat(review2): verification_basis — verified by the judge or by the scorer (D-149 (1))
2d10ae2 fix(review2): variant attach re-checks vetoes against nodes attached in the same pass (H-192)
21a4997 fix(review2): the 'sin identificar' placeholder is never a family concept (H-182)
a06dc1c fix(review2): build_clusters_v2 --rebuild reports the winners_v2 rows it deletes (H-194)
8b99855 docs(review2): migration chain 0018-0021, scorer re-scoring in the runbook, no unscoped DELETE of concepts (H-190, H-199)
```

## Cómo reproducir

```bash
git switch fix/review-2
py -m pytest -q                                   # 789 passed
py manage.py makemigrations --check --dry-run     # No changes detected
py manage.py migrate saturation_engine 0018 --plan   # muestra lo que el comando viejo de pair-scorer-v2.md desaplicaba
```

Después de fusionar:
- reconstruir las familias de `cv2.2` para quitar las 12 familias «sin identificar» (H-182):
  `build_clusters_v2 --build cv2.2 --judge-cache-only --rebuild` y luego `score_winners_v2 --build cv2.2`;
- lanzar los jobs largos de nuevo para que su log muestre el progreso (H-180).
