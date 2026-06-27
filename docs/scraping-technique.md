# Ingestion technique — capturing the API, not the HTML

> This document explains the data-acquisition technique the engine was designed
> around. The public repo ships only a synthetic `SampleDataSource`; the live
> marketplace adapter, any credentials, and any login flow are intentionally
> **not** included. What follows is the *method*, generalized and free of any
> specific marketplace.

## The idea: scrape the response, not the page

Most scrapers parse the **rendered HTML** — they locate CSS selectors / DOM
nodes and read text out of them. That approach is fragile: it breaks every time
the front-end changes its markup, it picks up presentational noise, and it only
ever sees what the page chose to render.

Modern marketplaces are single-page apps: the browser loads a thin shell and
then the front-end calls the marketplace's **own internal JSON API** over
XHR/fetch to populate the catalog. That JSON is the *same clean, structured
data the product team uses internally* — typed fields, ids, prices, galleries,
supplier objects — before any of it is flattened into HTML.

So instead of reading the HTML, this engine's ingestion adapter **intercepts the
network responses** and reads the JSON directly. It is more robust (markup
changes don't matter), cleaner (no DOM parsing, no presentational noise), and
richer (fields the page never displays are still in the payload).

```mermaid
flowchart LR
    subgraph Browser
      SPA["Front-end SPA"] -->|XHR / fetch| API["marketplace internal JSON API"]
      API -->|JSON response| SPA
    end
    LISTENER["Response listener<br/>(intercepts every JSON response)"] -. observes .-> API
    LISTENER --> DET["Catalog-API detector"]
    DET --> CAP["Live capture → JSONL"]
```

## How it works

### 1. Attach a response listener
A headless browser (Playwright) drives the session. Before any navigation, the
adapter subscribes to **every network response** and keeps the ones whose
content-type is JSON. No DOM, no selectors — just the raw payloads the page is
already receiving.

### 2. Auto-detect *which* endpoint is the catalog
A real SPA fires dozens of XHRs (config, geography, analytics, the catalog…).
The adapter doesn't hard-code a URL; it **scores** each JSON response by how
"product-shaped" it looks:

```python
# Illustrative — score a JSON response by the product fields it contains.
STRONG_KEYS = {"sku", "sale_price", "gallery", "supplier", "stock", ...}
WEAK_KEYS   = {"title", "name", "price", "image", ...}

def score_response(items: list[dict]) -> int:
    if not items:
        return 0
    sample = items[0]
    strong = sum(1 for k in STRONG_KEYS if k in sample)
    weak   = sum(1 for k in WEAK_KEYS   if k in sample)
    return strong * 10 + weak          # the endpoint with the top score wins
```

The response whose items carry the most **strong product keys** is the catalog
API. This makes the scraper resilient: when the marketplace renames or moves its
endpoint, the detector simply re-scores and finds it again — no code change.

### 3. Capture live while paginating
Once the catalog endpoint is identified, the adapter scrolls / clicks
"load more" and captures each **subsequent** XHR response as it arrives —
streaming products to disk (JSONL) instead of re-requesting pages blindly.

### 4. Enrich from sibling endpoints, with the browser's identity
Detail and supplier endpoints are called from *inside the page* (via
`page.evaluate(fetch …)`) rather than from a bare HTTP client. Why: the fetch
then inherits the browser's real headers and session, so the request is
indistinguishable from one the front-end itself would make — and the response is,
again, clean JSON.

### 5. Write atomically
Each pass writes to a temporary file and is renamed into place only when
complete, so a downstream loader scanning the output directory never reads a
half-written file.

## Why this is worth showing

- **Robustness:** immune to HTML/markup changes; survives front-end redesigns.
- **Data quality:** typed JSON with fields the page never renders (dimensions,
  supplier metadata, gallery, attributes) — exactly the signal the downstream
  ML needs.
- **Self-locating:** the scoring heuristic finds the catalog endpoint instead of
  depending on a hard-coded URL.
- **Lower footprint:** reads what the page already fetched instead of hammering
  the server with extra requests.

## What is deliberately omitted

The login/session bootstrap (including any multi-factor flow), credential
handling, and the marketplace-specific endpoint shapes are **not** part of this
public repo. The pipeline downstream of ingestion is fully decoupled from how the
data was acquired: it consumes the normalized product records described in
[`ingestion/base.py`](../saturation_engine/ingestion/base.py), whether they come
from the synthetic source or a real adapter built on the technique above.
