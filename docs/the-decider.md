# The Decider — Cross-Supplier Duplicate Detection

> **Documento del pipeline v1 (histórico).** El pipeline vigente es v2: ver [architecture-v2.md](architecture-v2.md). El contenido original en inglés se conserva sin cambios debajo de la sección «Qué cambió en v2 y por qué».

## Qué cambió en v2 y por qué

El pipeline v2 **no usa el Decider**. La [auditoría del pipeline v1](evidencia/2026-09-24-auditoria-pipeline.md) encontró:

- **Datos de entrenamiento degenerados:** 111 filas; los 75 negativos anclados en el producto 232; los rasgos de
  texto y por imagen en 0; el modelo aprendió «visual > 0.73 ⇒ match» (H-008).
- **Fuga de etiqueta:** `title_lexical_similarity` = 50.8 % de la ganancia; el modelo sin título rendía mejor
  pero se servía el completo (H-008).
- **Placeholders físicos como señal fuerte:** peso 1.00 en el 92 % del seed; `_ratio_min_max` daba 1.0 cuando
  ambos valores eran 0 (H-009, H-030).
- **Nunca se evaluó contra verdad de campo** y las componentes conexas encadenaban categorías (H-010, H-015).

En su lugar, el v2 usa ([cluster-v2.md](cluster-v2.md)):

- **bandas por par** con umbrales calibrados sobre etiquetas gratuitas en el
  [estudio de similitud](evidencia/2026-09-24-similarity-study.md) (D-014, D-041);
- un **juez LLM** (`qwen3:8b`) solo en la zona gris que toca candidatos a ganador ([pair-judge.md](pair-judge.md), D-015, D-017);
- **average-linkage con vetos**, nunca componentes conexas (D-040).

Queda pendiente reentrenar un modelo por pares cuando exista un gold set humano (research 01 §1, recomendaciones 2 y 12).

---

> A LightGBM pairwise classifier that decides whether two product listings refer
> to the **same underlying physical product**, used to cluster near-duplicate
> listings that different suppliers publish across the marketplace.

This document is a technical deep-dive into the model and the machinery around
it: the feature engineering, the weak-supervision labelling, the model and its
registry, how it plugs into the clustering worker, and — importantly — how it is
**honestly evaluated** with cluster-level coreference metrics.

---

## 1. Problem: entity resolution over a noisy marketplace

On a dropshipping marketplace, the *same* physical product is listed many times.
Different suppliers import the same item, write their own titles, set their own
prices, upload their own (sometimes identical, sometimes re-shot) photos, and
fill in physical attributes inconsistently or not at all. There is **no shared
catalog key** we can trust: barcodes and external codes are mostly empty,
taxonomy fields are largely unpopulated, and titles are free text in Spanish with
SEO noise ("ENVÍO GRATIS", "DESPACHO PRIORITARIO", emojis, variant suffixes).

To measure **market saturation** — how many distinct competitors sell the same
product — we must first answer the deduplication question: *are listing A and
listing B the same product?* This is a classic **entity resolution / record
linkage** problem, and at clustering time it becomes a **coreference** problem:
partition all listings into clusters where each cluster is one physical product.

The naive approach (the legacy path, still in the codebase) scores a pair with a
hand-tuned linear formula `w_visual · visual + w_text · text` plus rescue rules.
It works, but the weights are guessed, the thresholds are global, and there is no
principled way to add a 3rd, 5th, or 20th signal. **The Decider replaces that
linear formula with a learned model** that fuses ~22 heterogeneous signals and
outputs a calibratable probability of "same product".

```mermaid
flowchart LR
    A[Listing A] --> F[Feature Builder<br/>22 pairwise features]
    B[Listing B] --> F
    F --> D{Decider<br/>LightGBM}
    D -->|p >= 0.85| M[MATCH]
    D -->|p <= 0.30| N[NO_MATCH]
    D -->|gray zone| G[LLM arbiter]
```

---

## 2. Feature engineering

The pairwise feature vector is built by `services/feature_builder.py`
(`compute_features(product_a, product_b, **preloaded) -> dict`). It returns
**exactly 22 features**, grouped into eight families. The canonical column order
lives in `services/decider_predictor.py::FEATURE_COLUMNS` and is the single
source of truth shared by the trainer and the predictor.

A deliberate design choice runs through the whole module: **`compute_features`
does no database I/O**. Every embedding, category set, and image vector is passed
in as a keyword argument by the caller, which bulk-preloads them once per batch.
This is what makes the feature builder safe to call millions of times inside the
clustering worker without N+1 query blow-up.

### 2.1 Visual signals (4)

Images are embedded with a SigLIP vision encoder (1152-d, L2-normalized). Two
products carry a **centroid** vector (the average of their image embeddings) and
optionally a list of **per-image** vectors.

| Feature | Meaning |
|---|---|
| `visual_centroid_cosine` | cosine between the two product image centroids |
| `visual_max_per_image_cosine` | max cosine over the A×B cartesian product of per-image vectors |
| `visual_min_per_image_cosine` | min over the same cartesian product |
| `visual_avg_per_image_cosine` | mean over the same cartesian product |

The per-image triple (max/min/avg) captures cases the centroid hides: e.g. two
listings that share *one* identical product photo but pad it with different
lifestyle shots — `max` stays high while the centroid is dragged down.

### 2.2 Text signals (2)

| Feature | Meaning |
|---|---|
| `text_embedding_cosine` | cosine between MiniLM-L12 multilingual title/description embeddings (384-d, L2-norm) |
| `title_lexical_similarity` | `difflib.SequenceMatcher` ratio over lowercased, stripped titles |

The embedding cosine is semantic (handles synonyms / reordering); the lexical
ratio is a cheap surface-form backstop that catches near-identical strings the
embedding might smooth over.

### 2.3 Physical signals (3)

Suppliers report weight and L×W×H dimensions — when the product has been
*enriched* via the detail endpoint.

| Feature | Meaning |
|---|---|
| `weight_ratio` | `min/max` of the two weights |
| `dimensions_volume_ratio` | `min/max` of the two L·W·H volumes |
| `dimensions_max_side_ratio` | `min/max` of the two longest sides |

These three are **NaN when any operand is missing** (see §2.9) — the absence of
enrichment is itself a signal, and LightGBM consumes NaN natively.

### 2.4 Taxonomy signals (2)

| Feature | Meaning |
|---|---|
| `same_taxonomy_concept` | 1 if both products share a non-null concept label |
| `same_taxonomy_industry` | 1 if both share a non-null industry label |

These fields are mostly unpopulated today, so both features are usually 0; they
are kept because the schema and the upstream classifier are expected to fill them
over time, at which point they become strong block-level priors.

### 2.5 Category overlap (1)

| Feature | Meaning |
|---|---|
| `category_overlap_jaccard` | Jaccard of the two products' marketplace category-id sets |

### 2.6 Attribute signals (2)

Listings carry a free-form `attributes` list of key/value dicts (color, material,
size...).

| Feature | Meaning |
|---|---|
| `attribute_keys_overlap` | count of attribute *keys* present in both |
| `attribute_values_jaccard` | Jaccard over the `(key, value)` pairs of both |

### 2.7 Code signals (3)

| Feature | Meaning |
|---|---|
| `bar_code_match` | 1 if both barcodes are present, non-empty, and equal |
| `external_code_exact_match` | 1 if external codes are byte-equal |
| `external_code_normalized_match` | 1 if equal after lowercasing and stripping `-`/spaces |

When a code is absent the feature is **0, not NaN**: a missing code is not
evidence of sameness ("I don't know" is encoded as "I don't assert a match").

### 2.8 Price, supplier, logistics, variations (5)

| Feature | Meaning |
|---|---|
| `price_ratio` | `min/max` of the two suggested prices (NaN if either missing) |
| `provider_same` | 1 if both listings come from the same supplier |
| `n_shared_warehouses` | size of the intersection of fulfilment warehouse ids |
| `variation_count_ratio` | `min/max` of the number of variations (NaN if either is `None`; **1.0 if both are 0** — same count = max similarity) |
| `variation_value_overlap` | Jaccard over the set of variation *values* (e.g. `{"rojo", "azul", "m", "l"}`) |

`provider_same` deserves a note: it is computed and exposed to the model, but at
**dataset build time** any pair with `provider_same == 1` is *dropped* — two
listings from the same supplier are trivially related and would pollute the
saturation signal. So in training the feature is effectively constant 0; it earns
its keep as a guard rail in the live pipeline.

### 2.9 Null philosophy: "missing is a signal"

The module distinguishes two kinds of absence, encoded in
`decider_predictor._NAN_DEFAULT_FEATURES`:

- **NaN-default features** — `weight_ratio`, `dimensions_volume_ratio`,
  `dimensions_max_side_ratio`, `price_ratio`, `variation_count_ratio`. A missing
  operand here usually means *the product was never enriched*. NaN is preserved
  all the way into LightGBM, which learns its own split direction for missing
  values. "Has no weight" becomes a learnable feature, not a silent 0.
- **Zero-default features** — everything else. A missing code / embedding / set
  collapses to `0.0`, meaning "no positive evidence".

The predictor's `_row_from_features` re-applies this contract defensively, so the
dict key order is irrelevant and any feature the caller forgot is filled with the
correct default rather than crashing.

---

## 3. Labels: weak supervision without a human-labelled corpus

There is no hand-annotated training set of "these two listings are the same
product" — labelling tens of thousands of pairs by hand is exactly the cost we
are trying to avoid. Instead, `services/dataset_builder.py` mints **weak labels**
from cheap, high-precision heuristics, stratified by `source` so every row
carries a provenance tag.

A rule applies to **every** strata: **only pairs across *different* suppliers are
considered.** Same-supplier pairs are excluded everywhere.

### Positive strata

| `source` | Rule |
|---|---|
| `title_exact` (P1) | normalized title identical across two suppliers, after filtering "trash" titles |
| `sku_ean` (P2) | an EAN-like SKU (`^\d{12,}$`, not all-zeros) shared across two suppliers |
| `weak_sim` (P3) | `visual_centroid_cosine ≥ 0.90` **and** `text_embedding_cosine ≥ 0.85` across suppliers |

Title normalization lowercases, strips, and collapses internal whitespace.
`is_trash_title` rejects titles shorter than 8 chars, known SEO junk keywords
("envío gratis", "despacho prioritario", "test", "demo"…), and zero-price-looking
strings — so a coincidental match on "ENVÍO GRATIS" never becomes a positive.

### Negative strata

| `source` | Rule |
|---|---|
| `neg_easy` (N1) | different raw `product_type`, different supplier — obviously unrelated |
| `neg_hard` (N2) | `visual_centroid_cosine ∈ [0.50, 0.75]`, **different** normalized title, different supplier |

The hard negatives are the most valuable rows in the set: products that *look*
somewhat alike but are genuinely different (the classic "two black wireless
earbuds that are not the same model"). They force the model to learn the
boundary instead of collapsing visual similarity into identity.

### Balance and assembly

`assemble_dataset` targets a roughly balanced set (~30–50% positives) and does
**not** inflate negatives artificially. It sizes negatives off the positive
count (`target_neg = max(n_positives, 50)`), generates all strata, computes the
22 features per pair, drops `provider_same == 1` pairs, and emits rows of:

```
{ ...22 features, is_match, product_id_a, product_id_b, source, generated_at }
```

```mermaid
flowchart TD
    P[All cross-supplier listings] --> T[title_exact +]
    P --> S[sku_ean +]
    P --> W[weak_sim +]
    P --> NE[neg_easy -]
    P --> NH[neg_hard -]
    T & S & W & NE & NH --> FB[compute_features per pair]
    FB --> DS[(Labelled dataset<br/>27 columns)]
```

### Honest caveat: title leakage

Because `title_exact` is both a **label source** and `title_lexical_similarity`
is a **feature**, the prototype is contaminated by **title leakage**: the model
can shortcut "same title ⇒ match", inflating offline scores. This is documented
in the codebase (see the banner in `workers/clusterizer.py` and
`01-decisiones.md`) and is *the* reason the live Decider path ships **disabled by
default** (§5). The clean fixes — holding title features out for `title_exact`
rows, or training a leakage-free variant and logging both — are tracked work, not
hidden. Calling this out is the difference between a demo metric and an honest
one.

---

## 4. The model: LightGBM + a versioned registry

### Why LightGBM

The feature space is small (22), heterogeneous (cosines in `[-1,1]`, ratios in
`[0,1]`, integer counts, binary flags), and **riddled with NaNs by design**.
Gradient-boosted trees are the natural fit: they need no scaling, handle mixed
scales and missing values natively, are cheap to train and serve, and give
`feature_importances` (gain) for free — which matters for a portfolio piece where
*explaining* the model is half the point. LightGBM specifically gives fast
training and native NaN handling.

### Class imbalance

The dataset builder keeps the set near-balanced, so extreme imbalance is avoided
upstream rather than papered over. The remaining skew is handled at train time
with LightGBM's standard levers (e.g. `scale_pos_weight` / `class_weight`) and,
critically, by **not optimizing for raw accuracy** — the headline metric is
`precision_at_recall_95` (§6), because in clustering a false-positive match is far
more expensive than a miss: one bad edge can fuse two real products into one
cluster via transitivity (§5.3).

### The registry: `DeciderModelVersion`

Every training run inserts one row into `decider_model_versions`
(`models/decider.py`). The registry is what turns "a `.pkl` on disk" into an
operable, rollback-able model:

| Column | Purpose |
|---|---|
| `version_id`, `trained_at`, `algorithm` | provenance |
| `dataset_path`, `dataset_size` | exactly which data trained it |
| `f1_macro`, `precision_at_recall_95` | **real** validation metrics, not inflated |
| `file_path` | path to the joblib `.pkl` artifact |
| `feature_importances` | `{feature: gain}`, top-N, for explainability |
| `hyperparams` | full LightGBM config + split config |
| `metrics_extra` | confusion matrix, per-class F1, leakage notes, ablations |
| `is_active` | the one row the predictor serves in production |
| `notes` | free text |

The serialized artifact is a dict — `{"model", "feature_columns", "version_id",
"trained_at", "metadata"}` — so the **feature column order travels with the
model**, never drifting from the trainer.

**Rollback is a single boolean flip.** Set `is_active=True` on an older row and
the predictor picks it up; no redeploy, no file shuffling.

### Serving: `DeciderPredictor`

`services/decider_predictor.py` wraps inference:

```python
pred  = DeciderPredictor.load_active()        # the is_active=True row, cached by version_id
proba = pred.predict_proba(features_dict)     # float in [0, 1] = P(match)
```

`load_active` caches the loaded model keyed by `version_id` (thread-safe via a
lock); when the active row changes the cache invalidates and reloads, so a
rollback is reflected without restarting the worker. Inference re-orders the
feature dict to `FEATURE_COLUMNS`, applies the null contract, finds the positive
class by `classes_` (robust to label ordering), and exposes a vectorized
`predict_proba_batch`.

---

## 5. Integration with the clusterizer

The clustering worker (`workers/clusterizer.py`) has **two code paths behind a
feature flag**, so the new model never destabilizes production:

```python
def _flag_use_decider(default=False):
    raw = os.getenv("CLUSTERIZER_USE_DECIDER")
    return default if raw is None else raw.strip().lower() in ("1","true","yes","on")
```

- **`CLUSTERIZER_USE_DECIDER` unset/false (default):** the **legacy** linear
  path runs (`run_hybrid_clustering`) — unchanged, untouched.
- **`true`:** the **Decider** path (`HybridClusterizer._run_decider_cycle`)
  runs.

In legacy mode none of the Decider dependencies are even imported (lazy init), so
the rollback is genuinely free. Default-off is intentional: the active prototype
still has the title leakage of §3.4, and the goal of the integration is to land
*correct* code, not to flip it on blindly.

The new path is the textbook ER pipeline: **blocking → pairwise decide →
connected components.**

```mermaid
flowchart LR
    T[Target listings<br/>no cluster yet] --> BL[BlockingEngine<br/>7 recall lanes]
    BL --> PR[compute_features +<br/>Decider.predict_proba]
    PR --> DEC{proba}
    DEC -->|>= 0.85| MA[MATCH edge]
    DEC -->|<= 0.30| NO[NO_MATCH]
    DEC -->|gray 0.30-0.85| LLM[Ollama arbiter]
    LLM -->|yes| MA
    LLM -->|no / N/A| NO
    MA --> CC[ClusterBuilder<br/>connected components]
    CC --> DB[(clusters +<br/>memberships)]
```

### 5.1 Blocking — high recall, 7 lanes

Comparing all O(N²) pairs is infeasible and pointless. `BlockingEngine`
(`clusterizer_components/blocking_engine.py`) generates a candidate set per target
via **7 independent lanes**, unioned together:

1. **Visual KNN** — top-K cosine neighbors over `product_embeddings` (1152-d).
2. **Text KNN** — top-K cosine neighbors over `product_text_embeddings` (384-d).
3. **bar_code** equality (exact).
4. **external_code** equality (exact or normalized).
5. **Physical** — products with weight inside a ±tolerance band.
6. **taxonomy_concept** bucket.
7. **taxonomy_industry** bucket.

Each lane is wrapped in `try/except` and returns `set()` on failure or empty
data, so a dead lane (codes/taxonomy are mostly empty today) **never** takes
blocking down. Defaults are env-tunable (`visual_top_k=30`, `text_top_k=30`,
weight tol `0.15`, dim tol `0.20`, hard cap `max_candidates=200`). The philosophy
is **recall-first**: blocking must not lose true positives; precision is the
Decider's job. KNN is brute-force `<=>` today (fine at ~2.4K vectors); a runbook
note documents the HNSW index migration for scale.

### 5.2 Pairwise decide + the gray zone

For each unique `(target, candidate)` pair the worker builds the 22 features
(from the bulk-preloaded embeddings/categories) and calls
`predictor.predict_proba`. `_resolve_decision` maps the probability to a verdict
with **two thresholds**:

| Condition | Decision | `match_method` |
|---|---|---|
| `proba >= 0.85` (`CLUSTERIZER_MATCH_THRESHOLD`) | MATCH | `DECIDER_MATCH` |
| `proba <= 0.30` (`CLUSTERIZER_NO_MATCH_THRESHOLD`) | NO_MATCH | `DECIDER_NO_MATCH` |
| `0.30 < proba < 0.85` (**gray zone**) | escalate to LLM | see below |

The gray zone is the model honestly saying "I'm not sure". Rather than guess, the
worker calls `OllamaArbiter` (`clusterizer_components/ollama_arbiter.py`), a small
local Llama 3.2 prompt that judges the two listings from title / concept / weight
/ price and returns strict JSON `{match, confidence, reasoning}`:

- LLM says **match** → MATCH, `LLM_VERIFIED`
- LLM says **no** → NO_MATCH, `LLM_NO_MATCH`
- LLM **unavailable / undecided** → NO_MATCH, `NEEDS_AUDIT` (the pair is *not*
  grouped; it is flagged for human review)

The arbiter resolves its endpoint lazily and degrades gracefully (timeout / bad
JSON / no endpoint ⇒ `available: False`), so a missing LLM downgrades gray-zone
pairs to "audit" instead of crashing the cycle. Every gray-zone call also writes
an `AIFeedback` row (with `decider_proba`, LLM confidence, reasoning) so the human
audit queue and future re-training data accumulate automatically. Every pair —
match or not — is logged to `ClusterDecisionLog` with the full 22-feature JSON,
the proba, the method, and the active thresholds/version, making each decision
fully reconstructable.

### 5.3 Connected components — why, not Louvain

`ClusterBuilder.build_clusters` (`clusterizer_components/cluster_builder.py`)
takes the MATCH edges and runs **connected components** on the undirected graph:
if A–B and B–C are matches, `{A, B, C}` is one cluster even though A–C was never
compared directly. The decision is explicit in the code: the problem is *entity
resolution* — each cluster is **one** product identity — and the transitivity of
"is the same SKU" is exactly what connected components model. Community detection
(Louvain/Leiden) was rejected: it can split a legitimate cluster or fuse two real
products through a weak bridge, and it needs a tuned resolution parameter.
Connected components is deterministic, hyperparameter-free, and O(V+E).

The known cost — a single false-positive edge can chain-fuse two clusters — is
mitigated exactly by the design above: a **high** match threshold (0.85), the
gray-zone LLM, and blocking bounding the graph. The builder prefers
`scipy.sparse.csgraph.connected_components` and falls back to a pure-Python
union-find (with path compression) if scipy is absent, so the worker never dies
on a missing dependency. Multi-member components become clusters; targets with no
MATCH edge become singleton "orphan" clusters (tagged `NEEDS_AUDIT` if their only
verdict was gray-zone).

---

## 6. Evaluation: honest cluster-level metrics

A pairwise accuracy number would be both leaky and misleading — the product we
ship is *clusters*, so we evaluate *clusters*. `services/eval_runner.py` +
`services/cluster_metrics.py` + `models/eval.py` implement an evaluation that is
deliberately hard to fool.

### 6.1 The eval set

`WinnerProductsEvalPair` stores pairs annotated `MATCH` / `NO_MATCH` /
`AMBIGUOUS`, each with a `split` (`train`/`val`/`test`), a `difficulty_tier`
(`easy`/`corner_case`/`unseen`), and a `candidate_source`
(`title_exact`/`visual_knn`/`neg_easy`/`corner_case`). Sampling across sources and
difficulties is what makes the set cover the *real* distribution rather than only
the easy wins. A `unique_together(pid_a, pid_b)` constraint and DB check
constraints on label/split/difficulty keep it clean.

### 6.2 What `run_eval` does

`run_eval(decider_version_id=None, split='test', persist=True)` runs the **real**
pipeline (blocking → Decider → connected components) over the annotated split,
**in memory** — it never writes clusters to production tables — and computes:

1. **GOLD partition** — annotated MATCH pairs → connected components → a
   `{pid: gold_label}` map; everything else in the split becomes a singleton.
   `AMBIGUOUS` pairs are excluded from gold and from pair metrics.
2. **PRED partition** — blocking restricted to the split, features,
   `predict_proba`, threshold at MATCH, connected components → `{pid: pred_label}`.
3. Gold and pred cover **exactly the same set of product ids**, which is what
   makes B-cubed and CEAFE well-defined.

### 6.3 The metrics (`cluster_metrics.py`)

| Metric | What it measures |
|---|---|
| **B-cubed F1** (Bagga & Baldwin, 1998) | item-level precision/recall: for each listing, how much of its predicted cluster is correct, and how much of its true cluster it recovered |
| **CEAFE F1** (Luo, 2005) | optimal 1-to-1 alignment between gold and pred clusters via the Hungarian algorithm, scored by `φ(g,p)=2|g∩p|/(|g|+|p|)` |
| **Pairwise F1** | precision/recall over intra-cluster pairs |
| **precision@recall=0.95** | the max precision achievable while keeping recall ≥ 0.95 — the headline number, because high recall with controllable precision is what a fusion-averse clustering needs |
| **coverage** | fraction of split listings that landed in a multi-member predicted cluster |
| **gray_zone_rate** | fraction of evaluated pairs whose proba fell in `[0.30, 0.85]` |

B-cubed and CEAFE are deliberately chosen because they are **standard coreference
metrics** with known failure modes, not bespoke scores invented to flatter the
model. Both have pure-Python fallbacks (the Hungarian assignment is implemented
in numpy from scratch, with a scipy fast path) so the eval runs anywhere.

Pairwise F1 and precision@recall are computed with **`predict_proba` directly,
without blocking**, so they isolate the *model's* discrimination from the
recall ceiling that blocking imposes. B-cubed/CEAFE, by contrast, measure the
*whole pipeline* end-to-end. Reporting both separates "is the model good?" from
"is the system good?".

### 6.4 The eval report

Each run persists a `WinnerProductsEvalReport` (one row per version × split) with
`b_cubed_f1`, `ceafe_f1`, `pair_f1`, `precision_at_recall_95`, `coverage`,
`gray_zone_rate`, and the full result dict in `raw_metrics`. Persistence is
wrapped so it can never take the eval down, and an empty split yields a clean
zero-report rather than an exception. Tests inject fake predictors/blocking/
builders so the aggregation logic is verified without a GPU or an embedding DB.

```mermaid
flowchart TD
    EP[(EvalPairs<br/>annotated split)] --> GOLD[Gold partition<br/>MATCH -> components]
    EP --> PRED[Pred partition<br/>blocking+Decider -> components]
    GOLD --> M[b-cubed / CEAFE / pairwise]
    PRED --> M
    M --> R[(EvalReport<br/>per version x split)]
```

---

## 7. Summary

The Decider turns a guessed linear formula into a **learned, versioned,
rollback-able** model for cross-supplier product deduplication:

- **22 engineered pairwise features** across visual, text, physical, taxonomy,
  category, attribute, code, price/supplier/logistics and variation families,
  with a disciplined "missing is a signal" null contract.
- **Weak supervision** from cross-supplier title/SKU/similarity heuristics and
  hard visual negatives — no hand-labelled corpus required — with the title
  leakage of the prototype **documented, not hidden**.
- **LightGBM** for its native NaN handling, mixed-scale robustness, and free
  explainability, served from a registry where activating a model is one boolean.
- A clean **blocking → pairwise decide → connected components** pipeline behind a
  feature flag (default off), with an LLM arbiter for the gray zone and full
  per-decision audit logging.
- **Honest, cluster-level evaluation** (B-cubed, CEAFE, pairwise F1,
  precision@recall=0.95) on a stratified, split-aware eval set, run in memory and
  snapshotted per model version.

> Numbers such as the ~2.4K vector scale and the 30/50% balance target are taken
> from code defaults and comments; any specific F1/precision figure a reader sees
> elsewhere should be read off the `DeciderModelVersion` / `WinnerProductsEvalReport`
> rows, which carry the **real** validation metrics by design.
