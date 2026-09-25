"""Piezas puras de ``services/label_calibration`` (agente-calibracion)."""

from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd

from saturation_engine.services import label_calibration as lcal
from saturation_engine.services.clustering_v2.config import BANDS_V1, BANDS_V2


def test_binary_and_wilson():
    assert [lcal.binary(x) for x in ("SAME", "variant", "DIFFERENT", "UNSURE", None)] == [1, 1, 0, -1, -1]
    lo, hi = lcal.wilson(5, 10)
    assert 0.23 < lo < 0.24 and 0.76 < hi < 0.77
    assert all(math.isnan(x) for x in lcal.wilson(0, 0))
    assert lcal.fmt_prop(1, 2, ci=False) == "1/2 = 50.0 %"


def test_outcome_row_counts_and_metrics():
    labels = ["SAME", "DIFFERENT", "VARIANT", "DIFFERENT", "UNSURE", "SAME", "DIFFERENT"]
    bands = ["ACCEPT", "ACCEPT", "REJECT", "REJECT", "ACCEPT", "GRAY", "GRAY"]
    o = lcal.outcome_row(labels, bands)
    assert (o["n"], o["pos"], o["neg"], o["uns"]) == (7, 3, 3, 1)
    assert (o["accept_pos"], o["accept_neg"], o["accept_uns"]) == (1, 1, 1)
    assert (o["reject_neg"], o["reject_pos"]) == (1, 1)
    assert o["prec_accept"] == 0.5 and o["npv_reject"] == 0.5
    assert o["recall"] == 1 / 3 and o["fnr_reject"] == 1 / 3
    assert o["gray_share"] == 2 / 7


def test_final_bands_scorer_only_on_cross_supplier_gray():
    band = np.array(["ACCEPT", "GRAY", "GRAY", "GRAY", "GRAY", "SAME_SUPPLIER"], dtype=object)
    reason = np.array(["PHASH", "GRAY_VISUAL", "GRAY_VISUAL", "GRAY_VISUAL", "GRAY_VISUAL", "SAME_SUPPLIER"], dtype=object)
    same = np.array([False, False, False, False, True, True])
    p = np.array([0.0, 0.95, 0.001, 0.3, 0.99, 0.99])
    b, r, src = lcal.final_bands(band, reason, same, p, 0.9, 0.00378)
    assert b.tolist() == ["ACCEPT", "ACCEPT", "REJECT", "GRAY", "GRAY", "SAME_SUPPLIER"]
    assert r.tolist()[:3] == ["PHASH", "SCORER_ACCEPT", "SCORER_REJECT"]
    assert src.tolist() == ["RULES", "SCORER", "SCORER", None, None, "RULES"]


def test_stratified_weights_and_estimate():
    df = pd.DataFrame({
        "origin": ["candidate_pairs:gray", "candidate_pairs:gray", "candidate_pairs:random", "candidate_pairs:random",
                   "clusters_v2:intra"],
        "visual_cos": [0.85, 0.90, 0.85, 0.40, 0.99],
        "label": ["SAME", "DIFFERENT", "DIFFERENT", "DIFFERENT", "SAME"],
    })
    w = lcal.stratified_weights(df, n_gray_frame=300, n_rest=1000)
    assert w.tolist() == [100.0, 100.0, 100.0, 1000.0, 0.0]
    e = lcal.stratified_estimate(df["label"], ["ACCEPT", "ACCEPT", "GRAY", "REJECT", "ACCEPT"], w)
    assert e["accept_pos"] == 100.0 and e["accept_neg"] == 100.0 and e["prec_accept"] == 0.5


def test_auc_with_ties_and_missing():
    assert lcal.auc([1, 0, 1, 0], [0.9, 0.1, 0.8, 0.2]) == 1.0
    assert lcal.auc([1, 0], [0.5, 0.5]) == 0.5
    assert lcal.auc([1, 0, -1], [0.9, 0.1, 0.5]) == 1.0
    assert math.isnan(lcal.auc([1, 1], [0.2, 0.3]))


def test_rule_bands_from_a_frame_match_classify():
    df = pd.DataFrame([
        {"pid_a": 1, "pid_b": 2, "supplier_a": 1, "supplier_b": 2, "same_supplier": False, "visual_cos": 0.848,
         "title_cos_minilm": 0.869, "title_cos_bge": 0.68, "title_core_equal": False, "token_jaccard": 0.33,
         "price_ratio": 0.5, "phash_min_hamming": 38, "price_lo": 20000.0, "title_core_freq": 1,
         "both_have_image": 1, "model_conflict": False},
        {"pid_a": 3, "pid_b": 4, "supplier_a": 1, "supplier_b": 2, "same_supplier": False, "visual_cos": None,
         "title_cos_minilm": 1.0, "title_cos_bge": 1.0, "title_core_equal": True, "token_jaccard": 1.0,
         "price_ratio": 0.77, "phash_min_hamming": None, "price_lo": 50000.0, "title_core_freq": 19,
         "both_have_image": 1, "model_conflict": True},
    ])
    b1, r1 = lcal.rule_bands(df, BANDS_V1)
    b2, r2 = lcal.rule_bands(df, BANDS_V2)
    assert r1.tolist() == ["VISUAL_TITLE", "TITLE_EXACT"]
    assert r2.tolist() == ["GRAY_VISUAL_TITLE", "GRAY_MODEL_CODE"] and b2.tolist() == ["GRAY", "GRAY"]


def test_batch_of_pairs(tmp_path):
    for batch, pairs in (("b01", [(5, 3), (7, 9)]), ("b02", [(3, 5), (1, 2)])):
        (tmp_path / batch).mkdir()
        (tmp_path / batch / "pairs.json").write_text(
            json.dumps([{"pid_a": a, "pid_b": b} for a, b in pairs]), encoding="utf-8")
    assert lcal.batch_of_pairs(tmp_path) == {(3, 5): "b01", (7, 9): "b01", (1, 2): "b02"}


def test_md_table():
    out = lcal.md_table(["a", "b"], [["x", 1234], ["y", float("nan")]])
    assert out == ["| a | b |", "|---|---:|", "| x | 1,234 |", "| y | — |"]
