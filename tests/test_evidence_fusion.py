"""Fusión de evidencia (E1, D-250): piezas puras de ``services/evidence_fusion.py``."""

from __future__ import annotations

import math

import numpy as np
import pytest

from saturation_engine.services import evidence_fusion as ef


def test_reason_group():
    assert ef.reason_group("REJECT", "LOW_SIGNAL") == ef.REASON_REJECT
    assert ef.reason_group("REJECT", "PRICE_GAP") == ef.REASON_REJECT
    assert ef.reason_group("ACCEPT", "VISUAL_TITLE") == "VISUAL_TITLE"
    assert ef.reason_group("GRAY", "GRAY_MODEL_CODE") == "GRAY_MODEL_CODE"
    assert ef.reason_group(None, None) == ef.REASON_NO_CANDIDATE


def test_threshold_at_precision_takes_the_largest_recall():
    # scores desc: 0.9 P, 0.8 P, 0.7 N, 0.6 P, 0.5 P, 0.4 N, 0.3 N
    y = np.array([1, 1, 0, 1, 1, 0, 0, -1])
    s = np.array([0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3, 0.95])
    assert ef.threshold_at_precision(y, s, 0.8) == 0.5  # 4/5 = 0.8 at 0.5
    assert ef.threshold_at_precision(y, s, 0.95) == 0.8  # 2/2
    assert ef.threshold_at_precision(y, s, 1.01) == math.inf
    op = ef.operating_point(y, s, 0.5)
    assert (op["tp"], op["fp"], op["pos"]) == (4, 1, 4) and op["recall"] == 1.0
    # ties are never split
    assert ef.threshold_at_precision(np.array([1, 0, 1]), np.array([0.5, 0.5, 0.9]), 0.9) == 0.9


def test_forced_accepts_are_always_inside():
    # two forced ACCEPTs (+inf, one wrong), then scores
    y = np.array([1, 0, 1, 1, 0, 1])
    s = np.array([np.inf, np.inf, 0.9, 0.8, 0.7, np.nan])
    t = ef.threshold_at_precision(y, s, 0.75)
    assert t == 0.8  # (1 + 2) / 4 = 0.75
    op = ef.operating_point(y, s, t)
    assert (op["tp"], op["fp"]) == (3, 1)
    # only the forced ones reach the target: the threshold is +inf and they are still accepted
    t2 = ef.threshold_at_precision(np.array([1, 1, 0, 0]), np.array([np.inf, np.inf, 0.9, 0.8]), 0.95)
    assert t2 == math.inf and ef.operating_point(np.array([1, 1, 0, 0]), np.array([np.inf, np.inf, 0.9, 0.8]), t2)["tp"] == 2
    assert len(ef.pr_curve(y, s)) == 4  # the NaN is out, the forced ones in


def test_reject_threshold_at_fnr():
    y = np.array([1] * 10 + [0] * 5)
    s = np.r_[np.linspace(0.1, 1.0, 10), np.zeros(5)]
    assert ef.reject_threshold_at_fnr(y, s, 0.0) == pytest.approx(0.1)
    assert ef.reject_threshold_at_fnr(y, s, 0.1) == pytest.approx(0.2)  # 1 positive allowed below


def test_stacked_fusion_learns_rule_precision_and_scorer_slope():
    rng = np.random.default_rng(0)
    n = 2000
    reasons = rng.choice(["VISUAL_TITLE", "TITLE_EXACT", ef.REASON_REJECT], size=n)
    base = np.where(reasons == "TITLE_EXACT", 1.5, np.where(reasons == "VISUAL_TITLE", 0.0, -4.0))
    z = rng.normal(size=n)
    y = (rng.random(n) < ef.sigmoid(base + 2.0 * z)).astype(int)
    p_scorer = ef.sigmoid(z)
    m = ef.StackedFusion(C=10.0).fit(list(reasons), p_scorer, y)
    co = m.coefficients()
    assert co["rule=TITLE_EXACT"] > co["rule=VISUAL_TITLE"] > co[f"rule={ef.REASON_REJECT}"]
    assert co["scorer_logit"] > 0
    p = m.predict(["TITLE_EXACT", "VISUAL_TITLE"], [0.9, 0.9])
    assert p[0] > p[1]
    assert ef.auc(y, m.predict(list(reasons), p_scorer)) > 0.85
    # missing scorer is a column of its own, not a crash
    assert np.isfinite(m.predict(["VISUAL_TITLE"], [np.nan])).all()


def test_dawid_skene_recovers_the_population_prior():
    rng = np.random.default_rng(1)
    n = 20000
    truth = (rng.random(n) < 0.1).astype(int)
    # two conditionally independent binary sources with known accuracies
    s1 = np.where(truth == 1, rng.random(n) < 0.8, rng.random(n) < 0.05).astype(int)
    s2 = np.where(truth == 1, rng.random(n) < 0.7, rng.random(n) < 0.10).astype(int)
    lab = rng.choice(n, size=400, replace=False)
    unl = np.setdiff1d(np.arange(n), lab)
    m = ef.dawid_skene([s1[lab].tolist(), s2[lab].tolist()], truth[lab],
                       [s1[unl].tolist(), s2[unl].tolist()], unl_total_weight=len(unl))
    assert m.prior == pytest.approx(0.1, abs=0.02)
    p = m.predict([[1, 0, 1, 0], [1, 1, 0, 0]])
    assert p[0] > p[1] > p[3] and p[0] > p[2] > p[3]
    # a missing vote (None) contributes nothing
    assert m.predict([[None], [None]])[0] == pytest.approx(m.prior)


def test_discretize_auc_ece():
    assert ef.discretize([0.1, np.nan, 5.0], [0.0, 1.0]) == ["b1", None, "b2"]
    assert ef.auc([1, 0, 1, 0], [0.9, 0.1, 0.8, 0.2]) == 1.0
    assert math.isnan(ef.auc([1, 1], [0.2, 0.3]))
    assert ef.ece([1, 0], [1.0, 0.0]) == 0.0
    assert ef.ece([1, 0], [0.0, 1.0]) == 1.0
    lo, hi = ef.wilson(17, 17)
    assert lo > 0.8 and hi == 1.0
