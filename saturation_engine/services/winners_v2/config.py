"""Every tunable parameter of winners v2 in one dict (decisions D-070…D-079, D-148).

Sources are cited next to each value; ``docs/winners-v2.md`` explains them.
``score_winners_v2`` accepts overrides on the command line and copies the
effective values into every ``WinnerV2.breakdown["params"]``.
"""

from __future__ import annotations

import copy

#: D-145 (4) / D-148: use the calibrated P(same product) of ``pair_scores`` as the ``q`` of a
#: pending gray pair (fallback: the per-tier ``q_gray`` when the pair has no score).
USE_PAIR_SCORES = True

WINNERS_V1: dict = {
    # wv2.2: winner_score = p_low + bounded bonuses (H-153, D-153); selection unchanged.
    # wv2.3: q of a pending gray pair = p_same of pair_scores (D-148); winner_score as wv2.2.
    # wv2.4: trusted labels of pair_labels laid over the decisions build (label_overlay), verdict sources and
    #        breakdown.verification_basis with ``claude`` (D-321); a text-only cluster whose neighbours a label
    #        examined is VERIFIED, not UNVERIFIED. Scores and selection otherwise as wv2.3.
    "version": "wv2.4",
    # D-321: lay the HUMAN / CLAUDE labels that exist now over the decisions build (labels imported after the
    # build decide their pairs without rebuilding the clusters). False = the build's verdicts only (as wv2.3).
    "label_overlay": True,
    # ── sampling layer ─────────────────────────────────────────────────────
    # pi = fraction of the Dropi catalogue in the snapshot. 1.0 = "saturation
    # inside the scraped snapshot": the external coverage is unknown until the
    # scraper runs again (D-008). R04 §2.2 shows what pi < 1 does (0.115 -> P(S<=2|k=1) = 0.31).
    "pi": 1.0,
    # ── clustering-error layer ─────────────────────────────────────────────
    # "explicit": rho = recall of retrieval (duplicates never retrieved), and the
    #             retrieved-but-unresolved candidates enter as pending units (q_j).
    # "rho":      spec shortcut without pending units: rho drops from rho_base to
    #             rho_base - rho_gray_delta with the fraction of unresolved gray pairs.
    "error_model": "explicit",
    # rho = P(a true duplicate supplier is retrieved AND not auto-rejected), i.e. it ends
    # up merged or pending. Visual path: visual-lane recall of the silver positives at
    # 0.78 (retrieval evidence §9: 0.922) x share of duplicates above the reject edge
    # 0.783 (similarity study §5.4: 95 %) = 0.876 -> 0.88.
    "rho_visual": 0.88,
    # Text-only path (no visual embedding): a title lane retrieves 71.1 % of the 3,897
    # image-defined cross-supplier duplicates, but only 18.3 % pass the no-visual band rule
    # (title >= 0.867 or Jaccard >= 0.81); the rest are auto-REJECTed (H-07x). -> 0.18.
    "rho_text_only": 0.18,
    "rho_min": 0.05,
    # "rho" mode: rho_base - 0.17 when every gray pair of the cluster is unresolved
    # (orchestrator brief: 0.92 -> 0.75), floored at rho_min.
    "rho_gray_delta": 0.17,
    # Expected intruder suppliers per cluster. None = derived from the data:
    #   lam = intruder_rate * mean(k - 1)   over the counts used for the prior,
    # i.e. a fraction `intruder_rate` of all linked (non-anchor) suppliers are wrong,
    # which makes P(false pair | k = 2) ≈ intruder_rate. The brief's constant 0.05 is
    # incompatible with the data (mean(k - 1) = 0.045 over the title_core groups: the
    # deconvolved prior degenerates, D-072). A number forces a constant lam.
    "lam": None,
    # 1 - precision of an accepted link (fused >= 0.90 has precision 0.876 with a 2 %
    # prior, similarity study T9b; the D-041 accept band ≈ 0.9).
    "intruder_rate": 0.10,
    # 0 when every other supplier joined through the judge or a human (orchestrator brief).
    "lam_judge_verified": 0.0,
    "judge_join_methods": ["JUDGE_TEXT", "JUDGE_VISION", "HUMAN"],
    # ── pending candidate units ────────────────────────────────────────────
    # q_gray = P(duplicate | gray pair, not judged), per tier: [without photo, with photo &
    # fused < 0.75, with photo & fused >= 0.75] (fused = 0.6·visual + 0.4·title). Beta(2, 18)
    # prior (mean 0.10, weighted as 20 pairs) updated with the judged gray pairs of each tier,
    # whose SAME counts are divided by the judge's sensitivity (D-074): the text judge says
    # "same" to only 60-70 % of identical-title pairs and 20-40 % of visual >= 0.95 pairs
    # (judge benchmark §6, §8b), so its raw SAME rate understates duplicates. The false-"same"
    # rate (5-10 % on hard negatives) is NOT subtracted: conservative against false winners.
    "q_gray_prior": [2.0, 18.0],
    "q_gray_fused_edges": [0.75],
    "judge_sensitivity": 0.5,
    # Sensitivity knobs: force q_gray / q_accept (None = estimate) and scale q_gray.
    "q_gray_override": None,
    "q_gray_scale": 1.0,
    # Recalibration of the pair scores used as q (D-190 (3), D-303; agente-experimentos E1): each p_same of a pending
    # gray pair becomes sigmoid(logit(p) + shift) before q_gray_scale. 0.0 = the stored p_same (wv2.3). The shift
    # measured on the probability sample of CLAUDE labels (gray + random queues, weighted by stratum) is +1.73 for ps2
    # (docs/evidencia/exp-fusion-psf2/e1-recalibracion-q.md).
    "q_gray_logit_shift": 0.0,
    "q_accept_override": None,
    # Accepted by the pair rules but left in another cluster by average-linkage:
    # Beta(5, 5) prior (mean 0.5: precision of visual >= 0.95 with a 2 % prior is 0.656,
    # similarity study T9b) updated with judged ACCEPT-band pairs (pair_judgments:
    # 28/45 SAME). q_accept_unmerged is the value without judged pairs.
    "q_accept_prior": [5.0, 5.0],
    "q_accept_unmerged": 0.5,
    # Judged SAME/VARIANT but not merged: judge precision (not 1.0: small local models).
    "q_judged_same": 0.9,
    # ── calibrated pair scores (D-145 (4), D-148) ──────────────────────────
    # A pending gray pair with a row in pair_scores (model ``pair_scores_version``, features
    # ``pair_scores_features_version``) contributes q = p_same instead of its tier's q_gray; a
    # unit (other cluster / unclustered supplier) with several scored pending pairs gets
    # q = 1 − Π(1 − p). ps1 is calibrated to the population of cross-supplier candidate pairs
    # (docs/evidencia/2026-09-25-pair-scorer-v2.md §4). No row -> the per-tier q_gray above.
    "use_pair_scores": USE_PAIR_SCORES,
    "pair_scores_version": "ps1",
    "pair_scores_features_version": "psf-v1",
    # ── conservative bound ─────────────────────────────────────────────────
    "pessimistic_n0": 30.0,
    "pessimistic_level": 0.10,
    # ── selection ──────────────────────────────────────────────────────────
    "alpha": 0.10,
    # Local cap: a flagged candidate must itself have lfdr = 1 - p_low <= lfdr_max.
    # None = 2·alpha (0.2 at alpha 0.10, Efron 2010's reporting threshold), so alpha keeps
    # its meaning; 1.0 = pure set-level Bayesian FDR (the brief's literal rule).
    "lfdr_max": None,
    "min_listings": 1,
    # Price plausibility (D-07x): sale/suggested below 1,000 COP are placeholders (1 COP
    # listings exist); a raw margin > 0.90 (sale < 10 % of the suggested price) is not
    # trusted for margin_est. A cluster whose sellable listings all sell below 1,000 COP
    # is not eligible: the clusterizer's PRICE_GAP rule rejects all its lookalikes, so it
    # would look unique by construction.
    "price_min_cop": 1000.0,
    "margin_max_plausible": 0.90,
    "winner_threshold": 2,
    # Weights of winner_score (wv2.2, docs/winners-v2.md §5). None = stats.SCORE_WEIGHTS.
    "score_weights": None,
    # Clusters needed to fit the prior on the build itself; smaller builds (the
    # 15-cluster demo) fit it on the exact title_core groups of the catalogue (D-039).
    # On the build, the prior is fitted on the clusters WITH a visual embedding (rho high,
    # deconvolution well identified) and applied to every cluster.
    "prior_min_clusters": 200,
    # ── fallback bands (only when pair_decisions has no rows) ─────────────
    # Mirror of the clusterizer's BANDS_V1 (D-041 + D-109 + D-040 no-visual path).
    "bands": {
        "visual_accept": 0.953,
        "phash_accept_max": 4,
        "phash_visual_min": 0.783,
        "title_exact_visual_min": 0.70,
        "gray_visual_min": 0.783,
        "title_accept": 0.867,
        "jaccard_accept": 0.81,
        "text_only_title_accept": 0.95,
        "text_only_jaccard_accept": 0.81,
        "reject_visual_below": 0.783,
        "reject_title_below": 0.95,
        "price_ratio_min": 0.25,
        "no_visual_gray_title_min": 0.867,
    },
    "judge_same_relations": ["SAME", "VARIANT"],
    "judge_different_relations": ["DIFFERENT", "DIFFERENT_MODEL"],
}


def merged(base: dict = WINNERS_V1, **overrides) -> dict:
    """Deep copy with top-level overrides (``None`` values are ignored)."""
    out = copy.deepcopy(base)
    for k, v in overrides.items():
        if v is not None:
            out[k] = v
    return out
