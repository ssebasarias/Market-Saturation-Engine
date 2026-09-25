# Architecture

> **Documento del pipeline v1 (histórico).** El pipeline vigente es v2: ver [architecture-v2.md](architecture-v2.md). El contenido original en inglés se conserva sin cambios debajo de la sección «Qué cambió en v2 y por qué».

## Qué cambió en v2 y por qué

La [auditoría del pipeline v1](evidencia/2026-09-24-auditoria-pipeline.md) (hallazgos H-006…H-015 en [bitacora/hallazgos.md](bitacora/hallazgos.md))
mostró que la arquitectura de esta página falla por diseño, no por falta de datos. El v2 conserva la carga y el
vectorizer, y reemplaza todo lo que va del clasificador a los scorers:

| v1 (esta página) | v2 | Por qué |
|---|---|---|
| Clasificador LLM de texto libre antes de clusterizar | Ficha de concepto con dominio de lista cerrada, canonizada y propagada ([concept-v2.md](concept-v2.md)) | el clasificador nunca guardó un concepto (H-001, H-013, H-020) |
| Blocking de 7 carriles con tope aleatorio y texto con HTML | Recuperación por carriles con kNN exacto y embeddings de título limpios ([retrieval-v2.md](retrieval-v2.md)) | ruido y recall perdido (H-014, H-032, H-041) |
| Decider LightGBM + componentes conexas | Bandas calibradas + juez LLM en la zona gris + average-linkage con vetos ([cluster-v2.md](cluster-v2.md)) | Decider entrenado con 111 filas circulares (H-008); encadenamiento (H-010, H-046) |
| `unique_product_clusters` de un nivel, con contadores que se corrompen | `clusters_v2` en dos niveles (FAMILY ⊇ PRODUCT) con `build_version` (D-013) | H-011, H-012 |
| `winner_score` = saturación × margen | P(S≤2), S₉₀, FDR y estado de verificación ([winners-v2.md](winners-v2.md)) | todo clúster de un listado salía candidato (H-006, H-007) |
| Filtro de saturación en el loader | desactivado (D-005): no se descarta nada antes de clusterizar | hacía permanente la saturación falsa (auditoría §1) |

Arquitectura vigente: [architecture-v2.md](architecture-v2.md) · cómo ejecutarla: [runbook-v2.md](runbook-v2.md).

---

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
