"""Pure tests for clustering v2 pair bands (no database)."""

from __future__ import annotations

import math

import numpy as np
import pytest

from saturation_engine.services.clustering_v2 import bands as b
from saturation_engine.services.clustering_v2.config import BANDS_V1, merged


def _pt(*rows):
    return b.PairTable.from_records(list(rows))


def _row(pa=1, pb=2, sa=10, sb=20, **sig):
    return {"pid_a": pa, "pid_b": pb, "supplier_a": sa, "supplier_b": sb, **sig}


def _one(**sig):
    d = b.classify_pairs(_pt(_row(**sig)))
    return d.band[0], d.reason[0], d


# --------------------------------------------------------------------------- fused
def test_fused_uses_visual_and_title():
    band, reason, d = _one(visual_cos=0.9, title_cos_minilm=0.5)
    assert d.fused[0] == pytest.approx(0.6 * 0.9 + 0.4 * 0.5)
    assert not d.no_visual[0]


def test_fused_without_visual_is_title_and_flags_no_visual():
    band, reason, d = _one(visual_cos=None, title_cos_minilm=0.7)
    assert d.fused[0] == pytest.approx(0.7)
    assert d.no_visual[0]


# --------------------------------------------------------------------------- accept
@pytest.mark.parametrize(
    "sig, reason, join",
    [
        ({"visual_cos": 0.96, "title_cos_minilm": 0.2}, "VISUAL_HIGH", "AUTO_ACCEPT"),
        ({"visual_cos": 0.80, "title_cos_minilm": 0.2, "phash_min_hamming": 4}, "PHASH", "PHASH"),
        ({"visual_cos": 0.71, "title_cos_minilm": 0.9, "title_core_equal": True}, "TITLE_EXACT", "TITLE_EXACT"),
        ({"visual_cos": 0.80, "title_cos_minilm": 0.87}, "VISUAL_TITLE", "AUTO_ACCEPT"),
        ({"visual_cos": 0.80, "title_cos_minilm": 0.5, "token_jaccard": 0.82}, "VISUAL_JACCARD", "AUTO_ACCEPT"),
        ({"visual_cos": None, "title_cos_minilm": 0.96}, "TEXT_ONLY", "AUTO_ACCEPT"),
        ({"visual_cos": None, "title_cos_minilm": 0.5, "token_jaccard": 0.9}, "TEXT_ONLY", "AUTO_ACCEPT"),
        ({"visual_cos": None, "title_cos_minilm": 0.8, "token_jaccard": 1.0, "title_core_equal": True},
         "TITLE_EXACT", "TITLE_EXACT"),
    ],
)
def test_accept_rules(sig, reason, join):
    band, r, d = _one(**sig)
    assert band == "ACCEPT"
    assert r == reason
    assert d.join_method[0] == join


def test_phash_without_visual_support_is_not_accepted():
    # D-109: pHash <= 4 but visual 0.60 contradicts it -> reject (low signals)
    band, reason, _ = _one(visual_cos=0.60, title_cos_minilm=0.3, phash_min_hamming=0)
    assert band == "REJECT"
    assert reason == "LOW_SIGNAL"


def test_title_exact_needs_visual_070():
    band, reason, _ = _one(visual_cos=0.65, title_cos_minilm=0.9, title_core_equal=True, token_jaccard=1.0)
    # visual < 0.783 and title < 0.95 -> reject
    assert band == "REJECT"


# --------------------------------------------------------------------------- reject / gray
def test_low_signal_reject():
    band, reason, d = _one(visual_cos=0.70, title_cos_minilm=0.9)
    assert (band, reason) == ("REJECT", "LOW_SIGNAL")
    assert d.weight[0] == 0.0


def test_high_title_below_visual_band_is_gray():
    band, reason, _ = _one(visual_cos=0.70, title_cos_minilm=0.96)
    assert (band, reason) == ("GRAY", "GRAY_VISUAL")


def test_visual_band_without_title_is_gray():
    band, reason, _ = _one(visual_cos=0.90, title_cos_minilm=0.6, token_jaccard=0.3)
    assert (band, reason) == ("GRAY", "GRAY_VISUAL")


def test_price_gap_rejects_even_high_visual():
    band, reason, _ = _one(visual_cos=0.99, title_cos_minilm=0.9, price_ratio=0.2)
    assert (band, reason) == ("REJECT", "PRICE_GAP")


def test_price_gap_is_ignored_when_title_core_equal():
    band, reason, _ = _one(visual_cos=0.99, title_cos_minilm=0.9, price_ratio=0.2, title_core_equal=True)
    assert band == "ACCEPT"


def test_missing_price_ratio_is_not_a_gap():
    band, _, _ = _one(visual_cos=0.99, title_cos_minilm=0.9, price_ratio=None)
    assert band == "ACCEPT"


def test_no_visual_gray_and_reject():
    band, reason, _ = _one(visual_cos=None, title_cos_minilm=0.90, token_jaccard=0.5)
    assert (band, reason) == ("GRAY", "GRAY_NO_VISUAL")
    band, reason, _ = _one(visual_cos=None, title_cos_minilm=0.80, token_jaccard=0.4, title_cos_bge=0.7)
    assert (band, reason) == ("REJECT", "NO_VISUAL_LOW_TITLE")
    # short titles: MiniLM low but Jaccard or bge-m3 high -> GRAY, not REJECT
    band, reason, _ = _one(visual_cos=None, title_cos_minilm=0.69, token_jaccard=0.67, title_cos_bge=0.93)
    assert (band, reason) == ("GRAY", "GRAY_NO_VISUAL")
    band, reason, _ = _one(visual_cos=None, title_cos_minilm=0.69, token_jaccard=0.2, title_cos_bge=0.85)
    assert (band, reason) == ("GRAY", "GRAY_NO_VISUAL")


# --------------------------------------------------------------------------- same supplier
def test_same_supplier_is_never_accept_and_gets_soft_weight():
    d = b.classify_pairs(_pt(_row(sa=5, sb=5, visual_cos=0.99, title_cos_minilm=0.99)))
    assert d.band[0] == "SAME_SUPPLIER"
    assert d.weight[0] == pytest.approx(0.5 * (0.6 * 0.99 + 0.4 * 0.99))
    assert d.join_method[0] is None


def test_same_flag_from_column_wins():
    d = b.classify_pairs(_pt(_row(sa=None, sb=None, same_supplier=True, visual_cos=0.99, title_cos_minilm=0.9)))
    assert d.band[0] == "SAME_SUPPLIER"


# --------------------------------------------------------------------------- weights
def test_accept_weight_floor():
    # visual 0.96 with an unrelated title: fused 0.656 but accepted -> floor 0.88
    band, _, d = _one(visual_cos=0.96, title_cos_minilm=0.2)
    assert band == "ACCEPT"
    assert d.weight[0] == pytest.approx(0.88)
    band, _, d = _one(visual_cos=0.99, title_cos_minilm=0.99)
    assert d.weight[0] == pytest.approx(0.99)


def test_config_override_changes_threshold():
    cfg = merged(BANDS_V1, visual_accept=0.90)
    d = b.classify_pairs(_pt(_row(visual_cos=0.91, title_cos_minilm=0.1)), cfg)
    assert d.band[0] == "ACCEPT"


# --------------------------------------------------------------------------- human labels
def test_human_labels_override():
    pt = _pt(
        _row(1, 2, visual_cos=0.99, title_cos_minilm=0.99),  # would be accept
        _row(3, 4, visual_cos=0.50, title_cos_minilm=0.10),  # would be reject
        _row(5, 6, sa=7, sb=7, visual_cos=0.9, title_cos_minilm=0.9),  # same supplier
    )
    labels = {(1, 2): "DIFFERENT", (3, 4): "SAME", (5, 6): "DIFFERENT"}
    d = b.classify_pairs(pt, human_labels=labels)
    assert (d.band[0], d.reason[0], bool(d.veto[0])) == ("REJECT", "HUMAN_DIFFERENT", True)
    assert (d.band[1], d.reason[1], d.join_method[1]) == ("ACCEPT", "HUMAN_SAME", "HUMAN")
    assert d.weight[1] == pytest.approx(0.95)
    assert (d.band[2], d.reason[2]) == ("REJECT", "HUMAN_DIFFERENT")
    # band_initial keeps what the signals said
    assert d.band_initial[0] == "ACCEPT" and d.band_initial[1] == "REJECT"


def test_human_variant_on_same_supplier_stays_same_supplier():
    pt = _pt(_row(5, 6, sa=7, sb=7, visual_cos=0.9, title_cos_minilm=0.9))
    d = b.classify_pairs(pt, human_labels={(5, 6): "VARIANT"})
    assert d.band[0] == "SAME_SUPPLIER"
    assert d.reason[0] == "HUMAN_VARIANT"


def test_add_label_only_pairs_appends_missing_pairs():
    pt = _pt(_row(1, 2, visual_cos=0.99, title_cos_minilm=0.99))
    pt2 = b.add_label_only_pairs(pt, {(1, 2): "SAME", (9, 3): "SAME"}, suppliers={3: 30, 9: 90})
    assert len(pt2) == 2
    assert (pt2.pid_a[1], pt2.pid_b[1]) == (3, 9)
    assert (pt2.supplier_a[1], pt2.supplier_b[1]) == (30, 90)
    d = b.classify_pairs(pt2, human_labels={(3, 9): "SAME"})
    assert d.band[1] == "ACCEPT"
    assert math.isnan(d.fused[1])
    assert d.weight[1] == pytest.approx(0.95)


# --------------------------------------------------------------------------- judge
def test_apply_verdicts():
    pt = _pt(
        _row(1, 2, visual_cos=0.90, title_cos_minilm=0.5),
        _row(3, 4, visual_cos=0.90, title_cos_minilm=0.5),
        _row(5, 6, visual_cos=0.90, title_cos_minilm=0.5),
        _row(7, 8, visual_cos=0.90, title_cos_minilm=0.5),
    )
    d = b.classify_pairs(pt)
    assert list(d.band) == ["GRAY"] * 4
    b.apply_verdicts(d, {
        0: b.JudgeOutcome("SAME", 0.9, "gemma3:4b", "listwise"),
        1: b.JudgeOutcome("DIFFERENT_MODEL", 0.8, "gemma3:4b", "listwise"),
        2: b.JudgeOutcome("UNSURE", 0.4, "gemma3:4b", "text"),
        3: b.JudgeOutcome("VARIANT", 0.7, "qwen2.5vl:7b", "vision"),
    })
    assert (d.band[0], d.reason[0], d.join_method[0]) == ("ACCEPT", "JUDGE_SAME", "JUDGE_TEXT")
    assert d.weight[0] == pytest.approx(0.90)
    assert (d.band[1], d.reason[1], bool(d.veto[1])) == ("REJECT", "JUDGE_DIFFERENT", True)  # >= 0.8
    assert (d.band[2], d.reason[2]) == ("GRAY", "JUDGE_UNSURE")
    assert (d.band[3], d.join_method[3]) == ("ACCEPT", "JUDGE_VISION")
    assert d.judge_model[3] == "qwen2.5vl:7b"
    assert list(d.band_initial) == ["GRAY"] * 4


def test_band_counts():
    pt = _pt(
        _row(1, 2, visual_cos=0.99, title_cos_minilm=0.9),
        _row(3, 4, visual_cos=0.5, title_cos_minilm=0.1),
        _row(5, 6, sa=1, sb=1, visual_cos=0.5, title_cos_minilm=0.1),
    )
    d = b.classify_pairs(pt)
    counts = b.band_counts(d)
    assert counts["band"] == {"ACCEPT": 1, "REJECT": 1, "SAME_SUPPLIER": 1}
    assert counts["cross_supplier_band"] == {"ACCEPT": 1, "REJECT": 1}
    assert counts["reason"]["VISUAL_HIGH"] == 1


@pytest.mark.parametrize(
    "rel, conf, band, reason",
    [
        ("SAME", 0.3, "ACCEPT", "JUDGE_SAME"),
        ("VARIANT", 0.9, "ACCEPT", "JUDGE_SAME"),
        ("DIFFERENT_MODEL", 0.8, "REJECT", "JUDGE_DIFFERENT"),
        ("DIFFERENT_MODEL", 0.79, "GRAY", "JUDGE_WEAK_DIFFERENT"),
        ("DIFFERENT", 0.95, "GRAY", "JUDGE_WEAK_DIFFERENT"),
        ("UNSURE", 0.5, "GRAY", "JUDGE_UNSURE"),
    ],
)
def test_verdict_policy_d015(rel, conf, band, reason):
    assert b.verdict_band(b.JudgeOutcome(rel, conf, "qwen3:8b", "text")) == (band, reason)


def test_failed_verdict_stays_gray():
    out = b.JudgeOutcome("UNSURE", 0.0, "qwen3:8b", "text", json_ok=False)
    assert b.verdict_band(out) == ("GRAY", "JUDGE_FAILED")


def test_prompt_version_recorded():
    d = b.classify_pairs(_pt(_row(visual_cos=0.9, title_cos_minilm=0.5)))
    b.apply_verdicts(d, {0: b.JudgeOutcome("SAME", 0.9, "qwen3:8b", "listwise", prompt_version="pjl-v1")})
    assert d.judge_prompt_version[0] == "pjl-v1"


def test_placeholder_price_skips_price_gap():
    band, reason, _ = _one(visual_cos=0.99, title_cos_minilm=0.9, price_ratio=0.001, price_lo=46.0)
    assert band == "ACCEPT"
    band, reason, _ = _one(visual_cos=0.99, title_cos_minilm=0.9, price_ratio=0.1, price_lo=5000.0)
    assert (band, reason) == ("REJECT", "PRICE_GAP")
