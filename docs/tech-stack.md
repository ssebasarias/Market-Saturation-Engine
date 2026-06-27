# Tech Stack

A recruiter-facing tour of every technology in **market-saturation-engine** —
what it is, what role it plays here, and why it was chosen. The project is a
saturation-aware product-discovery pipeline: it ingests a marketplace catalog,
resolves near-duplicate listings into product *concepts*, measures how saturated
each concept is across suppliers, and ranks the openings that still have room to
win.

A guiding design constraint runs through every choice below: **the core pipeline
is fully local and reproducible — no cloud APIs, no secret keys.** The only
runtime services are PostgreSQL and a local Ollama server, both of which ship in
a one-command Docker Compose stack.

---

## 1. At a glance

| Layer | Technology | Role in this project |
|---|---|---|
| Language | Python 3.11 | Backend, pipeline workers, ML training/inference |
| Web framework | Django 5 | ORM, schema/migrations, management commands, app structure |
| API | Django REST Framework | JSON endpoints for the review/monitoring UIs |
| CORS | django-cors-headers | Lets the Vite dev server talk to the API in development |
| Database | PostgreSQL 17 | System of record for products, embeddings, clusters, eval data |
| Vector search | pgvector | Stores image/text embedding columns; nearest-neighbor queries |
| Task queue | ARQ + Redis | Runs each pipeline stage as an independent worker / scheduled job |
| Vision model | SigLIP SO400M (patch14-384) | 1152-d product-image embeddings (via `transformers` + `torch`) |
| Text model | MiniLM-L12-v2 (multilingual) | 384-d title embeddings (via `sentence-transformers`) |
| Duplicate model | LightGBM + scikit-learn | "The Decider" — pairwise same-product classifier with a model registry |
| Local LLM | Ollama (llama3.2) | Taxonomy classifier + cluster gray-zone arbiter, called over plain HTTP |
| Numerics | numpy, pandas | Feature engineering, dataset building, vector math |
| Imaging | Pillow | Image decode/normalize before SigLIP |
| Frontend | React 18 + Vite | Overview, Gold Mine, and Match Lab review UIs |
| Routing / icons | react-router-dom, lucide-react | Client-side routing and iconography for the UIs |
| Packaging | Docker / docker-compose | One-command local stack (db + ollama + backend + frontend) |
| Config | python-dotenv + env vars | Twelve-factor, env-driven settings; no hard-coded secrets |

---

## 2. Backend & API

### Python 3.11
The whole backend — pipeline workers, services, ML training and inference, and
the API — is Python. Type hints are used where they earn their keep (service
contracts, feature dictionaries). The Docker image is built on
`python:3.11-slim`.

### Django 5
Django is the backbone: it provides the ORM, the migration system, the app
layout (`saturation_engine`), and a fleet of **management commands** that double
as the pipeline's CLI (`unified_product_winner --stage <stage>`,
`train_decider`, `build_decider_dataset`, `run_eval`, …). Models live in
`saturation_engine/models/` (products, embeddings, clusters, the Decider
registry, evaluation tables). Settings are deliberately **minimal and
env-driven** (`config/settings.py`): a single `_env_bool` helper, a
`DATABASES` block that switches between PostgreSQL and a throwaway SQLite for
offline `makemigrations`, and nothing that requires a cloud account to boot.

### Django REST Framework (DRF)
DRF exposes the pipeline's results to the frontend as JSON. The endpoints live
in `saturation_engine/views/` — Gold Mine (ranked opportunities), cluster audit
(the "Match Lab" duplicate-review queue), eval annotation, an overview with live
metrics, and pipeline control. Configured as JSON-only with session auth; a
`DEMO_OPEN_API=1` switch opens the API for the local UI without an auth flow,
which keeps the portfolio demo frictionless while leaving the real auth seam in
`_compat/`.

### PostgreSQL 17 + pgvector
PostgreSQL is the single system of record. The **pgvector** extension adds first-
class vector columns, so embeddings live *next to* the products they describe —
no separate vector store to keep in sync. The embedding width is pinned in one
place (`models/base.py`: `EMBED_DIM = 1152`) so the writer, centroid calculator,
and clusterizer share one source of truth, and the module **fails fast with an
actionable message** if pgvector is missing rather than letting Django raise an
opaque error. The first migration (`0001_enable_pgvector`) enables the extension
before any vector column is created.

### ARQ + Redis (workers)
The pipeline is a set of long-running stages — loader, vectorizer, classifier,
clusterizer, scorers — each implemented as an **independent worker process**
under `saturation_engine/workers/`. ARQ (an async Redis-backed job queue) runs
them and drives the nightly scheduler (`tasks/scheduler.py`), which starts the
heavy stages inside a strict compute window (18:00–05:59 local) and releases a
shared "heavy lock" outside it so daytime workloads own the resources. Each
stage being its own process means a single stage can be re-run, scaled, or
debugged without touching the others.

---

## 3. Machine learning & data

The engine answers two questions — *is this the same product?* and *is it
saturated?* — and both lean on embeddings plus a tree-based decision model.

### Visual embeddings — SigLIP SO400M (patch14-384)
Product images are embedded with **SigLIP** (`google/siglip-so400m-patch14-384`)
loaded through Hugging Face `transformers` on top of `torch` /
`torchvision`. Output is a **1152-d** L2-normalized vector per image
(`services/ai_utils.py:get_image_embedding`, `workers/vectorizer_components/`).
The model loader is GPU-aware: it auto-detects CUDA, uses fp16 half-precision and
`torch.compile` when the GPU supports them, optionally caps VRAM for shared
desktops, and transparently falls back to fp32 / CPU otherwise. A
`model_version` string is stamped onto every stored embedding so a future model
swap auto-marks old vectors as stale.

### Text embeddings — MiniLM-L12-v2 (multilingual)
Titles are embedded with `sentence-transformers`
(`paraphrase-multilingual-MiniLM-L12-v2`) into a **384-d** vector
(`services/ai_utils.py`). The model is held as a lazy singleton so it loads once
and is shared across calls. Multilingual matters because real catalogs mix
languages in their titles.

Both towers write into pgvector columns, so the same database answers
"which products look/sound most like this one?" with an ordinary
nearest-neighbor query — the backbone of both the taxonomy classifier's
neighbor-consensus step and the clusterizer's candidate generation.

### The Decider — LightGBM + scikit-learn
The hard part of de-duplication is deciding whether two *listings* are the same
*physical product*. That call is made by **the Decider**, a **LightGBM** gradient-
boosted classifier (`services/decider_predictor.py`,
`management/commands/train_decider.py`). It consumes ~22 engineered features
(`services/feature_builder.py`) — visual centroid/per-image cosine distances,
text-embedding cosine, lexical title similarity, price ratio, weight and
physical-dimension deltas, barcode/external-code matches, supplier and warehouse
overlap, taxonomy agreement, and more. LightGBM handles missing features
natively (NaN), so the feature dict's key order doesn't matter; the predictor
re-orders to a canonical `FEATURE_COLUMNS` contract shared with the trainer.
Trained artifacts are versioned `.pkl` files in a model registry (the predictor
loads the `is_active=True` version), and scikit-learn supports the
train/split/metric tooling around it.

### numpy / pandas / Pillow
`numpy` and `pandas` do the vector math, feature assembly, and dataset building
(`services/dataset_builder.py`). `Pillow` decodes and normalizes images to RGB
before they reach SigLIP. `tqdm` gives the long batch jobs progress bars.

---

## 4. Local LLM (no cloud)

Two stages need judgment that's awkward to express as fixed rules, and both use a
**local Ollama server** running **llama3.2** — never a cloud LLM.

- **Taxonomy classifier** (`services/ai_classifier.py`) assigns each product a
  coarse concept before the expensive pairwise step. It is **two-tier**: a free
  *neighbor-consensus* pass resolves the large majority of products with zero
  model calls (if a product's visual nearest-neighbors already agree on a
  concept above a similarity threshold, that concept is adopted directly); only
  the ambiguous remainder is sent to the local LLM.
- **Cluster gray-zone arbiter** (`workers/clusterizer_components/ollama_arbiter.py`)
  is consulted only when the Decider leaves a pair in its uncertain band (roughly
  probability 0.30–0.85). The Decider resolves 90–95% of pairs on its own; the
  LLM only adjudicates the residual gray zone.

Both call Ollama's HTTP endpoint directly with `requests` — **no LangChain, no
Python client, no API key**. Endpoint resolution is shared
(`services/ollama_client.py:resolve_ollama_base_url`) and tries a configurable
list before falling back through `ollama` (container), `host.docker.internal`,
and `127.0.0.1`. Every LLM call **degrades gracefully**: if Ollama is
unreachable, the classifier returns `None` (the product stays `UNKNOWN`) and the
arbiter returns `match=None` (the pair is flagged for human audit) — the pipeline
never crashes on a missing LLM.

The payoff: the entire pipeline is **reproducible offline**, costs nothing per
run, and leaks no data to a third party.

---

## 5. Frontend

A small, focused React app (`frontend/`) renders the pipeline's output live from
the database. It is intentionally lean — no state-management or component
library beyond what the three screens need.

| Technology | Role |
|---|---|
| React 18 (`react`, `react-dom`) | UI for the three review/monitoring screens |
| Vite 5 (`vite`, `@vitejs/plugin-react`) | Dev server + build tooling (fast HMR, ESM) |
| react-router-dom 6 | Client-side routing between Overview / Gold Mine / Match Lab |
| lucide-react | Icon set |

The three screens:
- **Overview** — live pipeline metrics computed straight from the DB (products
  ingested, concepts resolved, pairwise Decider decisions, winner candidates).
- **Gold Mine** — resolved product concepts ranked by winner score
  (low saturation × healthy margin).
- **Match Lab** — a "Tinder for products" human-in-the-loop queue for the pairs
  the Decider wasn't confident about; each human decision becomes ground-truth
  feedback that sharpens the model.

Vite proxies API calls to the backend via `VITE_API_TARGET`, and the backend
whitelists the dev-server origin through CORS — so the two run side by side in
development with no extra config.

---

## 6. Infrastructure & reproducibility

### Docker / docker-compose
`docker-compose.yml` brings up the whole stack with one command: **db**
(`pgvector/pgvector:pg17`), **ollama** (`ollama/ollama:latest`), **backend**
(built from the repo `Dockerfile`), and **frontend** (`node:20-alpine` running
Vite). The backend image installs `libgomp1` (the OpenMP runtime LightGBM needs)
and, on start, applies migrations with `--fake-initial` so the schema baked into
the seed dump coexists cleanly with Django's migration state.

### Real-data seed
The `db` service mounts `seed/mse_seed.sql.gz` into PostgreSQL's
`docker-entrypoint-initdb.d/`, so on first boot the database loads a **real
scraped catalog (~3k products with visual + text embeddings and resolved
clusters)** automatically. That means the demo isn't a stub: the Overview, Gold
Mine, and Match Lab render genuine pipeline results immediately, and the Decider
metrics are computed on real data.

### Env-driven config
Everything that varies between environments is read from environment variables
via `python-dotenv` and `os.environ` (database DSN, `OLLAMA_BASE_URL`(`S`), model
names, the `VECTORIZER_*` GPU tuning flags, `DEMO_OPEN_API`, `USE_SQLITE`, the
`CLUSTERIZER_USE_DECIDER` feature flag). There are **no secrets in code** — the
defaults are safe local values, and a `.env.example` documents the surface.

### `_compat` adapter seams
In the original multi-tenant SaaS, a few concerns were owned by the host
application: access control, the heavy-pipeline scheduling lock, and container
orchestration. Rather than couple the engine to that host, those pieces are
isolated as thin, documented stubs in `saturation_engine/_compat/`
(`permissions.py`, `pipeline_lock.py`, `docker_utils.py`). The rest of the engine
imports them and reads exactly as it did in production; to run the pipeline
"for real" you wire these seams to your own auth / Redis / orchestrator. This
keeps the public repo honest about *where* a host plugs in without dragging in
host-specific code.

### Pluggable ingestion
Ingestion sits behind a `MarketplaceDataSource` interface
(`saturation_engine/ingestion/base.py`). The repo ships a synthetic
`SampleDataSource` (plus a generator under `sample_data/`), and a real
browser/API adapter would plug in behind the same interface — so the engine is
**platform-agnostic by construction** and carries no live marketplace adapter or
credentials in the public repo.

---

## 7. Why these choices

**Why pgvector instead of a dedicated vector database (Pinecone, Milvus, …).**
The embeddings are tightly bound to relational facts — supplier, price, margin,
warehouse, taxonomy. Putting vectors in PostgreSQL means a single transactional
store, a single backup, and *one* query that joins "looks similar to this" with
"and is sold by few suppliers." A separate vector DB would add a second system to
operate, keep consistent, and sync — cost with no benefit at this scale. pgvector
also keeps the stack reproducible (it's just a Postgres image) and the project
free of another cloud dependency.

**Why LightGBM for the Decider instead of a deep matching network.**
The de-duplication signal is mostly tabular: a couple dozen engineered features
(embedding distances, price/weight/dimension ratios, code matches). Gradient-
boosted trees are state-of-the-art on exactly this kind of heterogeneous tabular
data, train in seconds on CPU, handle missing features natively, and — crucially
for a human-in-the-loop product — are **inspectable** (feature importances explain
*why* a pair was called a match). A deep matching model would be slower to train,
harder to interpret, hungrier for labeled data, and overkill given the embeddings
already capture the visual/text signal as features.

**Why a local Ollama LLM instead of a cloud API (GPT-4-class, etc.).**
The LLM only handles two narrow, low-volume jobs (ambiguous taxonomy labels and
the Decider's gray-zone pairs), and both are wrapped in cheap pre-filters that
keep call volume tiny. For that workload, a local model wins on every axis that
matters here: **zero per-call cost, no API keys to manage, no data leaving the
machine, and full offline reproducibility** — anyone can clone the repo and run
the exact pipeline. The integration is deliberately thin (plain HTTP via
`requests`, no LangChain) and degrades gracefully if the server is down, so the
LLM is an *enhancement*, never a hard dependency.

**Why a staged, worker-per-stage pipeline instead of one monolithic job.**
Ingestion, embedding, classification, clustering, and scoring have very different
resource profiles (the vectorizer wants a GPU; the rest are happy on CPU) and
very different failure modes. Splitting them into independent ARQ workers lets
each stage be re-run, scaled, scheduled, or debugged in isolation, and lets the
nightly scheduler grant the GPU-heavy stages a clean compute window without
stalling everything else.

**Why React + Vite for the UI.**
The frontend's job is to render live DB-backed results and capture human
duplicate-review decisions — a small, interactive surface. React covers the
interactivity, Vite gives near-instant dev feedback and a trivial build, and the
dependency list is kept to the essentials (router + icons) so the UI stays easy
to read and maintain.
