"""Memoria de ``score_candidate_pairs`` (H-621): el cargador por cursor de servidor y la puntuación por trozos dan
lo mismo que antes."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from saturation_engine.management.commands.score_candidate_pairs import score_in_chunks
from saturation_engine.services.pair_scorer import features as F
from saturation_engine.services.pair_scorer import predict as P


class _StubScorer:
    """Row-wise stand-in for ``Scorer``: p_same = a logistic of a few features (NaN -> 0)."""

    version = "ps-stub"
    features_version = F.FEATURES_VERSION
    features = list(F.ALL_FEATURES)

    def p_same(self, X: pd.DataFrame) -> np.ndarray:
        z = (np.nan_to_num(X["visual_cos"].to_numpy(dtype=np.float64)) * 3
             + np.nan_to_num(X["title_cos_bge"].to_numpy(dtype=np.float64))
             - np.nan_to_num(X["log_price_ratio"].to_numpy(dtype=np.float64))
             + np.nan_to_num(X["rank_visual"].to_numpy(dtype=np.float64), nan=60.0) / -30.0)
        return 1.0 / (1.0 + np.exp(-z))


def _frame(n=37, seed=3):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        a, b = 1 + i, 100 + (i * 7) % 60
        a, b = min(a, b), max(a, b)
        if a == b:
            b += 1
        same = i % 5 == 0
        rows.append({"pid_a": a, "pid_b": b, "supplier_a": 1000 + a, "supplier_b": 1000 + a if same else 1000 + b,
                     "same_supplier": same, "visual_cos": None if i % 7 == 0 else float(rng.uniform(0.5, 1)),
                     "visual_max_img": float(rng.uniform(0.5, 1)), "title_cos_minilm": float(rng.uniform(0, 1)),
                     "title_cos_bge": float(rng.uniform(0, 1)), "token_jaccard": float(rng.uniform(0, 1)),
                     "price_ratio": float(rng.uniform(0.2, 1)), "n_lanes_raw": 1 + i % 3,
                     "r_vis_ab": i % 4, "r_vis_ba": (i + 1) % 3, "r_mini_ab": i % 2, "r_bge_ba": i % 6})
    return F.pair_frame_from_records(rows)


def _products():
    recs = [{"product_id": i, "supplier_id": 1000 + i, "price": 15000.0 + 100 * i, "title_core": f"t{i}",
             "categories": {"hogar"}, "weight": None, "volume": None, "has_image": i % 9 != 0,
             "dominio": "hogar" if i % 2 else None} for i in range(1, 200)]
    return F.ProductTable.from_records(recs)


@pytest.mark.parametrize("chunk", [1, 4, 10, 0, 10_000])
def test_chunked_scores_equal_one_call(chunk):
    pairs, prods, scorer = _frame(), _products(), _StubScorer()
    one = P.score_pairs(pairs, prods, scorer)
    got = score_in_chunks(pairs, prods, scorer, chunk)
    assert len(got) == len(one) == int((~pairs["same_supplier"]).sum())
    assert got["pid_a"].tolist() == one["pid_a"].tolist() and got["pid_b"].tolist() == one["pid_b"].tolist()
    np.testing.assert_array_equal(got["p_same"].to_numpy(), one["p_same"].to_numpy())
    np.testing.assert_array_equal(got["has_visual"].to_numpy(), one["has_visual"].to_numpy())
    assert got["features_hash"].tolist() == one["features_hash"].tolist()


@pytest.mark.django_db
def test_load_pair_frame_streams_one_build_with_the_same_columns():
    from saturation_engine.models import CandidatePair

    CandidatePair.objects.create(pid_a=1, pid_b=2, build_version="rv-t", supplier_a=11, supplier_b=12,
                                 same_supplier=False, visual_cos=0.91, title_cos_bge=0.7, price_ratio=0.8,
                                 lanes=["title_core_exact", "visual_knn"],
                                 lane_ranks={"visual_knn": [1, 3], "title_knn_bge": [0, 2]})
    CandidatePair.objects.create(pid_a=1, pid_b=3, build_version="rv-t", supplier_a=11, supplier_b=11,
                                 same_supplier=True, lanes=["phash"], lane_ranks={})
    CandidatePair.objects.create(pid_a=4, pid_b=5, build_version="rv-otro", lanes=[], lane_ranks={})
    df = F.load_pair_frame("rv-t", chunk=1)  # one row per fetch: exercises the streaming loop
    assert list(df.columns) == list(F.PAIR_COLUMNS)
    assert df["pid_a"].tolist() == [1, 1] and df["pid_b"].tolist() == [2, 3]
    assert df["pid_a"].dtype == np.int64 and df["same_supplier"].dtype == bool
    assert df["r_vis_ab"].dtype == np.int32 and df["visual_cos"].dtype == np.float32
    r = df.iloc[0]
    assert r["supplier_a"] == 11 and not r["same_supplier"] and r["visual_cos"] == pytest.approx(0.91)
    assert r["n_lanes_raw"] == 2 and r["lane_title_core"] and not r["lane_phash"]
    assert (r["r_vis_ab"], r["r_vis_ba"], r["r_bge_ab"], r["r_bge_ba"]) == (1, 3, 0, 2)
    assert np.isnan(r["title_cos_minilm"])
    s = df.iloc[1]
    assert s["same_supplier"] and s["lane_phash"] and np.isnan(s["visual_cos"])
    assert len(F.load_pair_frame("rv-nada")) == 0
    assert len(F.load_pair_frame(None)) == 3
