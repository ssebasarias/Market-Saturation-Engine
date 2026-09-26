"""psf-v2 (E2, D-251): piezas puras de ``pair_scorer/features_v2.py`` y los ganchos de ``train.prepare_rows``."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest
import scipy.sparse as sp

from saturation_engine.services.pair_scorer import features as F
from saturation_engine.services.pair_scorer import features_v2 as F2
from saturation_engine.services.pair_scorer import train as T
from saturation_engine.services.pair_scorer.config import MODEL_V1, merged


def test_r_from_sums_pads_missing_neighbours_with_the_lane_floor():
    r = F2.r_from_sums([10, 4, 0], [9.0, 3.6, 0.0], floor=0.78, k=10)
    assert r[0] == pytest.approx(0.9)
    assert r[1] == pytest.approx((3.6 + 6 * 0.78) / 10)
    assert np.isnan(r[2])


def test_csls_penalises_dense_neighbourhoods():
    # same cosine 0.85: a product in a dense zone (r = 0.95) scores lower than a rare one (r = 0.80)
    dense = F2.csls(0.85, 0.95, 0.95)
    rare = F2.csls(0.85, 0.80, 0.80)
    assert dense == pytest.approx(-0.2) and rare == pytest.approx(0.1) and rare > dense
    assert np.isnan(F2.csls(np.nan, 0.8, 0.8))


def _stats():
    tf = sp.csr_matrix(np.array([[1.0, 0.0], [0.6, 0.8], [0.0, 1.0]]))
    return F2.ProductStats(
        pids=np.array([1, 2, 3], dtype=np.int64),
        r_visual=np.array([0.9, 0.8, np.nan]), r_minilm=np.array([0.8, 0.8, 0.8]), r_bge=np.array([0.7, 0.7, 0.7]),
        kocc_visual=np.array([50.0, 0.0, 0.0]), kocc_title=np.array([3.0, 1.0, 0.0]),
        tc_freq=np.array([19.0, 1.0, 0.0]), burst=np.array([30.0, 1.0, np.nan]),
        codes=[frozenset({"nf9250"}), frozenset({"nf8070"}), frozenset()], tfidf=tf)


def test_pair_features_v2():
    pairs = F.pair_frame_from_records([
        {"pid_a": 1, "pid_b": 2, "visual_cos": 0.85, "title_cos_minilm": 0.9, "title_cos_bge": 0.8},
        {"pid_a": 2, "pid_b": 3, "title_cos_minilm": 0.75},       # no visual
        {"pid_a": 1, "pid_b": 9, "visual_cos": 0.9},               # unknown product 9
    ])
    X = F2.pair_features_v2(pairs, _stats())
    assert list(X.columns) == list(F2.FEATURES_V2)
    r0, r1, r2 = X.iloc[0], X.iloc[1], X.iloc[2]
    assert r0["csls_visual"] == pytest.approx(2 * 0.85 - 0.9 - 0.8, abs=1e-6)
    assert r0["kocc_vis_max"] == pytest.approx(np.log1p(50)) and r0["kocc_vis_min"] == pytest.approx(0.0)
    assert r0["title_tfidf_cos"] == pytest.approx(0.6, abs=1e-6)
    assert r0["tc_freq_max"] == pytest.approx(np.log1p(19), abs=1e-6)
    assert r0["model_code_conflict"] == 1.0 and r0["model_code_shared"] == 0.0
    assert r0["img_burst_max"] == pytest.approx(np.log1p(30), abs=1e-5)
    # a pair without visual has no visual-derived value
    assert np.isnan(r1["csls_visual"]) and np.isnan(r1["kocc_vis_max"])
    assert r1["model_code_conflict"] == 0.0  # one side without codes is no conflict
    assert np.isnan(r1["img_burst_min"])  # product 3 has no hash
    # unknown product: NaN, never a crash
    assert np.isnan(r2["csls_visual"]) and np.isnan(r2["title_tfidf_cos"])


def test_row_cosine_chunks():
    X = sp.csr_matrix(np.eye(3))
    out = F2.row_cosine(X, np.array([0, 1, -1]), np.array([0, 2, 1]), chunk=1)
    assert out[0] == 1.0 and out[1] == 0.0 and np.isnan(out[2])


def test_prepare_rows_masks_and_drops_the_extra_groups():
    X = pd.DataFrame({"title_cos_minilm": [0.9, 0.9, 0.9, 0.9], "title_tfidf_cos": [0.8, 0.8, 0.8, 0.8],
                      "img_burst_max": [1.0, 1.0, 1.0, 1.0], "phash_min_hamming": [0.0, 1.0, 9.0, 9.0],
                      "csls_visual": [0.1, 0.1, 0.1, 0.1], "has_visual": [1.0, 1.0, 1.0, 1.0],
                      "rank_visual": [1.0, 1.0, 1.0, 1.0]})
    lab = pd.DataFrame({"y": [1, 1, 0, 0], "mask_title": [True, False, False, False],
                        "mask_phash": [False, True, False, False], "has_visual": [True] * 4, "fold": [0, 1, 0, 1],
                        "source": ["pos_title", "pos_phash", "neg_clear", "neg_clear"]})
    cfg = merged(MODEL_V1, masking="naive", visual_dropout=1.0, mask_title_extra=["title_tfidf_cos"],
                 mask_phash_extra=["img_burst_max"], visual_drop_nan_extra=["csls_visual"])
    Xa, la, _ = T.prepare_rows(X, lab, cfg)
    real = Xa[~la["augmented"].to_numpy()]
    assert np.isnan(real.loc[0, "title_tfidf_cos"]) and not np.isnan(real.loc[1, "title_tfidf_cos"])
    assert np.isnan(real.loc[1, "img_burst_max"]) and not np.isnan(real.loc[0, "img_burst_max"])
    copies = Xa[la["augmented"].to_numpy()]
    assert len(copies) and copies["csls_visual"].isna().all()
    # without the keys the behaviour of ps1/ps2 is unchanged
    Xb, lb, _ = T.prepare_rows(X, lab, merged(MODEL_V1, masking="naive", visual_dropout=0.0))
    assert not Xb["title_tfidf_cos"].isna().any() and not Xb["csls_visual"].isna().any()
