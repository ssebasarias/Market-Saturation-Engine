# Etiquetas de Claude (fuente `CLAUDE` en `pair_labels`)

Claude (modelo Fable 5.1) etiqueta pares de listados como **SAME / VARIANT / DIFFERENT / UNSURE** con el
criterio de un dropshipper, mirando las fotos y los títulos. Sus etiquetas:

1. se guardan en `pair_labels` con **procedencia propia**: `source = 'CLAUDE'`, `labeled_by = 'claude-fable-5.1'`,
   `origin` = la cola del par (igual que la UI) y `notes = "[conf=<alta|media|baja>] <razón>"`;
2. cuentan como **verdad-terreno de confianza** para el clustering, los ganadores y el reentrenamiento del scorer,
   con **precedencia HUMAN > CLAUDE** cuando un par tiene las dos;
3. **no** sacan el par de la cola de revisión humana: el dueño y un dropshipper tester re-etiquetan una muestra
   para medir el acuerdo con Claude.

- Decisiones: D-190 (fuente CLAUDE), D-191 (precedencia), D-192 (la cola no excluye pares CLAUDE), D-193 (lotes
  para el anotador), D-194 (medición del acuerdo). Hallazgos H-220 y H-221. Todas **propuestas** del
  agente-etiquetas hasta que el orquestador las adopte.
- Código: `saturation_engine/services/labels_common.py` (fuentes y precedencia),
  `saturation_engine/services/claude_labels.py` (lotes, importación y aritmética del acuerdo), `scripts/export_review_pairs.py`,
  `scripts/import_claude_labels.py`, `scripts/label_agreement_report.py`.
- Tests: `tests/test_claude_labels.py`, `tests/test_claude_labels_scripts.py`.
- Evidencia: [`evidencia/2026-09-25-etiquetas-claude.md`](evidencia/2026-09-25-etiquetas-claude.md). Los lotes
  van en `docs/evidencia/etiquetas-claude/batches/<lote>/`; las fotos, en `raw_data/label_cache/` (fuera de git).

## 1. Criterio de etiquetado

Son los mismos criterios de la UI de revisión ([ui-v2.md](ui-v2.md), «Cómo las etiquetas alimentan el conjunto de
evaluación») y de las relaciones del juez ([pair-judge.md](pair-judge.md)). La pregunta es siempre la misma:
**¿un cliente que compra uno recibe el mismo artículo que si compra el otro?**

| Etiqueta | Cuándo | Equivale en el juez |
|---|---|---|
| `SAME` | El mismo artículo físico: mismo tipo, modelo, forma, función y capacidad. Cambian título, fotos, fondo, precio o proveedor. | `SAME` |
| `VARIANT` | La misma línea de producto; solo cambia color, talla, estampado, personaje/animal, sabor/aroma, el número de unidades del mismo artículo (x1 frente a x2) o la **cantidad de un consumible** (30 ml frente a 60 ml, 450 g frente a 1 kg de la misma fórmula). Va al mismo clúster PRODUCT (D-013). | `VARIANT` |
| `DIFFERENT` | Otro tipo de objeto, otra función u otro usuario, **o** el mismo tipo con otro modelo: otra referencia («T500» frente a «T800»), otro **tamaño de un bien duradero que cambia el uso** (olla 3 L frente a 10 L, regleta 60 cm frente a 120 cm, zapatero de 8 frente a 10 niveles), otro mecanismo, o un combo/kit frente al artículo suelto. | `DIFFERENT` y `DIFFERENT_MODEL` |
| `UNSURE` | La información no alcanza: foto genérica o de marcador (logo, «PRIVADO»), fotos que no dejan ver el modelo, títulos genéricos sin fotos útiles. **La duda va a UNSURE** (regla 1 del juez). | `UNSURE` |

Reglas de desempate:

1. **Mandan las fotos; el título confirma.** Un título distinto con la misma foto de catálogo suele ser `SAME`, salvo
   que el título diga otra capacidad, otro modelo o un combo.
2. Una diferencia **concreta** de modelo o de uso (60 W frente a 200 W, termo de 1 L frente a 2 L, set de 3 piezas frente
   a 1) hace `DIFFERENT`; «se ve parecido» no basta para `SAME`. La **capacidad** se decide así (D-215, igual que
   [protocolo-anotador.md](evidencia/etiquetas-claude/protocolo-anotador.md)): cantidad de un consumible o tamaño del
   pack (ml, g, unidades: champú 400 ml frente a 1 L, x1 frente a x3) → `VARIANT`; tamaño de un bien duradero que
   cambia el uso (olla 3 L frente a 10 L, regleta 60 frente a 120 cm) → `DIFFERENT`.
3. Precio muy distinto (×4 o más) es un indicio de otro modelo o de un combo, no una prueba.
4. Las señales del lote (`visual_cos`, `title_cos`, `fused`, `band`) son contexto: **no** se etiqueta por el número.
5. Confianza: `alta` = cualquier dropshipper diría lo mismo; `media` = hay un detalle que no se ve bien; `baja` = casi
   `UNSURE`. La razón es una frase concreta («mismo molde y tapa, cambia el color», «60 W vs 200 W»).

## 2. Flujo

```bash
# 1) Exportar un lote (solo lee la BD; baja las fotos a raw_data/label_cache/)
py scripts/export_review_pairs.py --batch-id b01 --queues winners,random,gray --per-queue 100

# 2) Etiquetar: el anotador lee docs/evidencia/etiquetas-claude/batches/b01/pairs.json, mira image_paths
#    y escribe docs/evidencia/etiquetas-claude/batches/b01/labels.csv

# 3) Importar (primero simulación)
py scripts/import_claude_labels.py docs/evidencia/etiquetas-claude/batches/b01/labels.csv \
    --batch-dir docs/evidencia/etiquetas-claude/batches/b01 --dry-run
py scripts/import_claude_labels.py docs/evidencia/etiquetas-claude/batches/b01/labels.csv \
    --batch-dir docs/evidencia/etiquetas-claude/batches/b01

# 4) Medir el acuerdo (juez, scorer, build publicado, humanos)
py scripts/label_agreement_report.py --out docs/evidencia/etiquetas-claude/acuerdo-b01.md

# 5) Usarlas: un build NUEVO las lee (runbook-v2 §3, pasos 6 y 6b)
py manage.py build_clusters_v2 --build cv2.N --judge-cache-only --summary-json docs/evidencia/cluster-v2/summary-cv2.N.json
py manage.py score_winners_v2 --build cv2.N
py manage.py publish_build --build cv2.N
```

### 2.1 `export_review_pairs.py`

| Opción | Defecto | Qué hace |
|---|---|---|
| `--batch-id` | (obligatorio) | nombre del lote (`[A-Za-z0-9_.-]`); reexportar el mismo id lo sobreescribe |
| `--build` | el publicado (`build_registry`) | build de clústeres de la cola `winners` y del contexto |
| `--queues` / `--per-queue` | `winners,random,gray` / 50 | colas en orden; un par sale una sola vez (la primera cola gana) |
| `--exclude-labeled` | `HUMAN,CLAUDE` | fuentes cuyas etiquetas sacan el par del lote (`none` = ninguna) |
| `--no-skip-exported` | — | por defecto se saltan los pares de los otros lotes de `--out-dir` (evita repetir pares aún sin importar) |
| `--include-judged` | — | cola `winners`: incluye pares con veredicto del juez ≥ 0.8 (como el interruptor de la UI) |
| `--vmin` / `--vmax` | 0.80 / 0.95 | banda de la cola `gray` |
| `--seed` | — | cola `random` repetible mientras no cambien los datos (`TABLESAMPLE … REPEATABLE` + `setseed`) |
| `--image-max` / `--cache-dir` / `--threads` / `--no-images` | 512 / `raw_data/label_cache` / 4 / — | fotos |
| `--out-dir` | `docs/evidencia/etiquetas-claude/batches` | carpeta de lotes |

Las colas son **las mismas funciones que la UI** (`views/v2/review.queue_pairs` + `enrich_pairs`), así que el origen
de cada par (`candidate_pairs:gray`, `candidate_pairs:random`, `pair_decisions:winner_neighbor`, `clusters_v2:intra`…)
es el que la UI habría guardado.

`pairs.json` es una lista; cada par:

```json
{"pair_id": "949629-1833324", "origin": "pair_decisions:winner_neighbor", "queue": "winners",
 "pid_a": 949629, "pid_b": 1833324,
 "a": {"pid": 949629, "title": "…", "title_core": "…", "price": 3500.0, "supplier_id": 259305,
       "supplier_name": "…", "categories": ["Belleza"], "description": "≤ 400 caracteres, sin HTML",
       "image_paths": ["C:\\…\\raw_data\\label_cache\\949629\\main.jpg", "…\\g1.jpg"], "image_urls": ["https://…"]},
 "b": {"…": "…"},
 "signals": {"visual_cos": null, "title_cos": 0.873, "phash_hamming": null, "fused": 0.873, "title_cos_bge": 0.832,
             "token_jaccard": 0.2, "price_ratio": 0.229, "lanes": ["title_knn_bge"], "…": "…"},
 "context": {"band": "GRAY", "judge_priority": "a", "winner_rank": 1, "winner_cluster_id": 205321,
             "share_cluster": false, "relation": "outside_neighbor", "…": "…"}}
```

- **Sin veredictos del juez ni `p_same`** (D-193): el anotador no los ve, así el acuerdo con el juez y el scorer se
  mide sin anclaje.
- Fotos: principal + hasta 2 de galería **distintas** (la principal puede repetirse en la galería con otra
  codificación, H-220), lado mayor 512 px, JPEG calidad 80, 3 reintentos, 20 s de timeout, ≤ 4 hilos, `User-Agent` de
  navegador. Se prueba la URL guardada y la clave S3 codificada (H-220). Caché por archivo con su URL de origen
  (`main.jpg.url`): no se vuelve a bajar lo que ya está, y se vuelve a bajar si la URL cambió. Un fallo se registra
  en `manifest.md` y no aborta.
- `image_paths` son **absolutas**: exporte desde el checkout donde se va a etiquetar (no desde un worktree que se
  va a borrar).
- `manifest.md`: build, comando, pares por cola y por origen, fuente de cada cola (y si fue el respaldo por
  `title_core`), fotos fallidas y pares con algún lado sin foto.

### 2.2 `labels.csv` e `import_claude_labels.py`

```csv
pair_id,pid_a,pid_b,label,confidence,reason
111-222,111,222,DIFFERENT,alta,60 W frente a 200 W
333-444,333,444,VARIANT,media,mismo molde y tapa; el otro es el pack x2
```

(ids ilustrativos)

- `label` ∈ SAME/VARIANT/DIFFERENT/UNSURE (mayúsculas o minúsculas); `confidence` ∈ alta/media/baja; `reason` una
  frase (se guarda hasta 1,000 caracteres). Columna `origin` opcional; si falta, se lee del `pairs.json` de
  `--batch-dir` (se puede repetir la opción); si tampoco está, se conserva el origen que ya tuviera la etiqueta.
- Con `pair_id` basta (`pid_a`/`pid_b` vacíos); si vienen los tres deben coincidir.
- Valida: productos existentes, `pid_a != pid_b`, etiqueta, confianza, origen con el patrón de la API.
- `update_or_create` por (par, `CLAUDE`, `--labeled-by`): **idempotente** (una fila igual a la guardada no se
  reescribe: «sin cambios»); si el CSV repite un par, gana la última fila. `--dry-run` no escribe; `--strict` no
  escribe nada si hay un solo rechazo. Código de salida 1 si hubo rechazos.
- Nunca toca las etiquetas HUMAN: las dos conviven en filas distintas (`pair_labels_uniq` incluye `source`).

### 2.3 `label_agreement_report.py`

Escribe (con `--out`) o imprime un markdown con:

1. distribución de etiquetas por cola (`origin`) y, para CLAUDE, por confianza;
2. acuerdo con el juez: el veredicto más reciente del par entre los de confianza ≥ 0.7 (SAME/VARIANT → positivo,
   DIFFERENT_MODEL/DIFFERENT → negativo), en total y por modelo y prompt;
3. acuerdo con el scorer: `pair_scores.p_same` del modelo del clusterizador (`SCORER_V1`, hoy `ps1`) calculado sobre
   el build de pares vigente, en las bandas REJECT (< 0.00378) / GRAY / ACCEPT (≥ 0.90), y `p_same` medio por etiqueta;
4. acuerdo con `pair_decisions` del build publicado (o `--build`), **apartando** los pares que decidió la propia
   etiqueta (`band_source` HUMAN/CLAUDE; sería circular, H-221) y, aparte, frente a `band_initial` (las señales);
5. HUMAN frente a CLAUDE en los pares con las dos, por anotador humano: matriz 4×4, acuerdo exacto y binario, y κ
   de Cohen (4 etiquetas y binario) cuando hay ≥ 20 pares.

Cada par cuenta una vez por fuente (su etiqueta más reciente). Si falta una tabla lo dice; con 0 etiquetas sale
limpio con las secciones vacías.

### 2.4 Re-etiquetado humano

El dueño y el tester etiquetan en la UI (`/v2/revision`) como siempre. Los pares que solo tienen etiqueta CLAUDE
**siguen en la cola** y la API los trae con `claude_label: {label, notes, labeled_by, created_at}` para que la UI
pueda mostrar el acuerdo más adelante (la UI todavía no lo muestra: no se tocó `frontend/`). Para medir el acuerdo
sin sesgo, conviene re-etiquetar primero pares de la cola `random` que Claude ya etiquetó.
`GET /api/v2/review/stats/` resume el solapamiento en `human_vs_claude`.

## 3. Cómo entran en el sistema (precedencia HUMAN > CLAUDE, D-191)

`TRUSTED_LABEL_SOURCES = ("HUMAN", "CLAUDE")` en `services/labels_common.py`: el orden **es** la precedencia. Para
cada par se toma la etiqueta de la primera fuente que decide; dentro de una fuente se mantiene la regla de antes.
`UNSURE` no decide nada y **no tapa** a la fuente siguiente: un humano que dice «no sé» no contradice a Claude.

| Consumidor | Dentro de una fuente | Entre fuentes | Qué cambia |
|---|---|---|---|
| Clustering (`clustering_v2.data.load_human_labels` → `bands`) | la más reciente | HUMAN > CLAUDE | una etiqueta CLAUDE actúa como humana (SAME/VARIANT ⇒ `ACCEPT` `HUMAN_SAME`, join `HUMAN`, piso 0.95; DIFFERENT ⇒ `REJECT` con veto); `pair_decisions.band_source = 'CLAUDE'` guarda quién decidió; el resumen del build trae `universe.labels_by_source` |
| Ganadores, camino de respaldo (`winners_v2.scoring._human_verdicts`) | mayoría de anotadores (empate ⇒ SAME) | HUMAN > CLAUDE | con `pair_decisions` del build, los ganadores leen las razones `HUMAN_*` que dejó el clustering |
| Scorer (`pair_scorer.labels.build_labels`, `train_pair_scorer`) | la del clustering | HUMAN > CLAUDE | `pos_human` / `neg_human` incluyen a Claude y deciden conflictos; `stats.human_label_counts.by_source` los separa |
| Cola de revisión (`GET /api/v2/review/pairs/`) | — | — | excluye **solo** pares con etiqueta HUMAN; trae `claude_label` |
| `GET /api/v2/review/stats/`, `GET /api/v2/overview/` | — | — | cuentan `human` y `claude` por separado |

No hizo falta migración: `pair_labels.source` es un `CharField` libre y `band_source` admite 16 caracteres.

## 4. Por qué la cola humana no excluye los pares de Claude (D-192)

- Las etiquetas de Claude son una **hipótesis de calidad desconocida** hasta medir el acuerdo con humanos. Si la cola
  las ocultara, el dueño nunca vería esos pares y no habría con qué medir.
- Una etiqueta humana posterior gana siempre (D-191), así que re-etiquetar un par de Claude corrige el sistema sin
  borrar nada: las dos filas quedan para el informe de acuerdo.
- Costo: el dueño puede ver pares que Claude ya resolvió. Por eso cada par trae `claude_label` (la UI podrá
  mostrarlo u ordenar por él) y `export_review_pairs.py` sí excluye los pares CLAUDE por defecto (Claude no se
  re-etiqueta a sí mismo).

## 5. Límites y riesgos

- **Circularidad (H-221).** Tras importar, el siguiente build decide esos pares con la propia etiqueta y un `ps2`
  reentrenado aprendería de ellas: comparar Claude con ese build o con ese scorer se mide a sí mismo. El informe
  aparta `band_source` HUMAN/CLAUDE, ofrece `band_initial` y usa `ps1` por defecto (entrenado sin etiquetas de Claude).
- **Sesgo de colas.** `winners` y `gray` buscan pares difíciles; solo `candidate_pairs:random` estima tasas
  (D-115, D-123). El informe separa por origen.
- **Claude no es verdad-terreno por definición.** Propuesta D-194: si con ≥ 50 pares re-etiquetados por humanos el
  acuerdo binario HUMAN–CLAUDE baja de 90 % o el κ binario de 0.8, se quita `"CLAUDE"` de
  `TRUSTED_LABEL_SOURCES` (una línea, sin borrar filas) y se reconstruye el build.
- **Fotos.** Algunas fotos ya no existen en el CDN (403 también para `compute_image_hashes`, H-220): esos pares se
  etiquetan por texto o como `UNSURE`; `manifest.md` los lista.
