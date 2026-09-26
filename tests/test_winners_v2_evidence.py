"""Pure tests for ``saturation_engine.services.winners_v2.evidence`` (band rules,
pending units, status counts)."""

from __future__ import annotations

import math

import pytest

from saturation_engine.services.winners_v2 import evidence as ev
from saturation_engine.services.winners_v2.config import WINNERS_V1


@pytest.mark.parametrize(
    "kw, band, reason",
    [
        (dict(visual_cos=0.96), "ACCEPT", "VISUAL_HIGH"),
        (dict(visual_cos=0.80, phash=3), "ACCEPT", "PHASH"),
        (dict(visual_cos=0.70, phash=3), "GRAY", "GRAY_VISUAL"),  # D-109: contradicted pHash -> judge
        (dict(visual_cos=0.70, phash=3, title_cos=0.5), "REJECT", "LOW_SIGNAL"),
        (dict(visual_cos=0.72, title_core_equal=True), "ACCEPT", "TITLE_EXACT"),
        (dict(visual_cos=0.85, title_cos=0.90), "ACCEPT", "VISUAL_TITLE"),
        (dict(visual_cos=0.85, title_cos=0.50, token_jaccard=0.85), "ACCEPT", "VISUAL_JACCARD"),
        (dict(visual_cos=0.85, title_cos=0.50), "GRAY", "GRAY_VISUAL"),
        (dict(visual_cos=0.70, title_cos=0.60), "REJECT", "LOW_SIGNAL"),
        (dict(visual_cos=0.70, title_cos=0.96), "GRAY", "GRAY_VISUAL"),
        (dict(visual_cos=0.99, price_ratio=0.2), "REJECT", "PRICE_GAP"),
        (dict(visual_cos=0.99, price_ratio=0.2, title_core_equal=True), "ACCEPT", "TITLE_EXACT"),
        (dict(title_cos=0.96), "ACCEPT", "TEXT_ONLY"),
        (dict(title_cos=0.90), "GRAY", "GRAY_NO_VISUAL"),
        (dict(title_cos=0.80), "REJECT", "NO_VISUAL_LOW_TITLE"),
        (dict(), "GRAY", "GRAY_NO_VISUAL"),  # no signal at all: never auto-decided
    ],
)
def test_classify_band_mirrors_d041(kw, band, reason):
    assert ev.classify_band(**kw) == (band, reason)


@pytest.mark.parametrize(
    "rel, out",
    [("SAME", "SAME"), ("variant", "SAME"), ("DIFFERENT_MODEL", "DIFFERENT"), ("DIFFERENT", "DIFFERENT"),
     ("UNSURE", None), (None, None), (True, "SAME"), (False, "DIFFERENT")],
)
def test_verdict_from_relation(rel, out):
    assert ev.verdict_from_relation(rel) == out


def test_q_gray_estimate_beta_update():
    # Beta(2, 18) + 7 SAME / 100 DIFFERENT -> (2 + 7) / (20 + 107)
    assert ev.q_gray_estimate(7, 100) == pytest.approx(9 / 127)
    assert ev.q_gray_estimate(0, 0) == pytest.approx(0.10)
    # accept prior Beta(5, 5) + 28 / 17 -> 33 / 55
    assert ev.q_gray_estimate(28, 17, prior_key="q_accept_prior") == pytest.approx(0.6)


def test_fused_score_and_tier():
    assert ev.fused_score(0.9, 0.5) == pytest.approx(0.74)  # 0.6*0.9 + 0.4*0.5
    assert ev.fused_score(None, 0.8) == pytest.approx(0.8)  # no visual: title alone
    assert ev.fused_score(0.9, None) is None
    assert [ev.fused_tier(x, [0.75]) for x in (None, 0.5, 0.75, 0.9)] == [0, 0, 1, 1]
    assert [ev.gray_tier(v, f, [0.75]) for v, f in ((False, 0.99), (True, 0.5), (True, 0.8), (True, None))] == [0, 1, 2, 1]


def test_summarize_cluster_q_function_and_strength():
    weak = ev.PairEvidence(1, 100, 20, "GRAY", True, fused=0.60)
    strong = ev.PairEvidence(1, 101, 20, "GRAY", True, fused=0.80)
    out = ev.summarize_cluster({10}, [weak, strong], _units({}), q_gray=lambda p: 0.2 if p.fused >= 0.75 else 0.05)
    (u,) = out.units  # both pairs reach supplier 20: one unit, represented by the strongest pair
    assert u.best_pair.other_pid == 101 and u.q == pytest.approx(0.2)


def _pair(other, sup, band, was_gray=None, verdict=None, vis=0.9):
    return ev.PairEvidence(member_pid=1, other_pid=other, other_supplier=sup, band=band,
                           was_gray=(band == "GRAY") if was_gray is None else was_gray,
                           verdict=verdict, visual_cos=vis)


def _units(mapping):
    """unit_of from {pid: (key, suppliers)}; unknown pids are their own supplier."""

    def unit_of(pid, sup):
        return mapping.get(pid, (("supplier", sup), frozenset({sup})))

    return unit_of


def test_summarize_cluster_units_and_counts():
    big = (("cluster", 77), frozenset({20, 21, 22, 10}))  # contains the cluster's own supplier 10
    pairs = [
        _pair(100, 20, "GRAY", vis=0.85),  # unit cluster 77 (3 new suppliers), gray
        _pair(101, 21, "ACCEPT", vis=0.97),  # same unit, accepted but unmerged -> stronger
        _pair(200, 30, "GRAY", vis=0.80),  # unit supplier 30, gray pending
        _pair(300, 40, "REJECT", was_gray=True, verdict="DIFFERENT"),  # judged different: resolved
        _pair(400, 50, "ACCEPT", was_gray=True, verdict="SAME"),  # judged same, unmerged
        _pair(500, 10, "GRAY"),  # own supplier only: cannot add a supplier -> ignored
        _pair(600, 60, "REJECT"),  # auto reject: resolved
    ]
    out = ev.summarize_cluster({10}, pairs, _units({100: big, 101: big}), q_gray=0.1)
    kinds = {u.key: (u.kind, u.size, u.q) for u in out.units}
    assert kinds == {
        ("cluster", 77): ("accept_unmerged", 3, WINNERS_V1["q_accept_unmerged"]),
        ("supplier", 30): ("gray_pending", 1, 0.1),
        ("supplier", 50): ("judged_same", 1, WINNERS_V1["q_judged_same"]),
    }
    assert out.n_external_pairs == 6
    assert out.n_gray_pairs == 4  # 100, 200, 300, 400
    assert out.n_gray_judged == 2
    assert out.n_gray_pending == 2
    assert out.n_accept_unmerged_pairs == 1
    assert out.judged_same_suppliers == frozenset({50})
    assert sorted(out.pending_size) == [1, 1, 3]
    assert out.examples[0].verdict == "SAME"


def test_summarize_cluster_without_pairs():
    out = ev.summarize_cluster({1, 2}, [], _units({}), q_gray=0.1)
    assert out.units == [] and out.n_gray_pairs == 0 and out.counts()["pending_units"] == 0


# --------------------------------------------------------------------------- pair scores (D-148)
from dataclasses import replace  # noqa: E402
from types import SimpleNamespace  # noqa: E402

import numpy as np  # noqa: E402

from saturation_engine.services.winners_v2 import config as wconfig  # noqa: E402
from saturation_engine.services.winners_v2 import pair_scores as wps  # noqa: E402

ON = wconfig.merged(use_pair_scores=True)
OFF = wconfig.merged(use_pair_scores=False)


def _gray(other, sup, p=None, fused=0.8, **kw):
    return replace(_pair(other, sup, "GRAY", **kw), fused=fused, p_same=p)


def test_winners_config_uses_pair_scores_ps1():
    assert wconfig.USE_PAIR_SCORES is True and WINNERS_V1["use_pair_scores"] is True
    assert WINNERS_V1["pair_scores_version"] == "ps1" and WINNERS_V1["pair_scores_features_version"] == "psf-v1"
    assert WINNERS_V1["version"] == "wv2.3"


def test_q_of_a_scored_gray_pair_is_p_same():
    pairs = [_gray(100, 20, p=0.02), _gray(200, 30, p=None)]
    on = {u.key: u.q for u in ev.summarize_cluster({10}, pairs, _units({}), q_gray=0.1, cfg=ON).units}
    off = {u.key: u.q for u in ev.summarize_cluster({10}, pairs, _units({}), q_gray=0.1, cfg=OFF).units}
    assert on == {("supplier", 20): pytest.approx(0.02), ("supplier", 30): pytest.approx(0.1)}  # no score: tier q
    assert off == {("supplier", 20): pytest.approx(0.1), ("supplier", 30): pytest.approx(0.1)}
    out = ev.summarize_cluster({10}, pairs, _units({}), q_gray=0.1, cfg=ON)
    assert out.n_units_scored == 1 and out.counts()["pending_units_scored"] == 1
    assert out.n_gray_pending == 2  # scored or not, both are still pending (status PENDING)


def test_unit_q_is_one_minus_product_over_its_scored_pairs():
    big = (("cluster", 77), frozenset({20, 21}))
    pairs = [_gray(100, 20, p=0.5, fused=0.70), _gray(101, 21, p=0.2, fused=0.90), _gray(102, 21, p=0.1)]
    (u,) = ev.summarize_cluster({10}, pairs, _units({100: big, 101: big, 102: big}), q_gray=0.05, cfg=ON).units
    assert u.q == pytest.approx(1 - 0.5 * 0.8 * 0.9)
    assert u.best_pair.other_pid == 101  # the unit is still represented by its strongest pair (fused)
    # an unscored pair of the same unit enters with its tier q
    mixed = pairs + [_gray(103, 20, p=None, fused=0.95)]
    (u2,) = ev.summarize_cluster({10}, mixed, _units({100: big, 101: big, 102: big, 103: big}), q_gray=0.05,
                                 cfg=ON).units
    assert u2.q == pytest.approx(1 - 0.5 * 0.8 * 0.9 * 0.95)


def test_q_gray_scale_scales_p_and_override_disables_scores():
    pairs = [_gray(100, 20, p=0.3)]
    (u,) = ev.summarize_cluster({10}, pairs, _units({}), q_gray=0.1, cfg=wconfig.merged(q_gray_scale=2.0)).units
    assert u.q == pytest.approx(0.6)
    (u,) = ev.summarize_cluster({10}, pairs, _units({}), q_gray=0.1, cfg=wconfig.merged(q_gray_scale=5.0)).units
    assert u.q == pytest.approx(1.0)
    (u,) = ev.summarize_cluster({10}, pairs, _units({}), q_gray=0.25,
                                cfg=wconfig.merged(q_gray_override=0.25)).units
    assert u.q == pytest.approx(0.25)


def test_q_gray_logit_shift_recalibrates_each_scored_pair():
    pairs = [_gray(100, 20, p=0.02)]
    cfg = wconfig.merged(q_gray_logit_shift=1.7286)
    (u,) = ev.summarize_cluster({10}, pairs, _units({}), q_gray=0.1, cfg=cfg).units
    assert u.q == pytest.approx(0.1031, abs=1e-4)  # sigmoid(logit(0.02) + 1.7286)
    # per pair, before 1 − Π(1 − p): two pairs of one unit
    big = (("cluster", 77), frozenset({20}))
    two = [_gray(100, 20, p=0.02), _gray(101, 20, p=0.05)]
    (u2,) = ev.summarize_cluster({10}, two, _units({100: big, 101: big}), q_gray=0.1, cfg=cfg).units
    q2 = 1 / (1 + math.exp(-(math.log(0.05 / 0.95) + 1.7286)))
    assert u2.q == pytest.approx(1 - (1 - 0.1031) * (1 - q2), abs=1e-4)
    # default: unchanged (wv2.3), and p = 0 / 1 stay put
    (u3,) = ev.summarize_cluster({10}, pairs, _units({}), q_gray=0.1, cfg=ON).units
    assert u3.q == pytest.approx(0.02)
    (u4,) = ev.summarize_cluster({10}, [_gray(100, 20, p=0.0)], _units({}), q_gray=0.1, cfg=cfg).units
    assert u4.q == 0.0


def test_scorer_decisions_are_not_judge_verdicts():
    """The loader turns 'band moved out of GRAY' into a verdict; SCORER_* pairs must not count as judged."""
    rej = replace(_pair(300, 40, "REJECT", was_gray=True, verdict="DIFFERENT"), reason="SCORER_REJECT", p_same=0.001)
    acc = replace(_pair(400, 50, "ACCEPT", was_gray=True, verdict="SAME"), reason="SCORER_ACCEPT", p_same=0.95)
    pending = _gray(500, 60, p=0.2)
    out = ev.summarize_cluster({10}, [rej, acc, pending], _units({}), q_gray=0.1, cfg=ON, q_accept=0.55)
    kinds = {u.key: (u.kind, round(u.q, 9)) for u in out.units}
    assert kinds == {("supplier", 50): ("accept_unmerged", 0.55), ("supplier", 60): ("gray_pending", 0.2)}
    assert out.judged_same_suppliers == frozenset()  # never REJECTED by a scorer ACCEPT
    assert out.n_gray_pairs == 3 and out.n_gray_judged == 0 and out.n_gray_pending == 1
    assert (out.n_gray_scored, out.n_scorer_accept_pairs, out.n_scorer_reject_pairs) == (2, 1, 1)
    assert out.n_judged_different_pairs == 0
    assert all(e.verdict is None for e in out.examples)
    c = out.counts()
    assert (c["gray_scored"], c["scorer_accept_pairs"], c["scorer_reject_pairs"]) == (2, 1, 1)
    # without the pending pair every gray pair is resolved: nothing pending -> VERIFIED downstream
    out2 = ev.summarize_cluster({10}, [rej], _units({}), q_gray=0.1, cfg=ON)
    assert out2.units == [] and out2.n_gray_pending == 0 and out2.n_gray_judged == 0


def test_as_log_carries_p_same():
    assert "p_same" not in _gray(1, 2).as_log()
    assert _gray(1, 2, p=0.123456).as_log()["p_same"] == pytest.approx(0.1235)


def test_pair_scores_lookup_is_order_free():
    arr = np.array([[1, 2, 0.9], [3, 7, 0.01], [5, 6, 0.3]], dtype=np.float64)
    got = wps.lookup(arr, [2, 3, 6, 8], [1, 7, 5, 9])
    assert got[:3].tolist() == pytest.approx([0.9, 0.01, 0.3]) and np.isnan(got[3])
    assert np.isnan(wps.lookup(np.zeros((0, 3)), [1], [2])).all()


def test_attach_pair_scores_in_place_and_disabled():
    cl = SimpleNamespace(pairs=[_gray(100, 20), _pair(200, 30, "ACCEPT"), _gray(300, 40)])
    data = SimpleNamespace(clusters=[cl])
    arr = np.array([[1, 100, 0.04], [1, 200, 0.97]], dtype=np.float64)
    assert wps.attach_pair_scores(data, OFF, scores=arr) == {"enabled": False, "model_version": "ps1"}
    assert cl.pairs[0].p_same is None
    info = wps.attach_pair_scores(data, ON, scores=arr)
    assert [p.p_same for p in cl.pairs] == [pytest.approx(0.04), pytest.approx(0.97), None]
    assert (info["n_evidence_pairs"], info["n_with_score"], info["n_gray_pending"],
            info["n_gray_pending_with_score"]) == (3, 2, 2, 1)
