"""Pure tests for ``saturation_engine.services.winners_v2.evidence`` (band rules,
pending units, status counts)."""

from __future__ import annotations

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
