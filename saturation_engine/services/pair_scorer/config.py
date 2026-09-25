"""Tunable settings of the pairwise scorer (Decider v2) in plain dicts.

Sources: the brief of `feat/pair-scorer-v2`, docs/evidencia/2026-09-24-similarity-study.md
(E2 scheme, T7 negatives), docs/evidencia/2026-09-24-image-hashes.md (free positives),
docs/evidencia/2026-09-25-cluster-v2.md (bands, judge policy D-015) and the
decisions D-140…D-146 of this phase.
"""

from __future__ import annotations

import copy

#: Label construction (labels.py). Every threshold here defines a label source.
LABELS_V1: dict = {
    "version": "psl-v1",
    # POSITIVE (a): cross-supplier photo matches after the generic-image filter
    # (image_duplicates.free_positive_pairs(max_hamming=...)).
    "phash_max_hamming": 2,
    # POSITIVE (b): identical title_core across suppliers AND visual_cos >= this.
    "title_core_visual_min": 0.70,
    # POSITIVE (c) / NEGATIVE (c): judge verdicts (pair_judgments).
    "judge_models": ["qwen3:8b"],  # D-015: gemma3:4b never decides; pj-v1 vision did not discriminate
    "judge_pos_prompts": ["pj-v1", "pjl-v1", "pj-v2"],
    "judge_pos_relations": ["SAME", "VARIANT"],
    "judge_pos_min_conf": 0.7,
    "judge_neg_prompts": ["pj-v2"],
    "judge_neg_relations": ["DIFFERENT_MODEL"],
    "judge_neg_min_conf": 0.8,
    "judge_neg_requires_conflict": True,
    # prompt generation order to pick the latest verdict of a pair (higher wins)
    "judge_prompt_rank": {"pj-v1": 1, "pjl-v1": 1, "pj-v2": 2},
    # NEGATIVE (a): same-supplier pairs, different title_core, disjoint Dropi categories
    # (similarity study T4 "CAT"); generic categories are ignored.
    "generic_categories": ["otro", "otros", "novedades", "accesorios", "mad"],
    # at most this many per supplier (the study capped too): one supplier (192984) alone has
    # 2,522 of the 4,471 pairs and would otherwise be most of the hard negatives (H-163)
    "same_cat_cap_per_supplier": 200,
    # ... and never a same-supplier pair with the same photo (pHash <= 4 or visual >= 0.97): a
    # template picture or a re-publication, not a clean negative (research 01 §6, H-163)
    "same_cat_exclude_phash_max": 4,
    "same_cat_exclude_visual_min": 0.97,
    # NEGATIVE (b): clear cross-supplier negatives, capped.
    "clear_neg_visual_below": 0.60,
    "clear_neg_title_below": 0.50,
    "clear_neg_cap_ratio": 1.0,  # at most ratio x (number of positives)
    "seed": 42,
}

#: Model (train.py). Small LightGBM: <= 300 trees, <= 15 leaves, >= 50 per leaf.
MODEL_V1: dict = {
    "version": "psm-v1",
    "n_estimators": 300,
    "learning_rate": 0.05,
    "num_leaves": 15,
    "max_depth": -1,
    "min_child_samples": 50,
    "subsample": 0.8,
    "subsample_freq": 1,
    "colsample_bytree": 0.8,
    "reg_lambda": 1.0,
    # class-balanced sample weights INSIDE each has_visual stratum (H-164): the free positives
    # need a photo, so a plain "balanced" weight would let has_visual stand in for the label
    "weights": "balanced_by_has_visual",
    # photo-less copies of this share of the rows (both classes) that still carry title signal
    "visual_dropout": 0.5,
    "features": None,  # None = features.MODEL_FEATURES_V1
    # +1: higher value => more likely the same product; -1: the opposite; 0: free.
    "monotone": {
        "visual_cos": 1, "visual_max_img": 1, "title_cos_minilm": 1, "title_cos_bge": 1,
        "token_jaccard": 1, "title_core_equal": 1, "price_ratio": 1, "log_price_ratio": -1,
        "phash_min_hamming": -1, "mutual_visual": 1, "mutual_title": 1, "rank_visual": -1,
        "rank_title": -1,
        # physical prior: the same article has the same weight / volume. Without it the model
        # learnt "equal volume -> different" from suppliers that repeat one box size (H-162)
        "weight_ratio": 1, "volume_ratio": 1,
    },
    "use_monotone": True,
    "n_folds": 5,
    "seed": 42,
    "n_jobs": 4,
    # "balanced" (default, D-141): title/pHash groups are masked for the positives
    # whose label they define AND for a random share of the other rows at the same
    # rate, so missingness carries no label. "naive": positives only. "none".
    "masking": "balanced",
    # weight multiplier of the rows labelled by a trusted HUMAN / CLAUDE label (pos_human / neg_human), on
    # top of the per-stratum class balance; 1.0 = ps1 (D-211: ps2 is chosen by CV on the CLAUDE labels)
    "human_weight": 1.0,
}

#: Prior of "same product" among the scored cross-supplier candidate pairs, per has_visual
#: stratum (calibrate.py). "rules_anchor" (default, D-143): share of the stratum that BANDS_V1
#: accepts; "em" (Saerens) and "mpe" (top-tail mixture proportion) are reported alongside.
PRIOR_V1: dict = {
    "version": "psp-v1",
    "method": "rules_anchor",
    "mpe_tpr": 0.5,  # MPE ratio read at the median score of the labelled positives
    "isotonic_pseudo_count": 2.0,  # Bayesian shrinkage of each isotonic block toward pi_L
}

#: Bands on the calibrated probability (calibrate.py / predict.py).
BANDS_PS_V1: dict = {
    "version": "psb-v1",
    "reject_below": 0.05,
    "accept_at": 0.90,
    "max_fpr": 0.01,  # accept threshold is raised until FPR on hard negatives <= this
    # alternative reject threshold reported next to the nominal one: the largest p that keeps
    # at most this share of the labelled positives (out of fold) below it
    "max_fnr": 0.02,
}


def merged(base: dict, **overrides) -> dict:
    """Deep copy of a config dict with top-level overrides (None values are ignored)."""
    out = copy.deepcopy(base)
    for k, v in overrides.items():
        if v is not None:
            out[k] = v
    return out
