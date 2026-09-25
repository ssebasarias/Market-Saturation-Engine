"""Score candidate pairs with a trained scorer version and persist ``pair_scores``.

``Scorer.load(dir)`` reads ``models/pair_scorer/<version>/`` (LightGBM text model +
``scoring.json``: features, isotonic knots, priors, bands); ``Scorer.p_same(X)`` applies
model -> isotonic -> prior shift per ``has_visual`` stratum. ``write_pair_scores`` replaces the
rows of one version in a single transaction with COPY (idempotent per version).
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from . import calibrate as cal
from .features import FEATURES_VERSION, ProductTable, build_features

ACCEPT, GRAY, REJECT = "ACCEPT", "GRAY", "REJECT"


@dataclass
class Scorer:
    version: str
    features_version: str
    features: list
    booster: object  # lightgbm.Booster
    iso: cal.IsotonicCalibrator
    pi_labelled: float
    pi_target: dict  # {"visual": pi, "no_visual": pi}
    bands: dict  # {"accept_at", "reject_below", "reject_below_fnr", ...}

    @classmethod
    def load(cls, model_dir: Path) -> "Scorer":
        import lightgbm as lgb

        model_dir = Path(model_dir)
        meta = json.loads((model_dir / "scoring.json").read_text(encoding="utf-8"))
        booster = lgb.Booster(model_file=str(model_dir / "model.txt"))
        return cls(version=meta["version"], features_version=meta["features_version"], features=list(meta["features"]),
                   booster=booster, iso=cal.IsotonicCalibrator.from_dict(meta["isotonic"]),
                   pi_labelled=float(meta["pi_labelled"]), pi_target=dict(meta["pi_target"]),
                   bands=dict(meta["bands"]))

    def raw(self, X: pd.DataFrame) -> np.ndarray:
        return np.asarray(self.booster.predict(X[self.features]), dtype=np.float64)

    def p_labelled(self, X: pd.DataFrame) -> np.ndarray:
        return self.iso.predict(self.raw(X))

    def prior_of(self, X: pd.DataFrame) -> np.ndarray:
        hv = X["has_visual"].to_numpy() > 0.5
        return np.where(hv, float(self.pi_target["visual"]), float(self.pi_target["no_visual"]))

    def p_same(self, X: pd.DataFrame, prior_scale: float = 1.0) -> np.ndarray:
        """P(same product) in the population of cross-supplier candidate pairs.

        ``prior_scale`` multiplies the target prior (sensitivity analysis only).
        """
        pi = np.clip(self.prior_of(X) * float(prior_scale), 1e-6, 1 - 1e-6)
        return cal.shift_prior(self.p_labelled(X), self.pi_labelled, pi)


def band_of(p: np.ndarray, accept_at: float, reject_below: float) -> np.ndarray:
    p = np.asarray(p, dtype=np.float64)
    return np.where(p >= accept_at, ACCEPT, np.where(p < reject_below, REJECT, GRAY))


def score_pairs(pairs: pd.DataFrame, products: ProductTable, scorer: Scorer, cross_only: bool = True) -> pd.DataFrame:
    """``pid_a, pid_b, p_same, has_visual`` for the (cross-supplier) pairs of a pair frame."""
    if scorer.features_version != FEATURES_VERSION:
        raise ValueError(f"scorer {scorer.version} was trained on features {scorer.features_version}, "
                         f"this code builds {FEATURES_VERSION}")
    sub = pairs[~pairs["same_supplier"].to_numpy(dtype=bool)] if cross_only else pairs
    X = build_features(sub, products)
    return pd.DataFrame({
        "pid_a": sub["pid_a"].to_numpy(dtype=np.int64),
        "pid_b": sub["pid_b"].to_numpy(dtype=np.int64),
        "p_same": scorer.p_same(X),
        "has_visual": X["has_visual"].to_numpy() > 0.5,
    })


def write_pair_scores(scores: pd.DataFrame, model_version: str, features_version: str,
                      progress=None) -> dict:
    """Replace the ``pair_scores`` rows of ``model_version`` (one transaction, COPY)."""
    from django.db import connection, transaction
    from django.utils import timezone

    from saturation_engine.models import PairScore

    say = progress or (lambda msg: None)
    now = timezone.now()
    pa = scores["pid_a"].to_numpy(dtype=np.int64)
    pb = scores["pid_b"].to_numpy(dtype=np.int64)
    if (pa >= pb).any():
        raise ValueError("pair_scores needs pid_a < pid_b")
    p = scores["p_same"].to_numpy(dtype=np.float64)
    if not np.isfinite(p).all():
        raise ValueError("p_same has NaN / inf")
    t0 = time.perf_counter()
    with transaction.atomic():
        deleted = PairScore.objects.filter(model_version=model_version).delete()[0]
        if deleted:
            say(f"borradas {deleted:,} filas previas de {model_version}")
        connection.ensure_connection()
        n = 0
        with connection.connection.cursor() as cur:
            with cur.copy("COPY pair_scores (pid_a, pid_b, p_same, model_version, features_version, scored_at) "
                          "FROM STDIN") as cp:
                for a, b, v in zip(pa.tolist(), pb.tolist(), p.tolist()):
                    cp.write_row((a, b, round(v, 8), model_version, features_version, now))
                    n += 1
    return {"deleted": int(deleted), "written": int(n), "seconds": round(time.perf_counter() - t0, 1)}
