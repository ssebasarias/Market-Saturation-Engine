"""Pure tests for the calibrated scorer in clustering v2 (D-145 / D-147): the SCORER band source.

The scorer only decides the pairs that are still GRAY after the rules, the human labels and the
judge; ``p >= 0.90`` accepts (``join_method = SCORER``, weight ``max(fused, 0.88)``), ``p < 0.00378``
rejects without veto, the rest stays GRAY. No database.
"""

from __future__ import annotations

import math

import numpy as np
import pytest

from saturation_engine.services.clustering_v2 import bands as b
from saturation_engine.services.clustering_v2.config import BANDS_V1, CLUSTER_V1, SCORER_V1, merged
from saturation_engine.services.clustering_v2.data import Catalog, match_pair_scores
from saturation_engine.services.clustering_v2.products import cluster_products, describe_clusters

NAN = float("nan")

# (pid_a, pid_b, supplier_a, supplier_b, signals) -> band after the rules
ROWS = [
    (1, 2, 10, 20, {"visual_cos": 0.85, "title_cos_minilm": 0.30}),  # 0 GRAY_VISUAL, fused 0.63
    (3, 4, 30, 40, {"visual_cos": 0.85, "title_cos_minilm": 0.30}),  # 1 GRAY_VISUAL
    (5, 6, 50, 60, {"visual_cos": 0.85, "title_cos_minilm": 0.30}),  # 2 GRAY_VISUAL (stays gray)
    (7, 8, 70, 80, {"visual_cos": 0.97, "title_cos_minilm": 0.20}),  # 3 ACCEPT VISUAL_HIGH
    (9, 11, 90, 91, {"visual_cos": 0.50, "title_cos_minilm": 0.20}),  # 4 REJECT LOW_SIGNAL
    (12, 13, 92, 92, {"visual_cos": 0.99, "title_cos_minilm": 0.99}),  # 5 SAME_SUPPLIER
    (14, 15, 93, 94, {"visual_cos": None, "title_cos_minilm": 0.90}),  # 6 GRAY_NO_VISUAL, no score
    (16, 17, 95, 96, {"visual_cos": 0.85, "title_cos_minilm": 0.30}),  # 7 GRAY_VISUAL
]


def _pt():
    return b.PairTable.from_records([
        {"pid_a": a, "pid_b": pb, "supplier_a": sa, "supplier_b": sb, **sig} for a, pb, sa, sb, sig in ROWS
    ])


def _p(*values):
    return np.array(values, dtype=np.float64)


# p_same per row:   gray-acc  gray-rej  gray-mid  rule-acc  rule-rej  same-sup  no-score  gray-edge
P = _p(0.95, 0.001, 0.30, 0.0001, 0.99, 0.97, NAN, 0.00378)


def test_scorer_config_is_the_proposal_d144():
    assert SCORER_V1["model_version"] == "ps1"
    assert SCORER_V1["accept"] == 0.90 and SCORER_V1["reject"] == 0.00378
    assert SCORER_V1["enabled"] is True
    assert BANDS_V1["accept_weight_floor"]["SCORER"] == 0.88
    assert "SCORER_REJECT" not in BANDS_V1["veto_reasons"]


def test_scorer_features_version_matches_the_scorer_package():
    from saturation_engine.services.pair_scorer.features import FEATURES_VERSION

    assert SCORER_V1["features_version"] == FEATURES_VERSION


def test_scorer_band_thresholds_are_inclusive_accept_exclusive_reject():
    got = b.scorer_band(_p(0.90, 0.8999, 0.00378, 0.003779, NAN, 1.0, 0.0), 0.90, 0.00378)
    assert got.tolist() == ["ACCEPT", "GRAY", "GRAY", "REJECT", None, "ACCEPT", "REJECT"]


def test_apply_scorer_decides_only_gray_pairs():
    pt = _pt()
    d = b.classify_pairs(pt)
    before = d.band.tolist()
    assert before == ["GRAY", "GRAY", "GRAY", "ACCEPT", "REJECT", "SAME_SUPPLIER", "GRAY", "GRAY"]
    ch = b.apply_scorer(d, P, SCORER_V1)
    assert d.band.tolist() == ["ACCEPT", "REJECT", "GRAY", "ACCEPT", "REJECT", "SAME_SUPPLIER", "GRAY", "GRAY"]
    assert d.reason[0] == "SCORER_ACCEPT" and d.join_method[0] == "SCORER"
    assert d.reason[1] == "SCORER_REJECT" and d.join_method[1] is None
    # rules keep precedence: a rule ACCEPT with p ~ 0 and a rule REJECT with p = 0.99 do not move
    assert (d.reason[3], d.join_method[3]) == ("VISUAL_HIGH", "AUTO_ACCEPT")
    assert d.reason[4] == "LOW_SIGNAL"
    assert d.band[5] == "SAME_SUPPLIER"
    # p exactly at the reject edge is not below it -> GRAY; a missing score stays GRAY
    assert d.band[7] == "GRAY" and d.band[6] == "GRAY"
    assert dict(ch) == {"gray_before": 5, "gray_with_score": 4, "accept": 1, "reject": 1, "gray_after": 3,
                        "gray_without_score": 1}
    # band_initial keeps the band of the signals
    assert d.band_initial.tolist() == before


def test_apply_scorer_weight_floor_and_no_veto():
    d = b.classify_pairs(_pt())
    b.apply_scorer(d, P, SCORER_V1)
    assert d.fused[0] == pytest.approx(0.6 * 0.85 + 0.4 * 0.30)
    assert d.weight[0] == pytest.approx(0.88)  # max(fused 0.63, floor 0.88)
    assert d.weight[1] == 0.0 and not d.veto[1]  # SCORER_REJECT is not a cannot-link
    assert not d.veto.any()


def test_apply_scorer_records_p_same_version_and_band_source():
    d = b.classify_pairs(_pt())
    assert d.band_source.tolist() == [None, None, None, "RULES", "RULES", "RULES", None, None]
    assert np.isnan(d.p_same).all()
    b.apply_scorer(d, P, SCORER_V1)
    assert d.band_source.tolist() == ["SCORER", "SCORER", None, "RULES", "RULES", "RULES", None, None]
    assert d.p_same[3] == pytest.approx(0.0001)  # recorded even where the rules decided
    assert math.isnan(d.p_same[6])
    assert d.scorer_version.tolist() == ["ps1"] * 6 + [None, "ps1"]
    counts = b.band_counts(d)
    assert counts["band_source_cross_supplier"] == {"SCORER": 2, "NONE": 3, "RULES": 2}
    assert counts["n_with_p_same"] == 7
    assert counts["reason"]["SCORER_ACCEPT"] == 1 and counts["reason"]["SCORER_REJECT"] == 1


def test_judge_and_human_keep_precedence_over_the_scorer():
    pt = _pt()
    d = b.classify_pairs(pt, human_labels={(1, 2): "DIFFERENT", (3, 4): "SAME"})
    judge = {
        2: b.JudgeOutcome("DIFFERENT_MODEL", 0.9, "qwen3:8b", "text", prompt_version="pj-v2", conflict="talla"),
        7: b.JudgeOutcome("UNSURE", 0.5, "qwen3:8b", "text", prompt_version="pj-v2", conflict=""),
    }
    b.apply_verdicts(d, judge)
    p = P.copy()
    p[1], p[2], p[7] = 0.0001, 0.99, 0.99  # the scorer disagrees with the human and the judge
    b.apply_scorer(d, p, SCORER_V1)
    assert (d.band[0], d.reason[0], d.band_source[0]) == ("REJECT", "HUMAN_DIFFERENT", "HUMAN") and d.veto[0]
    assert (d.band[1], d.reason[1], d.band_source[1]) == ("ACCEPT", "HUMAN_SAME", "HUMAN")
    assert (d.band[2], d.reason[2], d.band_source[2]) == ("REJECT", "JUDGE_DIFFERENT", "JUDGE") and d.veto[2]
    # an UNSURE verdict leaves the pair GRAY after the judge: the scorer may decide it
    assert (d.band[7], d.reason[7], d.band_source[7]) == ("ACCEPT", "SCORER_ACCEPT", "SCORER")
    assert d.judge_relation[7] == "UNSURE"  # the verdict itself stays recorded


def test_judge_accept_sets_band_source():
    d = b.classify_pairs(_pt())
    b.apply_verdicts(d, {0: b.JudgeOutcome("SAME", 0.9, "qwen3:8b", "text")})
    assert (d.band[0], d.band_source[0], d.join_method[0]) == ("ACCEPT", "JUDGE", "JUDGE_TEXT")


def test_apply_scorer_validates_inputs():
    d = b.classify_pairs(_pt())
    with pytest.raises(ValueError):
        b.apply_scorer(d, P[:3], SCORER_V1)
    with pytest.raises(ValueError):
        b.apply_scorer(d, P, merged(SCORER_V1, accept=0.001, reject=0.5))


def test_match_pair_scores_aligns_by_pair():
    pt = _pt()
    p = match_pair_scores(pt, np.array([16, 1, 7, 99]), np.array([17, 2, 8, 100]), _p(0.2, 0.95, 0.4, 0.9))
    assert p[0] == pytest.approx(0.95) and p[3] == pytest.approx(0.4) and p[7] == pytest.approx(0.2)
    assert np.isnan(p[[1, 2, 4, 5, 6]]).all()
    assert np.isnan(match_pair_scores(pt, np.array([], dtype=np.int64), np.array([], dtype=np.int64),
                                      _p())).all()


def test_scorer_edge_joins_two_singletons_at_the_product_cut():
    """A SCORER edge with fused 0.63 still reaches the 0.85 cut (floor 0.88, D-062), a rejected one never."""
    cat = Catalog.from_records([
        {"product_id": pid, "supplier_id": sup, "title": f"p{pid}", "price": 10000}
        for pid, sup in [(1, 10), (2, 20), (3, 30), (4, 40), (5, 50), (6, 60)]
    ])
    pt = b.PairTable.from_records([
        {"pid_a": 1, "pid_b": 2, "supplier_a": 10, "supplier_b": 20, "visual_cos": 0.85, "title_cos_minilm": 0.3},
        {"pid_a": 3, "pid_b": 4, "supplier_a": 30, "supplier_b": 40, "visual_cos": 0.85, "title_cos_minilm": 0.3},
        {"pid_a": 5, "pid_b": 6, "supplier_a": 50, "supplier_b": 60, "visual_cos": 0.85, "title_cos_minilm": 0.3},
    ])
    d = b.classify_pairs(pt)
    b.apply_scorer(d, _p(0.93, 0.001, 0.5), SCORER_V1)
    part = cluster_products(cat, pt, d, cfg=CLUSTER_V1)
    lab = part.labels
    n = cat.node_of([1, 2, 3, 4, 5, 6])
    assert lab[n[0]] == lab[n[1]]
    assert lab[n[2]] != lab[n[3]] and lab[n[4]] != lab[n[5]]
    pc = describe_clusters(cat, pt, d, part)
    assert pc.join_method[n[0]] == "SCORER" and pc.join_method[n[1]] == "SCORER"
    assert pc.join_method[n[2]] == "SINGLETON"
    # 5-6 is still GRAY: it is a pending pair of both singletons; 3-4 (SCORER_REJECT) is not
    assert pc.pending_gray[lab[n[4]]] == 1 and pc.pending_gray[lab[n[2]]] == 0
