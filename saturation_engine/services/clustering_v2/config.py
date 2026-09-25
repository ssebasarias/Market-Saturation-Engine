"""All tunable thresholds of clustering v2 in plain dicts (the orchestrator tunes here).

Sources: D-014 (adopts D-040…D-044), D-041 (bands), D-109 (pHash needs visual),
docs/evidencia/2026-09-24-similarity-study.md (T9–T12) and the decisions
D-060…D-069 of this phase.
"""

from __future__ import annotations

import copy

#: Pair bands (D-041 + D-109 + D-040 no-visual path). Cosines are the
#: `candidate_pairs` columns: `visual_cos` (SigLIP centroid) and
#: `title_cos_minilm` (MiniLM over `title_clean`; bge-m3 has a lower scale, H-106).
BANDS_V1: dict = {
    "version": "bands-v1",
    # fused = w_visual * visual_cos + w_title * title_cos_minilm (title only when visual is null)
    "w_visual": 0.6,
    "w_title": 0.4,
    # --- ACCEPT rules (any of) ------------------------------------------------
    "visual_accept": 0.953,  # q99 of same-supplier negatives (T11)
    "phash_accept_max": 4,  # pHash Hamming <= 4 ...
    "phash_visual_min": 0.783,  # ... and the visual does not contradict it (D-109)
    "title_exact_visual_min": 0.70,  # title_core equal and visual >= 0.70
    "gray_visual_min": 0.783,  # lower edge of the visual gray band (q05 of POS_T)
    "title_accept": 0.867,  # in the band: title >= q99 of NEG_CAT ...
    "jaccard_accept": 0.81,  # ... or token Jaccard >= 0.81 (FPR 0 in E2)
    # no-visual path (D-040): title >= 0.95 or Jaccard >= 0.81
    "text_only_title_accept": 0.95,
    "text_only_jaccard_accept": 0.81,
    # --- REJECT rules -----------------------------------------------------------
    "reject_visual_below": 0.783,  # visual < 0.783 ...
    "reject_title_below": 0.95,  # ... and title < 0.95
    "price_ratio_min": 0.25,  # min/max price < 0.25 (x4 gap) unless title_core equal
    # no visual: title below this is REJECT, between it and the text-only accept is GRAY
    "no_visual_gray_title_min": 0.867,
    # --- edge weights in the clustering graph --------------------------------
    # accepted edges weigh max(fused, floor): an accepted pair must be able to join
    # two singletons at the product cut (D-062); judge floor 0.90 is the brief's.
    "accept_weight_floor": {
        "AUTO_ACCEPT": 0.88,
        "PHASH": 0.88,
        "TITLE_EXACT": 0.88,
        "JUDGE_TEXT": 0.90,
        "JUDGE_VISION": 0.90,
        "HUMAN": 0.95,
    },
    "same_supplier_factor": 0.5,  # soft cannot-link: same-supplier edge = fused * 0.5
    # vetoes: a merged cluster may never contain a REJECT pair with these reasons
    "veto_reasons": ["JUDGE_DIFFERENT", "HUMAN_DIFFERENT"],
}

#: Agglomerative clustering (D-040/D-014 + D-061…D-064).
CLUSTER_V1: dict = {
    "version": "cluster-v1",
    "cut": 0.85,  # average-linkage cut on edge weights (missing edge = 0)
    "max_size": 200,  # clusters above this are re-clustered with a tighter cut
    "tighten_step": 0.01,
    # same-supplier variants (D-063): a singleton whose near-duplicate listing of the
    # SAME supplier is in another cluster joins it (adds no supplier), and leftover
    # same-supplier near-duplicates are average-linked among themselves.
    "variant_attach": True,
    "variant_min_fused": 0.92,
    "component_alarm": 50,  # diagnostic only: connected component of the ACCEPT graph
}

#: FAMILY level (D-065).
FAMILY_V1: dict = {
    "version": "family-v1",
    "cut": 0.80,  # average-linkage on bge-m3 cosine between PRODUCT representatives
    "knn_k": 30,
    "edge_min": 0.70,  # rep-rep edges kept for the averages
    "max_size": 400,
    "tighten_step": 0.01,
    "min_children_without_concept": 2,  # a FAMILY row needs >= 2 PRODUCT clusters or a concept
}

#: Judge in the gray zone (D-066, D-067).
ARBITER_V1: dict = {
    "version": "arbiter-v1",
    "text_model": "gemma3:4b",
    "vision_model": "qwen2.5vl:7b",
    "max_per_prompt": 8,  # listwise
    "escalate_conf_below": 0.6,
    "escalate_on_guard": True,  # SAME/VARIANT downgraded by the consistency guard -> escalate
    "vision": True,
    "budget_minutes": 60.0,
    "max_pairs": None,
    "max_consecutive_failures": 3,
    "priority_classes": ["a", "b"],
}


def merged(base: dict, **overrides) -> dict:
    """Deep copy of a config dict with top-level overrides (None values are ignored)."""
    out = copy.deepcopy(base)
    for k, v in overrides.items():
        if v is not None:
            out[k] = v
    return out
