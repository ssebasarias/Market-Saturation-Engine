# Arquitectura del pipeline v2

> **Estado:** vigente desde la noche del 2026-09-24/25 (rama `desarrollo`). Sustituye al pipeline v1
> descrito en [architecture.md](architecture.md), [data-flow.md](data-flow.md),
> [saturation-detection.md](saturation-detection.md) y [the-decider.md](the-decider.md), que se conservan
> como documentación histórica.
> **Plan maestro:** [bitacora/plan-v2.md](bitacora/plan-v2.md) · **Por qué se rehízo:**
> [auditoría del pipeline v1](evidencia/2026-09-24-auditoria-pipeline.md) (H-006…H-015).
> **Cómo ejecutarlo:** [runbook-v2.md](runbook-v2.md).

Regla de este documento: cada cifra lleva entre paréntesis el archivo de evidencia o el ID de la bitácora de
donde sale. Si una cifra no tiene fuente, no está.

---

## 1. La idea en una página

El v1 contaba **listados** de clústeres que se formaban con componentes conexas sobre un clasificador
entrenado con 111 filas circulares; la zona gris del juez nunca se resolvía y cada par indeciso terminaba como
un clúster de un listado, que la fórmula de ganador marcaba como candidato automáticamente (H-006, H-007,
H-008, H-010, H-011). El v2 parte de dos hechos medidos:

1. **El error caro es el duplicado no encontrado** (H-018): un ganador falso nace de un producto fragmentado.
   1 de cada 3 productos «únicos por título» con embedding visual tiene un gemelo visual de otro proveedor con
   coseno ≥ 0.90 (H-105, [evidencia de recuperación §8](evidencia/2026-09-25-retrieval-v2.md)).
2. **Una muestra no certifica un ganador, solo lo descarta** (H-017,
   [research 04](research/04-estadistica-de-saturacion-y-criterio-de-ganador.md)).

De ahí la cascada **recuperar → emparejar → escalar → verificar** (D-009, D-010):

| Paso | Qué hace | Dónde |
|---|---|---|
| **Recuperar** | Para cada listado vendible, juntar todo lo que *podría* ser el mismo producto de otro proveedor: kNN visual, kNN de título (MiniLM y bge-m3), `title_core` idéntico, pHash cercano. Recall primero. | `candidate_pairs` ([retrieval-v2.md](retrieval-v2.md)) |
| **Emparejar** | Bandas calibradas por par (aceptar / rechazar / zona gris) con los umbrales del estudio de similitud. | `pair_decisions` ([cluster-v2.md](cluster-v2.md)) |
| **Escalar** | La zona gris que toca candidatos a ganador va al juez LLM (`qwen3:8b`, prompt `pj-v2`). | `pair_judgments` ([pair-judge.md](pair-judge.md)) |
| **Agrupar** | Average-linkage con vetos (nunca componentes conexas) → clústeres PRODUCT; concepto y similitud de título → FAMILY. | `clusters_v2`, `cluster_membership_v2` |
| **Verificar** | Proveedores distintos activos, P(S≤2) empírico-Bayes, cota S₉₀, FDR bayesiana y estado `VERIFIED` / `PENDING` / `UNVERIFIED` / `REJECTED`. | `winners_v2` ([winners-v2.md](winners-v2.md)) |

Principios (del [plan maestro](bitacora/plan-v2.md)): recall primero para candidatos a ganador; contar
**proveedores distintos activos de listados vendibles**, nunca listados (D-035); sin componentes conexas;
dos niveles FAMILY ⊇ PRODUCT; todo umbral calibrado con datos; incertidumbre explícita en cada ganador.

---

## 2. Componentes

| Componente | Código | Comando(s) | Escribe | Documento · evidencia |
|---|---|---|---|---|
| Carga (v1; galería con `IMAGE_CDN_BASE`, H-216) | `workers/loader.py`, `workers/loader_components/` | `unified_product_winner --stage loader [--one-cycle]` | `products`, `suppliers`, `warehouses`, `product_images`, `product_stock_log` | [data-flow.md](data-flow.md) §2.2 (v1), D-184 |
| URLs de imagen | `services/image_urls.py` | biblioteca: la usan hashes, vectorizer, API v2, juez, exportaciones e informes | — | D-184, H-216, H-220 |
| Vectorizer (v1; descarga con `image_urls`) | `workers/vectorizer.py` | `unified_product_winner --stage vectorizer [--one-cycle]` | `product_embeddings` (SigLIP), `image_embeddings` (con `source_url`; re-vectoriza las filas con `stale_since`, que marcan el loader y `mark_stale_embeddings`), `product_text_embeddings` | [data-flow.md](data-flow.md) §2.3 (v1), D-550, D-551 |
| Importación del dataset | `scripts/import_droptools_dataset.sh` | `DST_DB=mse_dev bash scripts/import_droptools_dataset.sh` | tablas crudas + embeddings (no clústeres) | [salida](evidencia/2026-09-24-import-droptools.txt), D-004, D-006 |
| Higiene | `services/text_normalizer.py`, `physical_normalizer.py`, `listing_filter.py`, `saturation_metrics.py` | `normalize_products` | columnas derivadas de `products` | [hygiene.md](hygiene.md) · [evidencia](evidencia/2026-09-24-higiene.md) |
| Hashes de imagen | `services/image_hashing.py`, `image_duplicates.py` | `compute_image_hashes`, `image_duplicates_report` | `image_hashes` | [image-hashes.md](image-hashes.md) · [evidencia](evidencia/2026-09-24-image-hashes.md) |
| Embeddings de título | `services/title_embeddings.py` | `embed_titles` | `product_title_embeddings` | [retrieval-v2.md](retrieval-v2.md) §1 |
| Recuperación | `services/retrieval.py` | `build_candidate_pairs`, `enrich_candidate_pairs` | `candidate_pairs` | [retrieval-v2.md](retrieval-v2.md) · [evidencia](evidencia/2026-09-25-retrieval-v2.md) |
| Juez LLM/VLM | `services/pair_judge.py`, `services/ollama_llm.py` | biblioteca: la llaman el clusterizador y `scripts/judge_benchmark.py` | `pair_judgments` (caché) | [pair-judge.md](pair-judge.md) · [evidencia](evidencia/2026-09-24-judge-benchmark.md) |
| Concepto v2 | `services/concept_*.py` | `extract_concepts`, `canonicalize_concepts`, `propagate_concepts`, `compare_concepts` | `product_concepts`, `concepts` | [concept-v2.md](concept-v2.md) · [evidencia](evidencia/2026-09-24-concept-v2.md) |
| Clustering v2 | `services/clustering_v2/` | `build_clusters_v2` | `pair_decisions`, `clusters_v2`, `cluster_membership_v2` | [cluster-v2.md](cluster-v2.md) · [evidencia](evidencia/2026-09-25-cluster-v2.md) |
| Ganadores v2 | `services/winners_v2/` | `score_winners_v2` | `winners_v2` (+ `clusters_v2.competition_tier`) | [winners-v2.md](winners-v2.md) · [evidencia](evidencia/2026-09-25-winners-v2.md) |
| API v2 | `views/v2/` (montada en `/api/v2/`) | `runserver` | `pair_labels` (único POST) | [ui-v2.md](ui-v2.md) · [evidencia](evidencia/2026-09-25-ui-v2.md) |
| UI v2 | `frontend/src/views/v2/` | `npm run dev` | — | [ui-v2.md](ui-v2.md) |
| Build de demostración | `management/commands/seed_v2_demo.py` | `seed_v2_demo [--clear]` | filas con `build_version='demo'` | [ui-v2.md](ui-v2.md) §Build de demostración |
| Scripts de evidencia | `scripts/dataset_report.py`, `similarity_study.py`, `retrieval_report.py`, `judge_benchmark.py`, `cluster_v2_report.py`, `winners_report.py`, `concept_v2_*.py` | `py scripts/…` | solo `docs/evidencia/` | cada evidencia cita su script |

Las rutas de código son relativas a `saturation_engine/` salvo `scripts/` y `frontend/`. Los comandos se
ejecutan como `py manage.py <comando>` desde la raíz del repositorio.

Lo que **no** usa el v2: el Decider LightGBM (`decider_model_versions`), el clasificador v1
(`services/ai_classifier.py`), el árbitro v1 (`workers/clusterizer_components/ollama_arbiter.py`),
`unique_product_clusters` / `product_cluster_membership` y el `winner_scorer` v1. Siguen en el código, y la
API v1 (`/api/gold-mine/`, `/api/admin/cluster-audit/`…) sigue respondiendo, pero sus resultados no son
fiables (auditoría §8).

---

## 3. Flujo de datos

```mermaid
flowchart TD
    subgraph fuente["Fuente"]
        SCR["Scraper DropTools (dueño)<br/>RAW_DIR/*.jsonl"]
        IMP["import_droptools_dataset.sh<br/>(26k de droptools_db)"]
    end
    SCR --> LOAD["loader --one-cycle"]
    LOAD --> P[("products · suppliers<br/>product_images")]
    IMP --> P
    P --> VEC["vectorizer (SigLIP)"] --> EMB[("product_embeddings<br/>image_embeddings")]

    P --> HYG["normalize_products (h1)"] --> P
    P --> HASH["compute_image_hashes"] --> IH[("image_hashes")]
    P --> TIT["embed_titles<br/>MiniLM + bge-m3"] --> TE[("product_title_embeddings")]

    EMB --> RET["build_candidate_pairs<br/>+ enrich_candidate_pairs"]
    TE --> RET
    IH --> RET
    RET --> CP[("candidate_pairs<br/>rv2.1")]

    P --> CON["extract_concepts → canonicalize_concepts<br/>→ propagate_concepts"] --> PC[("product_concepts · concepts")]

    CP --> CLU["build_clusters_v2<br/>bandas → juez → average-linkage"]
    PL[("pair_labels<br/>(humanas)")] --> CLU
    PC --> CLU
    CLU <--> JUD["pair_judge<br/>qwen3:8b pj-v2"]
    JUD <--> PJ[("pair_judgments<br/>(caché)")]
    CLU --> PD[("pair_decisions")]
    CLU --> CV[("clusters_v2<br/>cluster_membership_v2")]

    CV --> WIN["score_winners_v2<br/>P(S≤2) · S₉₀ · FDR"]
    PD --> WIN
    PJ --> WIN
    WIN --> WV[("winners_v2")]

    WV --> API["/api/v2/"]
    CV --> API
    CP --> API
    PJ --> API
    PC --> API
    API --> UI["UI v2: Resumen · Ganadores · Familias · Revisión de pares"]
    UI -->|"POST etiqueta"| PL
```

Las etiquetas humanas cierran el ciclo: `build_clusters_v2` las lee como aristas (SAME/VARIANT ⇒ aceptar,
DIFFERENT ⇒ veto) y `score_winners_v2` las usa para verificar ganadores ([cluster-v2.md](cluster-v2.md) §2,
[winners-v2.md](winners-v2.md) §3).

---

## 4. Tablas

Las cifras de filas son las de `mse_dev` en la fecha de cada evidencia citada.

### 4.1 `products`: columnas de higiene (migración `0003_hygiene_fields`)

Las columnas crudas no se tocan; la higiene escribe columnas derivadas y versionadas (D-030).

| Columna | Qué guarda | Uso en v2 |
|---|---|---|
| `title_clean` | título NFKC, minúsculas, sin prefijos privados, SKU ni emojis; conserva modelos (`F9`, `W26`) | texto que se embebe (D-042, D-100) |
| `title_core` (índice) | `title_clean` sin cantidad, talla, color ni acentos | carril exacto y Jaccard; **no** es un veredicto (D-033, D-039) |
| `description_clean` | descripción sin HTML | prompts del juez y del concepto |
| `title_signals` (jsonb) | cantidad, combo, tallas, colores | variantes |
| `listing_kind` (índice, `db_default='PRODUCT'`) | `PRODUCT`, `SHIPPING_FEE`, `SERVICE_OR_ADJUSTMENT`, `TEST_OR_PLACEHOLDER` | solo un `PRODUCT` activo cuenta como competidor (D-034, D-035) |
| `listing_kind_reason` | regla que decidió | trazabilidad |
| `weight_kg_norm`, `volume_cm3_norm` | físico normalizado; `NULL` = sin evidencia | no se usa como señal fuerte (H-030) |
| `hygiene_version` | `h1`; `NULL` = nunca procesado | `--only-missing` |

Resultado h1: 25,904 `PRODUCT`, 29 `SHIPPING_FEE`, 17 `TEST_OR_PLACEHOLDER` y 8 `SERVICE_OR_ADJUSTMENT` de
25,958 listados ([evidencia de higiene §2](evidencia/2026-09-24-higiene.md)).

### 4.2 `image_hashes` (migración `0004_image_hashes`)

Una fila por `product_images.id`: `phash`, `dhash`, `ahash` (hex de 64 bits), `phash_int` (bigint para
XOR + popcount en SQL), tamaño, `status` (`OK` / `DOWNLOAD_ERROR` / `DECODE_ERROR`), `error`, `computed_at`.
62,120 de 63,700 imágenes con hash `OK` (97.5 %) en 47.7 min; 1,544 fallan con 403 porque la clave ya no
existe en S3 (H-080). Uso: carril pHash de la recuperación y `phash_min_hamming`, siempre sin imágenes
genéricas (D-047, D-104). Detalle: [image-hashes.md](image-hashes.md).

### 4.3 `product_title_embeddings` (migración `0008_retrieval_v2`)

1-a-1 con `products`: `emb_minilm` vector(384) y `emb_bge` vector(1024, nullable), ambos sobre `title_clean`
y L2-normalizados; `text_used`, `text_used_bge`, `model_versions`, `computed_at`. 25,958 filas con ambos
vectores ([evidencia de recuperación §1](evidencia/2026-09-25-retrieval-v2.md)). Reemplaza, para emparejar,
a `product_text_embeddings`, cuyo 64 % embebe HTML (H-032, H-041).

### 4.4 `candidate_pairs` (migración `0008_retrieval_v2`)

Un par no ordenado por fila (`pid_a < pid_b`, `CHECK` + `UNIQUE`), con todas las señales crudas: proveedores y
`same_supplier`, `visual_cos`, `visual_max_img`, `title_cos_minilm`, `title_cos_bge`, `title_core_equal`,
`token_jaccard`, `price_ratio`, `phash_min_hamming`, `lanes`, `mutual_*`, `rank_*`, `lane_ranks` y
`build_version`. `NULL` = sin evidencia, nunca 0 ni 1 (D-106).
Build `rv2.1`: **746,806 pares**, 701,545 entre proveedores y 45,261 del mismo proveedor; solo 563 de 25,904
productos (2.2 %) quedan sin candidato de otro proveedor (H-101). Detalle: [retrieval-v2.md](retrieval-v2.md) §3.

### 4.5 `pair_judgments` (migración `0005_pair_judgments`)

Caché del juez con clave única `(pid_a, pid_b, mode, model, prompt_version)` y `pid_a < pid_b`. Guarda
`relation` (SAME, VARIANT, DIFFERENT_MODEL, DIFFERENT, UNSURE), `same_product`, `confidence` (verbalizada, no
calibrada), `reasoning`, `attributes_a/b`, `evidence` (comparación, conflictos, relación cruda, señales),
`latency_s`, `output_tokens` e `input_hash` (SHA-1 del prompt: si la publicación cambia, el veredicto se
recalcula). **Los fallos nunca se cachean** (D-080). Detalle: [pair-judge.md](pair-judge.md) §5.

### 4.6 `pair_decisions` (migración `0015_pair_decisions`)

Una fila por par y build del clusterizador: `band` final y `band_initial` (antes del juez), `reason`,
`fused` (0.6·visual + 0.4·título), `no_visual`, `edge_weight`, `join_method`, `veto`, `judge_priority`
(`a` = el par toca un clúster con ≤ 2 proveedores) y los campos del veredicto aplicado (`judge_relation`,
`judge_relation_raw`, `judge_confidence`, `judge_model`, `judge_mode`, `judge_prompt_version`,
`judge_cached`). La fase de ganadores lee los pares `GRAY` que tocan un clúster para acotar su número real de
proveedores. Build `cv2.1`: 746,806 filas; entre proveedores, 11,360 `ACCEPT` (1.62 %), 159,711 `GRAY` (22.77 %)
y 530,474 `REJECT` (75.62 %), más 45,261 pares del mismo proveedor en `SAME_SUPPLIER`
([evidencia de clustering §1](evidencia/2026-09-25-cluster-v2.md), H-060). Detalle: [cluster-v2.md](cluster-v2.md) §6.

### 4.7 `product_concepts` y `concepts` (migración `0007_product_concepts`)

`product_concepts` (1-a-1 con `products`): `dominio_uso` (lista cerrada de 25), `tipo_objeto`,
`funcion_principal`, `usuario_objetivo` (enum de 7), `concepto`, `atributos_variante`, `marca_modelo`,
`es_combo`, `es_producto_vendible`, `source` (`LLM`, `PROPAGATED_TITLE`, `PROPAGATED_KNN`), `model`,
`prompt_version` (`concept-v2.4`), `raw_json` y `concept_key` (FK a `concepts`).
`concepts`: `concept_key` = `dominio|slug`, `nombre_canonico`, `n_products`, `aliases` y un `embedding` bge-m3.
La cobertura es **parcial**: 78 productos a las 02:37 y 1,780 a las 03:23 (6.9 %), con la corrida priorizada de
D-016 en curso (H-148, [evidencia docs-v2](evidencia/2026-09-25-docs-v2.md)); la corrida completa cuesta ≈ 15.1 h
de GPU dedicada con qwen3:8b (H-058). Ver también la [sección de límites del README](../README.md#qué-no-está-verificado-y-límites-conocidos). Detalle: [concept-v2.md](concept-v2.md).

### 4.8 `clusters_v2`, `cluster_membership_v2`, `winners_v2`, `pair_labels` (migraciones `0009`, `0011`, `0016`)

Contrato común definido por el orquestador (D-013) para que clusterizador, ganadores y UI trabajaran en paralelo.

| Tabla | Columnas clave | Escribe | Lee |
|---|---|---|---|
| `clusters_v2` | `level` (`PRODUCT` / `FAMILY`), `parent` (PRODUCT → FAMILY), `concept_key` (cadena, no FK), `dominio_uso`, `canonical_title`, `representative_product`, `n_listings`, `n_suppliers` (proveedores distintos activos con listados `PRODUCT`; identidades de proveedor desde `0023` si el build las usó), `n_suppliers_verified`, `n_accounts` y `supplier_identity_version` (`0023`, D-221), precios mín/mediana/máx, `coherence_mean/min`, `competition_tier`, `build_version` | `build_clusters_v2` (el tier lo actualiza `score_winners_v2`) | API, ganadores |
| `cluster_membership_v2` | `product`, `cluster`, `level`, `join_method` (`AUTO_ACCEPT`, `JUDGE_TEXT`, `JUDGE_VISION`, `TITLE_EXACT`, `PHASH`, `HUMAN`, `SINGLETON`, `PROPAGATED`, y `SAME_SUPPLIER` para variantes del mismo proveedor), `join_confidence`, `build_version` | `build_clusters_v2` | API |
| `winners_v2` | `cluster` (1-a-1), `n_suppliers`, `p_low_saturation` = P(S≤2), `s_upper90`, `margin_est` (**fracción**, D-118), `winner_score`, `breakdown` (todos los parámetros usados), `is_candidate`, `rank`, `verification_status` (`UNVERIFIED` / `PENDING` / `VERIFIED` / `REJECTED`), `verification_log`, `build_version`; desde `0024` (ranking-v2, propuesta D-230): `is_deliverable`, `winner_score_v2`, `rank_v2`, `ranking_version`, `ranking_breakdown` (nulas si el build no se ordenó con ranking-v2) | `score_winners_v2` (`--ranking ranking-v2`, `--ranking-only`) | API |
| `pair_labels` | `pid_a`, `pid_b`, `label` (`SAME`, `VARIANT`, `DIFFERENT`, `UNSURE`), `source` (`HUMAN` / `CLAUDE` / `LLM`; de confianza HUMAN > CLAUDE, D-190/D-191), `labeled_by` (por defecto `"dueño"`), `origin` (cola de revisión), `notes`, `created_at`, `updated_at` | `POST /api/v2/review/pairs/` | clusterizador, ganadores, evaluación |

`SAME` y `VARIANT` son positivos a nivel PRODUCT; `DIFFERENT` es negativo; `UNSURE` se excluye (D-115).

Notas sobre el build `cv2.1` ([evidencia de clustering §3, §8, §12](evidencia/2026-09-25-cluster-v2.md)):

- 21,464 clústeres PRODUCT (18,346 singletons; 2,583 con ≥ 2 proveedores; tamaño máximo 13 listados) y
  2,750 FAMILY; 6,866 clústeres PRODUCT tienen `parent`.
- `join_method` en `cv2.1`: SINGLETON 18,346 · AUTO_ACCEPT 4,047 · TITLE_EXACT 1,712 · SAME_SUPPLIER 1,312 ·
  PHASH 476 · JUDGE_TEXT 11. `SAME_SUPPLIER` (D-063) se añadió a las constantes de `ClusterMembershipV2` al
  fusionar la fase (`JOIN_SAME_SUPPLIER`, commit `1ae3858`); no requiere migración porque `join_method` es texto
  libre.
- `n_suppliers_verified` solo se llena si el juez miró ≥ 1 par del clúster y no queda ninguno gris que pueda
  añadir un proveedor (D-067): en `cv2.1` está puesto en 1 clúster. «No nulo» no equivale a ganador verificado;
  el estado de verificación de un ganador está en `winners_v2.verification_status`.
- `winners_v2` de `cv2.1`: una fila por clúster PRODUCT (21,464); 13,427 candidatos (`is_candidate`), con
  estados PENDING 14,619 · VERIFIED 4,346 · UNVERIFIED 2,496 · REJECTED 3 sobre todas las filas
  ([evidencia de ganadores §0](evidencia/2026-09-25-winners-v2.md), H-070). `breakdown.family` da la familia y
  sus proveedores como contexto, no como restricción ([winners-v2.md](winners-v2.md) §2).

### 4.8b `supplier_groups` (migración `0023_supplier_identity`)

Una fila por cuenta de `suppliers`: `supplier_id` (PK/FK), `group_id` (identidad = menor `supplier_id` del grupo),
`version` (`sg-v1`), `reason` (`phone` / `url` / `name_person` / `name_city` / `self`), `evidence` (JSON con el valor
normalizado que unió), `created_at`. La escribe `build_supplier_groups` (idempotente; una versión a la vez); la leen
`build_clusters_v2`, `score_winners_v2` y la API (`group_id` por listado). Reglas y límites:
[supplier-identity.md](supplier-identity.md).

### 4.9 Tablas v1 que siguen existiendo

`unique_product_clusters`, `product_cluster_membership`, `cluster_decision_logs`, `decider_model_versions`,
`winner_products_eval_pair`, `winner_products_eval_report`, `product_text_embeddings` y las de inteligencia
de mercado. El v2 no las escribe; la API v1 las sigue leyendo.

---

## 5. Versiones de build (`build_version` y equivalentes)

Cada etapa etiqueta lo que escribe para que dos corridas puedan compararse y la UI muestre una sola a la vez.

| Etapa | Etiqueta | Valor vigente | Semántica |
|---|---|---|---|
| Higiene | `products.hygiene_version` | `h1` | cambiar una regla obliga a subir `HYGIENE_VERSION` y re-ejecutar `normalize_products --only-missing` (D-030) |
| Embeddings de título | `product_title_embeddings.model_versions`, `text_used` | MiniLM + bge-m3 sobre `title_clean` | `embed_titles --only-missing` recalcula las filas cuyo `title_clean` cambió (D-108) |
| Recuperación | `candidate_pairs.build_version` | `rv2.1` | **un solo build en la tabla**: `--rebuild` hace `TRUNCATE` en la misma transacción que el `COPY` (D-107); sin `--rebuild` el comando se niega |
| Scorer por pares | `pair_scores.model_version` + procedencia `pairs_build_version`, `features_hash`, `model_sha1` | `ps1` sobre `rv2.1` | el clusterizador y ganadores avisan si leen puntuaciones de otro build de pares o sin procedencia; se re-puntúa con `score_candidate_pairs` (D-164, D-172) |
| Juez | clave de caché `(pid_a, pid_b, mode, model, prompt_version)` + `input_hash` | `pj-v1` por defecto; `pj-v2` para candidatos a ganador | no hay build: versiones de prompt distintas nunca mezclan caché (D-087, D-089, D-017); un veredicto cuyo `input_hash` (las dos publicaciones + versión + modo + modelo) ya no coincide con los listados actuales no se reutiliza, ni en el juez ni en el clusterizador (H-193, D-171) |
| Concepto | `product_concepts.prompt_version`, `model`, `source` | `concept-v2.4`, `qwen3:8b` | `--only-missing` reutiliza las fichas LLM y reemplaza las kNN (D-056) |
| Clustering | `.build_version` de `clusters_v2`, `cluster_membership_v2` y `pair_decisions`; estado en `build_registry` | `cv2.1-nj`, `cv2.1`, `cv2.2` (publicado), `demo` | **varios builds conviven**; `build_clusters_v2 --rebuild` borra solo las filas de su build y nunca `demo`, y **en cascada** las filas de `winners_v2` de ese build (hay que volver a correr `score_winners_v2`). `build_registry`: `building` → `ready` (o `failed`); `publish_build` publica uno por vez (D-170) |
| Identidad de proveedor | `supplier_groups.version`; `clusters_v2.supplier_identity_version` | `sg-v1` | una versión materializada a la vez; `build_supplier_groups` antes de cada build; el build guarda con qué versión contó y `score_winners_v2` la reutiliza (D-220, D-221) |
| Ganadores | `winners_v2.build_version`; config `WINNERS_V1` | `wv2.1` | la API filtra ganadores por el build **de su clúster**, no por el suyo (D-117) |
| API | `?build=` | el build **publicado** (`publish_build`, D-170); sin él, el `ready` más reciente con ganadores | nunca un build `building` o `failed` (H-135); reconstruir otro build ya no cambia lo que muestra la UI (H-149). El demo solo se muestra si no hay otro build. Reemplaza la regla «el más reciente» de D-111 |

La publicación de builds de clústeres es explícita y atómica desde `fix/hardening-1` (D-125 implementada como
D-170; [evidencia](evidencia/2026-09-25-hardening-1.md)). Sigue abierta la otra mitad de H-135: un `--rebuild` de
`candidate_pairs` bloquea las lecturas de la API durante el `COPY` (≈ 13 s); no abra la cola de revisión durante
ese paso.

---

## 6. Cadena de migraciones

Las fases se desarrollaron en paralelo, cada una en su rama y con migraciones que dependían solo de la base
común; el orquestador añadió **migraciones de fusión** (sin operaciones) al integrar cada rama en `desarrollo`.

| Migración | Depende de | Qué hace | Rama |
|---|---|---|---|
| `0001_enable_pgvector` | — | extensión `vector` | base |
| `0002_initial` | 0001 | esquema v1 completo | base |
| `0003_hygiene_fields` | 0002 | columnas de higiene en `products` | `feat/data-hygiene` |
| `0004_image_hashes` | 0002 | `image_hashes` | `feat/image-hashes` |
| `0005_pair_judgments` | 0002 | `pair_judgments` | `feat/pair-judge` |
| `0006` | — | **no existe**: el agente de concepto la dejó reservada para una fusión (D-059) y ninguna fusión usó ese número (H-141) | — |
| `0007_product_concepts` | 0002 | `product_concepts`, `concepts` | `feat/concept-v2` |
| `0008_retrieval_v2` | 0003 | `product_title_embeddings`, `candidate_pairs` | `feat/retrieval-v2` |
| `0009_clusters_v2` | 0003 | `clusters_v2`, `cluster_membership_v2`, `winners_v2`, `pair_labels` (D-013) | orquestador |
| `0010_merge_0004_0009` | 0004, 0009 | fusión | orquestador |
| `0011_pair_label_origin` | 0010 | `pair_labels.origin` y `updated_at` | orquestador |
| `0012_merge_0008_0011` | 0008, 0011 | fusión | orquestador |
| `0013_merge_0005_0012` | 0005, 0012 | fusión | orquestador |
| `0014_merge_0007_0013` | 0007, 0013 | fusión | orquestador |
| `0015_pair_decisions` | 0014 | `pair_decisions` | `feat/cluster-v2` |
| `0016_review_backfill_label_origin` | 0014 | solo datos: copia la cola `[origen=…]` de `notes` a `pair_labels.origin` (idempotente). En la revisión se llamaba `0014_review_backfill_label_origin`; se renumeró al fusionar (H-141) | `fix/review-1` |
| `0017_merge_0015_0016` | 0015, 0016 | fusión | `feat/cluster-v2` |
| `0018_pair_scores` | 0017 | `pair_scores` (scorer por pares ps1) | `feat/pair-scorer-v2` |
| `0019_review_indexes` | 0017 | índices parciales de la cola `winners` (`CREATE INDEX CONCURRENTLY`, no atómica) | `fix/ui-v2-defects` |
| `0020_merge_0018_0019` | 0018, 0019 | fusión | orquestador |
| `0021_pair_decisions_scorer` | 0020 | `pair_decisions.band_source`, `p_same`, `scorer_version` (D-147) | `feat/cluster-scorer-integration` |
| `0022_hardening` | 0021 | `build_registry` (registra los builds existentes y publica el que mostraba la API); `pair_scores.pairs_build_version`, `features_hash`, `model_sha1` (rellena `pairs_build_version` donde es demostrable); `pair_judgments.input_hash` nullable y reescrito con la definición `ih2` (D-170…D-172) | `fix/hardening-1` |
| `0023_supplier_identity` | 0022 | `supplier_groups` (identidad de proveedor por cuenta, `sg-v1`; la llena `build_supplier_groups`) y `clusters_v2.n_accounts`, `supplier_identity_version` (nullable, sin reescribir la tabla; `lock_timeout` 15 s) (D-220, D-221) | `feat/supplier-identity` |
| `0024_winner_ranking_v2` | 0023 | `winners_v2.is_deliverable`, `winner_score_v2`, `rank_v2`, `ranking_version`, `ranking_breakdown` (nullable, sin reescribir la tabla; `lock_timeout` 15 s) e índice parcial `(build_version, rank_v2) WHERE is_deliverable` (D-230) | `feat/ranking-v2` |

```mermaid
flowchart LR
    m1[0001] --> m2[0002]
    m2 --> m3[0003]
    m2 --> m4[0004]
    m2 --> m5[0005]
    m2 --> m7[0007]
    m3 --> m8[0008]
    m3 --> m9[0009]
    m4 --> m10[0010 fusión]
    m9 --> m10
    m10 --> m11[0011]
    m8 --> m12[0012 fusión]
    m11 --> m12
    m5 --> m13[0013 fusión]
    m12 --> m13
    m7 --> m14[0014 fusión]
    m13 --> m14
    m14 --> m15[0015]
    m14 --> m16[0016]
    m15 --> m17[0017 fusión]
    m16 --> m17
    m17 --> m18[0018]
    m17 --> m19[0019]
    m18 --> m20[0020 fusión]
    m19 --> m20
    m20 --> m21[0021]
    m21 --> m22[0022]
    m22 --> m23[0023]
    m23 --> m24[0024]
```

Reglas para quien añada una migración (ver también [bitacora/README.md](bitacora/README.md#cómo-continuar)):

1. Una rama nueva parte de `desarrollo` y numera **después** de la última hoja (hoy `0023`, al fusionar
   `feat/supplier-identity`; `0024` al fusionar `feat/ranking-v2`).
2. Si dos ramas crean el mismo número o dos hojas, la que se fusiona segunda se renumera, o se añade una
   `NNNN_merge_A_B` sin operaciones (`py manage.py makemigrations --merge`).
3. En `mse_dev` hubo secuencias desincronizadas tras la importación (`django_migrations_id_seq`,
   `product_images_id_seq`, H-087): si `migrate` falla con `duplicate key … id=1`, ver el
   [runbook](runbook-v2.md#6-problemas-conocidos).
4. `py -m pytest -q` crea su propia BD de pruebas por checkout (`test_mse_<hash>`, D-121), así que dos
   worktrees pueden correr tests a la vez.

---

## 7. Cómo se re-ejecuta cada etapa

| Etapa | Comando incremental | Comando completo | ¿Idempotente? | Invalida aguas abajo |
|---|---|---|---|---|
| Carga | `unified_product_winner --stage loader --one-cycle` | — | upsert por `product_id` | todo lo demás (productos nuevos) |
| Higiene | `normalize_products --only-missing` | `normalize_products` | sí (D-030) | embeddings de título si cambia `title_clean` |
| Hashes | `compute_image_hashes --only-missing` (`--retry-errors`) | `compute_image_hashes` | sí (upsert) | carril pHash, `phash_min_hamming` |
| Embeddings de título | `embed_titles --only-missing` | `embed_titles` | sí | `candidate_pairs` |
| Recuperación | — (siempre completa) | `build_candidate_pairs --rebuild` | sí (mismo build) | `pair_decisions`, clústeres, ganadores |
| Enriquecimiento | `enrich_candidate_pairs` (solo `NULL`) | `enrich_candidate_pairs --all` | sí; verifica la identidad del par (D-120) | — |
| Concepto | `extract_concepts --only-missing --max-minutes N` | — | sí, reanudable | canonización, propagación, FAMILY |
| Canonización | `canonicalize_concepts` | ídem (`--prune`) | sí (H-056) | `concept_key` de las FAMILY |
| Propagación | `propagate_concepts` | `propagate_concepts --replace-knn` | sí | FAMILY |
| Clustering | `build_clusters_v2 --build <v> --judge-cache-only --rebuild` (sin GPU) | `build_clusters_v2 --build <v> [--rebuild]` | sí dentro de un build | ganadores de ese build (se borran en cascada) |
| Ganadores | — | `score_winners_v2 --build <v> [--rebuild]` | sí | UI |

Orden completo y tiempos medidos: [runbook-v2.md](runbook-v2.md).

---

## 8. Modelos locales y uso de la GPU

Hay **una** GPU (RTX 4060 Laptop, 8 GB) servida por Ollama; solo cabe un modelo grande a la vez (H-054, H-098).

| Modelo | Rol en v2 | Medición | Decisión |
|---|---|---|---|
| SigLIP so400m-patch14-384 | embedding visual (1152-d) de `product_embeddings` / `image_embeddings`, importado de DropTools | 19,407 productos con embedding visual (H-036) | se mantiene; es la señal principal (AUC 0.975, H-043) |
| paraphrase-multilingual-MiniLM-L12-v2 | embedding de título (CPU) | 25,958 títulos en 77.1 s en CPU ([recuperación §0](evidencia/2026-09-25-retrieval-v2.md)) | carril de título (D-100) |
| bge-m3 (Ollama) | embedding de título; canonización y propagación de conceptos | 29.9 textos/s con la GPU compartida (H-100) | carril de título a 0.65 (D-103) |
| **qwen3:8b** (`think=false`) | **único juez de la zona gris** (texto); extractor de concepto por defecto | juez: 13.35 s de cómputo por par, 3.71 GPU·h por 1,000 pares (H-096); en el build `cv2.1`, 235 pares en 45 min (11.53 s de reloj por par, H-067); concepto: 1,645 productos/h (H-052) | D-015 y D-017 (juez con `pj-v2` sobre candidatos a ganador); D-055 (concepto) |
| gemma3:4b | extracción de concepto rápida, si hay que cubrir todo en una noche | 3,216 productos/h (H-052); como juez acepta el 65 % de los negativos duros (H-091) | **nunca decide un match** (D-015, D-081) |
| qwen2.5vl:7b | juez con imágenes (opcional, `--vision`) | 16.72 s por par, 4.64 GPU·h por 1,000 pares; no aportó discriminación con `pj-v1` en 39 pares (H-097) | desactivado por defecto (D-015) |
| llama3.1:8b | — | JSON pobre en la prueba ([plan maestro](bitacora/plan-v2.md) §Presupuesto) | descartado (D-011) |

El reparto original de D-011 (gemma3:4b para el concepto masivo) lo modificó D-055: qwen3:8b une mejor las
variantes y acierta más dominios. D-015 retiró a gemma3:4b del rol de juez.

Reglas de convivencia en la GPU (H-054, H-098, D-086, D-016):

- el mismo `num_ctx = 6144` en juez y extractor, para no forzar recargas;
- agrupar trabajos por modelo, nunca intercalarlos; `extract_concepts --unload-others` descarga los demás;
- si un cambio de modelo se bloquea, descargar el modelo ocioso con `keep_alive: 0`
  ([runbook §6](runbook-v2.md#6-problemas-conocidos));
- orden de prioridad (D-016): medición de `pj-v2` → juez sobre pares que tocan clústeres con ≤ 2
  proveedores → concepto priorizado sobre candidatos a ganador → canonización y propagación.

---

## 9. Qué se probó y dónde está la evidencia

| Fase | Evidencia principal | Tests |
|---|---|---|
| Higiene | [2026-09-24-higiene.md](evidencia/2026-09-24-higiene.md), [reporte del dataset](evidencia/2026-09-24-dataset-report.md) | `tests/test_text_normalizer.py`, `test_physical_normalizer.py`, `test_listing_filter.py`, `test_saturation_metrics.py`, `test_hygiene_fields.py`, `test_normalize_products_command.py` |
| Estudio de similitud | [2026-09-24-similarity-study.md](evidencia/2026-09-24-similarity-study.md) | `tests/test_similarity_study_cache.py` |
| Hashes | [2026-09-24-image-hashes.md](evidencia/2026-09-24-image-hashes.md) | `tests/hashes/` (hashing, descargador, duplicados, comando) |
| Recuperación | [2026-09-25-retrieval-v2.md](evidencia/2026-09-25-retrieval-v2.md) | `tests/test_retrieval.py`, `tests/test_retrieval_db.py` |
| Juez | [2026-09-24-judge-benchmark.md](evidencia/2026-09-24-judge-benchmark.md) | `tests/test_ollama_llm.py`, `test_pair_judge.py` |
| Concepto | [2026-09-24-concept-v2.md](evidencia/2026-09-24-concept-v2.md) | `tests/concept/` |
| Clustering | [2026-09-25-cluster-v2.md](evidencia/2026-09-25-cluster-v2.md) | `tests/test_cluster_v2_*.py` (bandas, árbitro, aglomerativo, familias, BD) |
| Ganadores | [2026-09-25-winners-v2.md](evidencia/2026-09-25-winners-v2.md) | `tests/test_winners_v2_*.py` |
| API/UI | [2026-09-25-ui-v2.md](evidencia/2026-09-25-ui-v2.md) | `tests/test_api_v2.py` |
| Revisión de código | [2026-09-25-code-review-1.md](evidencia/2026-09-25-code-review-1.md) (458 tests en verde tras la revisión; 703 en la rama de ganadores tras fusionar `desarrollo`, [cronología](bitacora/cronologia.md) 03:00) | varios |
