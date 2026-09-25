"""Pair scoring and acceptance bands (plan-v2 phase 3, step 1).

Every candidate pair gets a fused score and one of four bands:

* ``ACCEPT`` – D-041 auto-accept rules (with D-109: pHash needs visual >= 0.783),
  the D-040 no-visual text path, a human SAME/VARIANT label or a judge SAME/VARIANT;
* ``REJECT`` – low signals, a x4 price gap (unless ``title_core`` is equal), a human
  DIFFERENT label or a judge DIFFERENT / DIFFERENT_MODEL (the last two are *vetoes*);
* ``GRAY``   – everything else (goes to the judge by priority);
* ``SAME_SUPPLIER`` – both listings from the same supplier: never a competitor match,
  kept as a soft edge so variants can be co-clustered.

Everything is vectorised over numpy arrays so the 746,806 pairs of ``rv2.1`` are
classified in well under a second. Thresholds live in ``config.BANDS_V1``.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field, fields
from typing import Iterable, Mapping

import numpy as np

from .config import BANDS_V1

ACCEPT, REJECT, GRAY, SAME_SUPPLIER = "ACCEPT", "REJECT", "GRAY", "SAME_SUPPLIER"
BANDS = (ACCEPT, REJECT, GRAY, SAME_SUPPLIER)

# join methods (ClusterMembershipV2.JOIN_*)
J_AUTO, J_PHASH, J_TITLE = "AUTO_ACCEPT", "PHASH", "TITLE_EXACT"
J_JUDGE_TEXT, J_JUDGE_VISION, J_HUMAN = "JUDGE_TEXT", "JUDGE_VISION", "HUMAN"

SAME_RELATIONS = frozenset({"SAME", "VARIANT"})
DIFFERENT_RELATIONS = frozenset({"DIFFERENT", "DIFFERENT_MODEL"})
HUMAN_SAME_LABELS = frozenset({"SAME", "VARIANT"})
HUMAN_DIFFERENT_LABELS = frozenset({"DIFFERENT"})


# =============================================================================
# Pair table (columns of candidate_pairs as numpy arrays)
# =============================================================================
@dataclass
class PairTable:
    """Columns of ``candidate_pairs``; NaN / -1 mean NULL (never 0 or 1, D-106)."""

    pid_a: np.ndarray  # int64, pid_a < pid_b
    pid_b: np.ndarray
    supplier_a: np.ndarray  # int64, -1 = NULL
    supplier_b: np.ndarray
    same_supplier: np.ndarray  # bool
    visual_cos: np.ndarray  # float64, NaN = NULL
    title_cos_minilm: np.ndarray
    title_cos_bge: np.ndarray
    title_core_equal: np.ndarray  # bool
    token_jaccard: np.ndarray
    price_ratio: np.ndarray
    phash_min_hamming: np.ndarray  # float64 (NaN = NULL)
    source: np.ndarray = None  # "cp" (candidate_pairs) | "label" (human label only)
    price_lo: np.ndarray = None  # float64: the lower of the two sale prices (NaN = unknown)

    def __post_init__(self):
        if self.source is None:
            self.source = np.full(len(self.pid_a), "cp", dtype=object)
        if self.price_lo is None:
            self.price_lo = np.full(len(self.pid_a), np.nan)

    def __len__(self) -> int:
        return len(self.pid_a)

    @classmethod
    def empty(cls) -> "PairTable":
        return cls.from_records([])

    @classmethod
    def from_records(cls, rows: list[Mapping]) -> "PairTable":
        """Build from dicts (tests, label-only pairs). Missing keys are NULL."""

        def f(key):
            return np.array([np.nan if r.get(key) is None else float(r[key]) for r in rows], dtype=np.float64)

        def i(key):
            return np.array([-1 if r.get(key) is None else int(r[key]) for r in rows], dtype=np.int64)

        pa, pb = i("pid_a"), i("pid_b")
        lo, hi = np.minimum(pa, pb), np.maximum(pa, pb)
        swap = pa > pb
        sa, sb = i("supplier_a"), i("supplier_b")
        sa, sb = np.where(swap, sb, sa), np.where(swap, sa, sb)
        same = np.array([bool(r.get("same_supplier", False)) for r in rows], dtype=bool)
        same = same | ((sa >= 0) & (sa == sb))
        return cls(
            pid_a=lo, pid_b=hi, supplier_a=sa, supplier_b=sb, same_supplier=same,
            visual_cos=f("visual_cos"), title_cos_minilm=f("title_cos_minilm"), title_cos_bge=f("title_cos_bge"),
            title_core_equal=np.array([bool(r.get("title_core_equal", False)) for r in rows], dtype=bool),
            token_jaccard=f("token_jaccard"), price_ratio=f("price_ratio"),
            phash_min_hamming=f("phash_min_hamming"),
            source=np.array([r.get("source", "cp") for r in rows], dtype=object),
            price_lo=f("price_lo"),
        )

    def take(self, idx) -> "PairTable":
        return PairTable(**{fl.name: getattr(self, fl.name)[idx] for fl in fields(self)})

    def concat(self, other: "PairTable") -> "PairTable":
        return PairTable(**{
            fl.name: np.concatenate([getattr(self, fl.name), getattr(other, fl.name)]) for fl in fields(self)
        })

    def index(self) -> dict[tuple[int, int], int]:
        return {(int(a), int(b)): k for k, (a, b) in enumerate(zip(self.pid_a.tolist(), self.pid_b.tolist()))}


def add_label_only_pairs(pt: PairTable, labels: Mapping[tuple[int, int], str],
                         suppliers: Mapping[int, int]) -> PairTable:
    """Append labelled pairs that retrieval never produced (signals NULL)."""
    known = pt.index()
    extra = []
    for (a, b), _label in labels.items():
        lo, hi = (a, b) if a < b else (b, a)
        if lo == hi or (lo, hi) in known:
            continue
        known[(lo, hi)] = -1
        extra.append({"pid_a": lo, "pid_b": hi, "supplier_a": suppliers.get(lo), "supplier_b": suppliers.get(hi),
                      "source": "label"})
    if not extra:
        return pt
    return pt.concat(PairTable.from_records(extra))


# =============================================================================
# Decisions
# =============================================================================
@dataclass
class JudgeOutcome:
    """What the arbiter needs from a pair_judge.Verdict (or a cached PairJudgment row)."""

    relation: str
    confidence: float
    model: str
    mode: str  # text | listwise | vision
    relation_raw: str | None = None
    guard: str | None = None
    cached: bool = False
    latency_s: float | None = None
    error: str | None = None
    json_ok: bool = True
    prompt_version: str | None = None
    conflict: str | None = None  # pj-v2: the concrete difference behind a DIFFERENT_* (None = not asked)

    @property
    def decisive(self) -> bool:
        return self.json_ok and (self.relation in SAME_RELATIONS or self.relation in DIFFERENT_RELATIONS)

    @property
    def guarded(self) -> bool:
        """The consistency guard downgraded a SAME/VARIANT: the verdict contradicts itself."""
        return bool(self.guard) or (
            self.relation_raw in SAME_RELATIONS and self.relation not in SAME_RELATIONS
        )


@dataclass
class Decisions:
    band: np.ndarray  # object
    band_initial: np.ndarray
    reason: np.ndarray
    fused: np.ndarray  # float64 (NaN when both signals are missing)
    no_visual: np.ndarray  # bool
    weight: np.ndarray  # float64, 0 = no edge
    join_method: np.ndarray  # object (None for non-accepted)
    veto: np.ndarray  # bool
    same_supplier: np.ndarray  # bool
    judge_priority: np.ndarray = None  # object: None | "a" | "b"
    judge_relation: np.ndarray = None
    judge_relation_raw: np.ndarray = None
    judge_confidence: np.ndarray = None
    judge_model: np.ndarray = None
    judge_mode: np.ndarray = None
    judge_cached: np.ndarray = None
    judge_prompt_version: np.ndarray = None
    cfg: dict = field(default_factory=dict)

    def __post_init__(self):
        n = len(self.band)
        for name in ("judge_priority", "judge_relation", "judge_relation_raw", "judge_model", "judge_mode",
                     "judge_cached", "judge_prompt_version"):
            if getattr(self, name) is None:
                setattr(self, name, np.full(n, None, dtype=object))
        if self.judge_confidence is None:
            self.judge_confidence = np.full(n, np.nan)

    def __len__(self) -> int:
        return len(self.band)


def fused_score(visual, title, cfg: Mapping = BANDS_V1) -> np.ndarray:
    visual = np.asarray(visual, dtype=np.float64)
    title = np.asarray(title, dtype=np.float64)
    return np.where(np.isnan(visual), title, cfg["w_visual"] * visual + cfg["w_title"] * title)


def _ge(x: np.ndarray, t: float) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return np.nan_to_num(x, nan=-np.inf) >= t


def _lt(x: np.ndarray, t: float) -> np.ndarray:
    with np.errstate(invalid="ignore"):
        return np.nan_to_num(x, nan=np.inf) < t


def _accept_weight(fused: np.ndarray, join: np.ndarray, cfg: Mapping) -> np.ndarray:
    floors = cfg["accept_weight_floor"]
    floor = np.array([floors.get(j, 0.0) if j is not None else 0.0 for j in join], dtype=np.float64)
    base = np.nan_to_num(fused, nan=0.0)
    return np.maximum(base, floor)


def classify_pairs(pt: PairTable, cfg: Mapping = BANDS_V1,
                   human_labels: Mapping[tuple[int, int], str] | None = None) -> Decisions:
    n = len(pt)
    v, t, jac = pt.visual_cos, pt.title_cos_minilm, pt.token_jaccard
    fused = fused_score(v, t, cfg)
    no_visual = np.isnan(v)
    has_v = ~no_visual
    tce = pt.title_core_equal.astype(bool)
    same = pt.same_supplier.astype(bool)

    band = np.full(n, GRAY, dtype=object)
    reason = np.full(n, "GRAY_VISUAL", dtype=object)
    reason[no_visual] = "GRAY_NO_VISUAL"
    join = np.full(n, None, dtype=object)
    decided = np.zeros(n, dtype=bool)

    def assign(mask, b, r, j=None):
        m = mask & ~decided
        band[m] = b
        reason[m] = r
        if j is not None:
            join[m] = j
        decided[m] = True

    # 1) same supplier: variants / calibration pairs, never a competitor match
    assign(same, SAME_SUPPLIER, "SAME_SUPPLIER")
    # 2) price gap (x4) unless the cleaned titles are identical; placeholder prices
    #    (< price_floor COP, e.g. $1 or $46) say nothing about the product (H-038)
    placeholder = _lt(pt.price_lo, cfg.get("price_floor", 0.0))
    assign(_lt(pt.price_ratio, cfg["price_ratio_min"]) & ~tce & ~placeholder, REJECT, "PRICE_GAP")
    # 3) accept rules (most explainable evidence first for the join method)
    band_lo = _ge(v, cfg["gray_visual_min"])
    title_ok = _ge(t, cfg["title_accept"])
    jac_ok = _ge(jac, cfg["jaccard_accept"])
    assign(tce & _ge(v, cfg["title_exact_visual_min"]), ACCEPT, "TITLE_EXACT", J_TITLE)
    phash_ok = ~np.isnan(pt.phash_min_hamming) & (np.nan_to_num(pt.phash_min_hamming, nan=99) <= cfg["phash_accept_max"])
    assign(phash_ok & _ge(v, cfg["phash_visual_min"]), ACCEPT, "PHASH", J_PHASH)
    assign(_ge(v, cfg["visual_accept"]), ACCEPT, "VISUAL_HIGH", J_AUTO)
    assign(band_lo & title_ok, ACCEPT, "VISUAL_TITLE", J_AUTO)
    assign(band_lo & jac_ok, ACCEPT, "VISUAL_JACCARD", J_AUTO)
    text_ok = _ge(t, cfg["text_only_title_accept"]) | _ge(jac, cfg["text_only_jaccard_accept"])
    assign(no_visual & tce & text_ok, ACCEPT, "TITLE_EXACT", J_TITLE)
    assign(no_visual & text_ok, ACCEPT, "TEXT_ONLY", J_AUTO)
    # 4) reject rules
    assign(has_v & _lt(v, cfg["reject_visual_below"]) & _lt(t, cfg["reject_title_below"]), REJECT, "LOW_SIGNAL")
    nv_gray = (_ge(t, cfg["no_visual_gray_title_min"]) | _ge(jac, cfg.get("no_visual_gray_jaccard_min", 2.0))
               | _ge(pt.title_cos_bge, cfg.get("no_visual_gray_bge_min", 2.0)))
    assign(no_visual & ~nv_gray, REJECT, "NO_VISUAL_LOW_TITLE")
    # 5) the rest stays GRAY (reason already set)

    d = Decisions(
        band=band, band_initial=band.copy(), reason=reason, fused=fused, no_visual=no_visual,
        weight=np.zeros(n, dtype=np.float64), join_method=join, veto=np.zeros(n, dtype=bool),
        same_supplier=same, cfg=dict(cfg),
    )
    if human_labels:
        _apply_human(d, pt, human_labels)
        d.band_initial = _initial_from_signals(d, pt, human_labels)
    recompute_weights(d)
    return d


def _initial_from_signals(d: Decisions, pt: PairTable, labels) -> np.ndarray:
    """band_initial = the band the signals gave (before human labels)."""
    idx = pt.index()
    init = d.band.copy()
    keys = [idx[k] for k in _canon(labels) if k in idx]
    if keys:
        sub = classify_pairs(pt.take(np.array(keys)), d.cfg)
        init[np.array(keys)] = sub.band
    return init


def _canon(labels: Mapping[tuple[int, int], str]) -> dict[tuple[int, int], str]:
    out = {}
    for (a, b), lab in labels.items():
        out[(a, b) if a < b else (b, a)] = str(lab).upper()
    return out


def _apply_human(d: Decisions, pt: PairTable, labels: Mapping[tuple[int, int], str]) -> None:
    idx = pt.index()
    for key, lab in _canon(labels).items():
        k = idx.get(key)
        if k is None:
            continue
        if lab in HUMAN_DIFFERENT_LABELS:
            d.band[k], d.reason[k], d.join_method[k], d.veto[k] = REJECT, "HUMAN_DIFFERENT", None, True
        elif lab in HUMAN_SAME_LABELS:
            if d.same_supplier[k]:
                d.band[k], d.reason[k], d.join_method[k] = SAME_SUPPLIER, "HUMAN_VARIANT", None
            else:
                d.band[k], d.reason[k], d.join_method[k] = ACCEPT, "HUMAN_SAME", J_HUMAN
        # UNSURE labels are ignored


def recompute_weights(d: Decisions) -> None:
    cfg = d.cfg or BANDS_V1
    acc = d.band == ACCEPT
    w = np.zeros(len(d), dtype=np.float64)
    if acc.any():
        w[acc] = _accept_weight(d.fused[acc], d.join_method[acc], cfg)
    ss = d.band == SAME_SUPPLIER
    base = np.nan_to_num(d.fused, nan=0.0)
    human_var = ss & (d.reason == "HUMAN_VARIANT")
    base = np.where(human_var, np.maximum(base, cfg["accept_weight_floor"].get(J_HUMAN, 0.0)), base)
    w[ss] = np.clip(base[ss], 0.0, None) * cfg["same_supplier_factor"]
    d.weight = w
    veto_reasons = set(cfg.get("veto_reasons", ()))
    d.veto = (d.band == REJECT) & np.isin(d.reason, list(veto_reasons)) if veto_reasons else np.zeros(len(d), bool)


#: verdict -> band policy (orchestrator D-015 after the judge benchmark)
VERDICT_POLICY_D015 = {
    "accept_relations": ["SAME", "VARIANT"],
    "reject_relations": ["DIFFERENT_MODEL"],
    "reject_min_confidence": 0.8,
}


def verdict_band(v: JudgeOutcome, policy: Mapping = VERDICT_POLICY_D015) -> tuple[str, str]:
    """(band, reason) a verdict implies for a GRAY pair.

    SAME/VARIANT -> ACCEPT; a *confident* DIFFERENT_MODEL (>= 0.8) -> REJECT (veto); any
    other "different" (DIFFERENT, low-confidence or guard-downgraded DIFFERENT_MODEL) and
    UNSURE stay GRAY: with prompt pj-v1 the judge leans to "different" (H-090…H-099), and
    a false "different" fabricates a false winner (H-018).
    """
    if not v.json_ok:
        return GRAY, "JUDGE_FAILED"
    if v.relation in set(policy.get("accept_relations", SAME_RELATIONS)):
        return ACCEPT, "JUDGE_SAME"
    concrete = not (policy.get("reject_requires_conflict") and v.conflict is not None and not v.conflict.strip())
    if (v.relation in set(policy.get("reject_relations", DIFFERENT_RELATIONS))
            and v.confidence >= float(policy.get("reject_min_confidence", 0.0)) and concrete):
        return REJECT, "JUDGE_DIFFERENT"
    if v.relation in DIFFERENT_RELATIONS:
        return GRAY, "JUDGE_WEAK_DIFFERENT"
    return GRAY, "JUDGE_UNSURE"


def apply_verdicts(d: Decisions, verdicts: Mapping[int, JudgeOutcome],
                   policy: Mapping | None = None) -> Counter:
    """Fold judge verdicts into the decisions (only GRAY pairs change band).

    See ``verdict_band`` for the mapping; the verdict itself is always recorded.
    """
    policy = VERDICT_POLICY_D015 if policy is None else policy
    changes: Counter = Counter()
    for k, v in verdicts.items():
        d.judge_relation[k] = v.relation
        d.judge_relation_raw[k] = v.relation_raw
        d.judge_confidence[k] = v.confidence
        d.judge_model[k] = v.model
        d.judge_mode[k] = v.mode
        d.judge_cached[k] = v.cached
        d.judge_prompt_version[k] = v.prompt_version
        if d.band[k] != GRAY:
            changes["not_gray"] += 1
            continue
        band, reason = verdict_band(v, policy)
        d.band[k], d.reason[k] = band, reason
        if band == ACCEPT:
            d.join_method[k] = J_JUDGE_VISION if v.mode == "vision" else J_JUDGE_TEXT
            changes["accept"] += 1
        elif band == REJECT:
            d.join_method[k] = None
            changes["reject"] += 1
        else:
            changes[reason.lower().replace("judge_", "")] += 1
    recompute_weights(d)
    return changes


def band_counts(d: Decisions) -> dict:
    cross = ~d.same_supplier
    return {
        "band": dict(Counter(d.band.tolist())),
        "cross_supplier_band": dict(Counter(d.band[cross].tolist())),
        "reason": dict(Counter(d.reason.tolist())),
        "band_initial": dict(Counter(d.band_initial.tolist())),
        "n_pairs": int(len(d)),
        "n_cross_supplier": int(cross.sum()),
        "n_veto": int(d.veto.sum()),
    }


def iter_edges(d: Decisions, pt: PairTable, bands: Iterable[str] = (ACCEPT, SAME_SUPPLIER)):
    """(pid_a, pid_b, weight) arrays of the pairs that are graph edges."""
    m = np.isin(d.band, list(bands)) & (d.weight > 0)
    return pt.pid_a[m], pt.pid_b[m], d.weight[m]
