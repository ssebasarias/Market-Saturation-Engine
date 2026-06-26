# Architecture

This document gives the system-level view: components, data flow, the schema,
and the concurrency model. For the two headline techniques see
[saturation-detection.md](saturation-detection.md) and
[the-decider.md](the-decider.md).

## Data flow

The pipeline is a sequence of independent worker stages. Each stage reads from
the database (or, for ingestion, from a data source), does one job, and writes
back — so any stage can be re-run, scaled, or replaced in isolation.

```mermaid
flowchart TD
    DS["MarketplaceDataSource<br/>(SampleDataSource / live adapter)"]
    DS -->|JSONL records| L

    subgraph nightly["Nightly heavy window (18:00–05:59)"]
        L["Loader<br/>validate + upsert + saturation filter"]
        V["Vectorizer<br/>SigLIP 1152-d (image) + MiniLM 384-d (text)"]
        CL["Classifier<br/>LLM taxonomy concept"]
        CZ["Clusterizer<br/>blocking → Decider → connected components"]
        WS["winner_scorer<br/>saturation × margin"]
        L --> V --> CL --> CZ --> WS
    end

    subgraph external["External signals"]
        MT["market_trender<br/>search-trend index"]
        MS["market_scorer<br/>internal saturation snapshot"]
        SC["meta_scholar / shopify_auditor<br/>demand validation"]
    end

    WS --> MO["market_opportunity_score"]
    MT --> MO
    MS --> MO
    SC --> MO
    MO --> GM["Gold Mine<br/>ranked opportunities (API + UI)"]
```

## Components

### Ingestion (`saturation_engine/ingestion/`)
A `MarketplaceDataSource` yields product records (see
[`ingestion/base.py`](../saturation_engine/ingestion/base.py) for the schema).
The transport is abstract: the shipped `SampleDataSource` replays synthetic
JSONL; a production adapter would stream from a marketplace's API or a browser
session behind the same interface. The rest of the engine never knows the
difference.

### Loader (`workers/loader.py` + `loader_components/`)
The gateway to the database. It validates raw records, resolves images against a
CDN base, upserts `Product` / `Supplier` / `Warehouse` rows, and applies the
**saturation filter** (`loader_components/saturation_filter.py` +
`db_intel.py`) so already-saturated concepts and mass-supplier noise never reach
the expensive downstream stages.

### Vectorizer (`workers/vectorizer.py` + `vectorizer_components/`)
A producer–consumer async pipeline: it downloads product images, selects the
best one, runs the **SigLIP** vision tower (1152-d) and the **MiniLM** text
tower (384-d) over title text, and writes both embeddings to `pgvector` columns.
Centroids per cluster are maintained incrementally.

### Classifier (`workers/classifier.py`, `services/ai_classifier.py`)
An LLM assigns each product a coarse **taxonomy concept**. This is the cheap
grouping that constrains the expensive pairwise duplicate step to within-concept
candidates.

### Clusterizer (`workers/clusterizer.py` + `clusterizer_components/`)
Three steps: **blocking** (cheap candidate generation within a taxonomy
concept), the **Decider** (LightGBM pairwise same/different), and **connected
components** to assemble clusters. A local **Ollama arbiter** breaks ties in the
gray zone. Gated behind the `CLUSTERIZER_USE_DECIDER` feature flag so the new
model can be rolled out alongside the legacy path. See
[the-decider.md](the-decider.md).

### Scorers (`workers/winner_scorer.py`, `market_scorer.py`, `market_trender.py`)
`winner_score = 0.70·saturation + 0.30·margin` (candidate cutoff `0.55`), then
`market_opportunity_score = 0.60·winner + 0.40·external_demand`. The external
demand term comes from search-trend signals and demand-validation workers. See
[saturation-detection.md](saturation-detection.md).

### API & UI (`views/`, `frontend/`)
DRF endpoints expose the ranked **Gold Mine**, the **cluster-audit** review
queue, the **eval-annotation** tool, and **pipeline control**. The React
frontend (`frontend/`) renders the Gold Mine with score breakdowns and a
Tinder-style cluster-audit / eval-annotation UI used to build the evaluation
set.

## Schema (key models)

| Model | Table | Purpose |
|---|---|---|
| `Product` | `products` | One marketplace listing (title, price, dims, supplier FK, taxonomy). |
| `Supplier` / `Warehouse` | `suppliers` / `warehouses` | Supply-side lookups; supplier catalog size feeds saturation. |
| `ProductEmbedding` | `product_embeddings` | SigLIP visual embedding (1152-d, `pgvector`). |
| `ProductTextEmbedding` | `product_text_embeddings` | MiniLM text embedding (384-d, `pgvector`). |
| `UniqueProductCluster` | `unique_product_clusters` | A resolved product concept: centroid, `total_competitors`, `competition_tier`, `winner_score`, `market_opportunity_score`. |
| `ProductClusterMembership` | `product_cluster_membership` | Listing → cluster edges. |
| `DeciderModelVersion` | — | Versioned LightGBM model registry. |
| `WinnerProductsEvalPair` / `…EvalReport` | — | Human-labelled eval pairs and metric reports (B-cubed / CEAFE). |
| `MarketIntelligenceLog` / `MarketAnalysisReport` / `CompetitorFinding` | — | External demand & competition signals. |

Vector dimensionality lives in one place, `models/base.py` (`EMBED_DIM = 1152`),
so the whole pipeline shares one source of truth.

## Concurrency & scheduling

The heavy stages (image download, GPU embedding, clustering, LLM arbitration)
are expensive, so the system runs them inside a **nightly window** and guards
them with a single distributed lock (`_compat/pipeline_lock.py`): only one heavy
owner runs at a time. `is_winners_window()` enforces the real 18:00–05:59
schedule; the `tasks/scheduler.py` start/pause functions are invoked from ARQ
jobs. In this public repo the lock and container orchestration are documented
stubs under `_compat/` — point them at Redis and your orchestrator to run for
real.

## What's stubbed (and why)

This repo is the engine, not the host application. Three seams are stubbed in
`_compat/` so the code reads exactly as it did in production while staying
self-contained:

- **`permissions.py`** — role / subscription-tier access control → DRF stubs.
- **`pipeline_lock.py`** — the Redis heavy-lock → an in-memory implementation
  (the window logic is real).
- **`docker_utils.py`** — container start/stop/stats → no-op adapters.
