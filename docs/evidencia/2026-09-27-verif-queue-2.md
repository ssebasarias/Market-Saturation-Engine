# Cola `verif` más estrecha (`agente-verif-2`) · 2026-09-27/28

- Rama `feat/verif-queue-2` (worktree `mse-wt-verif2` desde `desarrollo@02a0769`). Solo lectura de la BD (no se
  tocó `mse_dev`); el análisis de señales es local sobre los `pairs.json`/`labels.csv` ya exportados
  (`docs/evidencia/etiquetas-claude/batches/b05/`, `.../b08/`), sin volver a consultar la BD.
- Encargo (H-412, `docs/bitacora/hallazgos.md`): la cola `verif` del top-300 de `cv2.7` (lote `b08`, 646 pares) dio
  0 SAME, 4 VARIANT, 622 DIFFERENT, 20 UNSURE (tasa de positivos 0.6 %); la mayoría son estrellas de un listado
  ancla contra artículos que solo comparten una palabra del título o la categoría. Objetivo: una regla que reduzca
  el volumen sin perder los pares que pueden ser el mismo producto.

## 1. Universo medido

`b05` (verificación del top-100 de `cv2.7`, 2026-09-26) + `b08` (verificación del top-300 de `cv2.7`, 2026-09-27;
`b08` excluye por diseño los pares ya exportados en `b05`, así que juntos cubren el top-300 sin repetir pares):

| lote | pares | `verif:top` | `verif:text` | SAME | VARIANT | DIFFERENT | UNSURE |
|---|---:|---:|---:|---:|---:|---:|---:|
| `b05` | 292 | 259 | 33 | 1 | 0 | 275 | 16 |
| `b08` | 646 | 570 | 76 | 0 | 4 | 622 | 20 |
| **total** | **938** | **829** | **109** | **1** | **4** | **897** | **36** |

Positivos + UNSURE a conservar al 100 %: **41** (1 SAME, 4 VARIANT, 36 UNSURE). Script de análisis: ad hoc, local,
sobre `pairs.json`/`labels.csv` de ambos lotes (no se deja en el repo; reproducible con las consultas de este
documento). Campos usados: `signals.visual_cos`, `signals.title_cos_minilm`, `signals.title_cos_bge`,
`signals.phash_min_hamming`, `signals.price_ratio`, `signals.token_jaccard`, `context.band`,
`context.winner_cluster_id`/`cluster_a`/`cluster_b` (para saber qué lado es el candidato) y `a/b.categories`,
`a/b.supplier_id`.

## 2. Qué separa a los positivos/UNSURE de los DIFFERENT triviales (H-475, H-476)

- **Un piso de similitud por sí solo apenas filtra.** El 95 % de los DIFFERENT (855/897) ya está en banda REJECT,
  que **por diseño** solo entra a la cola si `visual_cos` o el título (MiniLM/bge) llega a `strong_cos` (0.85):
  mediana de `title_cos` entre esos REJECT-DIFFERENT = **0.877**. Los positivos/UNSURE tienen su propio mínimo
  cerca (`title_cos` máx. entre MiniLM/bge: mínimo medido 0.6801; `visual_cos`: mínimo medido 0.2898), así que un
  piso sobre el mismo par de señales que ya decidió la banda solo puede recortar una franja estrecha antes de
  arriesgar un positivo.
  - `title_cos_best ≥ 0.65` (máx. de MiniLM/bge) por sí solo: quita 28/897 DIFFERENT (3.1 %), 0 positivos/UNSURE
    tocados.
  - `visual_cos ≥ 0.28` (solo si se conoce) por sí solo: quita 12/897 (1.3 %), 0 tocados.
  - Combinados (`AND`: hay que pasar los dos, un visual desconocido no descarta): **33/897 (3.7 %)**, 0 tocados.
- **`phash_min_hamming` y `price_ratio` no sirven como piso duro.** El máximo entre los positivos/UNSURE
  (44 de un espacio típico ≤ 64) está pegado al máximo de los DIFFERENT (48); el `price_ratio` de los
  positivos/UNSURE cubre casi todo el rango (0.006–1.0: una etiqueta UNSURE real tiene precios muy distintos). No
  se proponen como filtro.
- **Categoría compartida: no es segura como regla dura (H-478).** El 67 % de los DIFFERENT (602/897) comparte categoría con
  el candidato (era de esperar: la cola ya filtra por clúster/identidad, no por categoría), pero exigirla también
  habría descartado **7 de los 41** positivos/UNSURE, incluidos **2 de los 4 VARIANT confirmados**
  (`730369-866482` y `730378-866499`, las piscinas de pelotas de distinto color con categorías de catálogo
  distintas). Restringida solo a los pares en banda GRAY (que hoy entran sin ningún piso) sí sería segura sobre
  estos datos (los 6 UNSURE en banda GRAY comparten categoría), pero solo quita 5/29 GRAY-DIFFERENT adicionales y
  exige llevar categorías a `verif_queue.py` (hoy no las consulta). **No se implementa** por la poca ganancia frente
  al riesgo/complejidad.

## 3. El ahorro grande: deduplicar `verif:top` por (candidato, identidad rival) (H-477)

`verif:top` no deduplica por proveedor rival (a diferencia de `verif:text`, que ya trae `text_per_identity=1`): un
candidato con varios miembros (p. ej. una serie numerada de cuadros) puede traer varios pares contra **el mismo**
proveedor rival, casi siempre con el mismo veredicto porque preguntan lo mismo («¿esta serie es la de aquel
proveedor?»). Agrupando los 829 pares `verif:top` por `(lote, clúster candidato, supplier_id del lado rival)`:
655 grupos, 89 con más de un par (263 pares); tamaños de grupo 1×566, 2×66, 3×7, 4×3, 5×2, 6×1, 7×4, 8×3, 9×2, 12×1.

Regla: dentro de cada grupo, conservar los `max_per_identity` pares más fuertes **con el mismo orden que ya usa la
cola** (no-REJECT primero, luego fuerza de mayor a menor — el `p_same` del scorer no está en `pairs.json` por D-193,
así que la fuerza es el proxy usado aquí; en producción el orden real también usa `p_same`). Con `max_per_identity=1`
sobrevive el positivo/UNSURE más fuerte de cada grupo en **todos los 89 grupos salvo uno**: `1052717-1840032`
(UNSURE) se pierde porque el proveedor rival `400258` tenía **dos productos distintos** (`1840032` y `1840033`)
agrupados bajo la misma identidad y solo uno era el UNSURE. Con `max_per_identity=2` ese caso ya no se pierde (n = 0
riesgos medidos):

| `max_per_identity` | DIFFERENT quitados (de 897) | positivos/UNSURE perdidos (de 41) |
|---:|---:|---:|
| 1 | 173 (19.3 %) | 1 (el caso `1052717-1840032`) |
| **2** | **85 (9.5 %)** | **0** |
| 3 | 62 (6.9 %) | 0 |

**Recomendado: 2** (riesgo cero medido; 1 es más agresivo pero con un riesgo concreto y ya visto en 938 pares).

## 4. Regla combinada recomendada y soporte

`max_per_identity=2` + `min_title=0.65` + `min_visual=0.28` (orden: primero el piso de título/visual sobre cada
lado, después el tope por identidad sobre lo que queda) sobre los 938 pares de `b05`+`b08`:

| | pares totales | DIFFERENT | SAME+VARIANT | UNSURE |
|---|---:|---:|---:|---:|
| hoy (comportamiento actual) | 938 | 897 | 5 | 36 |
| con la regla recomendada | **820** (-12.6 %) | **779** (-13.2 %) | **5** (100 %) | **36** (100 %) |

**Soporte:** 938 pares etiquetados (5 positivos confirmados, 36 UNSURE), 0 positivos/UNSURE perdidos con los valores
recomendados. **Riesgo:** (a) `max_per_identity` agrupa por `supplier_id` (identidad de cuentas, no `sg-v1`/`sg-v2`
completa, porque el análisis es offline sobre `pairs.json`, que no guarda la identidad de proveedor usada por el
build); si dos productos genuinamente distintos del mismo proveedor rival compiten por los mismos 2 huecos, uno
podría no llegar a anotarse (medido: ocurre 1 vez en 938 pares con tope 1, 0 veces con tope 2). (b) La cifra es de
`cv2.7`; una pasada sobre `cv2.8` (otro catálogo, otra `sg-v2`) puede dar una reducción distinta — no se reexportó
`cv2.8` en esta tarea (regla de alcance: SQL de solo lectura, sin tocar la BD). (c) El orden de "más fuerte" dentro
de un grupo usa banda + `visual_cos`/`title_cos` como proxy de `p_same` (no exportado a `pairs.json`, D-193); en
producción el orden real también pesa `p_same`, así que el par exacto que sobrevive dentro de un grupo podría
diferir del medido aquí, aunque el conteo agregado no cambia.

## 5. Estimación para un top-300 (H-479)

Con los valores recomendados, de los 938 pares medidos para el top-300 de `cv2.7` (`b05` + `b08` combinados, sin
solapar) quedarían **820** en vez de 938 (-12.6 %), con los 5 positivos confirmados y los 36 UNSURE intactos. Es una
estimación retrospectiva sobre `cv2.7`; no se corrió `export_review_pairs.py` de nuevo sobre `cv2.8` (no publicado
en esta sesión).

## 6. Implementación

`saturation_engine/views/v2/verif_queue.py` (`VerifOptions`): tres campos nuevos, **todos con default = 0 / 0.0 →
mismo comportamiento que antes** (D-455, propuesta):

| campo / opción CLI | defecto | recomendado | qué hace |
|---|---:|---:|---|
| `max_per_identity` / `--verif-max-per-identity` | 0 (sin tope) | **2** | tope de pares `verif:top` por (candidato, identidad rival del otro lado); conserva los más fuertes en el orden ya usado por la cola |
| `min_title` / `--verif-min-title` | 0.0 (sin piso) | **0.65** | piso de título: (a) el mayor de MiniLM/bge; (b) el coseno del kNN de texto ya usado para retener el vecino |
| `min_visual` / `--verif-min-visual` | 0.0 (sin piso) | **0.28** | piso de `visual_cos` (o el de los centroides en `verif:text`) solo cuando se conoce; un par sin visual nunca se descarta por esto |

`scripts/export_review_pairs.py` expone las tres como flags y las pasa a `VerifOptions`. El manifiesto
(`claude_labels.manifest_markdown` → `verif_manifest_lines`) reporta `dropped_by_identity_cap` y `dropped_by_floor`
en `stats`. No se implementó un filtro de categoría (§2).

Comando recomendado para la próxima verificación de cabeza (p. ej. `cv2.8`):

```bash
py scripts/export_review_pairs.py --batch-id b09 --queues verif --build cv2.8 --top 300 \
    --verif-max-per-identity 2 --verif-min-title 0.65 --verif-min-visual 0.28
```

## 7. Tests

`py -m pytest -q` en el worktree: **1271 passed** (85 s). Nuevos en `tests/test_verif_queue.py` (6, dentro del
total): `test_options_validate_narrow_queue_fields`, `test_select_narrow_queue_defaults_are_a_no_op`,
`test_select_max_per_identity_caps_repeats_of_the_same_rival`, `test_select_min_title_and_min_visual_floors`,
`test_select_floor_applies_to_text_neighbours_too`, `test_export_script_narrow_queue_flags`.

## 8. Listo para fusionar

Código + tests + documentación; sin migraciones (no hay cambio de esquema); sin tocar `desarrollo` ni la BD. Falta,
si el orquestador lo pide: correr `export_review_pairs.py` con la regla recomendada sobre `cv2.8` una vez publicado,
para medir la reducción real (no retrospectiva) en ese build.
