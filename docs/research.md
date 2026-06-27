# Research notes & bibliography

The hard parts of this project weren't the plumbing — they were two research
problems: **resolving near-duplicate product listings** (entity resolution over
noisy, multimodal data) and **measuring market saturation** in a way that
actually predicts opportunity. This document records the research that informed
the design decisions, organized by the problem it addressed.

> Living document — being expanded with the full reading list and notes.
> Each section states the **problem**, the **approach taken**, and the
> **sources** that informed it.

---

## Problem 1 — Fine-grained product matching with a generic visual backbone

**The barrier.** A general-purpose vision backbone (SigLIP) understands "backpack"
as a broad concept but does **not** separate the many near-identical sub-variants
of the same product that coexist on a marketplace. Cosine similarity between two
*different* variants comes out too high, so naïve visual nearest-neighbours
over-merge distinct products.

**Approaches studied.**
- A trained **linear projection** on top of the frozen backbone to specialize the
  embedding space to the domain, rather than fine-tuning the whole tower.
- **Supervised contrastive learning (SupCon)** with **source-aware sampling**:
  two listings from the *same supplier* are almost never the same physical SKU
  (a supplier doesn't compete with itself), so they are reliable in-batch
  negatives — which solves the positive cold-start for contrastive training.
- **Conditional Similarity Networks** as a way to learn a "personality per
  concept" (comparing two backpacks is not the same as comparing two cosmetics)
  *implicitly from data*, instead of a hand-tuned weight table.

**Sources.**
- Caron et al., *Emerging Properties in Self-Supervised Vision Transformers (DINO)*, FAIR 2021 — arXiv:2104.14294.
- Peeters & Bizer, *Supervised Contrastive Learning for Product Matching*, 2022 — arXiv:2202.02098 (source-aware sampling; SOTA on Abt-Buy / Amazon-Google / WDC).
- Khosla et al., *Supervised Contrastive Learning*, 2020 — arXiv:2004.11362.
- Veit et al., *Conditional Similarity Networks*, CVPR 2017 — arXiv:1603.07810.
- Zhai et al., *Sigmoid Loss for Language Image Pre-Training (SigLIP)*, 2023 — arXiv:2303.15343.

> _Add your notes / additional sources here._

---

## Problem 2 — Labels without a labelled corpus (cold start)

**The barrier.** There is no ground-truth "these two listings are the same
product" dataset for a fresh marketplace.

**Approach taken.** **Weak supervision**: derive noisy positives from
title-exact and SKU/EAN matches across *different* suppliers, and easy/hard
negatives from same-supplier or dissimilar pairs — then train the Decider on
those. The repo's `build_decider_dataset` command implements exactly this. The
known weakness (title-derived labels leak into a title-similarity feature) is
**measured and reported**, not hidden — see Problem 4.

**Directions for improving label quality.**
- **Active learning** targeted at the model's gray zone (the pairs it's least
  sure about — surfaced in the Match Lab UI).
- **Label propagation** over the k-NN graph of embeddings to spread a few human
  labels to many neighbours.

**Sources.**
- _To expand:_ active-learning and label-propagation references.

> _Add your notes / additional sources here._

---

## Problem 3 — Entity resolution as a pairwise model (the Decider)

**Approach taken.** Frame "same physical product?" as a **pairwise binary
classification** with ~22 engineered features (visual-centroid cosine, per-image
visual distances, text cosine, price ratio, weight/dimension ratios, supplier
signals, category overlap, code matches), scored by **LightGBM**, then assembled
into clusters with **connected components** over the confident-match pairs. The
uncertain "gray zone" is routed to a local LLM arbiter or to human review.
Full write-up: [the-decider.md](the-decider.md).

**Sources.**
- Konda et al., *Magellan: Toward Building Entity Matching Management Systems*, VLDB 2016 (blocking → pairwise matching pipeline).
- Mudgal et al., *Deep Learning for Entity Matching*, SIGMOD 2018.
- Ke et al., *LightGBM: A Highly Efficient Gradient Boosting Decision Tree*, NeurIPS 2017.

> _Add your notes / additional sources here._

---

## Problem 4 — Honest evaluation of clustering

**The barrier.** Clustering quality is easy to fool yourself about; pairwise
accuracy hides over/under-merging.

**Approach taken.** A held-out **evaluation set** of human-labelled pairs and
**cluster-level metrics** — **B-cubed** (precision/recall per element) and
**CEAFE** (entity alignment) — instead of raw pairwise accuracy. The training
command also runs a **label-leakage analysis** that quantifies how much a single
feature (title similarity) inflates the score, and reports the honest number.

**Sources.**
- Bagga & Baldwin, *Algorithms for scoring coreference chains (B-cubed)*, 1998.
- Luo, *On Coreference Resolution Performance Metrics (CEAF)*, HLT/EMNLP 2005.
- Amigó et al., *A comparison of extrinsic clustering evaluation metrics based on formal constraints*, Information Retrieval 2009.

> _Add your notes / additional sources here._

---

## Problem 5 — Market saturation as an opportunity signal

**Approach taken.** Treat the **number of distinct suppliers** selling a resolved
concept as the core saturation signal, blend it with margin into a `winner_score`,
and cross internal saturation with **external demand** (search-trend signals) into
a `market_opportunity_score`. Full write-up:
[saturation-detection.md](saturation-detection.md).

> _Add your notes / additional sources here._

---

_Maintained by the author. Citations are to public papers; nothing here is
specific to any one marketplace._
