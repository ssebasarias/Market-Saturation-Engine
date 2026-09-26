"""Pure rules that turn candidate-pair evidence into per-cluster verification facts.

Input: the cross-supplier candidate pairs that touch a PRODUCT cluster from the
outside (one side is a member, the other is not), with their band
(``pair_decisions`` of the clusterizer, or the D-041 fallback of
``classify_band``) and the judge / human verdict when there is one.

Output (``summarize_cluster``):

* **pending units** — each other cluster (or unclustered supplier) that could be
  the same product and was not resolved, with ``q`` = probability of being a
  true duplicate and ``size`` = suppliers it would add. They feed the mixture
  over ``D`` of ``stats.posterior_s``. With ``cfg["use_pair_scores"]`` (D-145 (4),
  D-148) a pending gray pair that carries the calibrated ``p_same`` of
  ``pair_scores`` contributes ``q = p_same`` instead of its stratum prior, and a
  unit with several such pairs gets ``1 − Π(1 − p)``; without scores the old
  per-tier ``q_gray`` is used unchanged.
* **status counts** — gray pairs, judged / pending, suppliers that the judge
  confirmed as duplicates — for ``stats.verification_status``.

A pair whose other side only brings suppliers already in the cluster is
ignored: it cannot change the supplier count. A pair that the clusterizer's
calibrated scorer decided (``reason`` ``SCORER_ACCEPT`` / ``SCORER_REJECT``, D-147)
is not a judge verdict: a scorer REJECT is resolved like a rule REJECT and a scorer
ACCEPT left in another cluster is an "accepted but unmerged" unit.

Every verdict carries its source (``PairEvidence.verdict_source``: ``JUDGE``, ``HUMAN`` or
``CLAUDE``). ``verification_basis`` turns the counts into the basis of the verification shown on
the card (D-149 (1), D-321): ``judge`` (judge or human label), ``scorer``, ``claude`` (pairs decided
by a CLAUDE label, any band), ``mixed`` (more than one of them) or ``none``.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field, replace

from .config import WINNERS_V1

ACCEPT, REJECT, GRAY = "ACCEPT", "REJECT", "GRAY"
SAME, DIFFERENT = "SAME", "DIFFERENT"

#: reasons of the pairs the clusterizer's calibrated scorer decided (clustering_v2.bands, D-147)
SCORER_REASONS = frozenset({"SCORER_ACCEPT", "SCORER_REJECT"})

#: who gave a pair its SAME / DIFFERENT verdict (``PairEvidence.verdict_source``)
SRC_JUDGE, SRC_HUMAN, SRC_CLAUDE = "JUDGE", "HUMAN", "CLAUDE"
LABEL_SOURCES = frozenset({SRC_HUMAN, SRC_CLAUDE})

#: basis of the verification of a cluster (D-149 (1); ``claude`` D-321)
BASIS_JUDGE, BASIS_SCORER, BASIS_CLAUDE, BASIS_MIXED, BASIS_NONE = "judge", "scorer", "claude", "mixed", "none"
VERIFICATION_BASES = (BASIS_JUDGE, BASIS_SCORER, BASIS_CLAUDE, BASIS_MIXED, BASIS_NONE)


def _count(value) -> int:
    try:
        return max(0, int(value or 0))
    except (TypeError, ValueError):
        return 0


def verification_basis(counts: Mapping | None) -> str:
    """Basis of the verification from ``breakdown.pending`` counts. Pure.

    ``gray_judged`` = gray pairs with a verdict (judge, human or CLAUDE label); ``gray_claude`` / ``gray_human`` =
    those decided by a CLAUDE / HUMAN label; ``pairs_claude`` / ``pairs_human`` = external pairs of any band decided by
    a CLAUDE / HUMAN label; ``gray_scored`` = gray pairs the calibrated scorer decided. Absent keys = 0 (builds scored
    before wv2.3 / wv2.4). Judge = the judge's gray verdicts plus the human labels of any band (a human label counts
    as the judge, as before D-321).
    """
    c = counts if isinstance(counts, Mapping) else {}
    claude = _count(c.get("pairs_claude"))
    judge = (max(0, _count(c.get("gray_judged")) - _count(c.get("gray_claude")) - _count(c.get("gray_human")))
             + _count(c.get("pairs_human")))
    scorer = _count(c.get("gray_scored"))
    used = [b for b, n in ((BASIS_JUDGE, judge), (BASIS_SCORER, scorer), (BASIS_CLAUDE, claude)) if n]
    if not used:
        return BASIS_NONE
    return used[0] if len(used) == 1 else BASIS_MIXED

KIND_JUDGED_SAME = "judged_same"
KIND_ACCEPT = "accept_unmerged"
KIND_GRAY = "gray_pending"
_KIND_RANK = {KIND_JUDGED_SAME: 3, KIND_ACCEPT: 2, KIND_GRAY: 1}


def _f(x) -> float | None:
    if x is None:
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def classify_band(
    visual_cos=None,
    title_cos=None,
    token_jaccard=None,
    phash=None,
    price_ratio=None,
    title_core_equal: bool = False,
    cfg: Mapping | None = None,
) -> tuple[str, str]:
    """Band of a cross-supplier pair from its raw signals (fallback when the
    clusterizer's ``pair_decisions`` is missing). First matching rule wins, in
    the clusterizer's order (D-041 + D-109 + D-040 no-visual path):

    1. price gap ``min/max < 0.25`` unless ``title_core`` is equal → REJECT;
    2. ACCEPT: ``title_core`` equal and visual ≥ 0.70; pHash ≤ 4 and visual ≥ 0.783;
       visual ≥ 0.953; visual in [0.783, 0.953) and (title ≥ 0.867 or Jaccard ≥ 0.81);
       without visual: title ≥ 0.95 or Jaccard ≥ 0.81;
    3. REJECT: visual < 0.783 and title < 0.95; without visual: title < 0.867 and Jaccard < 0.81;
    4. otherwise GRAY. A missing signal never satisfies a rule (NULL = no evidence).
    """
    b = (cfg or WINNERS_V1)["bands"]
    v, t, j, h, pr = _f(visual_cos), _f(title_cos), _f(token_jaccard), _f(phash), _f(price_ratio)
    tce = bool(title_core_equal)

    def ge(x, thr):
        return x is not None and x >= thr

    def lt(x, thr):
        return x is not None and x < thr

    if lt(pr, b["price_ratio_min"]) and not tce:
        return REJECT, "PRICE_GAP"
    if tce and ge(v, b["title_exact_visual_min"]):
        return ACCEPT, "TITLE_EXACT"
    if h is not None and h <= b["phash_accept_max"] and ge(v, b["phash_visual_min"]):
        return ACCEPT, "PHASH"
    if ge(v, b["visual_accept"]):
        return ACCEPT, "VISUAL_HIGH"
    in_band = ge(v, b["gray_visual_min"])
    if in_band and ge(t, b["title_accept"]):
        return ACCEPT, "VISUAL_TITLE"
    if in_band and ge(j, b["jaccard_accept"]):
        return ACCEPT, "VISUAL_JACCARD"
    text_ok = ge(t, b["text_only_title_accept"]) or ge(j, b["text_only_jaccard_accept"])
    if v is None and text_ok:
        return ACCEPT, "TITLE_EXACT" if tce else "TEXT_ONLY"
    if v is not None and lt(v, b["reject_visual_below"]) and lt(t, b["reject_title_below"]):
        return REJECT, "LOW_SIGNAL"
    if v is None and lt(t, b["no_visual_gray_title_min"]) and not ge(j, b["jaccard_accept"]):
        return REJECT, "NO_VISUAL_LOW_TITLE"
    return GRAY, "GRAY_NO_VISUAL" if v is None else "GRAY_VISUAL"


def verdict_from_relation(relation, cfg: Mapping | None = None) -> str | None:
    """Judge / human relation → ``SAME`` / ``DIFFERENT`` / ``None`` (unsure or missing).

    D-115: SAME and VARIANT are the same product at the PRODUCT level.
    """
    if relation is None:
        return None
    if isinstance(relation, bool):
        return SAME if relation else DIFFERENT
    c = cfg or WINNERS_V1
    r = str(relation).strip().upper()
    if r in c["judge_same_relations"]:
        return SAME
    if r in c["judge_different_relations"]:
        return DIFFERENT
    return None


@dataclass(frozen=True)
class PairEvidence:
    """One cross-supplier candidate pair seen from a cluster: ``member_pid`` is
    inside, ``other_pid`` outside."""

    member_pid: int
    other_pid: int
    other_supplier: int
    band: str  # final band (after the judge): ACCEPT / REJECT / GRAY
    was_gray: bool  # band before the judge was GRAY
    verdict: str | None = None  # SAME / DIFFERENT from the judge or a human; None = not judged
    visual_cos: float | None = None
    title_cos: float | None = None
    reason: str | None = None
    fused: float | None = None  # 0.6·visual + 0.4·title (title alone without visual), as the clusterizer
    p_same: float | None = None  # calibrated P(same product) of pair_scores (None = no score), D-148
    verdict_source: str | None = None  # JUDGE / HUMAN / CLAUDE when ``verdict`` is set (D-321)

    @property
    def scorer_decided(self) -> bool:
        """The clusterizer's calibrated scorer (not the judge) moved this pair out of GRAY."""
        return self.reason in SCORER_REASONS

    @property
    def strength(self) -> float:
        for x in (self.fused, self.visual_cos, self.title_cos):
            if x is not None:
                return float(x)
        return 0.0

    def as_log(self) -> dict:
        out = {
            "pid_a": self.member_pid,
            "pid_b": self.other_pid,
            "other_supplier": self.other_supplier,
            "band": self.band,
            "verdict": self.verdict or ("QUEUED" if self.band == GRAY else None),
            "visual_cos": None if self.visual_cos is None else round(self.visual_cos, 4),
            "title_cos": None if self.title_cos is None else round(self.title_cos, 4),
            "fused": None if self.fused is None else round(self.fused, 4),
            "reason": self.reason,
        }
        if self.p_same is not None:
            out["p_same"] = round(float(self.p_same), 4)
        if self.verdict is not None and self.verdict_source:
            out["verdict_source"] = self.verdict_source
        return out


@dataclass
class PendingUnit:
    key: tuple  # ("cluster", cluster_id) or ("supplier", supplier_id)
    new_suppliers: frozenset
    kind: str  # judged_same / accept_unmerged / gray_pending
    q: float
    best_pair: PairEvidence

    @property
    def size(self) -> int:
        return len(self.new_suppliers)


@dataclass
class ClusterEvidence:
    units: list[PendingUnit] = field(default_factory=list)
    n_external_pairs: int = 0  # cross-supplier pairs that could add a supplier
    n_gray_pairs: int = 0  # ... whose band before the judge was GRAY
    n_gray_judged: int = 0  # ... of those, with a SAME/DIFFERENT verdict
    n_gray_pending: int = 0  # ... still GRAY (not judged, or judge unsure)
    n_accept_unmerged_pairs: int = 0  # ACCEPT without a judge verdict but not merged
    n_judged_different_pairs: int = 0
    n_gray_scored: int = 0  # gray pairs (before the judge) that the calibrated scorer decided (D-147)
    n_scorer_accept_pairs: int = 0  # ... of those, SCORER_ACCEPT (left in another cluster)
    n_scorer_reject_pairs: int = 0  # ... SCORER_REJECT (resolved, like a rule REJECT)
    n_units_scored: int = 0  # gray pending units whose q comes from pair_scores (D-148)
    n_pairs_claude: int = 0  # external pairs (any band) decided by a CLAUDE label (D-321)
    n_gray_claude: int = 0  # ... of those, GRAY before the judge
    n_pairs_labeled: int = 0  # external pairs decided by a trusted label (HUMAN or CLAUDE)
    n_pairs_human: int = 0  # ... by a HUMAN label (any band)
    n_gray_human: int = 0  # ... of those, GRAY before the judge
    judged_same_suppliers: frozenset = frozenset()
    examples: list[PairEvidence] = field(default_factory=list)

    @property
    def pending_q(self) -> list[float]:
        return [u.q for u in self.units]

    @property
    def pending_size(self) -> list[int]:
        return [u.size for u in self.units]

    def counts(self) -> dict:
        kinds = {k: 0 for k in _KIND_RANK}
        for u in self.units:
            kinds[u.kind] += 1
        return {
            "external_pairs": self.n_external_pairs,
            "gray_pairs": self.n_gray_pairs,
            "gray_judged": self.n_gray_judged,
            "gray_pending": self.n_gray_pending,
            "accept_unmerged_pairs": self.n_accept_unmerged_pairs,
            "judged_different_pairs": self.n_judged_different_pairs,
            "judged_same_suppliers": len(self.judged_same_suppliers),
            "gray_scored": self.n_gray_scored,
            "scorer_accept_pairs": self.n_scorer_accept_pairs,
            "scorer_reject_pairs": self.n_scorer_reject_pairs,
            "pending_units_scored": self.n_units_scored,
            "pairs_claude": self.n_pairs_claude,
            "gray_claude": self.n_gray_claude,
            "pairs_labeled": self.n_pairs_labeled,
            "pairs_human": self.n_pairs_human,
            "gray_human": self.n_gray_human,
            "pending_units": len(self.units),
            "pending_units_by_kind": kinds,
            "pending_new_suppliers": sum(u.size for u in self.units),
        }


def _pair_kind(p: PairEvidence) -> str | None:
    if p.verdict == SAME:
        return KIND_JUDGED_SAME
    if p.verdict == DIFFERENT:
        return None
    if p.band == ACCEPT:
        return KIND_ACCEPT
    if p.band == GRAY:
        return KIND_GRAY
    return None


def summarize_cluster(
    cluster_suppliers: Iterable[int],
    pairs: Iterable[PairEvidence],
    unit_of: Callable[[int, int], tuple[tuple, frozenset]],
    q_gray: float | Callable[[PairEvidence], float],
    cfg: Mapping | None = None,
    max_examples: int = 5,
    q_accept: float | None = None,
) -> ClusterEvidence:
    """Aggregate the external pairs of one cluster into pending units and counts.

    ``unit_of(other_pid, other_supplier)`` returns the unit the other listing
    belongs to — ``(("cluster", id), its suppliers)`` when it is in a PRODUCT
    cluster of the same build (a duplicate would merge the whole cluster: the
    H-018 "fragment of a saturated product" case) or
    ``(("supplier", sid), {sid})``. Per unit the strongest evidence wins:
    judged SAME (q = ``q_judged_same``) > accepted but unmerged
    (``q_accept``, default ``cfg["q_accept_unmerged"]``) > gray not judged
    (``q_gray``, a number or a function of the pair, e.g. tiers of the fused
    score) > resolved (dropped). Inside a kind, the strongest pair (fused score)
    represents the unit.

    Pair scores (D-148): when ``cfg["use_pair_scores"]`` is true and the pending
    gray pairs of a unit carry ``p_same``, the unit's ``q`` is
    ``1 − Π(1 − min(1, p·q_gray_scale))`` over those pairs (times ``1 − q_gray``
    of the strongest unscored gray pair, if any); a unit without scored pairs
    keeps ``q_gray``. ``cfg["q_gray_override"]`` (sensitivity) disables it.
    Pairs decided by the clusterizer's scorer (``SCORER_*`` reasons) carry no
    verdict: SCORER_REJECT is resolved, SCORER_ACCEPT is "accepted but unmerged".
    """
    c = cfg or WINNERS_V1
    qa = c["q_accept_unmerged"] if q_accept is None else q_accept
    q_fixed = {KIND_JUDGED_SAME: c["q_judged_same"], KIND_ACCEPT: qa}
    use_scores = bool(c.get("use_pair_scores", False)) and c.get("q_gray_override") is None
    scale = float(c.get("q_gray_scale", 1.0) or 1.0)
    shift = float(c.get("q_gray_logit_shift", 0.0) or 0.0)

    def p_adj(x: float) -> float:
        """p_same of a pending gray pair as q: logit shift (recalibration), then scale, capped at 1."""
        x = min(1.0, max(0.0, float(x)))
        if shift and 0.0 < x < 1.0:
            x = 1.0 / (1.0 + math.exp(-(math.log(x / (1.0 - x)) + shift)))
        return min(1.0, x * scale)

    def q_tier(p: PairEvidence) -> float:
        return float(q_gray(p) if callable(q_gray) else q_gray)

    gray_scores: dict[tuple, list[float]] = {}  # unit -> p_same of its scored pending gray pairs
    gray_unscored: dict[tuple, PairEvidence] = {}  # unit -> strongest pending gray pair without a score

    def q_of(kind: str, key: tuple, p: PairEvidence) -> tuple[float, bool]:
        if kind != KIND_GRAY:
            return float(q_fixed[kind]), False
        ps = gray_scores.get(key) if use_scores else None
        if not ps:
            return q_tier(p), False
        miss = 1.0
        for x in ps:
            miss *= 1.0 - p_adj(x)
        fb = gray_unscored.get(key)
        if fb is not None:
            miss *= 1.0 - q_tier(fb)
        return 1.0 - miss, True

    own = frozenset(int(s) for s in cluster_suppliers)
    ev = ClusterEvidence()
    best: dict[tuple, tuple[str, PairEvidence, frozenset]] = {}
    judged_same: set[int] = set()
    interesting: list[tuple[int, float, PairEvidence]] = []
    for p in pairs:
        key, sups = unit_of(p.other_pid, p.other_supplier)
        new = frozenset(sups) - own
        if not new:
            continue
        if p.scorer_decided:
            # the loader reads "band moved out of GRAY" as a verdict; the scorer is not the judge
            if p.verdict is not None:
                p = replace(p, verdict=None, verdict_source=None)
            ev.n_gray_scored += int(p.was_gray)
            ev.n_scorer_accept_pairs += int(p.band == ACCEPT)
            ev.n_scorer_reject_pairs += int(p.band == REJECT)
        ev.n_external_pairs += 1
        if p.was_gray:
            ev.n_gray_pairs += 1
            if p.verdict in (SAME, DIFFERENT):
                ev.n_gray_judged += 1
        if p.band == GRAY and p.verdict is None:
            ev.n_gray_pending += 1 if p.was_gray else 0
        if p.band == ACCEPT and p.verdict is None:
            ev.n_accept_unmerged_pairs += 1
        if p.verdict == DIFFERENT:
            ev.n_judged_different_pairs += 1
        if p.verdict in (SAME, DIFFERENT) and p.verdict_source in LABEL_SOURCES:
            ev.n_pairs_labeled += 1
            if p.verdict_source == SRC_CLAUDE:
                ev.n_pairs_claude += 1
                ev.n_gray_claude += int(p.was_gray)
            else:
                ev.n_pairs_human += 1
                ev.n_gray_human += int(p.was_gray)
        kind = _pair_kind(p)
        if kind == KIND_JUDGED_SAME:
            judged_same |= new
        if kind is None:
            if p.verdict == DIFFERENT:
                interesting.append((0, -p.strength, p))
            continue
        interesting.append((_KIND_RANK[kind], p.strength, p))
        if kind == KIND_GRAY:
            if p.p_same is not None:
                gray_scores.setdefault(key, []).append(float(p.p_same))
            else:
                prev = gray_unscored.get(key)
                if prev is None or p.strength > prev.strength:
                    gray_unscored[key] = p
        cur = best.get(key)
        if cur is None or _KIND_RANK[kind] > _KIND_RANK[cur[0]] or (
            _KIND_RANK[kind] == _KIND_RANK[cur[0]] and p.strength > cur[1].strength
        ):
            best[key] = (kind, p, new)
    units = []
    for k, (kind, p, new) in sorted(best.items(), key=lambda kv: (-_KIND_RANK[kv[1][0]], str(kv[0]))):
        q, scored = q_of(kind, k, p)
        ev.n_units_scored += int(scored)
        units.append(PendingUnit(key=k, new_suppliers=new, kind=kind, q=q, best_pair=p))
    ev.units = units
    ev.judged_same_suppliers = frozenset(judged_same)
    interesting.sort(key=lambda t: (-t[0], -t[1], t[2].other_pid))
    ev.examples = [p for _, _, p in interesting[:max_examples]]
    return ev


def q_gray_estimate(n_same: int, n_different: int, cfg: Mapping | None = None,
                    prior_key: str = "q_gray_prior") -> float:
    """Posterior mean of P(duplicate | pair) with a ``Beta(a, b)`` prior updated by
    judged pairs: ``(a + n_same) / (a + b + n_same + n_different)``."""
    a, b = (cfg or WINNERS_V1)[prior_key]
    return float((a + n_same) / (a + b + n_same + n_different))


def fused_score(visual_cos, title_cos, w_visual: float = 0.6, w_title: float = 0.4) -> float | None:
    """The clusterizer's fused score: ``0.6·visual + 0.4·title``; title alone without visual."""
    v, t = _f(visual_cos), _f(title_cos)
    if v is None:
        return t
    if t is None:
        return None
    return w_visual * v + w_title * t


def fused_tier(fused: float | None, edges) -> int:
    """Index of the fused-score tier (``None`` → tier 0, the weakest)."""
    if fused is None:
        return 0
    return sum(1 for e in edges if fused >= e)


def gray_tier(has_visual: bool, fused: float | None, edges) -> int:
    """q tier of a gray pair: 0 = without photo on some side (the text judge's own
    ground, H-066); 1.. = with photo, by fused-score tier."""
    if not has_visual:
        return 0
    return 1 + fused_tier(fused, edges)
