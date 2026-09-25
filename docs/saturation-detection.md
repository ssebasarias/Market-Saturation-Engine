# Market Saturation Detection

> **Documento del pipeline v1 (histórico).** El pipeline vigente es v2: ver [architecture-v2.md](architecture-v2.md). El contenido original en inglés se conserva sin cambios debajo de la sección «Qué cambió en v2 y por qué».

## Qué cambió en v2 y por qué

La técnica de esta página tenía tres fallos que la [auditoría del pipeline v1](evidencia/2026-09-24-auditoria-pipeline.md) midió sobre el seed:

- **Contaba listados, no proveedores:** `total_competitors = len(member_ids)`; el clúster #232 tenía 52
  «competidores» que eran tallas y colores de 4 proveedores (H-011).
- **El umbral de candidato aceptaba cualquier clúster de un listado:** con n = 1 y margen 0, `winner_score` = 0.56
  ≥ 0.55; 153 de los 218 candidatos eran pares indecisos guardados como clústeres de un listado (H-006, H-007).
- **No expresaba incertidumbre:** un concepto visto con 1 proveedor en una muestra tiene solo 31–49 % de
  probabilidad de tener realmente ≤ 2 (H-017, [research 04](research/04-estadistica-de-saturacion-y-criterio-de-ganador.md)).

En el v2 la saturación se mide así ([winners-v2.md](winners-v2.md)):

- competidores = **proveedores distintos** con listados activos de tipo `PRODUCT` (D-035);
- `p_low_saturation` = P(S≤2 | datos), con un modelo empírico-Bayes que propaga el error del clustering y los
  pares sin resolver; `s_upper90` = cota superior creíble del 90 %;
- los candidatos se eligen por **FDR bayesiana** y cada uno lleva un estado `VERIFIED` / `PENDING` /
  `UNVERIFIED` / `REJECTED`;
- el filtro de saturación del loader quedó desactivado (D-005) para no descartar datos antes de clusterizar;
- `market_opportunity_score` no se usa en v2: no hay señal de demanda medida.

---

> The crown-jewel technique of this engine: turning "how many people already sell this thing"
> into a quantitative, auditable signal that drives product discovery.

This document is a technical deep-dive on how the engine measures **market saturation** and
folds it into a single opportunity ranking. It is written to be platform-agnostic: the inputs
are generic marketplace primitives, so the method ports to any product marketplace.

---

## 1. The concept: what "saturation" means for product discovery

When a dropshipper or reseller hunts for a product to sell, the enemy is not a *bad* product —
it is a *crowded* one. If hundreds of sellers already offer the same item, margins collapse,
ad costs spike, and the window of opportunity has closed. A product is only a "winner" if
**demand exists** *and* **supply is still thin**.

So the core question the engine answers is:

> For this *concept* (a cluster of near-duplicate listings that are really the same product),
> how many competitors already sell it, and is that number growing?

"Saturation" is therefore a property of a **concept/cluster**, not of an individual listing.
Two listings of the same thermal blanket from two different suppliers are *one concept with two
competitors*, not two separate products. The clustering layer collapses near-duplicates into a
single `UniqueProductCluster`; saturation is then simply a function of how many listings landed
in that cluster (`total_competitors`) plus how that count behaves over time and against external
demand.

The engine attacks saturation at **four distinct points** in the pipeline, from cheapest/earliest
to richest/latest:

```mermaid
flowchart LR
    A[Ingestion-time<br/>saturation filter] --> B[Internal saturation<br/>snapshot + winner_score]
    B --> C[External demand<br/>+ trend signals]
    C --> D[market_opportunity_score<br/>blended ranking]

    style A fill:#fde2e2,stroke:#c0392b
    style B fill:#fdebd0,stroke:#e67e22
    style C fill:#d5f5e3,stroke:#27ae60
    style D fill:#d6eaf8,stroke:#2980b9
```

Each stage is described below with its **real configured defaults** taken directly from the code.

---

## 2. Stage 1 — Ingestion-time saturation filter

**File:** `saturation_engine/workers/loader_components/saturation_filter.py`
**Intel queries:** `saturation_engine/workers/loader_components/db_intel.py`

The cheapest place to fight saturation is *before* a record ever enters the database. The loader
is the gateway: the scraper produces raw listing records, but the loader decides what gets
upserted. `LoaderSaturationFilter.should_skip(record)` returns `(should_skip, reason)` and is
driven by three independent, env-configurable rules.

### 2.1 Cluster saturation (default ON)

```python
# saturated cluster: skip if the product already belongs to a crowded concept
if self._skip_saturated and pid and self._intel.cluster_is_saturated(pid):
    return True, f"saturated_cluster({pid})"
```

`cluster_is_saturated(product_id)` looks up the listing's cluster membership and compares the
cluster's `total_competitors` against a threshold:

```python
# db_intel.py — LoaderIntel
cluster_saturation_threshold: int = 5   # default
...
tc = membership.cluster.total_competitors or 0
result = tc > self._cluster_threshold    # > 5 competitors => saturated
```

| Parameter | Env var | Default |
|---|---|---|
| Enable cluster-saturation skip | `LOADER_SKIP_SATURATED_CLUSTER` | **`True`** |
| Competitor threshold | (constructor `cluster_saturation_threshold`) | **`5`** |

Important nuance encoded in the filter: **only already-known products can be skipped.** A brand
new listing has no cluster yet, so it always passes — the engine never blinds itself to genuinely
new concepts. This is the difference between "stop reprocessing a concept we already proved is
crowded" and "refuse to look at anything new."

### 2.2 Mass-supplier filter (default OFF)

```python
if self._skip_mass and sid and self._intel.supplier_is_mass(sid):
    return True, f"mass_supplier({sid})"
```

A "mass supplier" is one whose catalog is enormous; their listings tend to be weak winner
candidates (commodity wholesale).

```python
# db_intel.py — LoaderIntel
mass_supplier_threshold: int = 2000   # default
...
count = getattr(sup, "products_count", None) or 0
result = count > self._mass_threshold   # > 2000 products => mass supplier
```

| Parameter | Env var | Default |
|---|---|---|
| Enable mass-supplier skip | `LOADER_SKIP_MASS_SUPPLIER` | **`False`** |
| Catalog-size threshold | (constructor `mass_supplier_threshold`) | **`2000`** |

It defaults **off** on purpose: a wholesaler's catalog is still useful market data even if any
single item is a weak candidate.

### 2.3 Recently-seen filter (default OFF)

```python
if self._skip_recent and pid and self._intel.is_recently_seen(pid):
    return True, f"recently_seen({pid})"
```

If the loader runs frequently (e.g. every few minutes), there is no value in reprocessing a
listing that was already refreshed in the last `recently_seen_hours`.

```python
# db_intel.py — LoaderIntel
recently_seen_hours: int = 24   # default
...
cutoff = now - timedelta(hours=self._recent_hours)
Product.objects.filter(product_id=..., last_seen_at__gte=cutoff).exists()
```

| Parameter | Env var | Default |
|---|---|---|
| Enable recently-seen skip | `LOADER_SKIP_RECENT` | **`False`** |
| Freshness window (hours) | (constructor `recently_seen_hours`) | **`24`** |

Off by default because the upsert is idempotent and cheap, so refreshing is usually preferable.

### 2.4 Design properties of the filter

- **Read-only intel.** `LoaderIntel` never writes; writes remain the loader's monopoly.
- **Per-cycle caching.** Cluster and supplier verdicts are memoized for the duration of one
  loader cycle (`_cluster_saturated_cache`, `_supplier_mass_cache`) to avoid repeated queries.
- **Defensive failure.** Any query error (e.g. a not-yet-migrated column) returns `False`
  (do not skip) — the engine fails *open* so a transient DB issue never silently drops ingestion.
- **Auditability.** Every decision is counted by reason in `stats()`
  (`skipped_saturated_cluster`, `skipped_mass_supplier`, `skipped_recent`, `passed`).

```mermaid
flowchart TD
    R[Incoming listing record] --> C{known product<br/>in saturated cluster?<br/>total_competitors > 5}
    C -- yes --> SkipC[skip: saturated_cluster]
    C -- no --> RC{recently seen?<br/>< 24h  (flag OFF by default)}
    RC -- yes --> SkipR[skip: recently_seen]
    RC -- no --> MS{mass supplier?<br/>> 2000 products  (flag OFF)}
    MS -- yes --> SkipM[skip: mass_supplier]
    MS -- no --> Pass[upsert into DB]
```

---

## 3. Stage 2 — Internal saturation snapshot

**File:** `saturation_engine/workers/market_scorer.py` (`_snapshot_competitor_count`,
`evaluate_saturation_growth`)

The competitor count of a cluster is not static — new sellers pile onto a hot concept over weeks.
To detect a concept that is *becoming* saturated (i.e. losing its window), the engine keeps a
time series of competitor counts and computes a growth alert.

### 3.1 The snapshot

On each scoring cycle the engine appends the current count as evidence:

```python
# market_scorer.py
MarketIntelligenceLog.objects.create(
    cluster=cluster,
    source="marketplace",
    data_point="competitor_count",
    value_numeric=cluster.total_competitors or 0,
)
```

This snapshot is written **before** reading the history, deliberately, so the freshly-written row
(timestamped *now*) is never mistaken for the *oldest* point of the window.

### 3.2 The growth alert (pure function)

`evaluate_saturation_growth(current, oldest, threshold)` compares today's count against the
*oldest* count inside the lookback window and flags a concept whose supply is swelling:

```python
growth_ratio = (current - oldest) / oldest          # when oldest > 0
growing      = growth_ratio > threshold
```

Robustness rules baked in:

- **No history** (`oldest is None`) → `growing = False`, `growth_ratio = None`.
- **From zero to positive** (`oldest <= 0` but `current > 0`) → `growing = True`
  (competition appeared where there was none).

| Parameter | Env var | Default | Meaning |
|---|---|---|---|
| Lookback window | `SAT_GROWTH_WINDOW_DAYS` | **`21`** days | how far back "oldest" reaches |
| Growth threshold | `SAT_GROWTH_THRESHOLD` | **`0.5`** (= +50%) | relative increase that trips the alert |

The result is attached to the cluster's opportunity breakdown:

```python
breakdown["saturation_growing"] = sat["growing"]
breakdown["saturation_growth"]  = {
    "growth_ratio": ..., "oldest_competitors": ...,
    "current_competitors": ..., "window_days": 21, "threshold": 0.5,
}
```

`saturation_growing = True` is the engine's way of saying *"this concept is filling up — it is
ceasing to be an opportunity."* The default `0.5` means a concept that went from, say,
4 competitors to 7 over three weeks (illustrative numbers) is flagged.

---

## 4. Stage 3 — The `winner_score` (saturation × margin)

**File:** `saturation_engine/workers/winner_scorer.py` (`compute_winner_score`)

The `winner_score` is the Phase-1 ranking that combines **internal saturation** with **margin**.
It is intentionally simple, deterministic, and auditable — two signals only, no learned model:

```
winner_score = 0.70 * saturation_score + 0.30 * margin_score
```

### 4.1 `saturation_score` — fewer competitors is better

```python
sat_norm         = clamp01(competitors / SAT_REF)
saturation_score = clamp01(1.0 - sat_norm)
```

With the reference `SAT_REF = 5`:

| `total_competitors` | `saturation_score` |
|---|---|
| 0 | 1.00 |
| 1 | 0.80 |
| 2 | 0.60 |
| 3 | 0.40 |
| 5 or more | 0.00 |

Note the consistency with Stage 1: the loader filter skips clusters with **more than 5**
competitors, and the scorer drives `saturation_score` to **0** at 5. The number `5` is the
engine's single, shared definition of "saturated."

### 4.2 `margin_score` — wider margin is better

`margin_score` is the average per-member margin, normalized against a reference:

```python
margin       = (suggested_price - sale_price) / suggested_price   # clamped to [0, 1]
margin_score = clamp01(avg_margin / MARGIN_REF)                    # MARGIN_REF = 0.40
```

Only members with valid prices (`suggested_price > 0`, both present) contribute. A negative
margin (sale price above suggested) is clamped to `0` — the engine never rewards losses. With
`MARGIN_REF = 0.40`, an average margin of **40% or more** saturates `margin_score` to `1.0`.

### 4.3 The candidate threshold

```python
is_candidate = winner_score >= THRESHOLD     # THRESHOLD = 0.55 (fixed, not learned)
```

| Parameter | Env var | Default |
|---|---|---|
| Saturation reference | `WINNER_SAT_REF` | **`5`** |
| Margin reference | (constant `MARGIN_REF`) | **`0.40`** |
| Candidate threshold | `WINNER_SCORE_THRESHOLD` | **`0.55`** |

The `0.55` threshold is load-bearing. Because saturation carries 70% of the weight, a concept
needs to be genuinely thin on competition to clear the bar. For example, a concept with 1
competitor and a healthy margin scores `0.70 * 0.80 + 0.30 * 1.00 = 0.86` → **candidate**,
whereas a concept with 4 competitors and the same margin scores
`0.70 * 0.20 + 0.30 * 1.00 = 0.44` → **rejected** (illustrative).

```mermaid
flowchart LR
    TC[total_competitors] -->|1 - min&#40;n/5,1&#41;| SS[saturation_score]
    PR[member prices<br/>suggested - sale] -->|avg / 0.40| MS[margin_score]
    SS -->|x 0.70| W((winner_score))
    MS -->|x 0.30| W
    W -->|>= 0.55| CAND{is_candidate}

    style SS fill:#fdebd0,stroke:#e67e22
    style MS fill:#fdebd0,stroke:#e67e22
    style W fill:#d6eaf8,stroke:#2980b9
```

Each component is persisted in `winner_score_breakdown` (the exact `saturation_score`,
`margin_score`, `avg_margin`, `saturation_competitors`, references, and threshold) so any
ranking decision can be explained after the fact.

---

## 5. Stage 4 — The `market_opportunity_score` (internal × external)

**Files:** `saturation_engine/services/market_opportunity.py` (pure combiner),
`saturation_engine/workers/market_scorer.py` (orchestration),
`saturation_engine/workers/market_trender.py` (external trend collection)

`winner_score` answers *"is supply thin and margin healthy?"* using only marketplace-internal
data. But thin supply with **no demand** is a dead product, not an opportunity. Stage 4 blends
the internal score with **external demand** signals.

### 5.1 The formula

```
market_opportunity_score = 0.60 * winner_score
                         + 0.40 * external_demand_score

external_demand_score = clamp01(
      0.55 * trend_norm            # external search interest [0,1]
    + 0.30 * ads_validation        # competitors running ads  [0,1]
    - 0.25 * external_saturation   # off-marketplace saturation [0,1]
)

is_market_validated = market_opportunity_score >= MARKET_OPP_THRESHOLD   # 0.55
```

| Weight | Value | Role |
|---|---|---|
| `w_winner` | **0.60** | internal opportunity (saturation × margin) |
| `w_external` | **0.40** | external demand |
| `w_trend` | **0.55** | external search-interest sub-weight |
| `w_ads` | **0.30** | ad-validation sub-weight (demand proven by competitor spend) |
| `w_sat` | **0.25** | **penalty** for saturation on external storefronts |
| `MARKET_OPP_THRESHOLD` | **0.55** (`MARKET_OPP_THRESHOLD` env) | validation cutoff |

Two things to highlight:

1. **`external_saturation` enters with a minus sign.** Saturation outside the marketplace
   (e.g. many independent storefronts already selling the concept) *subtracts* from demand. This
   is the second saturation channel — internal competitor count drives `winner_score`, while
   off-marketplace saturation discounts the external demand component.
2. **Graceful degradation.** With no external data, `external_demand_score = 0` and the score
   degrades cleanly to `0.60 * winner_score`. The engine never crashes or blocks on missing
   third-party signals.

### 5.2 Where the external signals come from

`gather_external_signals(cluster)` is a thin, exception-tolerant IO layer that normalizes
everything to `[0, 1]`:

| Signal | Source | Normalization |
|---|---|---|
| `trend_norm` | latest `MarketIntelligenceLog(source='google_trends', data_point='trend_score')` | `value_numeric / 100` |
| `ads_validation` | latest market-analysis report | `competitors_with_ads / max(direct + indirect, 1)` |
| `external_saturation` | latest market-analysis report | `market_saturation_score` (already `[0,1]`) |

Any read failure falls back to `0` for that signal — the same fail-open philosophy as the loader
filter.

### 5.3 The external trend collector

`market_trender.py` is the worker that populates `trend_norm`. It walks **candidate** clusters
(`is_candidate=True`), derives a clean search keyword from the concept name (stripping logistics
and marketing noise, capping at 5 words), queries an external search-interest index for the
configured geography/timeframe, and persists the mean interest (`0–100`) as a
`MarketIntelligenceLog`. It is defensive about rate limits (exponential backoff on HTTP 429),
caches per keyword (`MARKET_TRENDER_CACHE_DAYS`, default 7), and degrades cleanly if the trends
dependency is absent. The blended score itself lives in `market_scorer`; the trender only feeds
it evidence.

### 5.4 The full Stage-4 cycle

Per stale candidate cluster, `market_scorer.run_cycle` does:

```mermaid
flowchart TD
    A[snapshot competitor_count<br/>&#40;internal saturation evidence&#41;] --> B[read oldest count in 21d window]
    B --> C[evaluate_saturation_growth<br/>=> saturation_growing flag]
    D[gather_external_signals<br/>trend / ads / external_saturation] --> E
    F[winner_score &#40;Stage 3&#41;] --> E[compute_market_opportunity]
    C --> G[breakdown += saturation_growing]
    E --> G
    G --> H[persist: market_opportunity_score,<br/>is_market_validated, breakdown]

    style A fill:#fdebd0,stroke:#e67e22
    style E fill:#d6eaf8,stroke:#2980b9
    style H fill:#d5f5e3,stroke:#27ae60
```

`market_opportunity_score`, `is_market_validated`, and the full `market_opportunity_breakdown`
(including the `saturation_growing` alert and every sub-component) are written back to the
cluster via batched `bulk_update`.

---

## 6. The saturation fields on the cluster

For reference, the saturation-relevant state lives on `UniqueProductCluster`
(`saturation_engine/models/clustering.py`):

| Field | Type | Meaning |
|---|---|---|
| `total_competitors` | int (default 1) | competitor count — the raw saturation input |
| `competition_tier` | char (`LOW`/`MID`/`HIGH`/`SATURATED`) | coarse saturation bucket |
| `saturation_score` | char | legacy/coarse saturation label |
| `market_saturation_level` | char | external saturation label |
| `winner_score` | decimal | Stage 3 score (saturation × margin) |
| `winner_score_breakdown` | json | audit of the Stage 3 components |
| `is_candidate` | bool | `winner_score >= 0.55` |
| `market_opportunity_score` | decimal | Stage 4 blended score |
| `market_opportunity_breakdown` | json | audit incl. `saturation_growing` |
| `is_market_validated` | bool | `market_opportunity_score >= 0.55` |

The numeric `winner_score`/`market_opportunity_score` plus their JSON breakdowns are the
machine-auditable record; `competition_tier` and the `*_level`/`saturation_score` char fields are
human-readable labels.

---

## 7. Why it generalizes

Nothing in this technique is tied to any particular marketplace. Every input is a generic
e-commerce primitive:

| Engine input | Generic meaning | Available on any marketplace? |
|---|---|---|
| `total_competitors` | size of the cluster of near-duplicate listings for one concept | yes — count listings that resolve to the same product |
| supplier `products_count` | size of a seller's catalog | yes |
| `last_seen_at` | when a listing was last observed | yes — any crawl timestamp |
| `suggested_price` / `sale_price` | reference vs. actual price → margin | yes |
| `trend_norm` | an external search-interest index | any trend/keyword API |
| `ads_validation` | fraction of competitors running ads | any ad-transparency source |
| `external_saturation` | competition on independent storefronts | any off-marketplace census |

The method itself is just arithmetic over those primitives:

1. **Cluster near-duplicates** into a concept.
2. **Count competitors** in the concept and threshold it (`> 5` = saturated; `saturation_score = 1 - min(n/5, 1)`).
3. **Snapshot the count over time** and flag concepts whose competition is growing (`> +50%` in 21 days).
4. **Combine saturation with margin** into a single internal score (`0.70 / 0.30`, candidate at `0.55`).
5. **Blend with external demand** and penalize external saturation (`0.60 / 0.40`, validated at `0.55`).

Because the clustering, the competitor count, the supplier catalog size, the margin, and the
external trend index are all marketplace-agnostic concepts, swapping the data source — any product
marketplace plus any trend/ad-intelligence provider — leaves the entire scoring stack unchanged.
Only the ingestion adapters need to know about a specific marketplace; the saturation logic does
not.

---

## 8. Tuning cheat-sheet (real defaults)

| Knob | Env var | Default | Stage |
|---|---|---|---|
| Skip saturated clusters at ingestion | `LOADER_SKIP_SATURATED_CLUSTER` | `True` | 1 |
| Cluster-saturation competitor threshold | (`cluster_saturation_threshold`) | `5` | 1 |
| Skip mass suppliers | `LOADER_SKIP_MASS_SUPPLIER` | `False` | 1 |
| Mass-supplier catalog threshold | (`mass_supplier_threshold`) | `2000` | 1 |
| Skip recently-seen | `LOADER_SKIP_RECENT` | `False` | 1 |
| Recently-seen window (h) | (`recently_seen_hours`) | `24` | 1 |
| Saturation-growth window (days) | `SAT_GROWTH_WINDOW_DAYS` | `21` | 2 |
| Saturation-growth threshold | `SAT_GROWTH_THRESHOLD` | `0.5` | 2 |
| Winner saturation reference | `WINNER_SAT_REF` | `5` | 3 |
| Winner margin reference | (`MARGIN_REF`) | `0.40` | 3 |
| Winner candidate threshold | `WINNER_SCORE_THRESHOLD` | `0.55` | 3 |
| Market-opportunity validation threshold | `MARKET_OPP_THRESHOLD` | `0.55` | 4 |

All thresholds are read from the environment at runtime, so saturation policy can be re-tuned
without code changes — and every decision is recorded in the corresponding `*_breakdown` JSON for
audit.
