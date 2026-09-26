"""Fusión de evidencia calibrada por par (E1 de la revisión 05, D-250; agente-experimentos, H-340…H-349).

Piezas **puras** (sin BD) para combinar las fuentes de evidencia de un par candidato en una ``P(mismo)``:

* la **regla** que aplica (banda + motivo de ``bands.classify_pairs``: ``TITLE_EXACT``, ``VISUAL_TITLE``, guardas GRAY,
  REJECT…), como variable categórica: su peso es el log-odds de la precisión medida de esa regla;
* el **scorer** (``p_same`` de ``pair_scores``) como log-odds;
* la **identidad de proveedor** (las dos cuentas son la misma identidad ``sg-v1``);
* el **juez** (veredicto cacheado) se prevé como fuente, pero no entra en el modelo si ningún par etiquetado lo tiene.

Dos combinadores:

* ``StackedFusion``: regresión logística (L2) sobre [one-hot del motivo, logit del scorer, faltante, identidad] con
  interacción opcional logit × banda. Es el «apilamiento simple» de D-250 (Wolpert; Snorkel/Fellegi–Sunter en su
  versión discriminativa).
* ``dawid_skene``: modelo de clases latentes con independencia condicional (Dawid y Skene, 1979), semisupervisado:
  las etiquetas fijan la clase de sus pares y el EM usa además una muestra de pares sin etiqueta con pesos.

Y la evaluación: umbral con precisión objetivo (máximo recobrado), selección anidada del umbral, PR, ECE, Wilson.
La etiqueta CLAUDE de un par **nunca** es una variable de su propio modelo: es el objetivo (y, al desplegar, la
etiqueta manda sobre la fusión, como hoy en el clusterizador).
"""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

#: motivos de regla que se agrupan en una sola categoría (todas las REJECT tienen ~100 % de precisión, H-240)
REJECT_REASONS = ("PRICE_GAP", "LOW_SIGNAL", "NO_VISUAL_LOW_TITLE")
REASON_NO_CANDIDATE = "NO_CANDIDATE"  # el par no está en candidate_pairs: sin señales ni scorer
REASON_REJECT = "REJECT_RULES"


def reason_group(band: str | None, reason: str | None) -> str:
    """Categoría de la fuente «regla» de un par (motivo de la banda de las señales, REJECT agrupados)."""
    if reason is None or band is None:
        return REASON_NO_CANDIDATE
    r = str(reason)
    if str(band) == "REJECT" and r in REJECT_REASONS:
        return REASON_REJECT
    return r


def logit(p, eps: float = 1e-4) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=np.float64), eps, 1.0 - eps)
    return np.log(p / (1.0 - p))


def sigmoid(z) -> np.ndarray:
    z = np.asarray(z, dtype=np.float64)
    return 1.0 / (1.0 + np.exp(-z))


# =============================================================================
# Diseño de la matriz de fuentes
# =============================================================================
@dataclass
class FusionDesign:
    """Columnas de la matriz: categorías del motivo (en orden), logit del scorer, faltante, identidad y, con
    ``interactions``, logit × banda (ACCEPT / GRAY / REJECT de las reglas)."""

    categories: list[str]
    interactions: bool = False
    use_identity: bool = True
    logit_mean: float = 0.0
    logit_sd: float = 1.0
    columns: list[str] = field(default_factory=list)

    @classmethod
    def fit(cls, reasons: Sequence[str], p_scorer, interactions: bool = False,
            use_identity: bool = True) -> "FusionDesign":
        cats = sorted({str(r) for r in reasons})
        z = logit(np.asarray(p_scorer, dtype=np.float64))
        ok = np.isfinite(np.asarray(p_scorer, dtype=np.float64))
        mu = float(z[ok].mean()) if ok.any() else 0.0
        sd = float(z[ok].std()) if ok.sum() > 1 and z[ok].std() > 0 else 1.0
        d = cls(categories=cats, interactions=interactions, use_identity=use_identity, logit_mean=mu, logit_sd=sd)
        d.columns = [f"rule={c}" for c in cats] + ["scorer_logit", "scorer_missing"] + (
            ["same_identity"] if use_identity else []) + (
            [f"scorer_logit×{b}" for b in ("ACCEPT", "GRAY", "REJECT")] if interactions else [])
        return d

    def transform(self, reasons: Sequence[str], p_scorer, same_identity=None, bands: Sequence[str] | None = None
                  ) -> np.ndarray:
        n = len(reasons)
        p = np.asarray(p_scorer, dtype=np.float64)
        miss = ~np.isfinite(p)
        z = np.where(miss, 0.0, (logit(np.where(miss, 0.5, p)) - self.logit_mean) / self.logit_sd)
        cols = [np.array([str(r) == c for r in reasons], dtype=np.float64) for c in self.categories]
        cols += [z, miss.astype(np.float64)]
        if self.use_identity:
            si = np.zeros(n) if same_identity is None else np.asarray(same_identity, dtype=np.float64)
            cols.append(np.nan_to_num(si, nan=0.0))
        if self.interactions:
            bb = np.asarray(bands if bands is not None else ["GRAY"] * n, dtype=object)
            for b in ("ACCEPT", "GRAY", "REJECT"):
                cols.append(z * (bb == b))
        return np.column_stack(cols) if cols else np.zeros((n, 0))


class StackedFusion:
    """Regresión logística L2 (``C``) sobre la matriz de ``FusionDesign``; ``predict`` = P(mismo)."""

    def __init__(self, C: float = 1.0, interactions: bool = False, use_identity: bool = True):
        self.C = C
        self.interactions = interactions
        self.use_identity = use_identity
        self.design: FusionDesign | None = None
        self.model = None

    def fit(self, reasons, p_scorer, y, same_identity=None, bands=None) -> "StackedFusion":
        from sklearn.linear_model import LogisticRegression

        y = np.asarray(y)
        keep = y >= 0
        r = [x for x, k in zip(reasons, keep) if k]
        self.design = FusionDesign.fit(r, np.asarray(p_scorer)[keep], self.interactions, self.use_identity)
        X = self.design.transform(r, np.asarray(p_scorer)[keep],
                                  None if same_identity is None else np.asarray(same_identity)[keep],
                                  None if bands is None else np.asarray(bands, dtype=object)[keep])
        self.model = LogisticRegression(C=self.C, max_iter=2000)
        self.model.fit(X, y[keep].astype(int))
        return self

    def predict(self, reasons, p_scorer, same_identity=None, bands=None) -> np.ndarray:
        X = self.design.transform(reasons, p_scorer, same_identity, bands)
        return self.model.predict_proba(X)[:, 1]

    def coefficients(self) -> dict[str, float]:
        out = {"intercept": float(self.model.intercept_[0])}
        out.update({c: float(v) for c, v in zip(self.design.columns, self.model.coef_[0])})
        return out


# =============================================================================
# Dawid–Skene semisupervisado (clases latentes, independencia condicional)
# =============================================================================
@dataclass
class DSModel:
    prior: float  # P(mismo) en la población de la muestra sin etiqueta
    tables: list[dict]  # por fuente: {valor: (P(valor | distinto), P(valor | mismo))}
    iterations: int = 0
    loglik: list = field(default_factory=list)

    def predict(self, sources: Sequence[Sequence]) -> np.ndarray:
        """P(mismo | votos) de cada par; ``sources`` = una secuencia de valores por fuente (misma longitud)."""
        n = len(sources[0]) if sources else 0
        l1 = np.full(n, math.log(self.prior))
        l0 = np.full(n, math.log(1.0 - self.prior))
        for tab, vals in zip(self.tables, sources):
            for i, v in enumerate(vals):
                p0, p1 = tab.get(v, tab.get(None, (1.0, 1.0)))
                l1[i] += math.log(p1)
                l0[i] += math.log(p0)
        return sigmoid(l1 - l0)


def dawid_skene(sources_lab: Sequence[Sequence], y_lab, sources_unl: Sequence[Sequence] = (),
                w_unl=None, unl_total_weight: float | None = None, alpha: float = 1.0,
                max_iter: int = 200, tol: float = 1e-7) -> DSModel:
    """EM de clases latentes binario con fuentes categóricas.

    * ``sources_lab`` / ``sources_unl``: una lista por fuente con el valor de cada par (cualquier hashable; None =
      sin voto de esa fuente, que no aporta verosimilitud).
    * ``y_lab``: 1 / 0 (los -1 se ignoran). Los pares etiquetados tienen la clase fija (peso 1 cada uno).
    * ``w_unl``: peso de cada par sin etiqueta (p. ej. tamaño del estrato / muestra); se reescala para que sumen
      ``unl_total_weight`` (por defecto, tantos como pares etiquetados: las etiquetas no se diluyen en millones).
    * ``alpha``: suavizado de Laplace de cada tabla.

    La prior ``P(mismo)`` se estima **solo** con la muestra sin etiqueta si la hay (las colas de etiquetas están
    sesgadas hacia pares difíciles); si no, con las etiquetas.
    """
    y_lab = np.asarray(y_lab)
    keep = y_lab >= 0
    S = len(sources_lab)
    lab = [np.asarray(s, dtype=object)[keep] for s in sources_lab]
    y = y_lab[keep].astype(int)
    unl = [np.asarray(s, dtype=object) for s in sources_unl] if sources_unl else []
    n_u = len(unl[0]) if unl else 0
    if n_u:
        w = np.ones(n_u) if w_unl is None else np.asarray(w_unl, dtype=np.float64)
        tot = float(len(y)) if unl_total_weight is None else float(unl_total_weight)
        w = w * (tot / w.sum()) if w.sum() > 0 else w
    else:
        w = np.zeros(0)
    values = [sorted({v for v in np.concatenate([lab[j], unl[j] if unl else np.array([], dtype=object)])
                      if v is not None}, key=str) for j in range(S)]

    def m_step(r_u: np.ndarray, use_unl: bool) -> tuple[float, list[dict]]:
        tabs = []
        for j in range(S):
            c1 = {v: alpha for v in values[j]}
            c0 = {v: alpha for v in values[j]}
            for v, yy in zip(lab[j], y):
                if v is None:
                    continue
                (c1 if yy == 1 else c0)[v] += 1.0
            if n_u and use_unl:
                for v, r, ww in zip(unl[j], r_u, w):
                    if v is None:
                        continue
                    c1[v] += ww * r
                    c0[v] += ww * (1.0 - r)
            t1, t0 = sum(c1.values()), sum(c0.values())
            tabs.append({v: (c0[v] / t0, c1[v] / t1) for v in values[j]})
        prior = float((w * r_u).sum() / w.sum()) if (n_u and use_unl and w.sum() > 0) else float(y.mean())
        return min(max(prior, 1e-6), 1 - 1e-6), tabs

    # init: tables and prior from the labelled pairs alone
    prior, tabs = m_step(np.zeros(n_u), use_unl=False)
    model = DSModel(prior=prior, tables=tabs)
    lls: list[float] = []
    it = 0
    for it in range(1, max_iter + 1):
        if not n_u:
            break
        r_u = model.predict(unl)
        prior, tabs = m_step(r_u, use_unl=True)
        model = DSModel(prior=prior, tables=tabs)
        l1 = np.full(n_u, math.log(prior))
        l0 = np.full(n_u, math.log(1 - prior))
        for tab, vals in zip(tabs, unl):
            for i, v in enumerate(vals):
                if v is None:
                    continue
                p0, p1 = tab[v]
                l1[i] += math.log(p1)
                l0[i] += math.log(p0)
        ll = float((w * np.logaddexp(l1, l0)).sum())  # weighted log-likelihood of the unlabelled pairs
        done = bool(lls) and abs(ll - lls[-1]) < tol * max(1.0, abs(ll))
        lls.append(ll)
        if done:
            break
    model.iterations = it
    model.loglik = lls
    return model


def discretize(x, edges: Sequence[float]) -> list:
    """Tramo de cada valor según ``edges`` (``None`` si es NaN): etiqueta ``b<k>``."""
    x = np.asarray(x, dtype=np.float64)
    out = []
    for v in x:
        if not np.isfinite(v):
            out.append(None)
        else:
            out.append(f"b{int(np.searchsorted(edges, v, side='right'))}")
    return out


# =============================================================================
# Evaluación
# =============================================================================
def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n <= 0:
        return float("nan"), float("nan")
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return max(0.0, c - h), min(1.0, c + h)


def threshold_at_precision(y, score, target: float = 0.95, min_tp: int = 1) -> float:
    """Menor umbral ``t`` con precisión(score ≥ t) ≥ ``target`` sobre las etiquetas decisivas (máximo recobrado
    con esa precisión); ``inf`` si ninguno la alcanza con al menos ``min_tp`` positivos. Un ``score`` de +inf es una
    aceptación forzada (siempre dentro); NaN = sin puntuación (nunca dentro)."""
    y = np.asarray(y)
    s = np.asarray(score, dtype=np.float64)
    ok = (y >= 0) & ~np.isnan(s)
    y, s = y[ok], s[ok]
    if not len(s):
        return float("inf")
    order = np.argsort(-s, kind="stable")
    ys, ss = y[order], s[order]
    tp = np.cumsum(ys == 1)
    fp = np.cumsum(ys == 0)
    # only cut between distinct scores (a threshold keeps every tie)
    last = np.r_[ss[1:] != ss[:-1], True]
    prec = tp / np.maximum(tp + fp, 1)
    good = last & (prec >= target) & (tp >= min_tp)
    if not good.any():
        return float("inf")
    k = int(np.flatnonzero(good).max())
    return float(ss[k])


def reject_threshold_at_fnr(y, score, max_fnr: float = 0.02) -> float:
    """Mayor umbral ``t`` con como mucho ``max_fnr`` de los positivos por debajo (``score < t``)."""
    y = np.asarray(y)
    s = np.asarray(score, dtype=np.float64)
    pos = np.sort(s[(y == 1) & np.isfinite(s)])
    if not len(pos):
        return float("-inf")
    k = int(math.floor(max_fnr * len(pos)))
    return float(pos[k]) if k < len(pos) else float("inf")


def operating_point(y, score, t: float) -> dict:
    y = np.asarray(y)
    s = np.asarray(score, dtype=np.float64)
    acc = np.nan_to_num(s, nan=-np.inf, posinf=np.inf, neginf=-np.inf) >= t
    tp, fp = int((acc & (y == 1)).sum()), int((acc & (y == 0)).sum())
    pos = int((y == 1).sum())
    lo, hi = wilson(tp, tp + fp)
    return {"threshold": t, "accept": int(acc.sum()), "tp": tp, "fp": fp, "pos": pos,
            "precision": tp / (tp + fp) if (tp + fp) else float("nan"), "precision_lo": lo, "precision_hi": hi,
            "recall": tp / pos if pos else float("nan")}


def pr_curve(y, score) -> list[dict]:
    """Precisión y recobrado en cada umbral distinto (de mayor a menor)."""
    y = np.asarray(y)
    s = np.asarray(score, dtype=np.float64)
    ok = (y >= 0) & ~np.isnan(s)
    y, s = y[ok], s[ok]
    order = np.argsort(-s, kind="stable")
    ys, ss = y[order], s[order]
    tp = np.cumsum(ys == 1)
    fp = np.cumsum(ys == 0)
    pos = max(int((y == 1).sum()), 1)
    last = np.r_[ss[1:] != ss[:-1], True]
    return [{"threshold": float(ss[i]), "tp": int(tp[i]), "fp": int(fp[i]),
             "precision": float(tp[i] / (tp[i] + fp[i])), "recall": float(tp[i] / pos)}
            for i in np.flatnonzero(last)]


def auc(y, score) -> float:
    y = np.asarray(y)
    s = np.asarray(score, dtype=np.float64)
    ok = (y >= 0) & np.isfinite(s)
    y, s = y[ok], s[ok]
    n1, n0 = int((y == 1).sum()), int((y == 0).sum())
    if not n1 or not n0:
        return float("nan")
    from scipy.stats import rankdata

    r = rankdata(s)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def ece(y, p, n_bins: int = 10) -> float:
    """Error de calibración esperado (tramos iguales en [0, 1]) sobre las etiquetas decisivas."""
    y = np.asarray(y)
    p = np.asarray(p, dtype=np.float64)
    ok = (y >= 0) & np.isfinite(p)
    y, p = y[ok], p[ok]
    if not len(p):
        return float("nan")
    b = np.minimum((p * n_bins).astype(int), n_bins - 1)
    tot = 0.0
    for k in range(n_bins):
        m = b == k
        if m.any():
            tot += m.sum() / len(p) * abs(float(y[m].mean()) - float(p[m].mean()))
    return float(tot)
