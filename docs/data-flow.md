# Data Flow — The Journey of One Product

> **Documento del pipeline v1 (histórico).** El pipeline vigente es v2: ver [architecture-v2.md](architecture-v2.md). El contenido original en inglés se conserva sin cambios debajo de la sección «Qué cambió en v2 y por qué».

## Qué cambió en v2 y por qué

El recorrido de un producto que describe esta página ya no es el vigente. La [auditoría del pipeline
v1](evidencia/2026-09-24-auditoria-pipeline.md) encontró que, en ese recorrido, un par que el Decider no sabía decidir terminaba como un clúster de un
listado y la fórmula de ganador lo marcaba como candidato (H-006, H-007), y que los competidores se contaban por
listados (H-011). En el v2 un producto recorre:

1. **Carga** (igual que en el v1) y **vectorizer** (SigLIP, igual que en el v1).
2. **Higiene** (`normalize_products`): `title_clean`, `title_core`, `listing_kind`, físico normalizado ([hygiene.md](hygiene.md)).
3. **Hashes de imagen** (`compute_image_hashes` → `image_hashes`) y **embeddings de título** (`embed_titles` →
   `product_title_embeddings`) ([image-hashes.md](image-hashes.md), [retrieval-v2.md](retrieval-v2.md)).
4. **Pares candidatos** (`build_candidate_pairs` → `candidate_pairs`) con todas las señales por par.
5. **Clustering v2** (`build_clusters_v2` → `pair_decisions`, `clusters_v2`, `cluster_membership_v2`), con el
   juez LLM en la zona gris ([cluster-v2.md](cluster-v2.md), [pair-judge.md](pair-judge.md)).
6. **Ganadores v2** (`score_winners_v2` → `winners_v2`): proveedores distintos, P(S≤2), estado de verificación
   ([winners-v2.md](winners-v2.md)).
7. **API v2** (`/api/v2/`) y **UI v2** (`/v2/ganadores`, `/v2/familias`, `/v2/revision`) ([ui-v2.md](ui-v2.md)).

Diagrama y tablas: [architecture-v2.md](architecture-v2.md) §3–§4.

---

This document follows a **single product record** from the moment it is ingested
until it surfaces as a ranked "winner" on the Gold Mine dashboard. For every
step it names the **file(s)** that do the work and the **database table(s)** the
data lands in.

The engine is a staged pipeline. Each stage is an independent process; they
share state only through PostgreSQL (with the `pgvector` extension) and are
coordinated by a single heavy-pipeline lock. The orchestrator entry point is
`saturation_engine/management/commands/unified_product_winner.py`, which runs one
stage at a time via `--stage`:

```
python manage.py unified_product_winner --stage <loader|vectorizer|classifier|clusterizer|winner_scorer|market_scorer>
```

The stage map (`STAGE_MAP` in that command) is the canonical list of worker
stages and the modules behind them. Stages are lazily imported so a light stage
(the loader) never pulls in the heavy ML dependencies (`torch`, `transformers`).

---

## Table of contents

1. [The journey of one product](#1-the-journey-of-one-product)
2. [Stage by stage](#2-stage-by-stage)
3. [How the data lives in the database](#3-how-the-data-lives-in-the-database)
4. [How the API serves it](#4-how-the-api-serves-it)
5. [A per-file map](#5-a-per-file-map)

---

## 1. The journey of one product

Imagine one listing — *"Bluetooth sleep mask"*, offered by supplier *Acme
Imports* — entering the system. Here is its complete journey.

```mermaid
flowchart TD
    A[Raw record<br/>JSON dict] -->|ingestion| B[Loaded row<br/>products + suppliers]
    B -->|vectorizer visual| C[Visual embeddings<br/>image + product centroid]
    B -->|vectorizer text| D[Text embedding<br/>384-d MiniLM]
    C --> E[Taxonomy concept<br/>products.taxonomy_concept]
    D --> E
    E -->|blocking_engine| F[Candidate pairs<br/>pgvector KNN + buckets]
    F -->|feature_builder + Decider| G[Pairwise decision<br/>MATCH / NO_MATCH / gray zone]
    G -->|cluster_builder| H[Cluster membership<br/>unique_product_clusters]
    H -->|winner_scorer| I[Winner score<br/>saturation + margin]
    I -->|market_scorer| J[Market opportunity<br/>trend + ads - saturation]
    J -->|API| K[Gold Mine card<br/>ranked opportunity]
```

**Step 1 — Raw record → ingestion.**
The product begins life as a plain dict produced by a `MarketplaceDataSource`
(`saturation_engine/ingestion/base.py`). The contract is only the record
*shape* — `id`, `title`, `price`, `supplier{}`, `gallery[]`, physical dimensions,
etc. — not the transport. The reference implementation,
`SampleDataSource` (`ingestion/sample_source.py`), replays a synthetic catalog
from JSONL on disk so the whole pipeline can run with no live marketplace.
*Touches: no DB yet — emits dicts.*

**Step 2 — Raw record → loaded row.**
The `loader` stage (`workers/loader.py`) validates the record, de-duplicates by
`(product_id, supplier_id)`, and upserts it. Before admitting a record it asks
the **saturation filter** (`loader_components/saturation_filter.py`, backed by
read-only DB lookups in `loader_components/db_intel.py`) whether the product
belongs to an already-saturated cluster, comes from a mass supplier, or was seen
too recently.
*Touches: `products`, `suppliers`, `warehouses`, `product_stock_log`,
`product_images`.*

**Step 3 — Loaded row → visual embeddings.**
The `vectorizer` stage (`workers/vectorizer.py`) finds products without
embeddings, selects up to 3 gallery images
(`vectorizer_components/image_selector.py`), downloads them asynchronously
(`image_downloader.py`), and runs them through the **SigLIP** vision tower
(`model_loader.py` + `embedding_generator.py`) to produce 1152-d L2-normalized
vectors. A per-product **centroid** is the L2-normalized mean of its image
vectors (`centroid_calculator.py`).
*Touches: `image_embeddings` (one row per image),
`product_embeddings` (one centroid row per product).*

**Step 4 — Loaded row → text embedding.**
In the same stage, an independent CPU text pass
(`vectorizer_components/text_pass.py`) concatenates title + description +
attributes and encodes them with the **MiniLM-L12 multilingual** model
(`services/ai_utils.py`) into a 384-d vector.
*Touches: `product_text_embeddings`.*

**Step 5 — Embeddings → taxonomy concept.**
The `classifier` stage (`workers/classifier.py`) gives the product a human
concept label such as *"Sleep mask"*. It first looks at the product's 20 nearest
visual neighbors (pgvector KNN on the centroid); if they agree strongly it copies
the consensus concept, otherwise it asks a local LLM
(`services/ai_classifier.py`, Ollama / Llama 3.2) to classify the term.
*Touches: `products.taxonomy_concept`, `products.taxonomy_industry`,
`products.taxonomy_level`.*

**Step 6 — Concept + embeddings → candidate pairs.**
The `clusterizer` stage (`workers/clusterizer.py`) now needs to know which *other*
products are the same physical SKU. It does **not** compare against everything —
that would be O(n²). Instead the **blocking engine**
(`clusterizer_components/blocking_engine.py`) cheaply gathers a small candidate
set per product from several "lanes": visual KNN, text KNN, exact bar/external
code, similar physical weight, and same taxonomy bucket.
*Touches (read): `product_embeddings`, `product_text_embeddings`, `products`.*

**Step 7 — Candidate pairs → pairwise Decider decision.**
For each `(product, candidate)` pair, `services/feature_builder.py` computes a
fixed vector of **22 features** (visual cosine, text cosine, title similarity,
weight/volume/price ratios, code matches, shared warehouses, etc.). The
**Decider** — a trained LightGBM model loaded by `services/decider_predictor.py`
from the active row of `decider_model_versions` — returns a match probability.
High probability → `MATCH`, low → `NO_MATCH`, and the uncertain **gray zone** is
sent to a local LLM tie-breaker (`clusterizer_components/ollama_arbiter.py`).
*Touches: `decider_model_versions` (read active model);
`cluster_decision_logs` and `ai_feedback` (audit trail).*

**Step 8 — Decisions → cluster membership.**
All the `MATCH` pairs are edges in a graph. The **cluster builder**
(`clusterizer_components/cluster_builder.py`) runs connected-components over them
(SciPy, with a pure-Python union-find fallback), so transitive matches
(`A≈B, B≈C ⇒ A≈C`) collapse into one cluster representing one real SKU.
*Touches: `unique_product_clusters` (one row per SKU identity),
`product_cluster_membership` (one row per product).*

**Step 9 — Cluster → winner score.**
The `winner_scorer` stage (`workers/winner_scorer.py`) scores each cluster on the
two internal signals it can compute from its own data: **saturation** (how many
competitors are in the cluster) and **margin** (suggested vs. sale price). The
score is `0.70 * saturation + 0.30 * margin`.
*Touches: `unique_product_clusters.winner_score`, `.winner_score_breakdown`,
`.is_candidate`, `.winner_score_updated_at`.*

**Step 10 — Winner score → market opportunity.**
The `market_scorer` stage (`workers/market_scorer.py`,
logic in `services/market_opportunity.py`) blends the winner score with
**external demand signals** — search-trend score, competitor ad activity,
external saturation — and flags clusters whose competition is *growing*.
*Touches: `unique_product_clusters.market_opportunity_score`,
`.market_opportunity_breakdown`, `.is_market_validated`;
appends a snapshot to `market_intelligence_logs`.*

**Step 11 — Market opportunity → Gold Mine card.**
Finally the DRF API serves the cluster. `views/client_safe.py`
(`GoldMineClientView`) returns the ranked, candidate-filtered clusters — title,
price, image, competitor count, winner score, market opportunity — as the
client-facing "Gold Mine" feed. `services/gold_mine_service.py` provides the
filtering and distribution stats behind it.
*Touches (read): `unique_product_clusters`, `products`, `suppliers`.*

At this point our sleep mask has traveled from an anonymous JSON line to a
ranked, explainable opportunity card.

---

## 2. Stage by stage

Each subsection lists **reads → computes → writes**, the **key files**, and
**why** the stage exists.

### 2.1 Ingestion (upstream of the orchestrator)

- **Reads:** an external source — file, HTTP API, or live browser session.
- **Computes:** nothing; it only normalizes records to the contract shape.
- **Writes:** JSONL records (no DB).
- **Files:** `ingestion/base.py` (the `MarketplaceDataSource` ABC and the
  `ProductRecord` shape), `ingestion/sample_source.py` (the synthetic replay
  source shipped with the repo).
- **Why:** decouples the pipeline from any specific marketplace. Anything that
  can emit the record shape can feed the engine, which keeps the public repo
  runnable on synthetic data and makes the real source swappable.

### 2.2 Loader

- **Reads:** JSONL product records; read-only DB lookups for the saturation
  filter (cluster size, supplier size, recency).
- **Computes:** validation (must have an id and a title/image), in-batch
  de-duplication by `(product_id, supplier_id)`, image-URL resolution, and the
  skip/keep decision from the saturation filter.
- **Writes:** `products`, `suppliers`, `warehouses`, `product_stock_log`
  (append-only stock history), `product_images` (one row per gallery image).
- **Files:** `workers/loader.py`, `loader_components/saturation_filter.py`
  (`LoaderSaturationFilter`), `loader_components/db_intel.py` (`LoaderIntel`,
  cached read-only queries).
- **Why:** turns a stream of dicts into normalized, queryable rows, and avoids
  wasting downstream GPU/LLM budget on products already known to be saturated or
  redundant.

### 2.3 Vectorizer

- **Reads:** `products` left-joined against `product_embeddings` to find pending
  work; `product_images` for the gallery URLs.
- **Computes:**
  - **Visual:** select ≤3 spatially-spread images → async-download → SigLIP
    1152-d L2-normalized embedding per image → L2-normalized centroid per
    product.
  - **Text (independent CPU pass):** title + description + attributes →
    MiniLM-L12 multilingual 384-d embedding.
- **Writes:** `image_embeddings` (per image), `product_embeddings` (centroid +
  `images_used`), `product_text_embeddings` (text vector + `text_source`).
- **Files:** `workers/vectorizer.py` and `vectorizer_components/` —
  `model_loader.py` (loads SigLIP once, fp16/`torch.compile` when a GPU is
  present), `image_selector.py` (picks ≤3 images, always including first and
  last), `image_downloader.py` (async `aiohttp`, drops images < 200px),
  `embedding_generator.py` (batched GPU inference, L2-normalizes output),
  `centroid_calculator.py` (mean + re-normalize), `embedding_writer.py`
  (`ON CONFLICT … DO UPDATE` upserts via `psycopg2` + pgvector),
  `text_pass.py` (the CPU text pipeline).
- **Why:** embeddings are the substrate for everything semantic downstream —
  near-neighbor search, clustering candidate generation, and the Decider's
  visual/text similarity features. Two separate towers (visual 1152-d, text
  384-d) live in two separate tables so each can evolve without a destructive
  migration of the other.

### 2.4 Classifier

- **Reads:** `products` (rows with `taxonomy_concept IS NULL`),
  `product_embeddings` (for KNN), `product_categories` (source categories).
- **Computes:** the 20 nearest visual neighbors via pgvector cosine distance,
  then a **consensus** — if a dominant concept appears in ≥80% of highly-similar
  neighbors (similarity > 0.88), it is adopted directly. Otherwise it calls the
  local Ollama LLM to classify the term and return a standardized concept name,
  industry, and level.
- **Writes:** `products.taxonomy_concept`, `.taxonomy_industry`,
  `.taxonomy_level`.
- **Files:** `workers/classifier.py`, `services/ai_classifier.py`
  (`TaxonomistAI`, consensus + Ollama fallback), `services/ai_utils.py`
  (embedding helpers shared with the vectorizer).
- **Why:** a human-readable concept gives the clusterizer cheap, high-recall
  "concept buckets" and gives the Gold Mine UI a label to display. Using neighbor
  consensus first keeps the LLM call count (and cost) low.

### 2.5 Clusterizer (deduplication)

This stage has two selectable pipelines behind the `CLUSTERIZER_USE_DECIDER`
feature flag. The legacy path uses a linear visual/text formula within concept
buckets; the new path is the Decider pipeline described here.

```mermaid
flowchart LR
    T[Target product] --> BE[Blocking engine<br/>multi-lane recall]
    BE --> FB[feature_builder<br/>22 features per pair]
    FB --> DP[Decider<br/>LightGBM predict_proba]
    DP -->|p ≥ 0.85| M[MATCH]
    DP -->|p ≤ 0.30| N[NO_MATCH]
    DP -->|gray zone| OA[Ollama arbiter<br/>LLM tie-break]
    OA --> M
    M --> CB[cluster_builder<br/>connected components]
    CB --> UPC[(unique_product_clusters<br/>+ membership)]
```

- **Reads:** `products`, `product_embeddings`, `product_text_embeddings`,
  `product_categories`, `product_cluster_membership` (to skip already-clustered
  products); `concept_weights` (legacy path only); `decider_model_versions`
  (active model).
- **Computes:**
  1. **Blocking** — `blocking_engine.py` (`BlockingEngine.get_candidates`) builds
     a candidate set per product from several lanes: visual KNN (top-30), text
     KNN (top-30), exact bar/external code, physical-weight band, and concept /
     industry buckets. Lanes are union-ed and hard-capped (≈200).
  2. **Featurization** — `feature_builder.py` (`compute_features`) produces the
     22-feature dict for each `(target, candidate)` pair.
  3. **Decision** — `decider_predictor.py` (`DeciderPredictor.predict_proba`)
     returns `p ∈ [0,1]`. `p ≥ match_threshold (0.85)` → `MATCH`;
     `p ≤ no_match_threshold (0.30)` → `NO_MATCH`; the gray zone goes to
     `ollama_arbiter.py` (`OllamaArbiter.decide`) for an LLM verdict.
  4. **Clustering** — `cluster_builder.py` (`ClusterBuilder.build_clusters`) runs
     connected-components (SciPy `connected_components`, union-find fallback) over
     the `MATCH` edges so transitive matches form a single cluster.
- **Writes:** `unique_product_clusters` (one row per SKU identity, with
  `representative_product`, `total_competitors`, `average_price`,
  `saturation_score`), `product_cluster_membership` (one row per product, with
  `match_confidence`, `match_method`), `cluster_decision_logs` (full pair audit),
  `ai_feedback` (LLM verdicts in the gray zone).
- **Why:** the same physical product is listed many times by different
  suppliers. Collapsing those listings into one cluster is what makes
  "competition count" and "saturation" meaningful. Blocking keeps it tractable;
  the Decider replaces a brittle hand-tuned formula with a learned model;
  connected components — not community detection like Louvain — is the correct
  algorithm because each cluster must be exactly one entity identity.

### 2.6 Winner scorer

- **Reads:** `unique_product_clusters` and their prefetched members
  (`product_cluster_membership` → `products`).
- **Computes:** `saturation_score = 1 - min(total_competitors / SAT_REF, 1)`,
  `margin_score = min(avg_margin / MARGIN_REF, 1)`, and
  `winner_score = 0.70 * saturation_score + 0.30 * margin_score`.
  `is_candidate` is set when the score clears a threshold (default 0.55).
- **Writes:** `unique_product_clusters.winner_score`, `.winner_score_breakdown`
  (the full component dict for transparency), `.is_candidate`,
  `.winner_score_updated_at`.
- **Files:** `workers/winner_scorer.py` (pure `compute_winner_score` + a batched
  `run_cycle` that only re-scores stale clusters).
- **Why:** a single, auditable, cheap-to-recompute internal score. Low
  competition + healthy margin is the core "untapped opportunity" thesis, and the
  stored breakdown makes every score explainable.

### 2.7 Market scorer

- **Reads:** `unique_product_clusters` (the `winner_score`), plus the latest
  external signals from `market_intelligence_logs` (trend score, historical
  competitor counts) and `market_analysis_reports` (competitor ad activity,
  external saturation).
- **Computes:** normalizes each signal to `[0,1]`, then
  `external_demand = clamp(0.55*trend + 0.30*ads - 0.25*saturation)` and
  `market_opportunity_score = 0.60*winner_score + 0.40*external_demand`. It also
  compares the current competitor count to a historical window to raise a
  *saturation-growing* flag.
- **Writes:** `unique_product_clusters.market_opportunity_score`,
  `.market_opportunity_breakdown`, `.is_market_validated`,
  `.market_opportunity_updated_at`; appends a competitor-count snapshot to
  `market_intelligence_logs`.
- **Files:** `workers/market_scorer.py`, `services/market_opportunity.py`
  (the pure formula engine and signal-gathering helpers).
- **Why:** internal data answers "is this saturated and profitable?"; external
  signals answer "does the market actually want it, right now?". Blending both,
  and tracking competition growth over time, distinguishes a genuine opportunity
  from a crowded race.

---

## 3. How the data lives in the database

The schema is PostgreSQL with the `pgvector` extension (enabled in migration
`0001_enable_pgvector.py`). Vector columns use `pgvector.django.VectorField`,
declared centrally in `models/base.py`: the **visual** width is
`EMBED_DIM = 1152` (SigLIP), and the **text** width is `384` (MiniLM, declared
inline where used). Cosine similarity is computed with the pgvector `<=>`
operator.

### Core product tables

| Table | Model · file | Purpose & notable columns |
|---|---|---|
| `products` | `Product` · `models/product.py` | One row per listing, PK `product_id`, FK `supplier`. Holds title/description/prices, physical dims (`weight`, `length`, `width`, `height`), `taxonomy_concept/industry/level`, and raw payload in `raw_data` (JSONB). Indexed on margin and on supplier. |
| `suppliers` | `Supplier` · `models/warehouse.py` | The seller. Enriched fields (`products_count`, `cities`, `categories`, reputation) feed the saturation heuristics. |
| `warehouses` | `Warehouse` · `models/warehouse.py` | Stock locations referenced by stock logs. |
| `product_images` | `ProductImage` · `models/product.py` | One row per gallery image (`url`, `position`, `is_main`). Lets the vectorizer embed every image, not just the thumbnail. |
| `product_stock_log` | `ProductStockLog` · `models/product.py` | Append-only stock snapshots per warehouse. |
| `product_categories` | `ProductCategory` · `models/product.py` | M2M product ↔ category. |

### Embedding tables (pgvector)

| Table | Model · file | Vector column | Notes |
|---|---|---|---|
| `image_embeddings` | `ImageEmbedding` · `models/product.py` | `embedding_visual` (1152-d) | One row per selected image (PK = `image_id`); carries a redundant `product_id` FK so the clusterizer can do max-similarity across images without an extra join. Indexed on `product` and `model_version`. |
| `product_embeddings` | `ProductEmbedding` · `models/product.py` | `embedding_visual` (1152-d) | One **centroid** row per product (PK = `product_id`) — the fast lane for "find me the 50 most similar products" KNN. |
| `product_text_embeddings` | `ProductTextEmbedding` · `models/product.py` | `embedding_text` (384-d) | One row per product (PK = `product_id`); keeps `text_source` for auditing. Indexed on `processed_at` (incremental backfill) and `model_version`. |

### Clustering tables

| Table | Model · file | Purpose & notable columns |
|---|---|---|
| `unique_product_clusters` | `UniqueProductCluster` · `models/clustering.py` | One row per resolved SKU identity. Holds `representative_product`, `total_competitors`, `average_price`, the cluster `visual_centroid` and three `visual_medoid_*` vectors, market intelligence fields, and the final `winner_score` / `market_opportunity_score` (+ their JSON breakdowns). Indexed on `-winner_score` and `-market_opportunity_score` for fast ranking. |
| `product_cluster_membership` | `ProductClusterMembership` · `models/clustering.py` | One row per product (PK = `product_id`, FK `cluster`), with `match_confidence` and `match_method` (e.g. `DECIDER_MATCH`, `NEEDS_AUDIT`). |
| `cluster_decision_logs` | `ClusterDecisionLog` · `models/clustering.py` | Full audit of every pairwise decision: both titles/images, `visual_score`, `text_score`, `final_score`, `decision`, `match_method`, `active_weights`, and the `features_json` snapshot. |
| `concept_weights` | `ConceptWeights` · `models/clustering.py` | Per-concept visual/text weights and thresholds for the legacy clusterizer path. |
| `ai_feedback` | `AIFeedback` · `models/clustering.py` | Decisions captured for model training — both LLM gray-zone verdicts and human audit feedback, with the scores and weight snapshot that produced them. |

### Decider & evaluation tables

| Table | Model · file | Purpose & notable columns |
|---|---|---|
| `decider_model_versions` | `DeciderModelVersion` · `models/decider.py` | Registry of trained LightGBM models — one row per training run with `f1_macro`, `precision_at_recall_95`, `file_path` (the `.pkl`), `feature_importances`, `hyperparams`. `is_active=True` marks the served version, so rollback is a single-row flip. Indexed on `(is_active, -trained_at)`. |
| `winner_products_eval_pair` | `WinnerProductsEvalPair` · `models/eval.py` | Ground-truth pairs `(pid_a, pid_b)` labeled `MATCH/NO_MATCH/AMBIGUOUS`, with `split` (train/val/test), `difficulty_tier`, and `candidate_source`. Check-constrained label/split/tier. Feeds training and honest evaluation of the Decider. |
| `winner_products_eval_report` | `WinnerProductsEvalReport` · `models/eval.py` | One metrics snapshot per Decider version × split (`pair_f1`, `b_cubed_f1`, `coverage`, `gray_zone_rate`, plus a full `raw_metrics` dump). |

### Market intelligence tables

| Table | Model · file | Purpose |
|---|---|---|
| `market_intelligence_logs` | `MarketIntelligenceLog` · `models/market_intelligence.py` | Time-series of external signals per cluster (trend score, competitor counts), each optionally carrying the vector context that produced it. |
| `market_analysis_reports` | `MarketAnalysisReport` · `models/market_intelligence.py` | Header of a saturation analysis for a cluster: candidate counts, direct/indirect competitors, competitors-with-ads, and the final saturation scores. |
| `competitor_findings` | `CompetitorFinding` · `models/market_intelligence.py` | One row per external competitor found, with `visual_similarity` and `match_type` (DIRECT/INDIRECT/REJECTED). |
| `domain_reputation` | `DomainReputation` · `models/market_intelligence.py` | Cache of analyzed storefront domains (is-it-a-real-shop score, ad activity) with explicit TTLs, so the same domain is not re-checked repeatedly. |

`models/base.py` is the single source of truth for vector dimensionality.
`models/category.py` adds semantic category/event tables (also pgvector-backed at
384-d) used by taxonomy and seasonality logic.

---

## 4. How the API serves it

The API is Django REST Framework. All endpoints are registered in
`config/urls.py`. There are three audiences: the **client** (Gold Mine), the
**admin reviewers** (Cluster Audit / Eval Annotation), and the **operator**
(pipeline control). View classes are re-exported from `views/__init__.py`.

```mermaid
flowchart TD
    DB[(unique_product_clusters<br/>+ embeddings + logs)]
    DB --> GM[GoldMineClientView<br/>GET /api/gold-mine/]
    DB --> OV[OverviewStatsView<br/>GET /api/overview/]
    DB --> CA[ClusterAuditNextView<br/>GET .../cluster-audit/next/]
    CA -->|human swipe| CAD[ClusterAuditDecideView<br/>POST .../cluster-audit/decide/]
    CAD -->|writes ai_feedback| DB
    DB --> EA[EvalAnnotationNextView<br/>GET .../eval-annotation/next/]
    EA -->|human label| EAD[EvalAnnotationDecideView<br/>POST .../eval-annotation/decide/]
    EAD -->|writes eval_pair| DB
```

### Gold Mine (client-facing, read-only)

- **`GET /api/gold-mine/`** → `GoldMineClientView` (`views/client_safe.py`).
  Returns the ranked list of opportunity clusters, filtered to candidates
  (`is_candidate=True` or `winner_score >= 0.55`). Each item exposes title,
  price, image, competitor count, `winner_score` + breakdown,
  `market_opportunity_score` + a **filtered** external breakdown
  (`external_demand_score`, `trend_norm`, `saturation_growing`, `ads_validation`,
  `external_saturation`). Supports `q`, `category`, price range, `order_by`,
  pagination. Queries `unique_product_clusters` with `select_related` on the
  representative product and supplier. **No writes.**
- **`GET /api/gold-mine/stats/`** → `GoldMineClientStatsView`. Returns the
  competitor-count distribution (a histogram) for the dashboard.
- Filtering, distribution stats, and visual-similarity search are backed by
  `services/gold_mine_service.py` (`GoldMineService`), which also exposes a
  pgvector KNN "find visually similar products" query.

### Cluster Audit — the "Tinder" review (admin)

- **`GET /api/admin/cluster-audit/next/`** → `ClusterAuditNextView`
  (`views/cluster_audit.py`). Serves the next product pair that needs a human
  same/different verdict, prioritizing `NEEDS_AUDIT` memberships, then gray-zone
  entries from `cluster_decision_logs` (final score 0.50–0.80), skipping pairs
  already in `ai_feedback`. Returns both products with their scores and context.
- **`POST /api/admin/cluster-audit/decide/`** → `ClusterAuditDecideView`. Persists
  the reviewer's verdict to `ai_feedback` and returns the next pair in the same
  response. **This is the human-in-the-loop signal that trains/corrects the
  model** — it is the only client of `cluster_audit.py` that writes.

### Eval Annotation — building honest ground truth (admin)

- **`GET /api/admin/eval-annotation/next/`** → `EvalAnnotationNextView`
  (`views/eval_annotation.py`). Serves the next unlabeled `winner_products_eval_pair`,
  balancing across difficulty tiers, with a progress summary.
- **`POST /api/admin/eval-annotation/decide/`** → `EvalAnnotationDecideView`. Writes
  the `MATCH/NO_MATCH/AMBIGUOUS` label plus annotator + timestamp back to the eval
  pair. Unlike Cluster Audit, this builds the **evaluation** set (used to measure
  the Decider), not the training-feedback stream.

### Overview & pipeline control (operator)

- **`GET /api/overview/`** → `OverviewStatsView` (`views/overview.py`). Headline
  KPIs: product/cluster totals, multi-member clusters, candidate count, pairwise
  decision count, needs-audit count, and the active Decider's
  version / `f1_macro` / train size (read from `decider_model_versions`).
- **`GET /api/winner-pipeline/kpis/`** → `WinnerPipelineKPIsView`
  (`views/pipeline_control.py`). Cumulative + last-24h counts of products loaded,
  vectorized, clusterized, classified.
- **`GET /api/winner-pipeline/summary/`** → `WinnerPipelineSummaryView`. Live
  pipeline status (lock owner, queue backlog, worker activity, window schedule,
  recent errors). Inspects Redis/Docker/lock state, not the product tables.
- **`POST /api/winner-pipeline/start/`** / **`/pause/`** →
  `WinnerPipelineStartView` / `WinnerPipelinePauseView`. Acquire/release the
  heavy-pipeline lock and start/stop the worker containers within the operating
  window. These are the only state-changing operator endpoints.

---

## 5. A per-file map

One line per file — the *why* it exists. Grouped by layer.

### Ingestion (`saturation_engine/ingestion/`)

| File | Responsibility |
|---|---|
| `base.py` | The `MarketplaceDataSource` contract and `ProductRecord` shape — decouples the pipeline from any source. |
| `sample_source.py` | `SampleDataSource`: replays a synthetic JSONL catalog so the whole pipeline runs without a live marketplace. |

### Models / schema (`saturation_engine/models/`)

| File | Responsibility |
|---|---|
| `base.py` | Central vector-field contract: `EMBED_DIM = 1152` and the pgvector `VectorField` import (single source of truth for dimensionality). |
| `product.py` | `Product`, `ProductImage`, `ProductEmbedding` (visual centroid), `ImageEmbedding` (per-image), `ProductTextEmbedding` (text), plus categories/stock — the heart of the catalog. |
| `warehouse.py` | `Supplier` and `Warehouse` lookup tables; supplier enrichment fields feed saturation heuristics. |
| `clustering.py` | `UniqueProductCluster`, `ProductClusterMembership`, `ClusterDecisionLog`, `ConceptWeights`, `AIFeedback` — the deduplication + audit schema. |
| `decider.py` | `DeciderModelVersion`: registry of trained LightGBM models for serving + one-flip rollback. |
| `eval.py` | `WinnerProductsEvalPair` / `WinnerProductsEvalReport`: the honest evaluation set and metric snapshots. |
| `market_intelligence.py` | `MarketIntelligenceLog`, `MarketAnalysisReport`, `CompetitorFinding`, `DomainReputation` — external-demand evidence. |
| `category.py` | `Category`, `MarketplaceFeedback`, `FutureEvent` — semantic taxonomy and seasonality vectors. |

### Services (`saturation_engine/services/`)

| File | Responsibility |
|---|---|
| `ai_utils.py` | Singleton embedding helpers — MiniLM text (384-d) and SigLIP image (1152-d). |
| `ai_classifier.py` | `TaxonomistAI`: neighbor-consensus logic + Ollama LLM fallback for taxonomy. |
| `feature_builder.py` | `compute_features`: the 22 pairwise features the Decider consumes (pure function, no I/O). |
| `decider_predictor.py` | `DeciderPredictor`: loads the active LightGBM model from `decider_model_versions` and returns match probabilities. |
| `market_opportunity.py` | Pure formula engine that blends winner score with external demand signals. |
| `gold_mine_service.py` | `GoldMineService`: filtering, distribution stats, and pgvector visual-similarity search for the client view. |

### Workers (`saturation_engine/workers/`)

| File | Responsibility |
|---|---|
| `loader.py` | Validates and upserts raw records into the catalog tables. |
| `loader_components/saturation_filter.py` | `LoaderSaturationFilter`: skip/keep decision (saturated cluster, mass supplier, recency). |
| `loader_components/db_intel.py` | `LoaderIntel`: cached, read-only DB lookups backing the saturation filter. |
| `vectorizer.py` | Orchestrates image selection, download, SigLIP inference, centroid, and the text pass. |
| `vectorizer_components/model_loader.py` | Loads SigLIP once (fp16 / `torch.compile` when a GPU is available). |
| `vectorizer_components/image_downloader.py` | Async batched image download; drops images that are too small. |
| `vectorizer_components/image_selector.py` | Picks ≤3 spatially-spread gallery images per product. |
| `vectorizer_components/embedding_generator.py` | Batched GPU inference → L2-normalized 1152-d vectors. |
| `vectorizer_components/embedding_writer.py` | Upserts visual + text embeddings via psycopg2 + pgvector. |
| `vectorizer_components/text_pass.py` | Independent CPU MiniLM text-embedding pipeline. |
| `vectorizer_components/centroid_calculator.py` | L2-normalized mean of a product's image vectors. |
| `classifier.py` | Assigns `taxonomy_concept/industry/level` via neighbor consensus or LLM. |
| `clusterizer.py` | Deduplication orchestrator (legacy formula or Decider pipeline behind `CLUSTERIZER_USE_DECIDER`). |
| `clusterizer_components/blocking_engine.py` | `BlockingEngine`: multi-lane high-recall candidate generation (KNN + buckets + codes). |
| `clusterizer_components/cluster_builder.py` | `ClusterBuilder`: connected-components over MATCH edges (SciPy + union-find fallback). |
| `clusterizer_components/ollama_arbiter.py` | `OllamaArbiter`: LLM tie-break for the Decider's gray zone. |
| `winner_scorer.py` | Computes `winner_score` (saturation + margin) per cluster. |
| `market_scorer.py` | Computes `market_opportunity_score` (winner score + external demand) and saturation-growth alerts. |

### Views / API (`saturation_engine/views/`)

| File | Responsibility |
|---|---|
| `client_safe.py` | `GoldMineClientView` / `GoldMineClientStatsView`: the client-facing ranked "Gold Mine" feed (read-only). |
| `cluster_audit.py` | `ClusterAuditNextView` / `ClusterAuditDecideView`: the Tinder-style same/different review that writes `ai_feedback`. |
| `eval_annotation.py` | `EvalAnnotationNextView` / `EvalAnnotationDecideView`: builds the labeled evaluation set. |
| `overview.py` | `OverviewStatsView`: dashboard headline KPIs incl. active Decider metrics. |
| `pipeline_control.py` | KPIs, live summary, and start/pause control of the worker pipeline. |
| `__init__.py` | Re-exports the view classes wired up in `config/urls.py`. |

### Orchestration

| File | Responsibility |
|---|---|
| `management/commands/unified_product_winner.py` | Single entry point; `--stage` runs one worker via the lazy `STAGE_MAP`. |
| `config/urls.py` | Maps every endpoint above to its view. |

---

*End of data-flow walkthrough.*
