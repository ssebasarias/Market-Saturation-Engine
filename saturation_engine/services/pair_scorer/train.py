"""Training of the pairwise scorer: product-grouped CV, masking, LightGBM, calibration, bands.

Lessons of the audit §4 (the old Decider) and how they are handled here:

* **No random row split.** Folds come from ``GroupKFold`` over the connected components of
  the labelled-pair graph: every pair that shares a product (directly or through a chain of
  labelled pairs) is in the same fold, so no product is seen in training and in test
  (``fold_integrity`` checks it; tests/test_pair_scorer.py too).
* **No title-derived label leaking into title features.** ``labels.apply_masking`` (E2 scheme):
  the title group is NaN for ``pos_title`` rows and the pHash group for ``pos_phash`` rows,
  and — ``balanced`` mode — the same share of the other rows, so missingness is not a label.
  Variants ``no_mask`` / ``naive_mask`` show what happens without it.
* **Calibration is mandatory**: isotonic on out-of-fold scores (``calibrate``), evaluated by
  cross-fitting, then a prior shift to the scored population.
* **Honest held-out numbers**: metrics are per fold (mean ± sd) on real rows only (never on
  the augmented copies), also without the trivially separable clear negatives ("hard").

Two corrections for the label sources' selection bias:

* the free positives need a photo (pHash, or ``title_core`` + visual): 98 % of positives have
  visual against 78 % of negatives, so ``has_visual`` would become a label proxy. Weights are
  class-balanced **inside each has_visual stratum** (``stratified_weights``) and
  ``augment_visual_dropout`` adds, for a random share of the rows of BOTH classes that still
  carry title signal, a copy without the photo features — so the text-only regime (37 % of
  the cross-supplier pairs) is learnt from same-photo positives' titles (E2 idea) instead of
  from 31 real no-photo positives (H-164).
"""

from __future__ import annotations

import json
import logging
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Mapping

import numpy as np
import pandas as pd
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import GroupKFold

from . import calibrate as cal
from .config import BANDS_PS_V1, MODEL_V1, PRIOR_V1, merged
from .features import FEATURES_VERSION, MODEL_FEATURES_V1, PHASH_GROUP, TITLE_GROUP
from .labels import NEG_CLEAR, NEG_HUMAN, NEG_JUDGE, POS_HUMAN, POS_JUDGE, apply_masking

log = logging.getLogger(__name__)

#: features blanked by the photo dropout (a pair without visual has none of them, H-164)
VISUAL_DROP_NAN = ("visual_cos", "visual_max_img", "rank_visual", "phash_min_hamming", "weight_ratio",
                   "volume_ratio")
VISUAL_DROP_ZERO = ("mutual_visual", "has_visual")


# =============================================================================
# Folds
# =============================================================================
def component_groups(pid_a, pid_b) -> np.ndarray:
    """Connected component (of the graph whose edges are the given pairs) of each pair."""
    pa = np.asarray(pid_a, dtype=np.int64)
    pb = np.asarray(pid_b, dtype=np.int64)
    if not len(pa):
        return np.zeros(0, dtype=np.int64)
    ids = np.unique(np.concatenate([pa, pb]))
    a, b = np.searchsorted(ids, pa), np.searchsorted(ids, pb)
    g = coo_matrix((np.ones(len(a)), (a, b)), shape=(len(ids), len(ids)))
    _, lab = connected_components(g, directed=False)
    return lab[a].astype(np.int64)


def assign_folds(pid_a, pid_b, n_folds: int = 5) -> np.ndarray:
    """Fold of each pair: ``GroupKFold`` over the connected components of the pair graph."""
    groups = component_groups(pid_a, pid_b)
    folds = np.full(len(groups), -1, dtype=np.int64)
    if len(np.unique(groups)) < n_folds:
        raise ValueError(f"only {len(np.unique(groups))} product groups for {n_folds} folds")
    for k, (_, test) in enumerate(GroupKFold(n_splits=n_folds).split(np.zeros(len(groups)), groups=groups)):
        folds[test] = k
    return folds


def fold_integrity(pid_a, pid_b, folds) -> dict:
    """Products whose pairs fall in more than one fold (must be 0) and fold sizes."""
    pa = np.asarray(pid_a, dtype=np.int64)
    pb = np.asarray(pid_b, dtype=np.int64)
    f = np.asarray(folds)
    prod = np.concatenate([pa, pb])
    ff = np.concatenate([f, f])
    df = pd.DataFrame({"p": prod, "f": ff}).drop_duplicates()
    multi = int((df.groupby("p")["f"].nunique() > 1).sum())
    return {"products": int(df["p"].nunique()), "products_in_several_folds": multi,
            "fold_sizes": {int(k): int(v) for k, v in pd.Series(f).value_counts().sort_index().items()}}


# =============================================================================
# Training rows: dropout augmentation and weights
# =============================================================================
def augment_visual_dropout(X: pd.DataFrame, lab: pd.DataFrame, rate: float, seed: int = 42,
                           title_group_col: str = "title_cos_minilm",
                           drop_nan_extra: Iterable[str] = ()) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Append photo-less copies of a random ``rate`` share of each class's eligible rows.

    Eligible: the row has visual and its title features are not masked (a copy with neither
    photo nor title would carry no signal). Copies keep the fold and the label, get
    ``augmented = True`` and never enter the metrics.
    """
    lab = lab.reset_index(drop=True).copy()
    X = X.reset_index(drop=True)
    lab["augmented"] = False
    if rate <= 0:
        return X, lab
    rng = np.random.default_rng(seed)
    elig = (X["has_visual"].to_numpy() > 0.5) & np.isfinite(X[title_group_col].to_numpy())
    pick = []
    for c in (0, 1):
        idx = np.flatnonzero(elig & (lab["y"].to_numpy() == c))
        k = int(round(rate * len(idx)))
        if k:
            pick.append(np.sort(rng.choice(idx, size=k, replace=False)))
    if not pick:
        return X, lab
    sel = np.concatenate(pick)
    Xc = X.iloc[sel].copy()
    in_visual_lane = np.isfinite(Xc["rank_visual"].to_numpy())
    if "n_lanes" in Xc.columns:
        nl = Xc["n_lanes"].to_numpy().astype(np.float64)
        Xc["n_lanes"] = np.where(np.isfinite(nl), np.maximum(nl - in_visual_lane, 0.0), nl).astype(np.float32)
    for c in (*VISUAL_DROP_NAN, *drop_nan_extra):
        if c in Xc.columns:
            Xc[c] = np.float32(np.nan)
    for c in VISUAL_DROP_ZERO:
        if c in Xc.columns:
            Xc[c] = np.float32(0.0)
    lc = lab.iloc[sel].copy()
    lc["augmented"] = True
    lc["has_visual"] = False
    return (pd.concat([X, Xc], ignore_index=True), pd.concat([lab, lc], ignore_index=True))


def stratified_weights(y, strata) -> np.ndarray:
    """Class-balanced weights inside each stratum: each class weighs n_stratum / 2 in its stratum."""
    y = np.asarray(y)
    s = np.asarray(strata)
    w = np.ones(len(y), dtype=np.float64)
    for sv in np.unique(s):
        m = s == sv
        n = int(m.sum())
        for c in (0, 1):
            mc = m & (y == c)
            if mc.any():
                w[mc] = n / (2.0 * mc.sum())
    return w


def make_model(cfg: Mapping, features: Iterable[str]):
    import lightgbm as lgb

    feats = list(features)
    params = dict(
        n_estimators=int(cfg["n_estimators"]), learning_rate=float(cfg["learning_rate"]),
        num_leaves=int(cfg["num_leaves"]), max_depth=int(cfg["max_depth"]),
        min_child_samples=int(cfg["min_child_samples"]), subsample=float(cfg["subsample"]),
        subsample_freq=int(cfg["subsample_freq"]), colsample_bytree=float(cfg["colsample_bytree"]),
        reg_lambda=float(cfg["reg_lambda"]), random_state=int(cfg["seed"]), n_jobs=int(cfg["n_jobs"]),
        verbose=-1,
    )
    if cfg.get("use_monotone", True):
        params["monotone_constraints"] = [int(cfg["monotone"].get(f, 0)) for f in feats]
    return lgb.LGBMClassifier(**params)


def training_weights(cfg: Mapping, lab: pd.DataFrame) -> np.ndarray:
    """Class-balanced weights per ``has_visual`` stratum (H-164), times ``cfg["human_weight"]`` for the rows
    whose label is a trusted HUMAN / CLAUDE label (``pos_human`` / ``neg_human``, D-211). Default 1.0 = ps1."""
    w = stratified_weights(lab["y"].to_numpy(), lab["has_visual"].to_numpy())
    hw = float(cfg.get("human_weight", 1.0) or 1.0)
    if hw != 1.0 and "source" in lab:
        is_h = lab["source"].isin([POS_HUMAN, NEG_HUMAN]).to_numpy()
        w = np.where(is_h, w * hw, w)
    return w


def fit_model(cfg: Mapping, features, X: pd.DataFrame, lab: pd.DataFrame):
    feats = list(features)
    w = training_weights(cfg, lab)
    model = make_model(cfg, feats)
    model.fit(X[feats], lab["y"].to_numpy().astype(int), sample_weight=w)
    return model


def raw_score(model, X: pd.DataFrame, features) -> np.ndarray:
    return model.predict_proba(X[list(features)])[:, 1]


# =============================================================================
# Metrics
# =============================================================================
def _auc(y, s) -> float:
    y = np.asarray(y)
    return float(roc_auc_score(y, s)) if len(np.unique(y)) == 2 else float("nan")


def _ap(y, s) -> float:
    y = np.asarray(y)
    return float(average_precision_score(y, s)) if len(np.unique(y)) == 2 else float("nan")


def fold_metrics(y, raw, p_cal, source, has_visual) -> dict:
    y = np.asarray(y, dtype=np.int64)
    raw = np.asarray(raw, dtype=np.float64)
    hard = np.asarray(source) != NEG_CLEAR
    hv = np.asarray(has_visual, dtype=bool)
    m = {
        "n": int(len(y)), "n_pos": int((y == 1).sum()), "n_neg": int((y == 0).sum()),
        "roc_auc": _auc(y, raw), "pr_auc": _ap(y, raw),
        "roc_auc_hard": _auc(y[hard], raw[hard]), "pr_auc_hard": _ap(y[hard], raw[hard]),
        "roc_auc_visual": _auc(y[hv], raw[hv]), "roc_auc_no_visual": _auc(y[~hv], raw[~hv]),
        "brier": cal.brier(p_cal, y), "ece": cal.ece(p_cal, y),
    }
    for r in (0.90, 0.95):
        pr = cal.precision_at_recall(y, raw, r)
        prh = cal.precision_at_recall(y[hard], raw[hard], r)
        m[f"precision_at_recall_{int(r * 100)}"] = pr["precision"]
        m[f"fpr_at_recall_{int(r * 100)}"] = pr["fpr"]
        m[f"precision_at_recall_{int(r * 100)}_hard"] = prh["precision"]
        m[f"fpr_at_recall_{int(r * 100)}_hard"] = prh["fpr"]
    return m


def summarize_folds(per_fold: list[dict]) -> dict:
    keys = [k for k in per_fold[0] if k not in ("n", "n_pos", "n_neg")]
    out = {}
    for k in keys:
        v = np.array([f[k] for f in per_fold], dtype=np.float64)
        v = v[np.isfinite(v)]
        out[k] = {"mean": float(v.mean()) if len(v) else float("nan"),
                  "sd": float(v.std(ddof=1)) if len(v) > 1 else float("nan"), "n_folds": int(len(v))}
    return out


# =============================================================================
# Cross-validation
# =============================================================================
@dataclass
class CVResult:
    name: str
    cfg: dict
    features: list
    lab: pd.DataFrame  # real labelled rows (with fold)
    oof_raw: np.ndarray
    oof_cal: np.ndarray
    per_fold: list = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    importance: dict = field(default_factory=dict)
    mask_info: dict = field(default_factory=dict)
    n_augmented: int = 0
    integrity: dict = field(default_factory=dict)


def prepare_rows(X_lab: pd.DataFrame, lab: pd.DataFrame, cfg: Mapping) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Masking + photo dropout of the labelled rows (``lab`` must carry ``fold``).

    Optional ``cfg`` keys for extra feature sets (experiments, e.g. ``features_v2``): ``mask_title_extra`` /
    ``mask_phash_extra`` join the anti-leakage groups and ``visual_drop_nan_extra`` is blanked in the photo-less copies.
    """
    Xm, info = apply_masking(X_lab, lab, mode=cfg["masking"], seed=int(cfg["seed"]),
                             title_group=(*TITLE_GROUP, *(cfg.get("mask_title_extra") or ())),
                             phash_group=(*PHASH_GROUP, *(cfg.get("mask_phash_extra") or ())))
    Xa, la = augment_visual_dropout(Xm, lab, rate=float(cfg.get("visual_dropout", 0.0)), seed=int(cfg["seed"]),
                                    drop_nan_extra=tuple(cfg.get("visual_drop_nan_extra") or ()))
    return Xa, la, info


def run_cv(name: str, X_lab: pd.DataFrame, lab: pd.DataFrame, cfg: Mapping, features) -> CVResult:
    """Grouped K-fold CV of one configuration. ``lab`` rows align with ``X_lab`` and carry ``fold``."""
    feats = list(features)
    lab = lab.reset_index(drop=True)
    X_lab = X_lab.reset_index(drop=True)
    Xa, la, info = prepare_rows(X_lab, lab, cfg)
    real = ~la["augmented"].to_numpy()
    oof = np.full(len(lab), np.nan)
    gains = []
    for k in sorted(lab["fold"].unique()):
        tr = la["fold"].to_numpy() != k
        te = (la["fold"].to_numpy() == k) & real
        model = fit_model(cfg, feats, Xa[tr], la[tr])
        oof[np.flatnonzero(te)] = raw_score(model, Xa[te], feats)  # real rows come first in ``la``
        g = model.booster_.feature_importance(importance_type="gain")
        gains.append(g / max(g.sum(), 1e-12))
    y = lab["y"].to_numpy()
    folds = lab["fold"].to_numpy()
    p_cal = cal.crossfit_calibrate(oof, y, folds)
    per_fold = []
    for k in sorted(np.unique(folds)):
        m = folds == k
        per_fold.append({"fold": int(k), **fold_metrics(y[m], oof[m], p_cal[m], lab["source"].to_numpy()[m],
                                                        lab["has_visual"].to_numpy()[m])})
    imp = dict(zip(feats, np.mean(gains, axis=0).tolist()))
    res = CVResult(name=name, cfg=dict(cfg), features=feats, lab=lab, oof_raw=oof, oof_cal=p_cal,
                   per_fold=per_fold, summary=summarize_folds(per_fold),
                   importance=dict(sorted(imp.items(), key=lambda kv: -kv[1])), mask_info=info,
                   n_augmented=int((~real).sum()),
                   integrity=fold_integrity(lab["pid_a"], lab["pid_b"], folds))
    return res


# =============================================================================
# Orchestration (DB) — used by `manage.py train_pair_scorer`
# =============================================================================
VARIANTS: dict[str, dict] = {
    # the production configuration (D-141…D-143)
    "main": {},
    # anti-leakage ablations (the brief asks for "without masking")
    "no_mask": {"masking": "none"},
    "naive_mask": {"masking": "naive"},
    # selection-bias ablations
    "no_visual_dropout": {"visual_dropout": 0.0},
    "with_same_dominio": {"features": "ALL"},
    "raw_same_supplier_ranks": {"raw_same_ranks": True},
    "no_monotone": {"use_monotone": False},
    # semi-independent judge check: never sees a judge label
    "no_judge_labels": {"exclude_sources": [POS_JUDGE, NEG_JUDGE]},
}


def _variant_cfg(base: Mapping, overrides: Mapping) -> tuple[dict, list]:
    from .features import ALL_FEATURES

    cfg = merged(base, **{k: v for k, v in overrides.items() if k != "features"})
    feats = list(ALL_FEATURES) if overrides.get("features") == "ALL" else list(base.get("features") or MODEL_FEATURES_V1)
    return cfg, feats


def raw_same_rank_features(X: pd.DataFrame, pairs: pd.DataFrame) -> pd.DataFrame:
    """Ablation: graph features of same-supplier pairs straight from ``candidate_pairs`` (H-162)."""
    X2 = X.copy()
    same = pairs["same_supplier"].to_numpy(dtype=bool)
    idx = X2.index[same]
    X2.loc[idx, "rank_visual"] = pairs["rank_visual"].to_numpy()[same].astype(np.float32)
    X2.loc[idx, "rank_title"] = pairs["rank_title"].to_numpy()[same].astype(np.float32)
    X2.loc[idx, "mutual_visual"] = pairs["mutual_visual"].to_numpy()[same].astype(np.float32)
    X2.loc[idx, "mutual_title"] = pairs["mutual_title"].to_numpy()[same].astype(np.float32)
    knn_lanes = (pairs["n_lanes_raw"].to_numpy() - pairs["lane_title_core"].to_numpy().astype(int)
                 - pairs["lane_phash"].to_numpy().astype(int))
    X2.loc[idx, "n_lanes"] = knn_lanes[same].astype(np.float32)
    return X2


def _select_rows(lab: pd.DataFrame, exclude_sources: Iterable[str] | None) -> pd.DataFrame:
    if not exclude_sources:
        return lab
    ex = set(exclude_sources)
    keep = np.array([not set(s.split("+")) <= ex for s in lab["sources"]], dtype=bool)
    return lab[keep]


def train_scorer(version: str, pairs: pd.DataFrame, X: pd.DataFrame, labels_frame: pd.DataFrame,
                 label_stats: dict, judgments: list[dict] | None = None, cfg: Mapping | None = None,
                 bands_cfg: Mapping | None = None, variants: Iterable[str] | None = None,
                 out_dir: Path | None = None, progress=None, products=None,
                 prior_cfg: Mapping | None = None) -> dict:
    """CV of every variant, final model, calibration, target prior, bands. Returns the manifest."""
    say = progress or (lambda msg: None)
    prior_cfg = dict(prior_cfg or PRIOR_V1)
    cfg = dict(cfg or MODEL_V1)
    cfg["features"] = list(cfg.get("features") or MODEL_FEATURES_V1)
    bands_cfg = dict(bands_cfg or BANDS_PS_V1)
    t0 = time.perf_counter()
    lab_all = labels_frame.reset_index(drop=True).copy()
    lab_all["fold"] = assign_folds(lab_all["pid_a"], lab_all["pid_b"], int(cfg["n_folds"]))
    integrity = fold_integrity(lab_all["pid_a"], lab_all["pid_b"], lab_all["fold"])
    if integrity["products_in_several_folds"]:
        raise RuntimeError(f"fold leakage: {integrity}")
    say(f"folds: {integrity}")
    X_raw_ranks = None
    results: dict[str, CVResult] = {}
    for name in (variants or VARIANTS):
        vcfg, feats = _variant_cfg(cfg, VARIANTS[name])
        lab_v = _select_rows(lab_all, vcfg.get("exclude_sources"))
        Xsrc = X
        if vcfg.get("raw_same_ranks"):
            X_raw_ranks = X_raw_ranks if X_raw_ranks is not None else raw_same_rank_features(X, pairs)
            Xsrc = X_raw_ranks
        X_lab = Xsrc.iloc[lab_v["pair_idx"].to_numpy()].reset_index(drop=True)
        res = run_cv(name, X_lab, lab_v, vcfg, feats)
        results[name] = res
        s = res.summary
        say(f"cv {name}: auc {s['roc_auc']['mean']:.4f}±{s['roc_auc']['sd']:.4f} "
            f"auc_hard {s['roc_auc_hard']['mean']:.4f} ece {s['ece']['mean']:.4f} "
            f"(n={len(lab_v)}, aug={res.n_augmented})")

    main = results["main"]
    feats = main.features
    # ---- final model on every labelled row (masked + augmented), calibrator on the OOF scores
    X_lab = X.iloc[lab_all["pair_idx"].to_numpy()].reset_index(drop=True)
    Xa, la, _ = prepare_rows(X_lab, lab_all, cfg)
    final = fit_model(cfg, feats, Xa, la)
    y = lab_all["y"].to_numpy()
    iso = cal.IsotonicCalibrator(pseudo_count=float(prior_cfg["isotonic_pseudo_count"])).fit(main.oof_raw, y)
    pi_l = float(y.mean())

    # ---- prior of the scored population (cross-supplier candidate pairs), per has_visual stratum
    cross = ~pairs["same_supplier"].to_numpy(dtype=bool)
    Xc = X[cross]
    raw_t = raw_score(final, Xc, feats)
    p_l_target = iso.predict(raw_t)
    hv = Xc["has_visual"].to_numpy() > 0.5
    rules_acc = rules_accept_mask(pairs, products)[cross] if products is not None else None
    hv_lab = lab_all["has_visual"].to_numpy(dtype=bool)
    priors: dict = {}
    for key, m, ml in (("visual", hv, hv_lab), ("no_visual", ~hv, ~hv_lab)):
        em_pi, em_it = cal.em_prior(p_l_target[m], pi_l)
        mpe = cal.mpe_prior(raw_t[m], main.oof_raw[(y == 1) & ml], tpr=float(prior_cfg["mpe_tpr"]))
        est = {"em": em_pi, "em_iterations": em_it, "mpe": mpe["pi"], "mpe_detail": mpe,
               "n_pairs": int(m.sum()), "mean_p_labelled_prior": float(p_l_target[m].mean()) if m.any() else None}
        if rules_acc is not None:
            est["rules_anchor"] = float(rules_acc[m].mean()) if m.any() else None
            est["rules_accept_pairs"] = int(rules_acc[m].sum())
        method = prior_cfg["method"]
        pi = est.get(method)
        if pi is None or not np.isfinite(pi) or pi <= 0:
            raise RuntimeError(f"prior method {method!r} unavailable for stratum {key}: {est}")
        est["pi"] = float(pi)
        est["method"] = method
        priors[key] = est
    brief = {k: {m: round(v[m], 5) for m in ("pi", "em", "mpe", "rules_anchor") if v.get(m) is not None}
             for k, v in priors.items()}
    say(f"pi_L={pi_l:.4f} pi_T={brief}")

    # ---- bands on the target scale, evaluated on the out-of-fold (cross-fitted) probabilities
    pi_row = np.where(hv_lab, priors["visual"]["pi"], priors["no_visual"]["pi"])
    p_t_oof = cal.shift_prior(main.oof_cal, pi_l, pi_row)
    src = lab_all["source"].to_numpy()
    hard_neg = (y == 0) & (src != NEG_CLEAR)
    acc = cal.choose_accept_threshold(p_t_oof, y, hard_neg, start=bands_cfg["accept_at"],
                                      max_fpr=bands_cfg["max_fpr"])
    t_rej = float(bands_cfg["reject_below"])
    t_rej_fnr = cal.reject_threshold_for_fnr(p_t_oof, y, float(bands_cfg["max_fnr"]))
    srcs_all = lab_all["sources"].to_numpy()
    bands = {"version": bands_cfg["version"], "accept_at": acc["threshold"], "reject_below": t_rej,
             "reject_below_fnr": t_rej_fnr, "max_fpr": bands_cfg["max_fpr"], "max_fnr": bands_cfg["max_fnr"],
             "accept_eval": acc,
             "eval": evaluate_bands(p_t_oof, y, srcs_all, hv_lab, acc["threshold"], t_rej),
             "eval_reject_fnr": evaluate_bands(p_t_oof, y, srcs_all, hv_lab, acc["threshold"], t_rej_fnr),
             "p_target_quantiles_by_source": _quantiles_by_source(p_t_oof, lab_all["source"].to_numpy())}

    judge_check = None
    if judgments is not None:
        judge_check = judge_agreement(pairs, X, judgments, results, lab_all, pi_l, priors, iso, final, feats)

    manifest = {
        "version": version,
        "diagnostics": source_diagnostics(pairs, X, lab_all),
        "features_version": FEATURES_VERSION,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "labels": {k: v for k, v in label_stats.items()},
        "config": {k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.items()},
        "prior_config": dict(prior_cfg),
        "features": feats,
        "folds": integrity,
        "fold_composition": fold_composition(lab_all),
        "cv": {name: cv_block(r) for name, r in results.items()},
        "calibration": {
            "pi_labelled": pi_l,
            "pi_target": priors,
            "isotonic_knots": int(len(iso.x)),
            "reliability_oof": cal.reliability_table(main.oof_cal, y).to_dict(orient="records"),
            "reliability_oof_by_visual": {
                "visual": cal.reliability_table(main.oof_cal[hv_lab], y[hv_lab]).to_dict(orient="records"),
                "no_visual": cal.reliability_table(main.oof_cal[~hv_lab], y[~hv_lab]).to_dict(orient="records"),
            },
            # the isotonic encodes the pooled mix pi_L; inside each stratum the labelled mix differs
            # (e.g. 31 positives among the rows without photo), so the likelihood ratio is checked after
            # moving each stratum to its own labelled prior
            "reliability_oof_stratum_prior": {
                key: {"pi_stratum": float(y[m].mean()) if m.any() else None,
                      "ece": cal.ece(cal.shift_prior(main.oof_cal[m], pi_l, float(y[m].mean())), y[m]) if m.any() else None,
                      "table": cal.reliability_table(cal.shift_prior(main.oof_cal[m], pi_l, float(y[m].mean())),
                                                     y[m]).to_dict(orient="records") if m.any() else []}
                for key, m in (("visual", hv_lab), ("no_visual", ~hv_lab))},
            "brier_oof": cal.brier(main.oof_cal, y),
            "ece_oof": cal.ece(main.oof_cal, y),
        },
        "bands": bands,
        "importance_final_gain": _importance(final, feats),
        "importance_cv_gain": main.importance,
        "judge_check": judge_check,
        "seconds": round(time.perf_counter() - t0, 1),
    }
    if out_dir is not None:
        save_artifacts(out_dir, final, iso, manifest, lab_all, main, p_t_oof)
    return manifest


def source_diagnostics(pairs: pd.DataFrame, X: pd.DataFrame, lab: pd.DataFrame) -> dict:
    """Artefacts of the label sources (H-162, H-164, H-165): per source, the share of rows with a
    photo, with a concept on both sides, with equal weight / volume; and the ranks of the
    same-supplier pairs as stored (own-supplier list) and as recomputed among other suppliers."""
    idx = lab["pair_idx"].to_numpy()
    Xl = X.iloc[idx]
    out: dict = {"by_source": {}}
    for s_name in sorted(lab["source"].unique()):
        m = (lab["source"] == s_name).to_numpy()
        sub = Xl[m]
        row = {"n": int(m.sum()), "has_visual": float((sub["has_visual"] > 0.5).mean()),
               "same_dominio_known": float(sub["same_dominio"].notna().mean())}
        for c in ("volume_ratio", "weight_ratio", "price_ratio"):
            v = sub[c].to_numpy(dtype=np.float64)
            row[f"{c}_known"] = float(np.isfinite(v).mean())
            row[f"{c}_eq1"] = float((np.nan_to_num(v, nan=0.0) >= 0.999).mean())
        out["by_source"][s_name] = row
    cross = ~pairs["same_supplier"].to_numpy(dtype=bool)
    out["cross_supplier_pairs"] = {
        "has_visual": float((X.loc[cross, "has_visual"] > 0.5).mean()),
        "same_dominio_known": float(X.loc[cross, "same_dominio"].notna().mean()),
        "volume_ratio_known": float(X.loc[cross, "volume_ratio"].notna().mean()),
        "weight_ratio_known": float(X.loc[cross, "weight_ratio"].notna().mean()),
    }
    same = ~cross
    raw_rv = pairs.loc[same, "rank_visual"].to_numpy(dtype=np.float64)
    new_rv = X.loc[same, "rank_visual"].to_numpy(dtype=np.float64)
    out["same_supplier_rank_visual"] = {
        "n": int(same.sum()),
        "stored_present": float(np.isfinite(raw_rv).mean()), "stored_mean": float(np.nanmean(raw_rv)),
        "stored_max": float(np.nanmax(raw_rv)),
        "recomputed_present": float(np.isfinite(new_rv).mean()), "recomputed_mean": float(np.nanmean(new_rv)),
        "recomputed_max": float(np.nanmax(new_rv)),
        "cross_supplier_mean": float(np.nanmean(X.loc[cross, "rank_visual"].to_numpy(dtype=np.float64))),
    }
    return out


def _quantiles_by_source(p, source) -> dict:
    out = {}
    for s_name in sorted(set(source)):
        v = p[source == s_name]
        out[s_name] = {f"q{int(q * 100):02d}": float(np.quantile(v, q)) for q in (0.05, 0.1, 0.25, 0.5, 0.75, 0.9)}
        out[s_name]["n"] = int(len(v))
    return out


def rules_accept_mask(pairs: pd.DataFrame, products) -> np.ndarray:
    """Pairs that the hand-set bands ``BANDS_V1`` accept from their signals (``band_initial``)."""
    from saturation_engine.services.clustering_v2.bands import ACCEPT, PairTable, classify_pairs
    from saturation_engine.services.clustering_v2.config import BANDS_V1

    pa = pairs["pid_a"].to_numpy(dtype=np.int64)
    pb = pairs["pid_b"].to_numpy(dtype=np.int64)
    ra, rb = products.rows(pa), products.rows(pb)
    price = np.r_[products.price, np.nan]
    lo = np.fmin(price[np.where(ra >= 0, ra, -1)], price[np.where(rb >= 0, rb, -1)])
    pt = PairTable(
        pid_a=pa, pid_b=pb, supplier_a=pairs["supplier_a"].to_numpy(dtype=np.int64),
        supplier_b=pairs["supplier_b"].to_numpy(dtype=np.int64),
        same_supplier=pairs["same_supplier"].to_numpy(dtype=bool),
        visual_cos=pairs["visual_cos"].to_numpy(dtype=np.float64),
        title_cos_minilm=pairs["title_cos_minilm"].to_numpy(dtype=np.float64),
        title_cos_bge=pairs["title_cos_bge"].to_numpy(dtype=np.float64),
        title_core_equal=pairs["title_core_equal"].to_numpy(dtype=bool),
        token_jaccard=pairs["token_jaccard"].to_numpy(dtype=np.float64),
        price_ratio=pairs["price_ratio"].to_numpy(dtype=np.float64),
        phash_min_hamming=pairs["phash_min_hamming"].to_numpy(dtype=np.float64),
        price_lo=lo,
    )
    return classify_pairs(pt, BANDS_V1).band == ACCEPT


def _importance(model, feats) -> dict:
    g = model.booster_.feature_importance(importance_type="gain")
    g = g / max(g.sum(), 1e-12)
    return dict(sorted(zip(feats, [float(x) for x in g]), key=lambda kv: -kv[1]))


def cv_block(r: CVResult) -> dict:
    yv = r.lab["y"].to_numpy()
    jl = r.lab["source"].isin([POS_JUDGE, NEG_JUDGE]).to_numpy()
    return {"judge_labels_oof_auc": _auc(yv[jl], r.oof_raw[jl]) if jl.any() else None,
            "judge_labels_n": int(jl.sum()),
            "summary": r.summary, "per_fold": r.per_fold, "n_rows": int(len(r.lab)),
            "n_pos": int((r.lab["y"] == 1).sum()), "n_neg": int((r.lab["y"] == 0).sum()),
            "n_augmented": r.n_augmented, "mask_info": r.mask_info, "features": r.features,
            "importance_gain": r.importance, "integrity": r.integrity,
            "brier_oof": cal.brier(r.oof_cal, r.lab["y"]), "ece_oof": cal.ece(r.oof_cal, r.lab["y"])}


def fold_composition(lab: pd.DataFrame) -> list[dict]:
    rows = []
    for k, g in lab.groupby("fold"):
        rows.append({"fold": int(k), "n": int(len(g)), "pos": int((g["y"] == 1).sum()),
                     "neg": int((g["y"] == 0).sum()),
                     **{f"src_{s}": int((g["source"] == s).sum()) for s in sorted(lab["source"].unique())}})
    return rows


def evaluate_bands(p, y, sources, has_visual, t_acc: float, t_rej: float) -> dict:
    """Share of each label source in ACCEPT / GRAY / REJECT under the bands (out-of-fold)."""
    p = np.asarray(p, dtype=np.float64)
    y = np.asarray(y)
    band = np.where(p >= t_acc, "ACCEPT", np.where(p < t_rej, "REJECT", "GRAY"))
    out = {"overall": {}, "by_source": {}, "by_visual": {}}
    for c, name in ((1, "positives"), (0, "negatives")):
        m = y == c
        out["overall"][name] = {b: int((band[m] == b).sum()) for b in ("ACCEPT", "GRAY", "REJECT")}
    hard = np.array([s != NEG_CLEAR for s in sources]) & (y == 0)
    out["overall"]["hard_negatives"] = {b: int((band[hard] == b).sum()) for b in ("ACCEPT", "GRAY", "REJECT")}
    srcs = sorted({x for s in sources for x in s.split("+")})
    for s in srcs:
        m = np.array([s in x.split("+") for x in sources], dtype=bool)
        out["by_source"][s] = {"n": int(m.sum()), **{b: int((band[m] == b).sum()) for b in ("ACCEPT", "GRAY", "REJECT")}}
    for key, m in (("visual", np.asarray(has_visual, bool)), ("no_visual", ~np.asarray(has_visual, bool))):
        out["by_visual"][key] = {
            c_name: {b: int((band[m & (y == c)] == b).sum()) for b in ("ACCEPT", "GRAY", "REJECT")}
            for c, c_name in ((1, "positives"), (0, "negatives"))}
    n_pos = max(int((y == 1).sum()), 1)
    n_neg = max(int((y == 0).sum()), 1)
    out["recall_accept"] = float(((band == "ACCEPT") & (y == 1)).sum() / n_pos)
    out["fnr_reject"] = float(((band == "REJECT") & (y == 1)).sum() / n_pos)
    out["fpr_accept"] = float(((band == "ACCEPT") & (y == 0)).sum() / n_neg)
    out["fpr_accept_hard"] = float(((band == "ACCEPT") & hard).sum() / max(int(hard.sum()), 1))
    out["tnr_reject"] = float(((band == "REJECT") & (y == 0)).sum() / n_neg)
    return out


def judge_agreement(pairs, X, judgments, results, lab_all, pi_l, pi_t, iso, final, feats) -> dict:
    """pj-v2 verdicts (qwen3:8b) on cross-supplier candidate pairs vs the scorer.

    * ``no_judge_labels`` model (never trained on a judge label): scored on EVERY pj-v2 pair;
    * main model: out-of-fold probabilities on the judge-labelled rows.
    """
    from .labels import pair_keys

    keys = pair_keys(pairs["pid_a"], pairs["pid_b"])
    order = np.argsort(keys)
    rows = []
    for r in judgments:
        if r.get("model") != "qwen3:8b" or r.get("prompt_version") != "pj-v2":
            continue
        k = int(pair_keys([r["pid_a"]], [r["pid_b"]])[0])
        pos = np.searchsorted(keys[order], k)
        if pos >= len(order) or keys[order][pos] != k:
            continue
        i = int(order[pos])
        if bool(pairs["same_supplier"].iat[i]):
            continue
        rows.append({"i": i, "relation": r["relation"], "confidence": float(r["confidence"] or 0.0),
                     "conflict": bool(str(r.get("conflict") or "").strip())})
    out: dict = {"n_pj_v2_cross_pairs": len(rows)}
    if not rows:
        return out
    jd = pd.DataFrame(rows).drop_duplicates("i", keep="last")
    Xi = X.iloc[jd["i"].to_numpy()]
    hv = Xi["has_visual"].to_numpy() > 0.5
    pi_row = np.where(hv, pi_t["visual"]["pi"], pi_t["no_visual"]["pi"])

    def target_p(model, fts):
        return cal.shift_prior(iso.predict(raw_score(model, Xi, fts)), pi_l, pi_row)

    res_nj = results.get("no_judge_labels")
    blocks = {}
    if res_nj is not None:
        # refit the no-judge configuration on all its rows (as the final model, without judge labels)
        lab_nj = _select_rows(lab_all, res_nj.cfg.get("exclude_sources"))
        Xl = X.iloc[lab_nj["pair_idx"].to_numpy()].reset_index(drop=True)
        Xa, la, _ = prepare_rows(Xl, lab_nj.reset_index(drop=True), res_nj.cfg)
        m_nj = fit_model(res_nj.cfg, res_nj.features, Xa, la)
        iso_nj = cal.IsotonicCalibrator(pseudo_count=iso.pseudo_count).fit(res_nj.oof_raw,
                                                                            res_nj.lab["y"].to_numpy())
        pi_l_nj = float(res_nj.lab["y"].mean())
        p_nj = cal.shift_prior(iso_nj.predict(raw_score(m_nj, Xi, res_nj.features)), pi_l_nj, pi_row)
        blocks["no_judge_labels_model"] = _judge_block(jd, p_nj, hv)
    blocks["final_model_in_sample"] = _judge_block(jd, target_p(final, feats), hv)
    out.update(blocks)
    # main model, out of fold, on the judge-labelled rows
    main = results["main"]
    jl = main.lab["source"].isin([POS_JUDGE, NEG_JUDGE]).to_numpy()
    if jl.any():
        hvj = main.lab["has_visual"].to_numpy(dtype=bool)[jl]
        p = cal.shift_prior(main.oof_cal[jl], pi_l, np.where(hvj, pi_t["visual"]["pi"], pi_t["no_visual"]["pi"]))
        yj = main.lab["y"].to_numpy()[jl]
        out["main_oof_on_judge_labels"] = {"n": int(jl.sum()), "n_pos": int(yj.sum()),
                                           "roc_auc": _auc(yj, main.oof_raw[jl]),
                                           "mean_p_pos": float(p[yj == 1].mean()) if (yj == 1).any() else None,
                                           "mean_p_neg": float(p[yj == 0].mean()) if (yj == 0).any() else None}
    return out


def _judge_block(jd: pd.DataFrame, p: np.ndarray, hv: np.ndarray) -> dict:
    rel = jd["relation"].to_numpy()
    same = np.isin(rel, ["SAME", "VARIANT"])
    dm = rel == "DIFFERENT_MODEL"
    both = same | dm
    blk = {"n": int(len(jd)), "by_relation": {}}
    for r_name in ("SAME", "VARIANT", "DIFFERENT_MODEL", "DIFFERENT", "UNSURE"):
        m = rel == r_name
        if m.any():
            blk["by_relation"][r_name] = {"n": int(m.sum()), "mean_p": float(p[m].mean()),
                                          "median_p": float(np.median(p[m])),
                                          "p_ge_0_5": int((p[m] >= 0.5).sum())}
    if both.any() and same.any() and dm.any():
        yb = same[both].astype(int)
        blk["same_vs_different_model"] = {
            "n": int(both.sum()), "n_same": int(same.sum()), "roc_auc": _auc(yb, p[both]),
            "agreement_at_0_5": float(((p[both] >= 0.5).astype(int) == yb).mean()),
            "roc_auc_visual": _auc(yb[hv[both]], p[both][hv[both]]),
            "roc_auc_no_visual": _auc(yb[~hv[both]], p[both][~hv[both]]),
        }
    return blk


# =============================================================================
# Artefacts
# =============================================================================
def default_model_dir(version: str) -> Path:
    from django.conf import settings

    return Path(settings.BASE_DIR) / "models" / "pair_scorer" / version


def save_artifacts(out_dir: Path, model, iso: cal.IsotonicCalibrator, manifest: dict, lab: pd.DataFrame,
                   main: CVResult, p_t_oof: np.ndarray) -> None:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    model.booster_.save_model(str(out_dir / "model.txt"))
    scoring = {
        "version": manifest["version"], "features_version": manifest["features_version"],
        "features": manifest["features"], "isotonic": iso.to_dict(),
        "pi_labelled": manifest["calibration"]["pi_labelled"],
        "pi_target": {k: v["pi"] for k, v in manifest["calibration"]["pi_target"].items()},
        "bands": {k: manifest["bands"][k] for k in ("version", "accept_at", "reject_below", "reject_below_fnr",
                                                     "max_fpr", "max_fnr")},
    }
    (out_dir / "scoring.json").write_text(json.dumps(scoring, indent=1), encoding="utf-8")
    (out_dir / "manifest.json").write_text(json.dumps(sanitize(manifest), indent=1, default=_json_default),
                                           encoding="utf-8")
    oof = lab[["pid_a", "pid_b", "y", "source", "sources", "has_visual", "fold"]].copy()
    oof["raw"] = main.oof_raw
    oof["p_labelled_prior"] = main.oof_cal
    oof["p_target"] = p_t_oof
    oof.to_csv(out_dir / "oof.csv", index=False)


def sanitize(o):
    """JSON-safe copy: numpy scalars to Python, NaN/inf to None, tuples/sets to lists."""
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, set, frozenset)):
        return [sanitize(v) for v in o]
    if isinstance(o, np.ndarray):
        return [sanitize(v) for v in o.tolist()]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (math.isnan(v) or math.isinf(v)) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        v = float(o)
        return None if math.isnan(v) else v
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (set, frozenset, tuple)):
        return list(o)
    return str(o)
