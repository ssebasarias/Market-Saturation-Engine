# Clustering v2 — pares → bandas → juez → average-linkage → PRODUCT ⊆ FAMILY

Fase 3 del plan v2 (`docs/bitacora/plan-v2.md`). Convierte los pares candidatos de la fase 2
(`candidate_pairs`, build `rv2.1`) en clústeres de dos niveles con **proveedores distintos activos**:

- **PRODUCT**: el mismo artículo físico vendido por proveedores distintos; las variantes (color,
  talla, personaje, cantidad) del mismo proveedor quedan en el mismo clúster sin contarse dos veces.
- **FAMILY**: línea / concepto (p. ej. «proyector de estrellas») que agrupa clústeres PRODUCT.

- Código: `saturation_engine/services/clustering_v2/` (`config.py`, `bands.py`, `arbiter.py`,
  `agglomerative.py`, `products.py`, `families.py`, `data.py`, `persist.py`, `pipeline.py`).
- Comando: `py manage.py build_clusters_v2`.
- Tablas: `clusters_v2`, `cluster_membership_v2` (esquema del orquestador, D-013; `0023` añade `n_accounts` y
  `supplier_identity_version`, §11) y `pair_decisions` (nueva, migración `0015_pair_decisions`).
- Evidencia: [`docs/evidencia/2026-09-25-cluster-v2.md`](evidencia/2026-09-25-cluster-v2.md) y
  tablas generadas en `docs/evidencia/cluster-v2/` (`scripts/cluster_v2_report.py`).
- Decisiones D-060…D-069 y hallazgos H-060…H-069 en `docs/bitacora/`.

## 1. Principios

1. **Nunca componentes conexas.** Average-linkage (UPGMA) exacto sobre el grafo disperso: la
   similitud entre dos clústeres es la media de los pesos de todas las parejas de miembros, y una
   arista ausente vale 0. Una cadena A–B–C no colapsa (research 02 §1; estudio de similitud T12).
2. **Bandas calibradas** (D-041 + D-109 + D-040): la mayoría de los pares se decide con señales
   baratas; el juez solo mira la zona gris, por prioridad.
3. **Contar proveedores distintos activos** con listados vendibles (`saturation_metrics`), nunca
   listados (D-035, D-044).
4. **Los pares del mismo proveedor nunca cuentan como competencia** (D-105): son una arista suave
   (peso × 0.5, *cannot-link* suave) y un paso aparte agrupa las variantes sin añadir proveedores.
5. **Todo umbral en un dict** (`config.py`: `BANDS_V1`, `CLUSTER_V1`, `FAMILY_V1`, `ARBITER_V1`) y cada
   build lleva su `build_version`.

## 2. Bandas por par (`bands.py`, `BANDS_V1`)

`fused = 0.6·visual_cos + 0.4·title_cos_minilm`; sin visual, `fused = title_cos_minilm` y se marca
`no_visual`. Orden de evaluación (el primero que aplica):

| # | condición | banda | motivo (`reason`) | `join_method` |
|---|---|---|---|---|
| 1 | mismo proveedor | `SAME_SUPPLIER` | `SAME_SUPPLIER` | — |
| 2 | `price_ratio < 0.25` (×4) y `title_core` distinto y precio menor ≥ 1,000 COP | `REJECT` | `PRICE_GAP` | — |
| 3 | `title_core` igual y visual ≥ 0.70 | `ACCEPT` | `TITLE_EXACT` | `TITLE_EXACT` |
| 4 | pHash ≤ 4 y visual ≥ 0.783 (D-109) | `ACCEPT` | `PHASH` | `PHASH` |
| 5 | visual ≥ 0.953 | `ACCEPT` | `VISUAL_HIGH` | `AUTO_ACCEPT` |
| 6 | visual ∈ [0.783, 0.953) y título ≥ 0.867 | `ACCEPT` | `VISUAL_TITLE` | `AUTO_ACCEPT` |
| 7 | visual ∈ [0.783, 0.953) y Jaccard ≥ 0.81 | `ACCEPT` | `VISUAL_JACCARD` | `AUTO_ACCEPT` |
| 8 | sin visual y (título ≥ 0.95 o Jaccard ≥ 0.81) (D-040) | `ACCEPT` | `TITLE_EXACT` / `TEXT_ONLY` | ídem |
| 9 | visual < 0.783 y título < 0.95 | `REJECT` | `LOW_SIGNAL` | — |
| 10 | sin visual, título < 0.867, Jaccard < 0.5 y bge-m3 < 0.80 (D-069) | `REJECT` | `NO_VISUAL_LOW_TITLE` | — |
| 11 | el resto | `GRAY` | `GRAY_VISUAL` / `GRAY_NO_VISUAL` | — |

Etiquetas de confianza (`pair_labels`, `source` HUMAN o CLAUDE; HUMAN gana si el par tiene las dos, y dentro de
cada fuente la más reciente; UNSURE no decide, D-190/D-191): SAME/VARIANT ⇒ `ACCEPT`
(`HUMAN`); DIFFERENT ⇒ `REJECT` con **veto**. Una etiqueta de Claude deja `band_source = 'CLAUDE'`. Los pares etiquetados que la recuperación no produjo se
añaden con señales `NULL`.

**Peso de arista** (D-062): una arista aceptada pesa `max(fused, piso)` con piso 0.88 (automáticas),
0.90 (juez) y 0.95 (humano): un par aceptado debe poder unir dos singletons al corte 0.85 (sin el
piso, la mitad de los `VISUAL_HIGH` tienen `fused` < 0.85 porque sus títulos difieren). Las aristas
`SAME_SUPPLIER` pesan `fused × 0.5`. `GRAY` y `REJECT` no son aristas (valen 0 en la media).

## 3. Juez en la zona gris (`arbiter.py`, `ARBITER_V1`; reglas D-015 del orquestador)

1. **Primera pasada** con las aristas ACCEPT (+ `SAME_SUPPLIER`) → clústeres provisionales.
2. **Clases**: `a` = el par gris toca un clúster con ≤ 2 proveedores (decide si es candidato a
   ganador); `b` = el resto. Con D-015 solo se juzga la clase `a`, por `fused` descendente.
3. **Lotes por objetivo**: el objetivo es el lado del clúster con menos proveedores; se juntan hasta 8
   candidatas pendientes suyas por prompt (`judge_listwise`); con una sola candidata, `judge_pair`
   en modo texto. Listwise solo si el prompt de lista es de la misma generación que el de pares
   (`pj-v1`/`pjl-v1`); si llega `pj-v2` sin `pjl-v2`, se juzga par a par.
4. **Modelo**: `qwen3:8b` en texto (`think=false`) con el prompt **`pj-v2`** (D-017), que recibe como
   dato el coseno visual y el pHash de `candidate_pairs`; `pj-v2` no tiene versión listwise, así que se
   juzga par a par (las candidatas de un mismo objetivo siguen yendo juntas en la cola). gemma3:4b nunca
   decide (D-015). Visión
   (`qwen2.5vl:7b`) desactivada por defecto; con `--vision` se escalan los pares de clase `a` con
   UNSURE, confianza < 0.6 o regla de coherencia aplicada, en una segunda fase (un solo cambio de
   modelo en la GPU).
5. **Veredicto → banda** (D-015): SAME/VARIANT ⇒ `ACCEPT` (`JUDGE_TEXT`/`JUDGE_VISION`);
   DIFFERENT_MODEL con confianza ≥ 0.8 **y conflicto concreto** (pj-v2) ⇒ `REJECT` con veto; cualquier otro «distinto»
   (`JUDGE_WEAK_DIFFERENT`), UNSURE (`JUDGE_UNSURE`) o fallo (`JUDGE_FAILED`) ⇒ sigue `GRAY`.
6. **Caché**: antes de llamar al modelo se registran todos los veredictos de `pair_judgments` de
   confianza (`trusted_models` = `qwen3:8b`, `trusted_prompt_versions` = `pj-v2`) y cambian de banda los
   que la política convierte en ACCEPT o REJECT. El propio juez cachea cada veredicto nuevo, así que
   `--judge-cache-only` reconstruye un build con juez sin GPU (así se reconstruyó `cv2.1`). Un veredicto
   cacheado solo se aplica si su `input_hash` coincide con el de los listados **actuales** (las dos
   publicaciones + versión de prompt + modo + modelo); los obsoletos o sin hash no se aplican y se cuentan en
   `summary.judge.cache_input_hash` (H-193, D-171).
7. **Presupuesto**: `--judge-budget-minutes` (reloj de pared) y `--judge-max-pairs`; tres fallos de
   infraestructura seguidos detienen el juez y el build sigue con lo decidido. Si
   `saturation_engine.services.pair_judge` no se puede importar, el build corre como `--no-judge`.

## 4. Clustering PRODUCT (`agglomerative.py`, `products.py`, `CLUSTER_V1`)

- **Average-linkage exacto disperso**: montículo de pares de clústeres con aristas, invalidación
  perezosa por versión y mapas `{vecino: suma de pesos}`; enlace = suma / (|A|·|B|). Verificado
  contra `scipy.cluster.hierarchy.linkage(method="average")` en los tests. Corte `0.85`.
- **Vetos**: un clúster nunca contiene un par `REJECT` de juez o humano (los conteos de veto se
  suman al fusionar).
- **Tamaño máximo 200**: un clúster mayor se re-agrupa con corte +0.01 hasta que quepa.
- **Variantes del mismo proveedor** (D-063): tras el average-linkage todo clúster con ≥ 2 miembros
  tiene ≥ 2 proveedores (las aristas aceptadas son entre proveedores). Un singleton cuyo casi
  duplicado del **mismo** proveedor (`fused ≥ 0.92`) está en otro clúster se une a ese clúster (no
  añade proveedores; decidido sobre el estado previo, así no hace de puente); los singletons
  restantes con casi duplicados del mismo proveedor se agrupan entre sí por average-linkage a 0.92.
  Evita que cada talla/color re-publicado sea un «ganador» UNIQUE falso (H-011, H-048).
- **Atributos** de cada clúster: `n_listings`, `n_suppliers` (proveedores distintos de listados
  activos `PRODUCT`, verificado en SQL tras escribir), precios min/mediana/máx, coherencia =
  media/mín de `fused` sobre los pares entre proveedores internos, `competition_tier`
  (`saturation_metrics.competition_tier`), representante = mejor imagen (visual, URL, nº de fotos)
  + título más completo + centralidad, `canonical_title` = `title_clean` del representante.
- **`n_suppliers_verified`** (D-067): solo en builds con juez, = `n_suppliers` cuando el juez dio
  veredicto sobre ≥ 1 par del clúster y no queda ningún par gris que pudiera añadirle un proveedor
  nuevo; si no, `NULL`.
- **Membresías**: `join_method` = método de la arista aceptada más fuerte del miembro dentro del
  clúster (`AUTO_ACCEPT`, `TITLE_EXACT`, `PHASH`, `JUDGE_TEXT`, `JUDGE_VISION`, `HUMAN`),
  `SINGLETON` si está solo, y **`SAME_SUPPLIER`** (valor nuevo, ver D-063) si entró solo como
  variante de su proveedor; `join_confidence` = enlace medio del miembro con el resto del clúster.

## 5. Nivel FAMILY (`families.py`, `FAMILY_V1`)

- Concepto de un clúster PRODUCT = concepto mayoritario de sus miembros en `product_concepts`
  (rama `feat/concept-v2`; `concept_key` real si existe en `concepts`, si no `dominio:concepto`).
  Clústeres con el mismo concepto empiezan en la misma familia.
- Después, average-linkage sobre el coseno bge-m3 entre representantes (kNN exacto k = 30, aristas
  ≥ 0.70, corte **0.80**); una familia nunca mezcla dos conceptos distintos.
- Fila FAMILY solo para grupos con ≥ 2 clústeres PRODUCT o con concepto; los demás PRODUCT quedan
  con `parent = NULL`. Membresías FAMILY con `join_method = PROPAGATED`.
- `concept_key` solo se escribe si es una clave real de `concepts`; `dominio_uso` y
  `canonical_title` (nombre canónico del concepto o título del clúster PRODUCT mayor) siempre.

## 6. Salida: `pair_decisions`

Una fila por par y build: `band`, `band_initial` (antes del juez), `reason`, `fused`, `no_visual`,
`edge_weight`, `join_method`, `veto`, `judge_priority` (`a`/`b`), `judge_relation`,
`judge_relation_raw`, `judge_confidence`, `judge_model`, `judge_mode`, `judge_prompt_version`,
`judge_cached`. La fase 4 (ganadores) usa los pares `GRAY` que tocan un clúster para acotar su número
real de proveedores (P(S ≤ 2), `s_upper90`).

## 7. Cómo ejecutar

```bash
py manage.py migrate saturation_engine                 # 0015_pair_decisions
# línea base sin juez (≈ 50 s con escritura)
py manage.py build_clusters_v2 --build cv2.1-nj --no-judge \
    --summary-json docs/evidencia/cluster-v2/summary-cv2.1-nj.json
# con juez (qwen3:8b texto, pj-v2, clase a, 45 min)
py manage.py build_clusters_v2 --build cv2.1 --judge-budget-minutes 45 \
    --summary-json docs/evidencia/cluster-v2/summary-cv2.1-juez-en-vivo.json
# reconstruir el build con juez desde la caché (sin GPU, ≈ 45 s)
py manage.py build_clusters_v2 --build cv2.1 --judge-cache-only --rebuild \
    --summary-json docs/evidencia/cluster-v2/summary-cv2.1.json
# tablas de evidencia
py scripts/cluster_v2_report.py --before cv2.1-nj --after cv2.1 \
    --summary-after docs/evidencia/cluster-v2/summary-cv2.1-juez-en-vivo.json --out docs/evidencia/cluster-v2/tablas.md
py scripts/cluster_v2_sweep.py            # sensibilidad a los cortes (no escribe en la BD)
```

Opciones: `--no-judge`, `--judge-cache-only` (solo veredictos cacheados), `--judge-budget-minutes`,
`--judge-max-pairs`, `--judge-text-model`, `--judge-vision-model`, `--vision`, `--judge-classes a,b`,
`--cut`, `--family-cut`, `--no-families`, `--no-variants`, `--limit-products N` (humo),
`--pairs-build rv2.1`, `--rebuild` (borra **solo** las filas de ese build; nunca `demo`),
`--dry-run`, `--summary-json`, `--merge-log`, `--bands bands-v1|bands-v2|bands-v2vt` (§10), `--cluster cluster-v1|cluster-v2|cluster-lab-obs|cluster-lab-obs-r75` (§12),
`--scorer-version ps1|ps2` (§9), `--no-labels`, `--supplier-identity auto|none|sg-v1` (§11),
`--created-before 2026-09-25T13:05:00-05:00` (foto del catálogo: solo listados con `products.created_at` hasta ese
instante; con el loader en marcha, los que llegan después no tienen embeddings ni pares y entrarían como
clústeres de un listado sin verificar; H-270, D-240; exige zona horaria). En Windows,
`PYTHONIOENCODING=utf-8` si la consola no es UTF-8.

Build con lo adoptado en D-183 (bandas `bands-v2vt`, scorer `ps2` + `psb-v2`, identidades `sg-v1`):

```bash
py manage.py build_supplier_groups --version sg-v1            # antes de cada build (el loader crea cuentas)
py manage.py build_clusters_v2 --build cv2.5 --judge-cache-only --bands bands-v2vt --scorer-version ps2     --supplier-identity sg-v1 --summary-json docs/evidencia/cluster-v2/summary-cv2.5.json
```

## 8. Limitaciones

- La zona gris (159,711 pares entre proveedores) es dos órdenes de magnitud mayor que lo que el juez
  local puede ver en una noche; sin juez, los productos cuyas fotos y títulos difieren entre
  proveedores quedan fragmentados y aparecen como UNIQUE/LOW (ver evidencia).
- Con `fused` descendente, los primeros pares grises son los **sin visual** (`fused` = coseno de
  título hasta 0.95), así que un presupuesto corto se gasta sobre todo en ellos (H-066, D-069).
- Umbrales heredados del estudio de similitud; se recalibran cuando haya etiquetas humanas.
- La familia por bge a 0.80 es estricta (familias pequeñas); con más conceptos de `feat/concept-v2`
  mejora sola.

## 9. Scorer calibrado en la zona gris (`cv2.2`, D-145 → D-147)

Tras las reglas, las etiquetas humanas y el juez, cada par entre proveedores que **sigue GRAY** se decide con la
probabilidad calibrada `p_same` de `pair_scores`, del scorer `ps1` ([`pair-scorer-v2.md`](pair-scorer-v2.md)).
Reglas, juez y humanos conservan la precedencia: el scorer nunca cambia un ACCEPT o un REJECT previo.

| `p_same` del par GRAY | banda | `reason` | `join_method` | peso de arista |
|---|---|---|---|---|
| ≥ 0.90 | ACCEPT | `SCORER_ACCEPT` | `SCORER` | `max(fused, 0.88)`, el piso de las automáticas (D-062) |
| < 0.00378 | REJECT **sin veto** | `SCORER_REJECT` | — | 0. No es un *cannot-link*: GRAY y REJECT valen 0 en la media |
| en medio, o sin fila en `pair_scores` | GRAY | el anterior | — | 0 |

- **Configuración:** `SCORER_V1 = {"model_version": "ps1", "accept": 0.90, "reject": 0.00378, "enabled": True,
  "features_version": "psf-v1"}` en `config.py`, y `BANDS_V1.accept_weight_floor["SCORER"] = 0.88`. Las filas de
  `pair_scores` con otra `features_version` se ignoran y se cuentan en el resumen (`scorer.n_rows_other_features`).
- **Código:**
  - `bands.scorer_band` y `bands.apply_scorer` (puros).
  - `data.load_pair_scores` / `match_pair_scores`.
  - Paso 5b de `pipeline.run_build`, que corre después del juez y antes del clustering final.
  - Opciones `--scorer-version ps1` y `--no-scorer`.
- **`pair_decisions`** tiene tres columnas nuevas, todas nulas por defecto (migración
  `0021_pair_decisions_scorer`, después de `0020_merge_0018_0019`):
  - `band_source`: `RULES`, `HUMAN`, `CLAUDE` (etiqueta de Claude, D-190), `JUDGE` o `SCORER`; NULL si el par sigue GRAY.
  - `p_same`: se guarda en todo par con puntuación, también en los que decidieron las reglas.
  - `scorer_version`.

  `band_initial` sigue siendo la banda de las señales, así que un build se puede auditar frente a las reglas.
- **Membresías:** `ClusterMembershipV2.JOIN_SCORER = "SCORER"`, sin migración. En el desempate del método de
  unión, `SCORER` va después de `AUTO_ACCEPT`.
- **Juez en vivo:** el scorer corre después del juez, así que el juez sigue viendo los pares por `fused`. Ordenar su
  cola por ganancia esperada (`p × proveedores nuevos`, D-145 (3)) queda propuesto en D-149.

```bash
py manage.py migrate    # sin destino: «migrate saturation_engine 0021…» desaplicaría 0022 (H-200)
py manage.py build_clusters_v2 --build cv2.2 --judge-cache-only --rebuild \
    --summary-json docs/evidencia/cluster-v2/summary-cv2.2.json          # ≈ 53 s, sin GPU
py manage.py score_winners_v2 --build cv2.2                             # siempre después de un --rebuild
py manage.py publish_build --build cv2.2                                 # la UI muestra el build publicado (D-170)
py scripts/cluster_scorer_report.py --before cv2.1 --after cv2.2         # tablas-scorer-cv2.2.md
```

**Resultado en `cv2.2`** (detalle en la [evidencia](evidencia/2026-09-25-cluster-v2-cv22.md)):

- La zona gris baja de **159,617 a 74,602** pares: 133 ACCEPT y 84,882 REJECT, que suman Σ p = 217.8 duplicados
  esperados.
- Los clústeres PRODUCT pasan de 21,464 a 21,436. Tamaño máximo 13 y pureza de 0.787 a 0.789.
- 62 clústeres con ≤ 2 proveedores ganan proveedores, 59 de ellos por una arista SCORER.
- Los 133 ACCEPT comparten p = 0.922, el último bloque de la isotónica, y el average-linkage solo fusiona 39.
- Con `--no-scorer`, el mismo código reproduce `cv2.1` a nivel PRODUCT.

## 10. Configuraciones de bandas: `bands-v2vt` (**vigente**, D-183), `bands-v3`, `bands-v4` y `bands-v2` (propuestas), `bands-v1` (anterior)

| `--bands` | estado | qué es |
|---|---|---|
| `bands-v2vt` | **vigente** (D-183; config D-222) | las guardas de `bands-v2` con `VISUAL_TITLE` **activa**: la opción intermedia (precisión de co-agrupación 31/35 = 88.6 %, recobrado 32.6 % sobre las etiquetas CLAUDE en la réplica de laboratorio, [builds-lab.md](evidencia/calibracion/builds-lab.md)) mientras no se recalibre la `q` de ganadores (D-216) |
| `bands-v3` | **propuesta** (D-330, D-331; adopción recomendada en D-333) | `bands-v2vt` + `PRICE_GAP` consciente de paquetes (GRAY en vez de REJECT) + guarda de foto marcador (`PHASH`/`VISUAL_HIGH` y el scorer no aceptan a través de un banner); §10.2 |
| `bands-v4` | **propuesta** (D-380; no recomendada todavía, D-381) | `bands-v3` + `VISUAL_TITLE` apagada (GRAY) + `PRICE_GAP` con la misma foto solo rechaza con palabra de combo o de original/réplica; §10.3 |
| `bands-v4pg` | **propuesta** (D-381: recomendada para `cv2.8`) | `bands-v3` + solo la parte `PRICE_GAP` de `bands-v4`; §10.3 |
| `bands-v2` | propuesta (D-210) | guardas + `VISUAL_TITLE` apagada (con `ps2 · psb-v2`: 22/23 = 95.7 %, recobrado 23.2 %, misma fuente) |
| `bands-v1` | anterior; **sigue siendo el defecto** del comando para reproducir los builds `cv2.1`…`cv2.3` | reglas D-041 + D-109 |

`BANDS_V2VT` (`config.py`) = `BANDS_V2` con `visual_title_enabled = True` y `version = "bands-v2vt"`; nada más
(`tests/test_bands_v2vt.py`). La guarda de códigos de modelo también detiene `VISUAL_TITLE`. Consecuencia conocida:
un par con `title_core` igual y visual entre 0.783 y 0.80 que la guarda de `TITLE_EXACT` deja en GRAY puede entrar por
`VISUAL_TITLE` si el título MiniLM llega a 0.867 (el falso «YERBA MAGIC X3» frente a «YERBA MAGIC», H-240): es el
coste de la opción intermedia. El defecto del comando no cambia (D-222): el orquestador pasa `--bands bands-v2vt`.

El resto de esta sección describe las guardas de `bands-v2` (comunes a `bands-v2vt`).

### 10.1 `bands-v2` — propuesta del agente-calibracion (D-210)

Medida con las 600 etiquetas CLAUDE ([evidencia](evidencia/2026-09-25-calibracion-etiquetas.md)): en `cv2.3`, 20 de los
63 pares etiquetados que las bandas aceptaron son DIFFERENT. `BANDS_V2` (`config.py`) = `BANDS_V1` más estas guardas; lo
que una guarda detiene queda **GRAY** con motivo propio (lo decide el scorer o el juez), nunca REJECT:

| guarda (clave) | qué hace | motivo | etiquetas afectadas |
|---|---|---|---|
| `title_exact_visual_min` 0.80 + `visual_jaccard_excludes_title_core_equal` | `TITLE_EXACT` con visual ≥ 0.80; `VISUAL_JACCARD` no re-acepta pares de `title_core` igual (su Jaccard es 1) | `GRAY_TITLE_LOW_VISUAL` | 1 DIFFERENT |
| `title_exact_max_core_freq` 4 + `title_exact_generic_visual_min` 0.90 | `title_core` de más de 4 listados = título plantilla: `TITLE_EXACT` solo con visual ≥ 0.90, nunca sin visual (tampoco `TEXT_ONLY`) | `GRAY_GENERIC_TITLE` | 3 DIFFERENT, 7 VARIANT |
| `model_code_guard` | códigos de modelo distintos en el título crudo (NF9250 / NF8070): ninguna regla de texto acepta | `GRAY_MODEL_CODE` | 8 DIFFERENT |
| `same_supplier_model_code_guard` | lo mismo entre dos listados de un proveedor: arista `SAME_SUPPLIER` de peso 0 y fuera del paso de variantes (H-245) | `SAME_SUPPLIER_MODEL_CODE` | — (pares del mismo proveedor) |
| `text_only_requires_missing_image` | `TEXT_ONLY` solo si un lado no tiene foto; si las dos existen, el visual está pendiente | `GRAY_TEXT_IMAGE_PENDING` | 2 DIFFERENT, 1 UNSURE |
| `visual_title_enabled` False | `VISUAL_TITLE` apagada (5/10 en la muestra `gray`, H-242) | `GRAY_VISUAL_TITLE` | 5 DIFFERENT, 10 positivos |

- **Contexto de catálogo.** Las guardas leen `PairTable.title_core_freq`, `both_have_image` y `model_conflict`, que llena
  `bands.attach_catalog_context(pairs, catalog)` (el pipeline lo llama solo si la config lo pide, `bands.needs_context`).
  `bands.model_codes(title)` = tokens con letras y dígitos que no son cantidad, unidad, pack ni ordinal («30ml», «x3», «4K»,
  «1080p», «3en1» no cuentan). `bands-v1` no cambia (test con y sin contexto).
- **Resultado sobre las etiquetas** (sin etiquetas en el build, `ps2` fuera de fold): precisión de ACCEPT 66.7 % → 96.4 %
  [82–99], recobrado 42.1 % → 28.4 %; co-agrupación en el clúster 61.5 % → 95.7 % de precisión y 42.1 % → 23.2 % de
  recobrado; 19 de los 20 falsos ACCEPT corregidos (queda un `PHASH`, H-249). Población: ACCEPT de las reglas 11,360 →
  4,923; GRAY final 74,679 → 100,391.
- **Cómo se usa:**

  ```bash
  py manage.py build_clusters_v2 --build cv2.4-lab --judge-cache-only --rebuild --bands bands-v2 --scorer-version ps2
  py manage.py score_winners_v2 --build cv2.4-lab --pair-scores-version ps2 --rebuild
  # sin etiquetas (medir sin circularidad, H-221):
  py manage.py build_clusters_v2 --build cv2.4-lab-nl --judge-cache-only --no-labels --bands bands-v2 --scorer-version ps2 --dry-run
  ```

  Opciones nuevas: `--bands bands-v1|bands-v2` (defecto v1), `--no-labels`, `--scorer-accept` / `--scorer-reject`
  (defecto: los de la versión, `SCORER_CONFIGS`; `ps2` → `psb-v2`, ACCEPT 0.50 / REJECT 0.005, D-212).
- **Builds de laboratorio** (no publicados, `ready`): `cv2.4-lab-v1` (`bands-v1` + `ps1` + etiquetas, control) y `cv2.4-lab`
  (`bands-v2` + `ps2` + etiquetas). Comparación con `cv2.3`: [`calibracion/builds-lab.md`](evidencia/calibracion/builds-lab.md).
- **Riesgo antes de adoptarla (D-216):** apagar `VISUAL_TITLE` y las demás guardas manda ~6,400 pares aceptados a GRAY;
  con `p_same` subconfiado (H-243) los ganadores los cuentan poco y los candidatos pendientes crecen (+1,392 productos del
  universo de `cv2.3` en candidatos de `cv2.4-lab`). Recalibrar la `q` de ganadores va con la adopción.

### 10.2 `bands-v3` — propuesta del agente-bandas (D-330, D-331)

Arregla las dos reglas que la auditoría 2 encontró escondiendo o fabricando pares (H-317, D-283). Lo que cambia queda
**GRAY** (juez, etiquetas, cola de verificación; para ganadores, un duplicado pendiente con q = `p_same`), nunca ACCEPT: ninguna
regla acepta más que en `bands-v2vt`. Evidencia: [2026-09-26-bands-v3.md](evidencia/2026-09-26-bands-v3.md).

| clave (`BANDS_V3`) | valor | qué hace | motivo |
|---|---|---|---|
| `price_gap_pack_aware` | `True` | un par con cociente de precios < 0.25 y `title_core` distinto **no** es `PRICE_GAP` si tiene la misma foto y (algún título vende paquete/cantidad **o** 1/cociente ∈ `pack_price_ratio_band`) | `GRAY_PACK_PRICE` |
| `pack_visual_min` / `pack_phash_max` | 0.93 / 2 | «la misma foto»: visual ≥ 0.93 (el vecino es el mismo producto ≈ 79 % de las veces, H-311) o pHash ≤ 2; nunca con foto marcador | — |
| `pack_price_ratio_band` | [8, 12] | un cero de más o de menos en el precio | — |
| `pack_price_blocks_scorer` | `True` | el scorer no acepta un `GRAY_PACK_PRICE` (sí puede rechazarlo): no hay etiquetas en esa zona y aceptaría perfumes originales frente a réplicas (H-362) | — |
| `placeholder_photo_guard` | `["PHASH", "VISUAL_HIGH"]` | esas reglas no aceptan si una foto principal es marcador («PRODUCTO PRIVADO», «imagen no disponible», logo de tienda, tabla de medidas, cuadro en blanco) | `GRAY_PLACEHOLDER_PHOTO` |
| `placeholder_photo_blocks_scorer` | `True` | el scorer (primera feature: coseno visual) no acepta un par con foto marcador; sí puede rechazarlo | — |

- **Paquete o cantidad en el título** (`bands.pack_signal`): «x5», «x 10», «x200und», «12 unid», «3 pares», «docena», «pack»,
  «paquete», «set de», «lote de», «caja de 12 / caja x 24 / caja de sachets», «unidades», «al por mayor», «mayoreo»; no son
  paquete las medidas («30 x 40», «x 30 cm», «X 100 ML»), «caja de herramientas», «Unidad mancuerna» ni un número con cero
  delante («01 Caja Sorpresa»).
- **Foto marcador** (`image_duplicates.placeholder_main_images(small_files=False)`, que el pipeline llama si la config lo pide:
  `bands.needs_placeholders`, `data.attach_placeholder_images`; ≈ 10 s): la detección de la cola de revisión (H-150/H-152) sin la
  regla de archivo < 3 KB (marca miniaturas reales) y con nombres de archivo («privado», «no disponible», «sin imagen»; «logo» y
  «shopify» solo si el nombre no dice nada más o la foto se reutiliza en ≥ 2 listados), pHash plano, tres pHash conocidos y el
  pHash exacto en ≥ 6 productos con títulos incoherentes. No se fía del hash si la misma URL tiene otro pHash en la galería
  (hash desalineado por el loader, H-365). En `cv2.5`: 785 listados.
- **Medido:** en las 900 etiquetas CLAUDE (sin circularidad) `bands-v3` = `bands-v2vt` (80/90 = 88.9 %, recobrado 40.2 %) salvo un
  UNSURE que deja de aceptarse: 0 falsos ACCEPT nuevos; los 8 pares de paquete de la revisión de la auditoría pasan a GRAY y los
  5 DIFFERENT siguen en `PRICE_GAP`; en `cv2.5`, 601 `PRICE_GAP` → GRAY y 2,050 aristas `PHASH`/`VISUAL_HIGH` entre banners dejan
  de aceptarse (H-360…H-363).
- **Cómo se usa:** `py manage.py build_clusters_v2 --build <b> --bands bands-v3 --scorer-version ps2 --judge-cache-only
  [--dry-run]`; el resumen trae `bands_v3` (marcadores por motivo, pares con marcador, pares con señal de paquete) y
  `scorer.applied.accept_blocked`. Se recomienda junto con `score_winners_v2 --ranking ranking-v2m` ([winners-v2.md
  §12.7](winners-v2.md), D-333).

### 10.3 `bands-v4` — propuesta del agente-bandas-3 (D-380)

Corrige las dos reglas que las etiquetas al azar de `cv2.7` (lote `b06`) encontraron equivocadas: la regla de fusión
automática `VISUAL_TITLE` acierta 43/99 = 43 % (H-390) y el `PRICE_GAP` con la misma foto acierta 53/83 = 64 % (H-391).
Lo que cambia queda **GRAY** (juez, etiquetas, scorer; para ganadores, un duplicado pendiente con q = `p_same`); ninguna
regla acepta ni rechaza más que en `bands-v3` (test). Evidencia: [2026-09-26-bands-v4.md](evidencia/2026-09-26-bands-v4.md)
(sección del 27–28 de septiembre).

| clave (`BANDS_V4`) | valor | qué hace | motivo |
|---|---|---|---|
| `visual_title_enabled` | `False` | `VISUAL_TITLE` (visual en [0.783, 0.953) y MiniLM ≥ 0.867) deja de aceptar; el scorer `ps2 · psb-v2` sí puede aceptar o rechazar esos pares, y `VISUAL_JACCARD` (visual ≥ 0.783 y Jaccard ≥ 0.81) los acepta si le tocan | `GRAY_VISUAL_TITLE` |
| `price_gap_same_photo_needs_text` | `True` | un `PRICE_GAP` (cociente < 0.25, `title_core` distinto) con la misma foto (visual ≥ 0.93 o pHash ≤ 2, sin foto marcador) solo es REJECT si algún título dice combo/kit/promo o lleva «+» entre dos palabras (`bands.combo_signal`), u «original»/«originales»/«1.1»/«réplica» (`bands.replica_signal`, D-370); si no, GRAY. El rescate de paquetes de `bands-v3` (`GRAY_PACK_PRICE`) va antes y una foto marcador mantiene el REJECT | `GRAY_SAME_PHOTO_PRICE` |
| `same_photo_price_blocks_scorer` | `True` | el scorer no acepta un `GRAY_SAME_PHOTO_PRICE` (sí puede rechazarlo), como `GRAY_PACK_PRICE` | — |

- **`bands-v4pg`** (`BANDS_V4PG`, D-381): solo la parte `PRICE_GAP` (claves `price_gap_same_photo_needs_text` y
  `same_photo_price_blocks_scorer`) sobre `bands-v3`; `VISUAL_TITLE` sigue aceptando. Es la recomendada para `cv2.8`.
- **Medido** (evidencia §C–§F): con las 2,600 etiquetas, precisión del ACCEPT de las reglas 73.5 % → 91.1 %, del REJECT
  96.7 % → 98.8 %, recobrado 55 % → 38 %; en `cv2.7`, 222,322 aristas `VISUAL_TITLE` fuera y +11,688 clústeres; con el
  modelo de ganadores repetido, ≈ +2,650 candidatos (mitades de clústeres de 2 identidades con q subconfiada) frente a
  −18 con `bands-v4pg`. Por eso `VISUAL_TITLE` no se apaga todavía (D-381, D-382).
- **Por qué sin sub-regla de `VISUAL_TITLE`:** la búsqueda de una sub-regla con precisión ≥ 90 % (1,008 conjunciones de
  visual, bge-m3, vecinos mutuos, categorías, precio y Jaccard) da 75 % en validación cruzada (200 × 2 mitades): ninguna
  llega (H-402).
- **Contexto de catálogo:** `bands.attach_catalog_context` llena `PairTable.combo_signal` y `replica_signal` (una pasada de
  regex por listado); `bands.needs_context` y `needs_placeholders` son verdaderos para `bands-v4`. El resumen del build trae
  el bloque `bands_v4` (pares con combo, con réplica y GRAY iniciales de cada motivo nuevo).
- **Cómo se usa:** `py manage.py build_clusters_v2 --build <b> --bands bands-v4 --scorer-version ps2 --supplier-identity
  sg-v1 --created-before <T> [--dry-run]`. El defecto del comando sigue siendo `bands-v1`.
- **Fotos marcador por frecuencia** (`services/placeholder_frequency.py`, agente-bandas-2): herramienta de análisis, **no**
  forma parte de `bands-v4` (8/15 aciertos en la cabeza y 1/14 en la cola a ojo, H-401; D-382).

### 10.4 `bands-v5` — propuesta del agente-fusion (D-511): unión de clústeres pequeños con aceptación fuerte

Contra la sobre-partición de `cv2.8` ([2026-09-28-sobreparticion.md](evidencia/2026-09-28-sobreparticion.md)). El enlace
promedio cuenta como 0 cada arista ausente, así que un listado aceptado (VISUAL_HIGH, PHASH, etiqueta humana…) contra 1–4
miembros de un clúster de 8 no llega al corte 0.85 (4 × 0.88 / 8 = 0.44): en `cv2.8` 486,248 de los 653,555 pares ACCEPT
quedaron entre clústeres distintos, incluidas etiquetas `HUMAN_SAME` de la auditoría de recobrado (H-531).

| clave (`BANDS_V5`) | valor | qué hace |
|---|---|---|
| `attach_accepted.max_source_size` | `2` | después del enlace promedio y de las variantes del mismo proveedor, un clúster de 1–2 listados… |
| `attach_accepted.reasons` | VISUAL_HIGH, PHASH, TITLE_EXACT, SCORER_ACCEPT, JUDGE_SAME, HUMAN_SAME | …con aristas ACCEPT de esos motivos hacia un clúster **mayor**… |
| `attach_accepted.min_member_share` | `0.5` | …y al menos la mitad de sus listados con arista hacia ese clúster, se une a él (`agglomerative.attach_accepted_clusters`) |

- Elige el destino con más aristas, luego el más grande, luego la arista más pesada. Respeta vetos y el tope de 200; no
  encadena (un clúster que se mueve no recibe y uno que recibe no se mueve). `VISUAL_TITLE` queda fuera (43 %, H-390).
- Las bandas de los pares no cambian (misma clasificación que `bands-v4pg`, test); solo la partición. El resumen del build
  trae `clusters.partition.n_attached_accepted`.
- **Efecto medido sin reconstruir** (`e1_efecto_attach.py` sobre la partición y las decisiones de `cv2.8`): 9,743
  clústeres se unen (4,615 de 1 listado, 5,128 de 2); 142,465 → 132,722 clústeres PRODUCT; 9,773 clústeres con ≤ 2
  identidades pasan a ≥ 3. Solo de 1 listado (`max_source_size 1`): 4,974 uniones, 137,491 clústeres.
- **Precisión medida** (detalle ciego, docs/evidencia/2026-09-28-sobreparticion.md §5): 17 de 21 pares de la zona de
  unión eran SAME/VARIANT (81 %, IC 60–92 %; 9/10 en los estratos no usados para elegir la regla); a nivel de clúster,
  arregla 6 de los 57 clústeres partidos de la muestra (10.5 %) y elige bien el destino en 6 de 7.
- **Opciones de laboratorio medidas y apagadas** (D-512): `top_visual_accept` (GRAY_VISUAL con visual ≥ 0.93 entre los 3
  primeros vecinos visuales → ACCEPT `TOP_VISUAL`, 13/17; lee `candidate_pairs.rank_visual`, que `data.load_pair_table` carga
  ahora) y `scorer_region_accept` (umbral de ACCEPT del scorer 0.20 en GRAY_VISUAL con visual ≥ 0.90 y puesto ≤ 5, 26/47).
  Ninguna configuración con nombre las activa.
- **Cómo se usa:** `py manage.py build_clusters_v2 --build cv2.9 --bands bands-v5 --scorer-version ps2
  --supplier-identity sg-v2 --created-before <T> --pairs-build <rv2.x>`.

## 11. Identidad de proveedor (`--supplier-identity`, `sg-v1`; D-183 (4), D-221)

Detalle en [supplier-identity.md](supplier-identity.md). Con `supplier_groups` construida
(`py manage.py build_supplier_groups --version sg-v1`), el build cuenta **identidades de proveedor**: las cuentas de
Dropi del mismo negocio (mismo teléfono, misma URL de tienda o mismo nombre + persona/ciudad) son un proveedor.

- `--supplier-identity auto` (defecto): `sg-v1` si la tabla tiene filas de esa versión, si no cuentas; `none`: cuentas
  (comportamiento anterior); `sg-v1`: exigida (sin filas, el comando falla antes de registrar el build).
- Cuentan identidades: `n_suppliers` (PRODUCT y FAMILY), `n_suppliers_verified` (D-067, en identidades),
  `competition_tier`, `clusters_le2_suppliers` del resumen y la clase de prioridad del juez (`a` = toca un clúster de
  ≤ 2 identidades). `clusters_v2.n_accounts` = cuentas; `clusters_v2.supplier_identity_version` = la versión (NULL =
  cuentas).
- **No cambian**: las bandas, `same_supplier` de los pares, las aristas `SAME_SUPPLIER` y el paso de variantes (son por
  cuenta). Dos cuentas de una identidad que venden lo mismo siguen necesitando un par aceptado para quedar en el mismo
  clúster; si quedan juntas, cuentan una vez.
- Resumen del build: bloque `supplier_identity` (versión, filas, cuentas agrupadas, hora de construcción, cuentas e
  identidades del universo) y en `clusters` `clusters_fewer_identities_than_accounts` y `clusters_le2_only_by_identity`.
  La verificación SQL (`consistency`) recuenta en la misma unidad (`n_suppliers_mismatches`, `n_accounts_mismatches`).
- Medido en seco sobre `mse_dev` (10:01–10:02, `--bands bands-v2vt --scorer-version ps2 --judge-cache-only
  --no-families`, 49,725 listados): la partición es la misma con y sin identidad (45,764 clústeres); 97 clústeres
  tienen menos identidades que cuentas y 16 pasan a ≤ 2 proveedores; la cola gris de clase `a` pasa de 152,757 a
  153,013 pares ([evidencia](evidencia/2026-09-25-supplier-identity.md), H-252).

## 12. Enlace: uniones obligatorias (`--cluster cluster-v2`, propuesta D-525/D-526) y enlaces de laboratorio (D-527)

Contra la sobre-partición de `cv2.8` (D-516). Evidencia:
[2026-09-28-enlace-clustering.md](evidencia/2026-09-28-enlace-clustering.md) (re-simulación de la partición con este código
sobre las decisiones de `cv2.8`, validación cruzada con etiquetas apartadas y revisión ciega de las fusiones nuevas).

- **Por qué el enlace promedio deja ACCEPT sin unir** (H-545): de los 102,340 pares de clústeres de `cv2.8` con ≥ 1 ACCEPT
  entre ellos, 102,187 quedan separados porque la media sobre los |A|·|B| pares no llega a 0.85 (153 por veto, 0 por el tope).
  En esos |A|·|B| pares (ponderado por aristas) hay 48 % aristas, **29 % GRAY** y 8 % REJECT, que valen 0, y solo **14 %
  ausentes** (nunca recuperados). Una arista de etiqueta (0.95) o de juez (0.90) pesa más que casi todas las automáticas y
  se fusiona primero.
- **`cluster-v2` = `cluster-v1` + `must_link`** (`config.CLUSTER_V2`, `agglomerative.merge_must_links`): después del enlace
  promedio (y antes de las variantes del mismo proveedor y de la unión de `bands-v5`), los dos clústeres que contienen los
  extremos de un par obligatorio se unen, salvo que un par vetado (`HUMAN_DIFFERENT`, `JUDGE_DIFFERENT`) quede dentro o se
  pase de `max_size` (200). Pares obligatorios: `HUMAN_SAME` (etiqueta HUMAN o CLAUDE SAME/VARIANT), `HUMAN_VARIANT` (dos
  listados de un proveedor) y `JUDGE_SAME`. Van por peso (etiqueta antes que juez) y por nodo; los vetos se suman al unir,
  así que ninguna unión posterior junta un par vetado. El primer pase del build (clases del juez) ya lleva las uniones.
- **Medido** (sobre `bands-v5`): etiquetas apartadas en 4 pliegues P 0.896 → 0.904, R 0.275 → 0.324; un par al azar de
  otra identidad en las fusiones nuevas es el mismo artículo 30/38 = 79 % (dentro de los clústeres de `cv2.8`: 24/40 = 60 %);
  132,724 → 132,570 clústeres; máximo 92 → 120 listados.
- **Opciones de la clave `must_link`:** `mode` `post` (la de `cluster-v2`) o `pre` (los pares son grupos iniciales;
  `average_linkage(..., tighten_keeps_init=True)` para que el tope no los parta); `exclude_from_linkage` (la arista etiquetada
  no entra al enlace). Medidas y no adoptadas: `pre` 0.899 / 0.305; `exclude_from_linkage` añade fusiones que son el mismo
  artículo 18/30 = 60 %.
- **Enlaces de laboratorio** (clave `linkage`, `average_linkage(denominator="observed", obs_i, obs_j, min_coverage)`): la
  media sobre los pares *observados* (aristas + pares de `observed_bands`, peso 0) en vez de |A|·|B|; los pares que nunca
  pueden quedar entre dos clústeres con arista se descartan antes (`observed_pairs_in_reach`). `cluster-lab-obs` (REJECT y
  GRAY = 0, solo los ausentes fuera) apenas une más y suma cadenas; `cluster-lab-obs-r75` (GRAY desconocido, cobertura ≥ 75 %)
  une más pero sus fusiones nuevas son el mismo artículo 15/30 = 50 %. Sin `observed_bands` es el enlace simple con vetos:
  396 clústeres ≥ 51 listados (H-547). Ninguno se adopta (D-527).
- **Cómo se usa:** `py manage.py build_clusters_v2 --build cv2.9 --bands bands-v5 --cluster cluster-v2 --scorer-version ps2
  --supplier-identity sg-v2 --created-before <T> --pairs-build <rv2.x>`. El defecto del comando sigue siendo `cluster-v1`
  (los builds anteriores se reproducen). Resumen: `options.cluster_version` y `clusters.partition.must_link` (`pairs`,
  `merged`, `already_together`, `veto_blocked`, `size_blocked`); el informe imprime «uniones obligatorias (post): …».
- **Lo que no arregla:** la sobre-partición que está en la zona gris (48 % de las copias, H-532) y Ceelike (H-549: sin ACCEPT
  ni etiqueta entre sus clústeres; con sus 10 etiquetas ciegas queda en un grupo). Eso es trabajo del juez y de las
  etiquetas (D-514, D-528, D-529).
