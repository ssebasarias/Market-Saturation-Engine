"""Pure tests of the pairwise scorer (feat/pair-scorer-v2): labels, masking, folds, calibration.

No database: synthetic pair frames (``features.pair_frame_from_records``) and product tables.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from saturation_engine.services.pair_scorer import calibrate as cal
from saturation_engine.services.pair_scorer import features as F
from saturation_engine.services.pair_scorer import labels as L
from saturation_engine.services.pair_scorer import train as T
from saturation_engine.services.pair_scorer.config import LABELS_V1, MODEL_V1, merged

PARAMS = F.RetrievalParams(k=50, visual_min=0.78, title_min=0.70, title_min_bge=0.65)


def _products(n=40, sup_of=None, cats=None, **extra):
    recs = []
    for i in range(1, n + 1):
        recs.append({"product_id": i, "supplier_id": (sup_of or {}).get(i, 100 + i), "price": 20000.0,
                     "title_core": f"t{i}", "categories": (cats or {}).get(i, {"hogar"}),
                     "weight": None, "volume": None, "has_image": True, "dominio": None, **extra.get(i, {})})
    return F.ProductTable.from_records(recs)


def _pair(a, b, **kw):
    base = {"pid_a": a, "pid_b": b, "supplier_a": 100 + a, "supplier_b": 100 + b, "visual_cos": 0.7,
            "visual_max_img": 0.7, "title_cos_minilm": 0.6, "title_cos_bge": 0.6, "token_jaccard": 0.1,
            "price_ratio": 0.9, "n_lanes_raw": 1}
    base.update(kw)
    return base


# =============================================================================
# Labels on synthetic frames
# =============================================================================
def _label_fixture():
    rows = [
        _pair(1, 2, visual_cos=0.99, phash_min_hamming=0),                    # pHash positive
        _pair(3, 4, visual_cos=0.85, title_core_equal=True, title_cos_minilm=1.0),  # title_core positive
        _pair(5, 6, visual_cos=0.65, title_core_equal=True),                  # title_core but visual < 0.70
        _pair(7, 8, visual_cos=None, title_core_equal=True),                  # title_core without visual
        _pair(9, 10, visual_cos=0.50, title_cos_minilm=0.40),                 # clear negative
        _pair(11, 12, visual_cos=0.55, title_cos_minilm=0.30),                # clear negative
        _pair(13, 14, visual_cos=0.58, title_cos_minilm=0.45),                # clear negative
        _pair(15, 16, supplier_a=7, supplier_b=7, same_supplier=True),        # same supplier, disjoint cats
        _pair(17, 18, supplier_a=7, supplier_b=7, same_supplier=True),        # same supplier, shared cat
        _pair(19, 20, supplier_a=8, supplier_b=8, same_supplier=True, visual_cos=0.99),  # same photo -> excluded
        _pair(21, 22, visual_cos=0.9),                                        # judge SAME
        _pair(23, 24, visual_cos=0.9, title_core_equal=True),                 # title positive + judge DM -> conflict
        _pair(25, 26, visual_cos=0.9),                                        # judge DM without conflict -> none
        _pair(27, 28, visual_cos=0.9),                                        # human DIFFERENT overrides judge SAME
    ]
    pairs = F.pair_frame_from_records(rows)
    cats = {15: {"hogar"}, 16: {"belleza"}, 17: {"hogar"}, 18: {"hogar", "otro"}, 19: {"hogar"}, 20: {"mascotas"}}
    sup = {15: 7, 16: 7, 17: 7, 18: 7, 19: 8, 20: 8}
    prods = _products(30, sup_of=sup, cats=cats)
    phash = pd.DataFrame({"pid_a": [1, 29], "pid_b": [2, 30], "hamming": [0, 0]})  # (29, 30) not a candidate
    judg = [
        {"pid_a": 21, "pid_b": 22, "model": "qwen3:8b", "prompt_version": "pj-v2", "relation": "SAME",
         "confidence": 0.9, "conflict": "", "created_ts": 1.0},
        {"pid_a": 23, "pid_b": 24, "model": "qwen3:8b", "prompt_version": "pj-v2", "relation": "DIFFERENT_MODEL",
         "confidence": 0.9, "conflict": "60W vs 200W", "created_ts": 1.0},
        {"pid_a": 25, "pid_b": 26, "model": "qwen3:8b", "prompt_version": "pj-v2", "relation": "DIFFERENT_MODEL",
         "confidence": 0.9, "conflict": "", "created_ts": 1.0},
        {"pid_a": 27, "pid_b": 28, "model": "qwen3:8b", "prompt_version": "pj-v2", "relation": "SAME",
         "confidence": 0.9, "conflict": "", "created_ts": 1.0},
        # gemma3:4b never decides (D-015)
        {"pid_a": 9, "pid_b": 10, "model": "gemma3:4b", "prompt_version": "pj-v1", "relation": "SAME",
         "confidence": 0.99, "conflict": None, "created_ts": 2.0},
    ]
    human = {(28, 27): "DIFFERENT"}
    return pairs, prods, phash, judg, human


def test_labels_sources_and_provenance():
    pairs, prods, phash, judg, human = _label_fixture()
    ls = L.build_labels(pairs, prods, phash, judg, human, cfg=merged(LABELS_V1, clear_neg_cap_ratio=10.0))
    fr = ls.frame.set_index(["pid_a", "pid_b"])
    assert fr.loc[(1, 2), "y"] == 1 and fr.loc[(1, 2), "source"] == L.POS_PHASH
    assert fr.loc[(3, 4), "y"] == 1 and fr.loc[(3, 4), "source"] == L.POS_TITLE
    assert (5, 6) not in fr.index  # title_core equal but visual < 0.70
    assert (7, 8) not in fr.index  # title_core equal without visual
    for k in ((9, 10), (11, 12), (13, 14)):
        assert fr.loc[k, "y"] == 0 and fr.loc[k, "source"] == L.NEG_CLEAR
    assert fr.loc[(15, 16), "y"] == 0 and fr.loc[(15, 16), "source"] == L.NEG_SAME_CAT
    assert (17, 18) not in fr.index  # categories overlap ("otro" is generic but "hogar" is shared)
    assert (19, 20) not in fr.index  # same photo inside a supplier: template / re-publication
    assert fr.loc[(21, 22), "y"] == 1 and fr.loc[(21, 22), "source"] == L.POS_JUDGE
    assert (23, 24) not in fr.index  # pos_title + neg_judge conflict -> dropped
    assert (25, 26) not in fr.index  # DIFFERENT_MODEL without a concrete conflict is not a label
    assert fr.loc[(27, 28), "y"] == 0 and fr.loc[(27, 28), "sources"] == L.NEG_HUMAN  # human wins
    st = ls.stats
    assert st["phash_pairs_not_in_candidates"] == 1
    assert st["conflicts_dropped"] == 1
    assert st["same_cat_excluded_same_photo"] == 1
    assert st["n_pos"] == 3 and st["n_neg"] == 5


def test_masks_follow_the_defining_source():
    pairs, prods, phash, judg, human = _label_fixture()
    fr = L.build_labels(pairs, prods, phash, judg, human).frame.set_index(["pid_a", "pid_b"])
    assert bool(fr.loc[(3, 4), "mask_title"]) and not bool(fr.loc[(3, 4), "mask_phash"])
    assert bool(fr.loc[(1, 2), "mask_phash"]) and not bool(fr.loc[(1, 2), "mask_title"])
    assert not bool(fr.loc[(21, 22), "mask_title"]) and not bool(fr.loc[(21, 22), "mask_phash"])
    assert not fr.loc[fr["y"] == 0, ["mask_title", "mask_phash"]].to_numpy().any()


def test_clear_negatives_are_capped_by_positives():
    pairs, prods, phash, judg, human = _label_fixture()
    ls = L.build_labels(pairs, prods, phash, judg, human, cfg=merged(LABELS_V1, clear_neg_cap_ratio=0.5))
    assert ls.stats["clear_negative_pool"] == 3
    assert ls.stats["clear_negative_used"] == 2  # ceil(0.5 * 3 positives)
    assert int((ls.frame["source"] == L.NEG_CLEAR).sum()) == 2


def test_same_cat_cap_per_supplier():
    rows = [_pair(i, i + 1, supplier_a=7, supplier_b=7, same_supplier=True) for i in range(1, 20, 2)]
    pairs = F.pair_frame_from_records(rows)
    cats = {i: ({"hogar"} if i % 2 else {"belleza"}) for i in range(1, 21)}
    prods = _products(20, sup_of={i: 7 for i in range(1, 21)}, cats=cats)
    ls = L.build_labels(pairs, prods, None, [], None, cfg=merged(LABELS_V1, same_cat_cap_per_supplier=3))
    assert ls.stats["same_cat_pool"] == 10
    assert ls.stats["same_cat_used"] == 3


def test_latest_judge_verdict_wins_by_prompt_generation():
    rows = [
        {"pid_a": 5, "pid_b": 1, "model": "qwen3:8b", "prompt_version": "pj-v2", "relation": "DIFFERENT_MODEL",
         "confidence": 0.9, "conflict": "talla", "created_ts": 1.0},
        {"pid_a": 1, "pid_b": 5, "model": "qwen3:8b", "prompt_version": "pj-v1", "relation": "SAME",
         "confidence": 0.9, "conflict": None, "created_ts": 5.0},
    ]
    v = L.latest_judge_verdicts(rows)
    (only,) = v.values()
    assert only["prompt_version"] == "pj-v2"
    assert L.judge_label(only) == 0


# =============================================================================
# Masking
# =============================================================================
def _mask_frames(n_pos=40, n_neg=160, seed=0):
    rng = np.random.default_rng(seed)
    n = n_pos + n_neg
    X = pd.DataFrame({c: rng.random(n).astype(np.float32) for c in F.ALL_FEATURES})
    y = np.r_[np.ones(n_pos, dtype=np.int8), np.zeros(n_neg, dtype=np.int8)]
    mt = np.zeros(n, bool)
    mp = np.zeros(n, bool)
    mt[:20] = True  # 20 title positives
    mp[15:35] = True  # 20 pHash positives (5 with both)
    lab = pd.DataFrame({"y": y, "mask_title": mt, "mask_phash": mp, "has_visual": np.ones(n, bool)})
    return X, lab


def test_masking_modes():
    X, lab = _mask_frames()
    Xn, _ = L.apply_masking(X, lab, "none")
    assert not Xn.isna().any().any()
    Xv, _ = L.apply_masking(X, lab, "naive")
    assert Xv.loc[lab["mask_title"], list(F.TITLE_GROUP)].isna().all().all()
    assert Xv.loc[lab["mask_phash"], list(F.PHASH_GROUP)].isna().all().all()
    assert not Xv.loc[lab["y"] == 0].isna().any().any()  # naive: negatives untouched
    assert not Xv.loc[~lab["mask_title"], ["visual_cos", "title_cos_minilm"]]["title_cos_minilm"].isna().any()
    with pytest.raises(ValueError):
        L.apply_masking(X, lab, "sometimes")


def test_balanced_masking_equalises_the_pattern_distribution():
    X, lab = _mask_frames()
    Xb, info = L.apply_masking(X, lab, "balanced", seed=3)
    pos, neg = info["pattern_share_pos"], info["pattern_share_neg"]
    for k in ("none", "title", "phash", "both"):
        assert abs(pos[k] - neg[k]) < 1.0 / 160 + 1e-9, (k, pos, neg)
    # the masked title group is NaN exactly where the pattern says so
    title_nan = Xb["title_cos_minilm"].isna().to_numpy()
    assert title_nan[lab["y"] == 1].mean() == pytest.approx(0.5)
    assert title_nan[lab["y"] == 0].mean() == pytest.approx(0.5)
    # missingness of any group is no longer a label marker
    any_nan = Xb[list(F.TITLE_GROUP) + list(F.PHASH_GROUP)].isna().any(axis=1).to_numpy()
    assert abs(any_nan[lab["y"] == 1].mean() - any_nan[lab["y"] == 0].mean()) < 0.01
    # features outside the groups are never masked
    assert not Xb["visual_cos"].isna().any()


def test_title_and_phash_groups_do_not_overlap():
    assert not set(F.TITLE_GROUP) & set(F.PHASH_GROUP)
    assert set(F.TITLE_GROUP) | set(F.PHASH_GROUP) <= set(F.ALL_FEATURES)


# =============================================================================
# Features
# =============================================================================
def test_pseudo_cross_ranks_for_same_supplier_pairs():
    # product 1 has three cross-supplier visual neighbours (0.95, 0.90, 0.85) and one
    # same-supplier pair (1, 5) with visual 0.88 -> it would rank 3rd among other suppliers
    rows = [
        _pair(1, 2, visual_cos=0.95, r_vis_ab=1, r_vis_ba=4),
        _pair(1, 3, visual_cos=0.90, r_vis_ab=2),
        _pair(1, 4, visual_cos=0.85, r_vis_ab=3),
        _pair(1, 5, visual_cos=0.88, supplier_a=101, supplier_b=101, same_supplier=True, r_vis_ab=1, r_vis_ba=1),
        _pair(6, 7, visual_cos=0.60, supplier_a=106, supplier_b=106, same_supplier=True, r_vis_ab=1, r_vis_ba=1),
    ]
    pairs = F.pair_frame_from_records(rows)
    rk = F.pseudo_cross_ranks(pairs, PARAMS)
    assert rk["r_vis_ab"][3] == 3  # 0.95 and 0.90 are above 0.88
    assert rk["r_vis_ba"][3] == 1  # product 5 has no cross neighbour: it would be first
    assert rk["r_vis_ab"][4] == 0 and rk["r_vis_ba"][4] == 0  # below visual_min 0.78: not in the lane
    assert list(rk["r_vis_ab"][:3]) == [1, 2, 3]  # cross-supplier ranks are kept
    X = F.build_features(pairs, _products(10, sup_of={1: 101, 5: 101, 6: 106, 7: 106}), PARAMS)
    assert X.loc[3, "rank_visual"] == 1 and X.loc[3, "mutual_visual"] == 1.0
    assert np.isnan(X.loc[4, "rank_visual"]) and X.loc[4, "mutual_visual"] == 0.0


def test_pseudo_rank_is_absent_beyond_k():
    params = F.RetrievalParams(k=2, visual_min=0.5, title_min=0.5, title_min_bge=0.5)
    rows = [
        _pair(1, 2, visual_cos=0.95, r_vis_ab=1),
        _pair(1, 3, visual_cos=0.94, r_vis_ab=2),
        _pair(1, 4, visual_cos=0.80, supplier_a=101, supplier_b=101, same_supplier=True),
    ]
    rk = F.pseudo_cross_ranks(F.pair_frame_from_records(rows), params)
    assert rk["r_vis_ab"][2] == 0  # would be 3rd with k = 2


def test_features_placeholders_are_nan():
    rows = [_pair(1, 2, price_ratio=0.001, visual_cos=None), _pair(3, 4)]
    recs = {1: {"price": 46.0}, 2: {"price": 46000.0}, 3: {"weight": 1.2}, 4: {"weight": 0.6}}
    prods = F.ProductTable.from_records([
        {"product_id": i, "supplier_id": 100 + i, "price": recs.get(i, {}).get("price", 20000.0),
         "title_core": "", "categories": set(), "weight": recs.get(i, {}).get("weight"), "volume": None,
         "has_image": i != 2, "dominio": "hogar" if i in (3, 4) else None}
        for i in range(1, 5)])
    X = F.build_features(F.pair_frame_from_records(rows), prods, PARAMS)
    assert np.isnan(X.loc[0, "price_ratio"]) and np.isnan(X.loc[0, "log_price_ratio"])  # $46 placeholder
    assert X.loc[0, "has_visual"] == 0.0 and X.loc[0, "both_have_image"] == 0.0
    assert np.isnan(X.loc[0, "weight_ratio"]) and np.isnan(X.loc[0, "same_dominio"])
    assert X.loc[1, "weight_ratio"] == pytest.approx(0.5)
    assert X.loc[1, "same_dominio"] == 1.0
    assert X.loc[1, "log_price_ratio"] == pytest.approx(-np.log(0.9), rel=1e-5)


# =============================================================================
# Folds
# =============================================================================
def test_group_kfold_keeps_every_product_in_one_fold():
    rng = np.random.default_rng(1)
    # 120 product groups of 6 listings; pairs inside a group, plus chains a-b, b-c across pairs
    grp = rng.integers(0, 120, 900)
    pa = grp * 10 + rng.integers(0, 5, 900)
    pb = pa + rng.integers(1, 5, 900)
    folds = T.assign_folds(pa, pb, 5)
    assert set(np.unique(folds)) == {0, 1, 2, 3, 4}
    integ = T.fold_integrity(pa, pb, folds)
    assert integ["products_in_several_folds"] == 0
    # pairs chained through a shared product end up in the same fold
    groups = T.component_groups(pa, pb)
    for g in np.unique(groups)[:50]:
        assert len(np.unique(folds[groups == g])) == 1


def test_augmented_copies_have_no_photo_and_keep_the_fold():
    X, lab = _mask_frames()
    lab["fold"] = np.arange(len(lab)) % 5
    lab["row_id"] = np.arange(len(lab))
    X["has_visual"] = 1.0
    X["rank_visual"] = 3.0
    X["n_lanes"] = 2.0
    Xa, la = T.augment_visual_dropout(X, lab, rate=0.5, seed=0)
    aug = la["augmented"].to_numpy()
    assert aug.sum() == 100  # half of each class
    assert la.loc[aug, "y"].value_counts().to_dict() == {0: 80, 1: 20}
    assert Xa.loc[aug, "visual_cos"].isna().all() and (Xa.loc[aug, "has_visual"] == 0).all()
    assert (Xa.loc[aug, "n_lanes"] == 1.0).all()  # the visual lane is gone
    assert not Xa.loc[aug, "title_cos_minilm"].isna().any()  # title signal kept
    orig_fold = lab.set_index("row_id")["fold"]
    assert (la.loc[aug, "fold"].to_numpy() == orig_fold.loc[la.loc[aug, "row_id"]].to_numpy()).all()
    assert not la.loc[aug, "has_visual"].any()
    # rows whose title is masked carry no signal without the photo: never copied
    X2 = X.copy()
    X2.loc[:, "title_cos_minilm"] = np.nan
    _, la2 = T.augment_visual_dropout(X2, lab, rate=0.5, seed=0)
    assert not la2["augmented"].any()


def test_stratified_weights_balance_classes_inside_each_stratum():
    y = np.array([1, 0, 0, 0, 1, 1, 1, 0])
    s = np.array([0, 0, 0, 0, 1, 1, 1, 1])
    w = T.stratified_weights(y, s)
    for sv in (0, 1):
        m = s == sv
        assert w[m & (y == 1)].sum() == pytest.approx(w[m & (y == 0)].sum())


# =============================================================================
# Calibration
# =============================================================================
def test_isotonic_calibration_is_monotone_and_bounded():
    rng = np.random.default_rng(0)
    s = rng.random(3000)
    y = (rng.random(3000) < s ** 2).astype(int)
    iso = cal.IsotonicCalibrator(pseudo_count=2.0).fit(s, y)
    grid = np.linspace(-0.5, 1.5, 500)
    p = iso.predict(grid)
    assert np.all(np.diff(p) >= -1e-12)
    assert p.min() > 0 and p.max() < 1
    back = cal.IsotonicCalibrator.from_dict(iso.to_dict())
    assert np.allclose(back.predict(grid), p)


def test_isotonic_shrinks_pure_blocks_toward_the_base_rate():
    s = np.r_[np.linspace(0, 0.4, 100), np.linspace(0.6, 1, 100)]
    y = np.r_[np.zeros(100), np.ones(100)]
    p = cal.IsotonicCalibrator(pseudo_count=2.0).fit(s, y).predict([0.1, 0.9])
    assert p[0] == pytest.approx(1.0 / 102)  # (0 + 2 * 0.5) / (100 + 2)
    assert p[1] == pytest.approx(101.0 / 102)


def test_crossfit_calibration_is_monotone_within_each_fold():
    rng = np.random.default_rng(2)
    s = rng.random(2000)
    y = (rng.random(2000) < s).astype(int)
    folds = np.arange(2000) % 5
    p = cal.crossfit_calibrate(s, y, folds)
    for k in range(5):
        m = folds == k
        order = np.argsort(s[m])
        assert np.all(np.diff(p[m][order]) >= -1e-12)
    assert abs(cal.ece(p, y)) < 0.05


def test_prior_shift_round_trip_and_direction():
    p = np.array([0.01, 0.3, 0.5, 0.9, 0.999])
    low = cal.shift_prior(p, 0.3, 0.02)
    assert np.all(low < p)
    assert np.allclose(cal.shift_prior(low, 0.02, 0.3), p)
    assert np.all(np.diff(low) > 0)  # monotone


def test_em_prior_recovers_the_mixture_proportion():
    rng = np.random.default_rng(4)
    # calibrated under pi_L = 0.5: LR known exactly for two Gaussian classes
    n = 20000
    y = rng.random(n) < 0.1
    x = np.where(y, rng.normal(2, 1, n), rng.normal(0, 1, n))
    lr = np.exp(2 * x - 2)  # N(2,1) / N(0,1)
    p_half = lr / (1 + lr)
    pi, _ = cal.em_prior(p_half, 0.5)
    assert pi == pytest.approx(0.1, abs=0.01)


def test_reliability_table_and_ece():
    p = np.array([0.05, 0.05, 0.95, 0.95])
    y = np.array([0, 0, 1, 1])
    t = cal.reliability_table(p, y, 10)
    assert t["n"].sum() == 4
    assert cal.ece(p, y) == pytest.approx(0.05)
    assert cal.brier(p, y) == pytest.approx(0.0025)


def test_thresholds_for_fpr_and_fnr():
    p = np.array([0.95, 0.92, 0.91, 0.5, 0.2, 0.01, 0.93, 0.3, 0.001, 0.002])
    y = np.array([1, 1, 1, 1, 1, 1, 0, 0, 0, 0])
    hard = np.ones(len(p), bool)
    acc = cal.choose_accept_threshold(p, y, hard, start=0.90, max_fpr=0.0)
    assert acc["threshold"] > 0.93 and acc["fpr_hard"] == 0.0
    t = cal.reject_threshold_for_fnr(p, y, max_fnr=1 / 6)
    assert (p[y == 1] < t).sum() <= 1
    pr = cal.precision_at_recall(y, p, 0.5)
    assert pr["recall"] >= 0.5 and 0 <= pr["precision"] <= 1


# =============================================================================
# Model config sanity (small LightGBM as briefed)
# =============================================================================
def test_model_config_is_small_and_constraints_align():
    assert MODEL_V1["n_estimators"] <= 300 and MODEL_V1["num_leaves"] <= 15
    assert MODEL_V1["min_child_samples"] >= 50
    model = T.make_model(MODEL_V1, F.MODEL_FEATURES_V1)
    mc = model.get_params()["monotone_constraints"]
    assert len(mc) == len(F.MODEL_FEATURES_V1)
    assert mc[F.MODEL_FEATURES_V1.index("visual_cos")] == 1
    assert mc[F.MODEL_FEATURES_V1.index("phash_min_hamming")] == -1
    assert "same_dominio" not in F.MODEL_FEATURES_V1


# =============================================================================
# Provenance of pair_scores (D-164, D-172)
# =============================================================================
def test_features_hashes_are_deterministic_per_row_and_nan_canonical():
    from saturation_engine.services.pair_scorer.predict import features_hashes

    X = pd.DataFrame({"a": np.array([0.5, 0.5, np.nan, 0.25], dtype=np.float32),
                      "b": np.array([1.0, 1.0, 2.0, 2.0], dtype=np.float32)})
    h = features_hashes(X)
    assert len(h) == 4 and all(len(x) == 16 for x in h)
    assert h[0] == h[1] and h[0] != h[3] and h[2] != h[3]
    # a NaN with another bit pattern (payload) is the same missing value
    other_nan = np.array([0x7FC00001], dtype=np.uint32).view(np.float32)[0]
    X2 = X.copy()
    X2.loc[2, "a"] = other_nan
    assert features_hashes(X2)[2] == h[2]
    assert features_hashes(X[["b", "a"]]) != h  # column order is part of the model input


def test_model_fingerprint_covers_model_and_scoring(tmp_path):
    from saturation_engine.services.pair_scorer.predict import model_fingerprint

    (tmp_path / "model.txt").write_text("tree 1", encoding="utf-8")
    (tmp_path / "scoring.json").write_text("{}", encoding="utf-8")
    f1 = model_fingerprint(tmp_path)
    assert len(f1) == 40
    (tmp_path / "scoring.json").write_text('{"bands": 1}', encoding="utf-8")
    assert model_fingerprint(tmp_path) != f1
