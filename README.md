# market-saturation-engine

> A saturation-aware product-discovery pipeline. It ingests a marketplace
> catalog, resolves near-duplicate listings into product *concepts*, measures
> how **saturated** each concept is across suppliers, and scores the ones that
> still have room to win.

This is the data/ML core of a larger system, extracted and generalized as a
standalone, platform-agnostic engine. The techniques here apply to **any**
product marketplace, not a specific one.

---

## The problem

On any dropshipping/reseller marketplace, thousands of suppliers list the same
handful of trending products under slightly different titles, prices, and
photos. Two questions decide whether a product is worth selling:

1. **Is it the same product?** The same item appears as dozens of separate
   listings across suppliers. To reason about a *product* you first have to
   collapse its listings back together — entity resolution over noisy data.
2. **Is it saturated?** Once you can count how many suppliers already sell a
   concept, you can tell a *crowded* market (everyone sells it → thin margins,
   no edge) from an *opening* one (few sellers, rising demand → opportunity).

This engine answers both, then ranks the openings.

## The approach

A staged pipeline, each stage a separate worker:

```mermaid
flowchart LR
    A["Ingestion<br/>(pluggable data source)"] --> B["Loader<br/>+ saturation filter"]
    B --> C["Vectorizer<br/>SigLIP 1152-d + MiniLM 384-d"]
    C --> D["Classifier<br/>LLM taxonomy"]
    D --> E["Clusterizer<br/>blocking + Decider"]
    E --> F["Scorers<br/>winner_score / market_opportunity"]
    F --> G["Gold Mine<br/>ranked opportunities"]
```

| Stage | What it does |
|---|---|
| **Ingestion** | A `MarketplaceDataSource` yields raw product records. The repo ships a synthetic `SampleDataSource`; a real adapter (browser/API) plugs in behind the same interface. |
| **Loader** | Validates and upserts records. A **saturation filter** drops listings whose concept is already known-saturated, so the pipeline spends compute on signal, not noise. |
| **Vectorizer** | Two embedding towers: **SigLIP** (vision, 1152-d) over product images and **MiniLM-L12** (text, 384-d) over titles. Stored in PostgreSQL via `pgvector`. |
| **Classifier** | An LLM assigns each product a taxonomy concept (coarse grouping before the expensive pairwise step). |
| **Clusterizer** | Blocking → pairwise **Decider** → connected components, grouping near-duplicate listings into one concept across suppliers. |
| **Scorers** | `winner_score` blends **saturation × margin**; `market_opportunity_score` blends internal saturation with **external demand** (search-trend signals). |

## The two ideas worth reading

The engine's value is in two techniques, each with its own deep-dive:

- **[Market saturation detection](docs/saturation-detection.md)** — how the
  engine turns "how many suppliers sell this concept" into a ranked opportunity
  signal, from the ingestion-time filter to `winner_score`
  (`0.70·saturation + 0.30·margin`, candidate cutoff `0.55`) to
  `market_opportunity_score` (`0.60·winner + 0.40·external_demand`). Platform-
  agnostic by construction.
- **[The Decider](docs/the-decider.md)** — a LightGBM model with ~22 engineered
  features (visual/text embedding distances, price ratios, physical-dimension
  deltas, supplier signals…) that decides whether two listings are the same
  product. Trained with weak supervision, evaluated honestly with cluster
  metrics (B-cubed, CEAFE).

See **[docs/architecture.md](docs/architecture.md)** for the full data flow and
schema.

## Tech stack

- **Backend / ORM:** Python 3.11+, Django 5, Django REST Framework
- **Storage:** PostgreSQL 17 + `pgvector` (vector columns for image/text embeddings)
- **Workers / queue:** ARQ (Redis), each pipeline stage an independent process
- **Vision:** SigLIP SO400M (patch14-384) — 1152-d product-image embeddings
- **Text:** MiniLM-L12-v2 — 384-d multilingual title embeddings
- **Duplicate model:** LightGBM (the Decider) + a versioned model registry
- **LLM-assisted:** GPT-class taxonomy classifier; local Ollama arbiter for the clustering gray zone
- **Frontend:** React + Vite (review/monitoring UIs — see `frontend/`)

## Repository layout

```
saturation_engine/
├── ingestion/        # pluggable data source (MarketplaceDataSource + SampleDataSource)
├── models/           # Django models: products, embeddings, clusters, decider, eval
├── services/         # feature builder, dataset builder, scoring, gold-mine, predictors
├── workers/          # pipeline stages: loader, vectorizer, classifier, clusterizer, scorers
│   ├── loader_components/      # saturation filter + DB intel
│   ├── vectorizer_components/  # SigLIP/MiniLM embedding generation
│   └── clusterizer_components/ # blocking, cluster builder, Ollama arbiter
├── views/            # DRF endpoints: gold-mine, cluster audit, eval annotation, pipeline control
├── tasks/            # nightly scheduler
└── _compat/          # infra adapters (auth / lock / orchestration stubs)
docs/                 # architecture + the two technique deep-dives
sample_data/          # synthetic catalog + generator
scripts/              # stage orchestrator + decider training / eval commands
frontend/             # React review & monitoring UIs
```

## Try the data flow

The engine runs against a synthetic catalog so you can see the shape of the data
without any live marketplace:

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Generate a synthetic catalog of near-duplicate listings across suppliers
python sample_data/generate_sample_catalog.py --products 600 --out sample_data/catalog.jsonl
```

The synthetic catalog is built from a fixed set of *concepts*, each offered by a
varying number of suppliers (some deliberately saturated, some not), which is
exactly the structure the clusterizer and saturation detector are designed to
untangle.

## Status & scope

This is a **portfolio showcase**: the engineering, architecture, and data-
science techniques are real and extracted from a production system, then
generalized. It is presented as a readable, documented codebase rather than a
turn-key deployment — the live marketplace adapter, secrets, and host-app
integration are intentionally **not** included. The `_compat/` package documents
the seams where a host application would plug in (auth, the scheduling lock,
container orchestration).

## License

[MIT](LICENSE)
