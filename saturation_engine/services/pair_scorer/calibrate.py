"""Calibration of the pairwise scorer: isotonic on out-of-fold scores, prior shift, reliability.

Two steps turn a LightGBM margin into P(same product) for a candidate pair:

1. **Isotonic regression on out-of-fold scores** (never on in-sample predictions). The
   classifier is trained with balanced weights, so its raw output is not a probability; the
   isotonic map gives ``P_L(y | score)`` under the class mix of the labelled set (``pi_L``).
   ``crossfit_calibrate`` evaluates that map honestly: each fold is calibrated by an isotonic
   fitted on the other folds.
2. **Prior shift to the scored population** (label shift, Saerens, Latinne & Decaestecker 2002).
   The labelled mix (``pi_L`` ~ 0.3) is not the share of duplicates among the 701,545
   cross-supplier candidate pairs. ``em_prior`` estimates that share by EM on the unlabelled
   pairs — the mixture-model step of research 01 §6 anchored by the free labels — and
   ``shift_prior`` rescales the odds. It is done per ``has_visual`` stratum: pairs with and
   without a photo are two very different populations (H-164).

The EM assumes the class-conditional score distributions are the same in the labelled set
and in the candidate pairs. The free positives are the easy ones (same photo, same title),
so this is only approximately true; the evidence reports the sensitivity to ``pi_T``.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.isotonic import IsotonicRegression

#: last-resort clip of the isotonic output (the block shrinkage already keeps it inside)
EPS = 1e-4


@dataclass
class IsotonicCalibrator:
    """Monotone map score -> probability, stored as (x, y) knots (JSON-friendly, no pickle).

    Each isotonic block (k positives out of n) is shrunk toward the base rate with
    ``pseudo_count`` pseudo-observations, ``(k + m*pi) / (n + m)``, and PAVA is re-applied, so
    the top block of 800 positives is 0.998 and not an arbitrary 1 - eps: a prior shift of
    that value is then meaningful.
    """

    x: np.ndarray = field(default_factory=lambda: np.zeros(0))
    y: np.ndarray = field(default_factory=lambda: np.zeros(0))
    eps: float = EPS
    pseudo_count: float = 2.0

    def fit(self, scores, labels, sample_weight=None) -> "IsotonicCalibrator":
        s = np.asarray(scores, dtype=np.float64)
        yv = np.asarray(labels, dtype=np.float64)
        ok = np.isfinite(s)
        s, yv = s[ok], yv[ok]
        w = np.ones(len(s)) if sample_weight is None else np.asarray(sample_weight, dtype=np.float64)[ok]
        iso = IsotonicRegression(y_min=0.0, y_max=1.0, increasing=True, out_of_bounds="clip")
        fitted = iso.fit_transform(s, yv, sample_weight=w)
        if self.pseudo_count <= 0:
            self.x = np.asarray(iso.X_thresholds_, dtype=np.float64)
            self.y = np.asarray(iso.y_thresholds_, dtype=np.float64)
            return self
        base = float(np.average(yv, weights=w)) if len(yv) else 0.5
        order = np.argsort(s, kind="stable")
        s_o, y_o, w_o, f_o = s[order], yv[order], w[order], fitted[order]
        cut = np.flatnonzero(np.r_[True, f_o[1:] != f_o[:-1]])  # block starts (constant fitted value)
        ends = np.r_[cut[1:], len(s_o)]
        n = np.array([w_o[a:b].sum() for a, b in zip(cut, ends)])
        k = np.array([(w_o[a:b] * y_o[a:b]).sum() for a, b in zip(cut, ends)])
        smooth = (k + self.pseudo_count * base) / (n + self.pseudo_count)
        smooth = IsotonicRegression(increasing=True).fit_transform(np.arange(len(smooth)), smooth, sample_weight=n)
        xs, ys = [], []
        for (a, b), v in zip(zip(cut, ends), smooth):
            xs.extend([s_o[a], s_o[b - 1]])
            ys.extend([v, v])
        self.x = np.asarray(xs, dtype=np.float64)
        self.y = np.asarray(ys, dtype=np.float64)
        return self

    def predict(self, scores) -> np.ndarray:
        s = np.asarray(scores, dtype=np.float64)
        if not len(self.x):
            raise RuntimeError("calibrator not fitted")
        return np.clip(np.interp(s, self.x, self.y), self.eps, 1.0 - self.eps)

    def to_dict(self) -> dict:
        return {"x": [float(v) for v in self.x], "y": [float(v) for v in self.y], "eps": self.eps,
                "pseudo_count": self.pseudo_count}

    @classmethod
    def from_dict(cls, d: dict) -> "IsotonicCalibrator":
        return cls(x=np.asarray(d["x"], dtype=np.float64), y=np.asarray(d["y"], dtype=np.float64),
                   eps=float(d.get("eps", EPS)), pseudo_count=float(d.get("pseudo_count", 2.0)))


def crossfit_calibrate(scores, labels, folds) -> np.ndarray:
    """Calibrated out-of-fold probabilities: fold k is mapped by an isotonic fitted on the other folds."""
    s = np.asarray(scores, dtype=np.float64)
    yv = np.asarray(labels, dtype=np.float64)
    f = np.asarray(folds)
    out = np.full(len(s), np.nan)
    for k in np.unique(f):
        test = f == k
        train = ~test
        if train.sum() < 2 or len(np.unique(yv[train])) < 2:
            continue
        out[test] = IsotonicCalibrator().fit(s[train], yv[train]).predict(s[test])
    return out


def shift_prior(p, pi_from: float, pi_to) -> np.ndarray:
    """Rescale calibrated probabilities from class prior ``pi_from`` to ``pi_to`` (odds ratio)."""
    p = np.asarray(p, dtype=np.float64)
    pi_to = np.asarray(pi_to, dtype=np.float64)
    a = p * (pi_to / pi_from)
    b = (1.0 - p) * ((1.0 - pi_to) / (1.0 - pi_from))
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(a + b > 0, a / (a + b), 0.0)


def em_prior(p_labelled_prior, pi_from: float, tol: float = 1e-7, max_iter: int = 1000) -> tuple[float, int]:
    """Prior of the unlabelled population by EM (Saerens et al. 2002).

    ``p_labelled_prior``: probabilities calibrated under ``pi_from`` for the unlabelled items.
    Iterates ``pi <- mean(shift_prior(p, pi_from, pi))`` to convergence.
    """
    p = np.asarray(p_labelled_prior, dtype=np.float64)
    if not len(p):
        return float(pi_from), 0
    pi = float(pi_from)
    for it in range(1, max_iter + 1):
        new = float(np.mean(shift_prior(p, pi_from, pi)))
        if abs(new - pi) < tol:
            return new, it
        pi = new
    return pi, max_iter


def mpe_prior(target_scores, positive_scores, tpr: float = 0.5) -> dict:
    """Top-tail mixture proportion estimate: share of the target above the score that keeps a
    fraction ``tpr`` of the labelled positives, divided by ``tpr``.

    Exact if the target positives score like the labelled ones and no target negative scores
    above that point; it is biased LOW when the target positives are harder than the labelled
    ones and HIGH when negatives leak above the threshold.
    """
    t_s = np.asarray(target_scores, dtype=np.float64)
    p_s = np.asarray(positive_scores, dtype=np.float64)
    if not len(t_s) or not len(p_s):
        return {"pi": float("nan"), "threshold": float("nan"), "target_above": 0}
    thr = float(np.quantile(p_s, 1.0 - tpr))
    real_tpr = float((p_s >= thr).mean())
    above = int((t_s >= thr).sum())
    return {"pi": float(above / len(t_s) / real_tpr), "threshold": thr, "target_above": above, "tpr": real_tpr}


def reject_threshold_for_fnr(p, y, max_fnr: float) -> float:
    """Largest threshold t such that the share of positives with p < t is <= ``max_fnr``."""
    p = np.asarray(p, dtype=np.float64)
    y = np.asarray(y)
    pos = np.sort(p[y == 1])
    if not len(pos):
        return 0.0
    k = int(np.floor(max_fnr * len(pos)))  # at most k positives strictly below t
    return float(pos[k]) if k < len(pos) else float(pos[-1])


# =============================================================================
# Metrics
# =============================================================================
def brier(p, y) -> float:
    p = np.asarray(p, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    return float(np.mean((p - y) ** 2)) if len(p) else float("nan")


def reliability_table(p, y, n_bins: int = 10) -> pd.DataFrame:
    """Equal-width bins on [0, 1]: n, mean predicted, observed positive rate, |gap|."""
    p = np.asarray(p, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, n_bins - 1)
    rows = []
    for b in range(n_bins):
        m = idx == b
        n = int(m.sum())
        rows.append({
            "bin": f"[{edges[b]:.1f}, {edges[b + 1]:.1f}{']' if b == n_bins - 1 else ')'}",
            "n": n,
            "p_mean": float(p[m].mean()) if n else float("nan"),
            "pos_rate": float(y[m].mean()) if n else float("nan"),
            "gap": float(abs(p[m].mean() - y[m].mean())) if n else float("nan"),
        })
    return pd.DataFrame(rows)


def ece(p, y, n_bins: int = 10) -> float:
    """Expected calibration error: sum over bins of (n_bin / n) * |mean p - positive rate|."""
    t = reliability_table(p, y, n_bins)
    n = t["n"].sum()
    if not n:
        return float("nan")
    return float((t["n"] * t["gap"].fillna(0.0)).sum() / n)


def precision_at_recall(y, score, recall: float) -> dict:
    """Best precision among thresholds whose recall is >= ``recall`` (plus that threshold and its FPR)."""
    y = np.asarray(y, dtype=np.int64)
    s = np.asarray(score, dtype=np.float64)
    n_pos = int((y == 1).sum())
    n_neg = int((y == 0).sum())
    if not n_pos:
        return {"precision": float("nan"), "threshold": float("nan"), "fpr": float("nan"), "recall": float("nan")}
    order = np.argsort(-s, kind="stable")
    ss, yy = s[order], y[order]
    tp = np.cumsum(yy == 1)
    fp = np.cumsum(yy == 0)
    # only cut between distinct scores
    last = np.r_[ss[1:] != ss[:-1], True]
    tp, fp, thr = tp[last], fp[last], ss[last]
    rec = tp / n_pos
    prec = tp / np.maximum(tp + fp, 1)
    ok = rec >= recall - 1e-12
    if not ok.any():
        return {"precision": float("nan"), "threshold": float("nan"), "fpr": float("nan"), "recall": float("nan")}
    i = np.flatnonzero(ok)[np.argmax(prec[ok])]
    return {"precision": float(prec[i]), "threshold": float(thr[i]),
            "fpr": float(fp[i] / n_neg) if n_neg else float("nan"), "recall": float(rec[i])}


def choose_accept_threshold(p, y, hard_negative, start: float = 0.90, max_fpr: float = 0.01) -> dict:
    """Lowest threshold >= ``start`` whose FPR on the hard negatives is <= ``max_fpr``."""
    p = np.asarray(p, dtype=np.float64)
    y = np.asarray(y, dtype=np.int64)
    hard = np.asarray(hard_negative, dtype=bool) & (y == 0)
    cands = np.unique(np.r_[start, p[(p >= start)]])
    chosen = None
    for t in cands:
        fpr = float((p[hard] >= t).mean()) if hard.any() else 0.0
        if fpr <= max_fpr:
            chosen = float(t)
            break
    if chosen is None:
        chosen = float(np.nextafter(1.0, 2.0))
    acc = p >= chosen
    return {
        "threshold": chosen,
        "fpr_hard": float(acc[hard].mean()) if hard.any() else float("nan"),
        "fpr_all": float(acc[y == 0].mean()) if (y == 0).any() else float("nan"),
        "recall": float(acc[y == 1].mean()) if (y == 1).any() else float("nan"),
    }
