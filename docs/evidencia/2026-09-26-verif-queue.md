# Evidencia · Cola `verif` (verificación de la cabeza de la lista) y base de verificación `claude` — lote `b04` sobre `cv2.5`

- **Actor:** agente-verif (IDs H-350…H-359, D-320…D-329; usados H-350…H-352 y D-320…D-321).
- **Rama / worktree:** `feat/verif-queue` en `../mse-wt-verif`, desde `desarrollo@8c1b89f`. Sin fusionar ni subir.
- **BD:** `mse_dev` (docker, puerto 5434), **solo lectura**: la exportación solo escribe archivos (lote en
  `docs/evidencia/etiquetas-claude/batches/b04/`, fotos en `raw_data/label_cache/` del checkout principal); los informes
  ponen la sesión en `READ ONLY`. Sin GPU. Sin migraciones. No se repuntuó ningún build.
- **Horas** locales (UTC−5) de `date`; el nombre del archivo sigue el encargo (2026-09-26), el trabajo se hizo entre las
  22:45 y las 23:55 del 2026-09-25.
- **RAM:** la máquina estuvo casi todo el tiempo con 0.1–1.2 GB libres (otros agentes y Docker); la exportación de `b04`
  esperó a una ventana con 2,963 MB libres (23:31).
- **Encargo:** D-282 de la auditoría 2 ([2026-09-25-auditoria-pipeline-2.md](2026-09-25-auditoria-pipeline-2.md) §3 (c)): verificar la
  cabeza de la lista con el anotador Claude, también contra duplicados con otra foto (H-314), y que el resultado se vea
  como base de verificación `claude`.

## 1. Qué se construyó

| pieza | archivo | qué hace |
|---|---|---|
| cola `verif` | `saturation_engine/views/v2/verif_queue.py` | para los top-N entregables por `rank_v2`: (a) `verif:top` = sus pares de `pair_decisions` con otra identidad `sg-v1`, fuera del clúster, sin etiqueta, en cualquier banda (REJECT solo con visual o título ≥ 0.85); (b) `verif:text` = hasta 5 vecinos de título (kNN exacto bge-m3 sobre `product_title_embeddings`, coseno ≥ 0.80) sin par visual, uno por identidad. Topes 12 por candidato (huecos reservados para (b)) y 1,600 en total; un par sale una vez |
| API | `views/v2/review.py` | `GET /api/v2/review/pairs/?strategy=verif&top=&per_candidate=&text_k=` (`text_k` 0 por defecto, H-352) |
| exportación | `scripts/export_review_pairs.py --queues verif --top N` (+ `--verif-*`) | `pairs.json` con `origin` `verif:top`/`verif:text`, `context.winner_rank` (= `rank_v2`), `winner_cluster_id`; `manifest.md` con la sección «Cola `verif`» (`services/claude_labels.verif_manifest_lines`) |
| ganadores `wv2.4` | `services/winners_v2/{evidence,scoring,stats,config}.py`, `score_winners_v2 --no-label-overlay` | fuente de cada veredicto (JUDGE/HUMAN/CLAUDE); etiquetas de `pair_labels` superpuestas al build al puntuar (`label_overlay`); `breakdown.verification_basis` con `claude` y `breakdown.n_pairs_claude`; un clúster solo texto examinado por una etiqueta pasa a VERIFIED ([winners-v2.md §13](../winners-v2.md)) |
| API / UI / tester | `views/v2/{builders,winners,serializers}.py`, `frontend/src/views/v2/*`, `services/winners_v2/tester_export.py`, `scripts/export_winners_for_tester.py` | la base guardada gana a los conteos; `?basis=claude`; `n_pairs_claude`; insignia «verificado (Claude)»; pestaña «Verificación» en la revisión de pares; columnas `base_verificacion` y `pares_claude` y «VERIFIED (claude)» en la lista del tester |
| informes | `scripts/analysis/verif_queue_report.py`, `scripts/analysis/verif_knn_timing.py` | tablas de §3 y tiempos de §4 |

Tests: `tests/test_verif_queue.py` (selección pura, cola sobre un build sintético con identidades, decisiones, pares,
títulos bge/MiniLM y centroides SigLIP, script sin red y API) y `tests/test_winners_v2_claude_basis.py` (base desde los
conteos, estado solo texto, fuente de los veredictos, superposición que decide, añade y respeta HUMAN > CLAUDE, camino
de respaldo, persistencia, API y fila del tester), más un caso en `tests/test_api_v2.py`. Se actualizaron las
aserciones de versión `wv2.3` → `wv2.4`. Resultado final en §6.

## 2. Lote `b04`

```bash
py scripts/export_review_pairs.py --batch-id b04 --queues verif --build cv2.5 --top 100 \
    --cache-dir C:/Users/guerr/Documents/market-saturation-engine/raw_data/label_cache    # 23:31 → 23:39, 8 min 11 s
```

(`--cache-dir` absoluto al checkout principal para que `image_paths` sobreviva al worktree.) Registro:
[`verif-queue/b04-export.log`](verif-queue/b04-export.log); lote y manifiesto:
[`etiquetas-claude/batches/b04/`](etiquetas-claude/batches/b04/manifest.md).

| cifra | valor |
|---|---:|
| candidatos pedidos / encontrados (entregables por `rank_v2`) | 100 / 100 |
| candidatos con al menos un par | **56** |
| candidatos sin nada que revisar con estos criterios | 44 |
| pares | **362** |
| `verif:top` | 325 (REJECT 281, GRAY 44) |
| `verif:text` | 37 (22 con el otro listado fuera del build; 15 son pares REJECT del build) |
| motivos de `verif:top` | `LOW_SIGNAL` 196, `PRICE_GAP` 68, `GRAY_VISUAL` 43, `SCORER_REJECT` 14, `NO_VISUAL_LOW_TITLE` 3, `GRAY_NO_VISUAL` 1 |
| candidatos recortados por el tope de 12 | 16 (18 candidatos llegan a 12 pares) |
| pares excluidos (etiqueta u otro lote) / repetidos con un candidato mejor | 2 / 1 |
| fotos | 539 pedidas para 392 productos: 529 disponibles (13 de caché), 10 fallidas (HTTP 403) |
| pares con foto en los dos lados / con algún lado sin foto | 355 / 7 |

No se anotó: lo hace el orquestador con anotadores (protocolo [etiquetas-claude.md §1](../etiquetas-claude.md) y
[protocolo-anotador.md](etiquetas-claude/protocolo-anotador.md)).

## 3. Qué cubre el lote (informe [`verif-queue/b04-informe.md`](verif-queue/b04-informe.md))

```bash
py scripts/analysis/verif_queue_report.py --batch-dir docs/evidencia/etiquetas-claude/batches/b04 --build cv2.5 \
    --top 100 --out docs/evidencia/verif-queue/b04-informe.md      # 23:40, 4.0 s, solo lectura
```

Estado y base de los 100 en `cv2.5` (antes del lote): VERIFIED · `none` 66, VERIFIED · `scorer` 15, PENDING · `none` 12,
PENDING · `scorer` 7. Cobertura:

| estado en `cv2.5` · qué trae el lote | candidatos |
|---|---:|
| VERIFIED · sin pares en el lote | 44 |
| VERIFIED · sin GRAY pendientes; pares REJECT/ACCEPT/texto | 37 |
| PENDING · **todos** sus GRAY pendientes en el lote | 18 |
| PENDING · sin GRAY pendientes sin etiqueta (sus 2 GRAY ya tienen etiqueta CLAUDE de `b03`, H-351) | 1 |

- Los 44 pares GRAY pendientes de otra identidad que tocan al top-100 están todos en el lote (la auditoría contaba 46 con
  cualquier identidad). Si los anotadores los deciden (no UNSURE), los 18 PENDING pasan a VERIFIED o REJECTED al
  repuntuar con `wv2.4`.
- De los 281 REJECT de `verif:top`, 269 entraron por **título MiniLM ≥ 0.85 con visual < 0.85** (el «mismo título,
  otra foto»), 7 solo por título bge y 5 por visual ≥ 0.85. Había 631 pares `verif:top` posibles; el tope dejó 325.
- `verif:text` tiene coseno bge 0.80–0.85 en 31 de 37 y visual < 0.78 en 31: es la zona que ninguna capa mira hoy.

## 4. Hallazgos

- **H-350** — la cabeza de `cv2.5` casi no tiene pares dudosos «visuales»: 44 GRAY; lo que hay son REJECT de título (269
  de 281 entran por MiniLM ≥ 0.85 con visual < 0.85) y 44 de los 100 candidatos no tienen **nada** que revisar con estos
  criterios (sin pendientes, sin REJECT fuertes, sin vecino bge ≥ 0.80 sin par visual): seguirán VERIFIED · `none`. Para
  esos, la verificación que falta es de cobertura (π, D-285), no de pares.
- **H-351** — las etiquetas importadas después de un build no llegan a sus ganadores: en `cv2.5`, 145 candidatos tienen
  pares que el build dejó sin decidir y que ya tienen etiqueta decisiva HUMAN/CLAUDE (casi todas de `b03`); 62 PENDING
  tienen **todos** sus GRAY etiquetados y 36 tienen algún SAME/VARIANT (cota: la consulta no filtra por identidad;
  [SQL](verif-queue/etiquetas-no-aplicadas-cv2.5.sql), [salida](verif-queue/etiquetas-no-aplicadas-cv2.5.txt), 23:41). En
  el top-100 es el rango 26 («billetera cuero castell trama»): PENDING por 2 GRAY que `b03` etiquetó DIFFERENT. `wv2.4`
  (`label_overlay`) lo resuelve al repuntuar, sin reconstruir clústeres (D-321).
- **H-352** — el kNN exacto de títulos con bge-m3 es lento sin índice: los vectores ocupan 4,100 B (TOAST) frente a
  1,544 B de MiniLM (`pg_column_size`, 2,000 filas), y el producto cartesiano descomprime cada vector en cada
  comparación. Para los 109 miembros del top-100 sobre 135,489 títulos: ≈ 437 s con bge (la etapa `verif` tardó 439.8 s,
  de ellos 2.8 s los pares de decisiones) y 55.3 s con MiniLM, que con ≥ 0.80 devuelve 3,121 vecinos frente a 239 de bge
  (umbrales no comparables). Se midió con la máquina bajo presión de memoria. Consecuencia: la API usa `text_k = 0` por
  defecto; propuesta para después (no hecha: la BD es de solo lectura para este agente): un índice HNSW sobre
  `emb_bge` (`vector_cosine_ops`) o un prefiltro MiniLM + coseno bge exacto.

```bash
py scripts/analysis/verif_knn_timing.py --build cv2.5 --top 100 --models minilm      # 23:43, 55.3 s
```

## 5. Cómo queda `verification_basis`

Con `wv2.4` (`score_winners_v2` escribe `breakdown.verification_basis` y `breakdown.n_pairs_claude`):

| base | cuándo |
|---|---|
| `judge` | solo veredictos del juez en pares grises o etiquetas HUMAN (cualquier banda) |
| `scorer` | solo `SCORER_*` en pares grises |
| `claude` | solo etiquetas CLAUDE, en cualquier banda (también REJECT de regla y vecinos de texto) |
| `mixed` | más de una de las tres |
| `none` | ninguna |

`verification_status`: VERIFIED cuando no queda ningún GRAY sin decidir por etiqueta, juez o scorer (como antes, pero
ahora cuentan las etiquetas que existen al puntuar); un solo-texto con algún par decidido por etiqueta deja de ser
UNVERIFIED; un SAME que lleve a ≥ 3 identidades lo deja REJECTED. Las filas anteriores a `wv2.4` derivan la base de los
conteos (nunca `claude`). La API (`?basis=claude`, `n_pairs_claude`), la UI y la exportación del tester la muestran.

Tras anotar `b04`, el orquestador puede ver el efecto sin escribir:

```bash
py scripts/import_claude_labels.py docs/evidencia/etiquetas-claude/batches/b04/labels.csv --batch-dir docs/evidencia/etiquetas-claude/batches/b04
py manage.py score_winners_v2 --build cv2.5 --ranking ranking-v2 --dry-run --json-out <scratch>/wv24-cv2.5.json
#   summary.candidates_by_basis ("VERIFIED:claude", …) y summary.label_overlay {labels, overridden, added}
```

## 6. Tests

```bash
py -m pytest -q        # 23:48, BD de pruebas propia del worktree (D-121)
# 1016 passed, 3 warnings in 66.04s
# tras fusionar desarrollo (0ef890a, con fix/refresco-2) en la rama, 23:58: 1046 passed, 3 warnings in 75.13s
py -m pytest -q tests/test_verif_queue.py tests/test_winners_v2_claude_basis.py    # 6 + 9 tests nuevos
```

## 7. Qué no se hizo y por qué

- **No se anotó `b04`** ni se importó nada: lo hará el orquestador con anotadores (encargo).
- **No se repuntuó `cv2.5`** (ni en `--dry-run`): la auditoría midió ≈ 5.7 GB para `score_winners_v2` sobre `cv2.5` y la
  máquina tuvo 0.1–1.2 GB libres casi toda la sesión; además repuntuar el build publicado cambia su lista (decisión del
  orquestador). El efecto de `wv2.4` sobre datos reales queda sin medir; H-351 da la cota.
- **Sin índice vectorial** ni migración (BD de solo lectura); propuesto en H-352.
- **No se relajaron los umbrales** para los 44 candidatos sin pares (H-350): bajar `text_min` a 0.75 o mirar vecinos de
  la misma identidad con otro clúster es una variante para un lote siguiente.
- La UI no se compiló ni se probó en navegador (cambios de texto y de una constante; sin `node_modules` en el worktree).
