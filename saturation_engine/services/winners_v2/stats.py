"""Winners v2 — pure statistics of supplier saturation (no database, no Django).

Specification: ``docs/research/04-estadistica-de-saturacion-y-criterio-de-ganador.md``
(cited below as "R04 §x"), plan-v2 phase 4, decisions D-070…D-079. The owner's
rule is *winner ⇔ S ≤ 2*, where ``S`` is the true number of distinct suppliers
that sell the physical product. We never observe ``S``; we observe ``k`` = the
distinct active sellable suppliers the clusterizer put in the PRODUCT cluster.

Generative model (all layers are documented in ``docs/winners-v2.md``)::

    S            ~ 1 + NegBin(r, mu)                        prior, empirical Bayes (R04 §2.2)
    K | S        ~ Binomial(S, pi)            (K >= 1)       sampling of the catalogue (R04 §2.2)
    K~ | K       = 1 + Binomial(K - 1, rho) + Poisson(lam)   clustering error (R04 §6.2)
    K~           = k + D,   D = sum_j size_j * Bernoulli(q_j)   pending candidates

(``k`` = suppliers observed in the cluster; ``K~`` = the linked count once the
pending true duplicates are counted.)

* ``pi``  – fraction of the catalogue that was scraped (1.0 = "saturation inside
  the snapshot"; the external coverage of Dropi is unknown until the scraper
  runs again).
* ``rho`` – recall: probability that each *other* true supplier of the product
  was linked to the cluster (sub-fusion / missed duplicates → false winners).
* ``lam`` – expected intruder suppliers (over-fusion → missed winners).
* The clustering layer is *anchored*: a cluster always contains at least one
  true supplier of its own product (its anchor), so the ``K - 1`` others are the
  ones that can be missed. This is the item-level reading of the B-cubed recall
  that R04 §6.2 uses to estimate ``rho`` (the item itself is always in its own
  cluster); the literal ``Binomial(K, rho)`` would let a singleton be "explained"
  by a cluster made only of intruders, which is not the product being measured.
* ``D`` – candidate duplicates that retrieval *did* find but nobody resolved
  (gray pairs not judged, accepted pairs left in another cluster). Each pending
  unit ``j`` (another cluster or an unclustered supplier) is a true duplicate
  with probability ``q_j`` and would add ``size_j`` new suppliers. Its
  uncertainty is propagated as a mixture, like the Monte-Carlo of R04 §6.3::

      P(S | data) = sum_d P(D = d) · P(S | K~ = k + d)

  so ``rho`` only has to cover duplicates that were never retrieved.

Outputs per cluster: ``p_low = P(S <= 2 | data)`` (R04 §2.3 ``p_gan``),
``s_upper90`` = 90 % credible upper bound of ``S`` (R04 §2.1, "sort by the
bound, not the mean"), a conservative lower bound of ``p_low`` under
pessimistic error parameters, and the Bayesian-FDR selection (R04 §2.1/§2.3).
"""

from __future__ import annotations

import math
import statistics
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from scipy import optimize
from scipy import stats as sps

__all__ = [
    "MU_MAX",
    "MU_MIN",
    "R_MAX",
    "R_MIN",
    "FdrSelection",
    "Posterior",
    "Prior",
    "bayes_fdr_select",
    "chao1",
    "extra_suppliers_pmf",
    "fit_prior",
    "good_turing_coverage",
    "margin_est",
    "p_low_lower_bound",
    "p_le",
    "p_low_saturation",
    "pessimistic_parameters",
    "posterior_s",
    "s_credible_interval",
    "s_upper",
    "support_size",
    "verification_status",
    "wilson_like_rank_key",
    "winner_score",
]

#: Bounds of the negative-binomial prior parameters (numerical safety).
R_MIN, R_MAX = 1e-3, 1e3
MU_MIN, MU_MAX = 1e-4, 1e3
#: Hard cap of the support of S (a cluster never has more than a few hundred suppliers).
SMAX_CAP = 3000
_TINY = 1e-300


# ── prior ─────────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Prior:
    """Prior on the true supplier count ``S >= 1``.

    Default form (R04 §2.2): ``S = 1 + Y``, ``Y ~ NegBin(r, mu)`` — the
    Gamma–Poisson mixture, with mean ``mu`` and variance ``mu + mu²/r``.
    ``Prior.from_pmf`` builds an explicit discrete prior (tests, sensitivity).
    The pmf is truncated at the support size and renormalised.
    """

    r: float | None = None
    mu: float | None = None
    explicit: tuple[float, ...] | None = None
    method: str = field(default="fixed", compare=False)
    n_obs: int = field(default=0, compare=False)
    loglik: float | None = field(default=None, compare=False)
    fit_params: dict = field(default_factory=dict, compare=False, hash=False)

    @classmethod
    def from_pmf(cls, pmf: Sequence[float]) -> "Prior":
        arr = np.asarray(pmf, dtype=float)
        if arr.ndim != 1 or arr.size < 2 or np.any(arr < 0) or arr[1:].sum() <= 0:
            raise ValueError("pmf must be a non-negative vector over S = 0..n with mass on S >= 1")
        arr = arr.copy()
        arr[0] = 0.0
        arr /= arr.sum()
        return cls(explicit=tuple(float(x) for x in arr), method="explicit")

    def pmf(self, smax: int) -> np.ndarray:
        """``P(S = s)`` for ``s = 0..smax`` (``P(S = 0) = 0``), renormalised."""
        out = np.zeros(smax + 1)
        if self.explicit is not None:
            ex = np.asarray(self.explicit)
            n = min(ex.size, smax + 1)
            out[:n] = ex[:n]
        else:
            if self.r is None or self.mu is None:
                raise ValueError("Prior needs (r, mu) or an explicit pmf")
            p = self.r / (self.r + self.mu)
            out[1:] = sps.nbinom.pmf(np.arange(smax), self.r, p)
        total = out.sum()
        if total <= 0:
            raise ValueError("prior has no mass on the support")
        return out / total

    def mean(self) -> float:
        if self.explicit is not None:
            ex = np.asarray(self.explicit)
            return float((np.arange(ex.size) * ex).sum())
        return 1.0 + float(self.mu)

    def as_dict(self) -> dict:
        d = {"form": "1 + NegBin(r, mu)" if self.explicit is None else "explicit",
             "method": self.method, "n_obs": self.n_obs}
        if self.explicit is None:
            d.update(r=round(float(self.r), 6), mu=round(float(self.mu), 6),
                     mean_S=round(self.mean(), 6),
                     var_S=round(float(self.mu + self.mu ** 2 / self.r), 6))
        else:
            d["pmf"] = [round(x, 6) for x in self.explicit]
        if self.loglik is not None:
            d["loglik"] = round(float(self.loglik), 4)
        if self.fit_params:
            d["fit_params"] = dict(self.fit_params)
        return d


# ── posterior over S ──────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Posterior:
    """Discrete posterior ``P(S = s | data)`` for ``s = 0..len-1``."""

    pmf: np.ndarray

    def mean(self) -> float:
        return float((np.arange(self.pmf.size) * self.pmf).sum())

    def cdf(self, s: int) -> float:
        return float(self.pmf[: s + 1].sum())


def support_size(k_max: int, prior: Prior, pi: float) -> int:
    """Support ``0..smax`` of S that holds all the relevant posterior mass.

    Large enough for (a) the observed counts plus pending suppliers, inflated by
    ``1/pi`` (unseen suppliers, R04 §2.2) and (b) the prior tail up to 1e-12.
    """
    base = max(40, int(math.ceil(3 * (k_max + 10) / max(pi, 1e-3))))
    if prior.explicit is not None:
        base = max(base, len(prior.explicit) - 1)
    else:
        p = prior.r / (prior.r + prior.mu)
        tail = sps.nbinom.ppf(1 - 1e-12, prior.r, p)
        if np.isfinite(tail):
            base = max(base, int(tail) + 2)
    return int(min(base, SMAX_CAP))


def _cluster_error_likelihood(kt: int, rho: float, lam: float, kmax: int) -> np.ndarray:
    """``c[K] = P(K~ = kt | K)`` for ``K = 0..kmax`` (anchored model, ``c[0] = 0``).

    ``K~ = 1 + Binomial(K-1, rho) + Poisson(lam)``, so
    ``P(K~ = kt | K) = sum_{i=0}^{kt-1} Pois(i; lam) · Binom(kt-1-i; K-1, rho)``.
    """
    K = np.arange(kmax + 1)
    c = np.zeros(kmax + 1)
    n = np.maximum(K - 1, 0)
    for i in range(kt):
        w = 1.0 if (lam == 0.0 and i == 0) else (0.0 if lam == 0.0 else sps.poisson.pmf(i, lam))
        if w == 0.0:
            continue
        c += w * sps.binom.pmf(kt - 1 - i, n, rho)
    c[0] = 0.0
    return c


@lru_cache(maxsize=4096)
def _likelihood(kt: int, rho: float, lam: float, pi: float, smax: int) -> np.ndarray:
    """``L[s] = P(K~ = kt | S = s)`` for ``s = 0..smax`` (both layers)."""
    c = _cluster_error_likelihood(kt, rho, lam, smax)
    if pi >= 1.0:
        L = c
    else:
        nz = np.nonzero(c > c.max() * 1e-14)[0]
        khi = int(nz[-1]) if nz.size else kt
        K = np.arange(1, khi + 1)
        S = np.arange(smax + 1)[:, None]
        L = (sps.binom.pmf(K[None, :], S, pi) * c[1: khi + 1][None, :]).sum(axis=1)
    L = np.asarray(L, dtype=float)
    L.setflags(write=False)
    return L


@lru_cache(maxsize=256)
def _prior_pmf(prior: Prior, smax: int) -> np.ndarray:
    pmf = prior.pmf(smax)
    pmf.setflags(write=False)
    return pmf


def extra_suppliers_pmf(q: Sequence[float], sizes: Sequence[int] | None = None,
                        cap: int | None = None) -> np.ndarray:
    """pmf of ``D = sum_j size_j · Bernoulli(q_j)`` (weighted Poisson-binomial).

    Units are treated as independent; overlapping supplier sets are counted
    twice, which can only lower ``p_low`` (conservative). With ``cap`` the mass
    above ``cap`` is lumped at ``cap``.
    """
    q = [float(x) for x in q]
    sizes = [1] * len(q) if sizes is None else [int(s) for s in sizes]
    if len(sizes) != len(q):
        raise ValueError("q and sizes must have the same length")
    pmf = np.array([1.0])
    for qj, sj in zip(q, sizes):
        if sj <= 0 or qj <= 0.0:
            continue
        qj = min(qj, 1.0)
        new = np.zeros(pmf.size + sj)
        new[: pmf.size] += (1.0 - qj) * pmf
        new[sj:] += qj * pmf
        pmf = new
        if cap is not None and pmf.size > cap + 1:
            pmf = np.concatenate([pmf[:cap], [pmf[cap:].sum()]])
    return pmf


def posterior_s(
    k_observed: int,
    prior: Prior,
    rho: float,
    lam: float,
    pi: float = 1.0,
    *,
    pending_q: Sequence[float] = (),
    pending_size: Sequence[int] | None = None,
    smax: int | None = None,
) -> Posterior:
    """Posterior ``P(S | k, pending)`` (see the module docstring for the model).

    ``k_observed`` = distinct active sellable suppliers in the cluster (>= 1).
    ``pending_q`` / ``pending_size`` = probability and new-supplier count of each
    unresolved candidate unit (default size 1). Exact enumeration over
    ``S = 0..smax``; single-``K~`` likelihoods are cached, so scoring thousands of
    clusters costs a few vector products each.
    """
    k = int(k_observed)
    if k < 1:
        raise ValueError("a cluster has at least one supplier (k_observed >= 1)")
    if not 0.0 < pi <= 1.0:
        raise ValueError("pi must be in (0, 1]")
    if not 0.0 <= rho <= 1.0 or lam < 0.0:
        raise ValueError("rho must be in [0, 1] and lam >= 0")
    d_pmf = extra_suppliers_pmf(pending_q, pending_size)
    if smax is None:
        smax = support_size(k + d_pmf.size - 1, prior, pi)
    mix = np.zeros(smax + 1)
    for d, wd in enumerate(d_pmf):
        if wd < 1e-12:
            continue
        mix += wd * _single_posterior(min(k + d, smax), float(rho), float(lam), float(pi), int(smax), prior)
    mix /= mix.sum()
    return Posterior(mix)


@lru_cache(maxsize=8192)
def _single_posterior(kt: int, rho: float, lam: float, pi: float, smax: int, prior: Prior) -> np.ndarray:
    """Normalised ``P(S | K~ = kt)`` (cached: clusters share few distinct keys)."""
    un = _prior_pmf(prior, smax) * _likelihood(kt, rho, lam, pi, smax)
    z = un.sum()
    if z <= _TINY:  # observation impossible under the prior support: all mass at kt
        un = np.zeros(smax + 1)
        un[kt] = 1.0
        z = 1.0
    out = un / z
    out.setflags(write=False)
    return out


def p_low_saturation(post: Posterior, threshold: int = 2) -> float:
    """``P(S <= threshold | data)`` — the owner's winner rule is ``S <= 2`` (R04 §2.3)."""
    return float(min(1.0, max(0.0, post.cdf(threshold))))


def s_upper(post: Posterior, q: float = 0.90) -> int:
    """Upper credible bound: smallest ``s`` with ``P(S <= s) >= q`` (R04 §2.3 ``U90``)."""
    c = np.cumsum(post.pmf)
    return int(np.searchsorted(c, q - 1e-12))


def p_le(post: Posterior, max_suppliers: Iterable[int] = (1, 2, 3, 4)) -> dict[int, float]:
    """``{m: P(S <= m | data)}`` for each ``m`` (saturation explorer, D-420): the owner's rule ``S <= 2``
    generalised to "at most ``m`` suppliers", read from the same posterior (``p_le(post)[2] == p_low_saturation``)."""
    c = np.cumsum(post.pmf)
    return {int(m): float(min(1.0, max(0.0, c[min(int(m), c.size - 1)]))) for m in max_suppliers}


def s_credible_interval(post: Posterior, level: float = 0.90) -> tuple[int, int]:
    """Equal-tailed credible interval of ``S``: ``(lo, hi)`` with ``P(S < lo) <= (1-level)/2`` and
    ``P(S <= hi) >= (1+level)/2`` (``(1, 3)`` = "between 1 and 3 suppliers, 90 %"). ``S >= 1`` always."""
    c = np.cumsum(post.pmf)
    tail = (1.0 - float(level)) / 2.0
    lo = int(np.searchsorted(c, tail + 1e-12, side="left"))
    hi = int(np.searchsorted(c, 1.0 - tail - 1e-12, side="left"))
    return max(1, lo), max(1, hi)


def pessimistic_parameters(rho: float, q: Sequence[float], n0: float = 30.0,
                           level: float = 0.10) -> tuple[float, list[float]]:
    """Unfavourable ends of the error parameters for the conservative bound.

    Each rate ``x`` is treated as the mean of ``Beta(x·n0, (1-x)·n0)`` — the
    uncertainty of a recall/precision measured on ~``n0`` labelled pairs — and
    replaced by its ``level`` quantile (``rho``, lower is worse) or its
    ``1 - level`` quantile (``q``, higher is worse). Rates of exactly 0 or 1 stay.
    """

    return _beta_q(float(rho), float(n0), float(level)), [_beta_q(float(x), float(n0), 1.0 - level) for x in q]


@lru_cache(maxsize=4096)
def _beta_q(x: float, n0: float, lv: float) -> float:
    if x <= 0.0 or x >= 1.0:
        return float(x)
    return float(sps.beta.ppf(lv, x * n0, (1.0 - x) * n0))


def p_low_lower_bound(
    k_observed: int,
    prior: Prior,
    rho: float,
    lam: float,
    pi: float = 1.0,
    *,
    pending_q: Sequence[float] = (),
    pending_size: Sequence[int] | None = None,
    n0: float = 30.0,
    level: float = 0.10,
    smax: int | None = None,
) -> float:
    """Conservative ``p_low``: the posterior recomputed with pessimistic errors.

    ``rho`` at its ``level`` quantile, every ``q_j`` at its ``1 - level``
    quantile (``pessimistic_parameters``) and no credit for intruders
    (``lam = 0``). All three move ``p_low`` down together, so the joint corner is
    below the ``level`` quantile of ``p_low`` under parameter uncertainty: the
    Bayesian analogue of ranking by the Wilson lower bound (R04 §2.1, Miller).
    """
    rho_lo, q_hi = pessimistic_parameters(rho, list(pending_q), n0=n0, level=level)
    post = posterior_s(k_observed, prior, rho_lo, 0.0, pi, pending_q=q_hi,
                       pending_size=pending_size, smax=smax)
    return p_low_saturation(post)


# ── empirical-Bayes prior ─────────────────────────────────────────────────────
def _moments(k: np.ndarray, rho: float, lam: float) -> tuple[float, float]:
    """Method of moments for ``S = 1 + Y`` under ``K~ = 1 + Binom(Y, rho) + Pois(lam)``.

    With ``m``/``v`` the mean/population variance of ``K~ - 1``:
    ``m = rho·mu + lam`` and ``v = rho²·var_Y + rho(1-rho)·mu + lam``, so
    ``mu = (m - lam)/rho``, ``var_Y = (v - lam - rho(1-rho)·mu)/rho²`` and the
    negative-binomial ``r = mu² / (var_Y - mu)`` (``R_MAX`` = Poisson limit when
    ``var_Y <= mu``).
    """
    y = k.astype(float) - 1.0
    m, v = float(y.mean()), float(y.var())
    mu = max((m - lam) / max(rho, 1e-9), MU_MIN)
    var_y = (v - lam - rho * (1.0 - rho) * mu) / max(rho, 1e-9) ** 2
    r = R_MAX if var_y <= mu else mu * mu / (var_y - mu)
    return float(min(max(r, R_MIN), R_MAX)), float(min(max(mu, MU_MIN), MU_MAX))


def fit_prior(
    observed_counts: Iterable[int],
    *,
    rho: float = 1.0,
    lam: float = 0.0,
    pi: float = 1.0,
    method: str = "mle",
    smax: int | None = None,
) -> Prior:
    """Empirical-Bayes prior on ``S`` from the observed ``n_suppliers`` of all
    PRODUCT clusters (R04 §2.3: "(r, mu) por máxima verosimilitud sobre los k
    observados, condicionando en k >= 1").

    * ``method="mle"`` (default): maximises the *marginal* likelihood of the
      observed counts under the full model (prior → sampling ``pi`` → clustering
      error ``rho``/``lam``), conditioned on the product appearing in the sample
      (``K >= 1``)::

          P(K~ = k | seen) = sum_s prior(s) P(K~ = k | s) / sum_s prior(s) (1 - (1-pi)^s)

      i.e. it *deconvolves* the errors instead of treating ``k`` as ``S``.
      Optimised over ``(log r, log mu)`` with Nelder–Mead from the moments start.
    * ``method="moments"``: closed form of ``_moments`` (only ``pi = 1``).

    With ``rho = 1, lam = 0, pi = 1`` both reduce to fitting a negative binomial
    to ``k - 1``. Chosen as default: MLE is efficient for the heavy right tail
    (a few clusters with dozens of suppliers dominate the sample variance and
    make the moments estimate of ``r`` unstable).
    """
    k = np.asarray([int(x) for x in observed_counts if x is not None and int(x) >= 1])
    if k.size == 0:
        raise ValueError("fit_prior needs at least one cluster with k >= 1")
    params = {"rho": float(rho), "lam": float(lam), "pi": float(pi)}
    if method == "moments":
        if pi < 1.0:
            raise ValueError("method='moments' only supports pi = 1")
        r, mu = _moments(k, rho, lam)
        return Prior(r=r, mu=mu, method="moments", n_obs=int(k.size), fit_params=params)
    if method != "mle":
        raise ValueError(f"unknown method {method!r}")

    values, freq = np.unique(k, return_counts=True)
    r0, mu0 = _moments(k, min(rho, 1.0), lam) if pi >= 1.0 else _moments(k, rho * pi, lam)
    probe = Prior(r=max(r0, 0.05), mu=max(mu0 / max(pi, 1e-3), 0.05))
    if smax is None:
        smax = min(SMAX_CAP, max(support_size(int(values.max()), probe, pi), 4 * int(values.max()) + 40))
    M = np.stack([_likelihood(int(v), float(rho), float(lam), float(pi), int(smax)) for v in values], axis=1)
    seen = 1.0 - (1.0 - pi) ** np.arange(smax + 1)

    def nll(theta: np.ndarray) -> float:
        r = float(np.exp(np.clip(theta[0], np.log(R_MIN), np.log(R_MAX))))
        mu = float(np.exp(np.clip(theta[1], np.log(MU_MIN), np.log(MU_MAX))))
        pri = Prior(r=r, mu=mu).pmf(smax)
        marg = pri @ M
        z = float(pri @ seen)
        return -float((freq * np.log(np.maximum(marg, _TINY) / max(z, _TINY))).sum())

    starts = [np.log([max(r0, R_MIN), max(mu0, MU_MIN)]), np.log([0.5, max(mu0, 0.1)]),
              np.log([2.0, max(mu0, 0.1)])]
    best = None
    for x0 in starts:
        res = optimize.minimize(nll, x0, method="Nelder-Mead",
                                options={"xatol": 1e-6, "fatol": 1e-9, "maxiter": 2000})
        if best is None or res.fun < best.fun:
            best = res
    r = float(np.exp(np.clip(best.x[0], np.log(R_MIN), np.log(R_MAX))))
    mu = float(np.exp(np.clip(best.x[1], np.log(MU_MIN), np.log(MU_MAX))))
    params["smax"] = int(smax)
    params["converged"] = bool(best.success)
    return Prior(r=r, mu=mu, method="mle", n_obs=int(k.size), loglik=-float(best.fun), fit_params=params)


# ── Bayesian FDR ──────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class FdrSelection:
    selected: np.ndarray  # bool mask, input order
    n_selected: int
    fdr: float  # mean local fdr (1 - p) of the selected set; 0 when empty
    p_cutoff: float | None  # smallest selected p
    alpha: float


def bayes_fdr_select(p_values: Sequence[float], alpha: float = 0.10, lfdr_max: float = 1.0) -> FdrSelection:
    """Largest set whose expected share of false winners is <= ``alpha``.

    Bayesian FDR (R04 §2.1/§2.3; Efron 2010, Benjamini & Hochberg 1995): the
    local false-discovery rate of cluster ``c`` is ``lfdr_c = 1 - p_c`` and the
    expected FDR of a set is the mean of its ``lfdr``. Sorting by ``p``
    descending makes the running mean non-decreasing, so the selection is the
    longest prefix with mean ``lfdr <= alpha``. Ties keep input order.

    ``lfdr_max`` additionally caps each member's own ``lfdr`` (Efron 2010
    reports cases with local fdr <= 0.2). It truncates the same sorted prefix,
    so the set FDR stays <= ``alpha``; without it, thousands of near-certain
    clusters can "carry" members that are individually more likely false than not.
    """
    p = np.asarray(list(p_values), dtype=float)
    mask = np.zeros(p.size, dtype=bool)
    if p.size == 0:
        return FdrSelection(mask, 0, 0.0, None, float(alpha))
    order = np.argsort(-p, kind="stable")
    lfdr = 1.0 - p[order]
    running = np.cumsum(lfdr) / np.arange(1, p.size + 1)
    n = int(np.searchsorted(running, alpha + 1e-12, side="right"))
    n = min(n, int(np.searchsorted(lfdr, lfdr_max + 1e-12, side="right")))
    mask[order[:n]] = True
    fdr = float(running[n - 1]) if n else 0.0
    cutoff = float(p[order[n - 1]]) if n else None
    return FdrSelection(mask, n, fdr, cutoff, float(alpha))


# ── margin, ranking, status ───────────────────────────────────────────────────
def _num(x) -> float | None:
    if x is None:
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def margin_est(members: Iterable[tuple], min_price: float | None = None,
               max_margin: float | None = None) -> float | None:
    """Median over members of ``(suggested - sale) / suggested`` clipped to [0, 1].

    ``members`` yields ``(sale_price, suggested_price)``. A fraction (0.35 = 35 %,
    D-118). Members without a positive sale and suggested price are skipped;
    ``None`` when no member has both. Optional plausibility filter (D-07x):
    prices below ``min_price`` (placeholders such as 1 COP) and raw margins
    above ``max_margin`` (sale < 10 % of the suggested price) are skipped too.
    """
    vals = []
    for sale, sugg in members:
        s, g = _num(sale), _num(sugg)
        if s is None or g is None or s <= 0 or g <= 0:
            continue
        if min_price is not None and (s < min_price or g < min_price):
            continue
        m = (g - s) / g
        if max_margin is not None and m > max_margin:
            continue
        vals.append(min(1.0, max(0.0, m)))
    return float(statistics.median(vals)) if vals else None


#: Winner-score buckets of the conservative p_low bound: a 1-2-5 series on the risk
#: scale 1 - p (0.5, 0.2, 0.1, 0.05, 0.02, 0.01, 0.005, 0.002, 0.001), so that 0.965
#: (3.5 % risk) and 0.9986 (0.14 %) never share a bucket (D-07x).
SCORE_EDGES: tuple[float, ...] = (0.0, 0.5, 0.8, 0.9, 0.95, 0.98, 0.99, 0.995, 0.998, 0.999, 1.0)
SCORE_W_MARGIN = 0.8
SCORE_W_STOCK = 0.2
#: Margin used for the tie-break is capped at 0.70 (≈ p95 of catalogue margins): above
#: it the supplier's suggested price is rarely credible, and an uncapped margin would
#: let those listings take the top of every bucket.
SCORE_MARGIN_CAP = 0.70


def _bucket(p: float, edges: Sequence[float] = SCORE_EDGES) -> tuple[float, float]:
    p = min(1.0, max(0.0, float(p)))
    i = int(np.searchsorted(np.asarray(edges), p, side="right")) - 1
    i = min(max(i, 0), len(edges) - 2)
    return float(edges[i]), float(edges[i + 1])


def wilson_like_rank_key(p_low_lb: float, margin: float | None, in_stock: bool | None,
                         edges: Sequence[float] = SCORE_EDGES, w_margin: float = SCORE_W_MARGIN,
                         w_stock: float = SCORE_W_STOCK, margin_cap: float = SCORE_MARGIN_CAP) -> float:
    """Sort key "by the lower bound" (R04 §2.1, Miller): primarily the conservative
    ``p_low`` bound, tie-broken by margin and then by stock availability.

    ``p_low_lb`` falls in a bucket ``[lo, hi)`` of ``SCORE_EDGES`` (narrow near 1,
    where a point of probability is a large relative change in risk); inside it
    the tie-break ``w_margin·min(margin, cap)/cap + w_stock·in_stock`` (in [0, 1])
    orders the clusters. The key stays on the probability scale::

        key = lo + 0.999 · (hi - lo) · tie        (lo <= key < hi <= 1)

    Monotone in each argument. Unknown margin / stock count as 0 (never
    rewarded). There is no demand proxy in the snapshot (``product_stock_log``
    is empty); stock present is availability, not demand, and listings across
    suppliers are never used as demand.
    """
    lo, hi = _bucket(p_low_lb or 0.0, edges)
    m = min(max(float(margin), 0.0), margin_cap) / margin_cap if margin is not None else 0.0
    tie = w_margin * m + w_stock * (1.0 if in_stock else 0.0)
    return lo + 0.999 * (hi - lo) * tie


#: ``winner_score`` of winners v2.2 (H-153, D-153): ``p_low`` plus small bounded bonuses.
#: The bucketed key of v2.1 (``wilson_like_rank_key``) saturated: 245 candidates with one
#: supplier, a photo, margin >= 0.70 and stock shared 0.998999 and the rank among them was
#: the ``cluster_id``. Every bonus is continuous or nearly so and the largest possible sum
#: (0.02 + 0.01 + 0.005·log1p(20) + 0.001 = 0.0462) keeps the score in [0, 1.05).
SCORE_WEIGHTS: dict = {
    "margin": 0.02,         # × margin_est clipped to [0, 1]
    "photo": 0.01,          # × some sellable listing has a visual embedding
    "listings": 0.005,      # × log1p(min(sellable listings, listings_cap))
    "listings_cap": 20,
    "no_pairs": -0.005,     # × no cross-supplier candidate pair touches the cluster at all
    "stock": 0.001,         # × min(log1p(units), log1p(stock_cap)) / log1p(stock_cap)  (tie-break)
    "stock_cap": 10000,
}
SCORE_MAX = 1.05
#: Candidates whose score still ties are separated by this step in rank order (scoring.score_build).
SCORE_TIE_STEP = 1e-9


def winner_score(p_low: float | None, margin: float | None, *, has_photo: bool, n_listings: int,
                 has_pairs: bool | None, stock: float | None = None,
                 weights: Mapping | None = None) -> tuple[float, dict]:
    """``winner_score`` (v2.2) plus its components for ``breakdown["score"]``::

        score = p_low
              + 0.02  · clip(margin, 0, 1)
              + 0.01  · has_photo
              + 0.005 · log1p(min(n_listings, 20))
              − 0.005 · [no cross-supplier candidate pair at all]
              + 0.001 · min(log1p(stock), log1p(10000)) / log1p(10000)

    clamped to [0, 1.05). Primarily ``p_low`` (P(S ≤ 2)): the bonuses add at most 0.046,
    so they only reorder clusters whose ``p_low`` differ by less than that, and the score
    is monotone in ``p_low`` and in every bonus. Unknown margin / stock count as 0;
    ``has_pairs=None`` (no candidate-pair table) applies no penalty. There is still no
    demand signal (H-075): stock is availability, not sales.
    """
    w = dict(SCORE_WEIGHTS if weights is None else weights)
    p = 0.0 if p_low is None else min(1.0, max(0.0, float(p_low)))
    m = 0.0 if margin is None else min(1.0, max(0.0, float(margin)))
    n = max(0, int(n_listings or 0))
    units = max(0.0, float(stock or 0.0))
    cap = float(w["stock_cap"])
    terms = {
        "margin": w["margin"] * m,
        "photo": w["photo"] * (1.0 if has_photo else 0.0),
        "listings": w["listings"] * math.log1p(min(n, int(w["listings_cap"]))),
        "no_pairs": w["no_pairs"] * (1.0 if has_pairs is False else 0.0),
        "stock": w["stock"] * min(math.log1p(units), math.log1p(cap)) / math.log1p(cap),
    }
    score = min(max(p + sum(terms.values()), 0.0), math.nextafter(SCORE_MAX, 0.0))
    return score, {
        "formula": ("p_low + 0.02*clip(margin,0,1) + 0.01*has_photo + 0.005*log1p(min(n_listings,20)) "
                    "- 0.005*no_pairs + 0.001*min(log1p(stock),log1p(10000))/log1p(10000), en [0, 1.05)"),
        "version": "wv2.2",
        "p_low": round(p, 9),
        "margin": None if margin is None else round(float(margin), 6),
        "has_photo": bool(has_photo),
        "n_listings": n,
        "has_pairs": has_pairs,
        "stock": round(units, 3),
        "terms": {k: round(v, 9) for k, v in terms.items()},
        "weights": w,
        "demand_proxy": None,
    }


def verification_status(k: int, has_candidate_data: bool, n_pending_gray: int = 0,
                        n_judged_same_suppliers: int = 0, n_label_examined: int = 0) -> str:
    """Verification status of a cluster (D-013 vocabulary), first rule that applies:

    * ``REJECTED``   – judged duplicates push a cluster with ``k <= 2`` to ``>= 3``
      suppliers (``k + n_judged_same_suppliers >= 3``).
    * ``PENDING``    – some gray cross-supplier candidate pairs touching the
      cluster were not judged (a judge verdict, a trusted label or the scorer).
    * ``UNVERIFIED`` – the duplicate search could not examine the cluster
      (``has_candidate_data`` false: no candidate-pair tables, or no member with
      a visual embedding — the text-only path sees ~18 % of true duplicates) and
      no trusted label (HUMAN / CLAUDE) decided any of its external pairs.
    * ``VERIFIED``   – every gray cross-supplier pair was decided, or there were none;
      for a text-only cluster, also when a label examined its neighbours
      (``n_label_examined`` > 0: the ``verif`` queue looks at photos and titles, D-321).
    """
    if k <= 2 and k + n_judged_same_suppliers >= 3:
        return "REJECTED"
    if n_pending_gray > 0:
        return "PENDING"
    if not has_candidate_data and not n_label_examined:
        return "UNVERIFIED"
    return "VERIFIED"


# ── sample coverage (context for the report) ──────────────────────────────────
def good_turing_coverage(counts: Iterable[int]) -> float | None:
    """Chao–Jost (2012, ec. 4a) sample coverage of the (supplier, product)
    incidences: ``C = 1 - f1/n · (n-1)f1 / ((n-1)f1 + 2 f2)`` (R04 §1.1), with
    ``counts`` = distinct suppliers per product cluster."""
    c = [int(x) for x in counts if x and int(x) > 0]
    n = sum(c)
    if n == 0:
        return None
    f = Counter(c)
    f1, f2 = f.get(1, 0), f.get(2, 0)
    if f1 == 0:
        return 1.0
    return 1.0 - (f1 / n) * ((n - 1) * f1 / ((n - 1) * f1 + 2 * f2))


def chao1(counts: Iterable[int]) -> float | None:
    """Chao1 lower bound of the number of products (R04 §1.1, Chao–Jost ec. 8)."""
    c = [int(x) for x in counts if x and int(x) > 0]
    n = sum(c)
    if n == 0:
        return None
    f = Counter(c)
    f1, f2 = f.get(1, 0), f.get(2, 0)
    a = (n - 1) / n
    f0 = a * f1 * f1 / (2 * f2) if f2 > 0 else a * f1 * (f1 - 1) / 2
    return len(c) + f0
