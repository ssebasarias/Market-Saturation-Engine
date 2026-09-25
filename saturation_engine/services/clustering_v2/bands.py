"""Pair scoring and acceptance bands (plan-v2 phase 3, step 1).

Every candidate pair gets a fused score and one of four bands:

* ``ACCEPT`` – D-041 auto-accept rules (with D-109: pHash needs visual >= 0.783),
  the D-040 no-visual text path, a trusted (HUMAN or CLAUDE, D-190) SAME/VARIANT label or a
  judge SAME/VARIANT;
* ``REJECT`` – low signals, a x4 price gap (unless ``title_core`` is equal), a trusted
  DIFFERENT label or a judge DIFFERENT / DIFFERENT_MODEL (the last two are *vetoes*);
* ``GRAY``   – everything else (goes to the judge by priority). What is still GRAY after
  the judge and the human labels is decided by the calibrated pair scorer when it is
  sure (``apply_scorer``, D-145/D-147: ``SCORER_ACCEPT`` / ``SCORER_REJECT``, no veto);
* ``SAME_SUPPLIER`` – both listings from the same supplier: never a competitor match,
  kept as a soft edge so variants can be co-clustered.

Everything is vectorised over numpy arrays so the 746,806 pairs of ``rv2.1`` are
classified in well under a second. Thresholds live in ``config.BANDS_V1``.
"""

from __future__ import annotations

import re
import unicodedata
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
J_SCORER = "SCORER"  # GRAY pair accepted by the calibrated pair scorer (D-145/D-147)

# what decided the final band of a pair (pair_decisions.band_source; None = still GRAY)
SRC_RULES, SRC_HUMAN, SRC_JUDGE, SRC_SCORER = "RULES", "HUMAN", "JUDGE", "SCORER"
#: ``band_source`` of a pair decided by a CLAUDE label (``pair_labels.source = 'CLAUDE'``). The label acts
#: exactly like a human one (reason ``HUMAN_*``, join method ``HUMAN``, veto); only the provenance
#: column says who decided it (D-190).
SRC_CLAUDE = "CLAUDE"
R_SCORER_ACCEPT, R_SCORER_REJECT = "SCORER_ACCEPT", "SCORER_REJECT"
#: bands-v2: same-supplier pair whose raw titles name different models: SAME_SUPPLIER band with weight 0, so it
#: is neither a soft edge nor a variant link (D-063 attached every "Reloj Naviforce Original NFxxxx Analogo" of
#: one supplier to the cluster of another model, H-245)
R_SS_MODEL_CODE = "SAME_SUPPLIER_MODEL_CODE"
SCORER_REASONS = frozenset({R_SCORER_ACCEPT, R_SCORER_REJECT})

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
    # --- catalog context of the pair (``attach_context``); only ``bands-v2`` reads it (D-210) ----------
    title_core_freq: np.ndarray = None  # int64: active listings sharing the title_core (max of both; -1 unknown)
    both_have_image: np.ndarray = None  # int8: 1 both have an image URL, 0 one lacks it, -1 unknown
    model_conflict: np.ndarray = None  # bool: both raw titles carry model codes and they share none

    def __post_init__(self):
        n = len(self.pid_a)
        if self.source is None:
            self.source = np.full(n, "cp", dtype=object)
        if self.price_lo is None:
            self.price_lo = np.full(n, np.nan)
        if self.title_core_freq is None:
            self.title_core_freq = np.full(n, -1, dtype=np.int64)
        if self.both_have_image is None:
            self.both_have_image = np.full(n, -1, dtype=np.int8)
        if self.model_conflict is None:
            self.model_conflict = np.zeros(n, dtype=bool)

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
            title_core_freq=i("title_core_freq"),
            both_have_image=np.array([-1 if r.get("both_have_image") is None else int(bool(r["both_have_image"]))
                                      for r in rows], dtype=np.int8),
            model_conflict=np.array([bool(r.get("model_conflict", False)) for r in rows], dtype=bool),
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
# Catalog context of a pair (bands-v2, D-210)
# =============================================================================
_CODE_JOIN = re.compile(r"(?<=[a-z])[-_](?=\d)|(?<=\d)[-_](?=[a-z])")
_CODE_TOKEN = re.compile(r"[a-z0-9]+")
#: tokens with letters and digits that are a quantity, a unit, a pack or an ordinal, not a model:
#: 30ml, 450g, 12v, 4k, 1080p, 64gb, x3, x100, 2x, 1ra, 2da, 3en1...
_NOT_A_CODE = re.compile(
    r"^(?:x?\d+(?:ml|l|lt|lts|g|gr|grs|kg|mg|cm|mm|m|mt|mts|w|v|mah|ah|a|gb|tb|mb|oz|hz|khz|k|p|x|u|und|unds|uds"
    r"|un|pcs|pc|pz|pzs|piezas|pulg|in|da|do|ra|ro|er|ta|to|va|vo|na|no|mo|ma|s|h|d)|x\d+|\d+x\d*|\d*(?:en|in)\d+)$"
)


def model_codes(title: str | None) -> frozenset[str]:
    """Model references of a raw title: tokens with letters and digits that are not a quantity, a unit, a
    pack or an ordinal ("NF9250", "T-500" -> {"nf9250", "t500"}; "30ml", "x3", "4K" are not). Pure.

    ``title_core`` / ``title_clean`` drop these codes (H-240: "Reloj Naviforce Original Nf9250 Analogo" and
    "... Nf8070 ..." share the title_core "reloj naviforce original analogo"), so they are read from the
    raw title.
    """
    t = unicodedata.normalize("NFKD", (title or "").lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = _CODE_JOIN.sub("", t)
    out = set()
    for w in _CODE_TOKEN.findall(t):
        if len(w) < 2 or w.isdigit() or w.isalpha() or _NOT_A_CODE.match(w):
            continue
        out.add(w)
    return frozenset(out)


def codes_conflict(a: frozenset, b: frozenset) -> bool:
    """Both titles name a model and no model is shared (T500 vs T800). Pure."""
    return bool(a) and bool(b) and not (a & b)


def attach_context(pt: PairTable, pids: np.ndarray, titles: np.ndarray, title_cores: np.ndarray,
                   has_image_url: np.ndarray) -> PairTable:
    """Fill ``title_core_freq``, ``both_have_image`` and ``model_conflict`` of ``pt`` in place from the
    catalog columns (``pids`` sorted; ``titles`` raw; ``title_cores``; ``has_image_url``). Pure.

    ``title_core_freq`` = number of catalog listings with the pair's ``title_core`` (the larger of the two
    sides; 0 when the core is empty). A pair whose product is not in the catalog keeps -1 / unknown.
    """
    pids = np.asarray(pids, dtype=np.int64)
    n = len(pt)
    if not n:
        return pt
    cores = np.asarray(title_cores, dtype=object)
    freq = np.zeros(len(pids), dtype=np.int64)
    nonempty = np.array([bool(c) for c in cores], dtype=bool)
    if nonempty.any():
        uniq, inv, counts = np.unique(cores[nonempty].astype(str), return_inverse=True, return_counts=True)
        freq[nonempty] = counts[inv]

    def node(ids):
        ids = np.asarray(ids, dtype=np.int64)
        if not len(pids):
            return np.full(len(ids), -1, dtype=np.int64)
        pos = np.clip(np.searchsorted(pids, ids), 0, len(pids) - 1)
        return np.where(pids[pos] == ids, pos, -1)

    na, nb = node(pt.pid_a), node(pt.pid_b)
    known = (na >= 0) & (nb >= 0)
    ca, cb = np.clip(na, 0, None), np.clip(nb, 0, None)
    fq = np.maximum(freq[ca], freq[cb]) if len(pids) else np.zeros(n, dtype=np.int64)
    pt.title_core_freq = np.where(known, fq, -1).astype(np.int64)
    img = np.asarray(has_image_url, dtype=bool)
    both = (img[ca] & img[cb]) if len(pids) else np.zeros(n, dtype=bool)
    pt.both_have_image = np.where(known, both.astype(np.int8), -1).astype(np.int8)
    code_cache: dict[int, frozenset] = {}
    titles = np.asarray(titles, dtype=object)

    def codes(k: int) -> frozenset:
        if k not in code_cache:
            code_cache[k] = model_codes(titles[k])
        return code_cache[k]

    conflict = np.zeros(n, dtype=bool)
    for r in np.flatnonzero(known):
        conflict[r] = codes_conflict(codes(int(na[r])), codes(int(nb[r])))
    pt.model_conflict = conflict
    return pt


def attach_catalog_context(pt: PairTable, catalog) -> PairTable:
    """``attach_context`` with a ``clustering_v2.data.Catalog``."""
    return attach_context(pt, catalog.pids, catalog.title, catalog.title_core, catalog.has_image_url)


#: bands keys that read the catalog context of a pair (``attach_context``)
CONTEXT_KEYS = ("title_exact_max_core_freq", "model_code_guard", "text_only_requires_missing_image",
                "title_exact_no_visual_requires_missing_image")


def needs_context(cfg: Mapping) -> bool:
    """True when the bands config uses the catalog context of a pair (bands-v2)."""
    return any(cfg.get(k) not in (None, False) for k in CONTEXT_KEYS)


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
    band_source: np.ndarray = None  # object: RULES | HUMAN | CLAUDE | JUDGE | SCORER; None = GRAY (undecided)
    p_same: np.ndarray = None  # float64: calibrated P(same product) of pair_scores (NaN = no score)
    scorer_version: np.ndarray = None  # object: pair_scores.model_version of p_same (None = no score)
    cfg: dict = field(default_factory=dict)

    def __post_init__(self):
        n = len(self.band)
        for name in ("judge_priority", "judge_relation", "judge_relation_raw", "judge_model", "judge_mode",
                     "judge_cached", "judge_prompt_version", "scorer_version"):
            if getattr(self, name) is None:
                setattr(self, name, np.full(n, None, dtype=object))
        if self.band_source is None:
            self.band_source = np.full(n, None, dtype=object)
            self.band_source[np.asarray(self.band) != GRAY] = SRC_RULES
        for name in ("judge_confidence", "p_same"):
            if getattr(self, name) is None:
                setattr(self, name, np.full(n, np.nan))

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
                   human_labels: Mapping[tuple[int, int], str] | None = None,
                   label_sources: Mapping[tuple[int, int], str] | None = None) -> Decisions:
    """Bands of every pair. ``human_labels``: trusted labels (HUMAN > CLAUDE, ``data.load_human_labels``);
    ``label_sources``: ``{pair: source}`` of those labels, only for ``band_source`` (default HUMAN)."""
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

    # bands-v2 guards (D-210; all off in bands-v1): a generic title_core, disjoint model codes, a text-only
    # match while both photos exist but are not embedded yet, and the VISUAL_TITLE rule switched off
    g = _guards(pt, cfg, tce, v)
    # 1) same supplier: variants / calibration pairs, never a competitor match. bands-v2: two listings of one
    #    supplier with disjoint model codes are not variants of each other (no edge, no variant attach, H-245)
    if cfg.get("same_supplier_model_code_guard"):
        assign(same & g["code"], SAME_SUPPLIER, R_SS_MODEL_CODE)
    assign(same, SAME_SUPPLIER, "SAME_SUPPLIER")
    # 2) price gap (x4) unless the cleaned titles are identical; placeholder prices
    #    (< price_floor COP, e.g. $1 or $46) say nothing about the product (H-038)
    placeholder = _lt(pt.price_lo, cfg.get("price_floor", 0.0))
    assign(_lt(pt.price_ratio, cfg["price_ratio_min"]) & ~tce & ~placeholder, REJECT, "PRICE_GAP")
    # 3) accept rules (most explainable evidence first for the join method)
    band_lo = _ge(v, cfg["gray_visual_min"])
    title_ok = _ge(t, cfg["title_accept"])
    jac_ok = _ge(jac, cfg["jaccard_accept"])
    text_ok = _ge(t, cfg["text_only_title_accept"]) | _ge(jac, cfg["text_only_jaccard_accept"])
    te_visual = tce & _ge(v, cfg["title_exact_visual_min"])
    assign(te_visual & ~g["code"] & ~(g["generic"] & ~g["generic_visual_ok"]), ACCEPT, "TITLE_EXACT", J_TITLE)
    phash_ok = ~np.isnan(pt.phash_min_hamming) & (np.nan_to_num(pt.phash_min_hamming, nan=99) <= cfg["phash_accept_max"])
    assign(phash_ok & _ge(v, cfg["phash_visual_min"]), ACCEPT, "PHASH", J_PHASH)
    assign(_ge(v, cfg["visual_accept"]), ACCEPT, "VISUAL_HIGH", J_AUTO)
    vt_band = _ge(v, cfg.get("visual_title_visual_min", cfg["gray_visual_min"]))
    vt_title = _ge(t, cfg.get("visual_title_title_min", cfg["title_accept"]))
    vt_on = bool(cfg.get("visual_title_enabled", True))
    if vt_on:
        assign(vt_band & vt_title & ~g["code"], ACCEPT, "VISUAL_TITLE", J_AUTO)
    # bands-v2: a pair with equal title_core has token Jaccard 1 by construction, so VISUAL_JACCARD would
    # re-accept it below the TITLE_EXACT visual floor and past the generic-title guard
    vj_skip = tce if cfg.get("visual_jaccard_excludes_title_core_equal") else np.zeros(n, dtype=bool)
    assign(band_lo & jac_ok & ~g["code"] & ~vj_skip, ACCEPT, "VISUAL_JACCARD", J_AUTO)
    te_text = no_visual & tce & text_ok
    assign(te_text & ~g["code"] & ~g["generic"] & ~g["te_pending"], ACCEPT, "TITLE_EXACT", J_TITLE)
    assign(no_visual & text_ok & ~g["code"] & ~g["generic"] & ~g["pending"], ACCEPT, "TEXT_ONLY", J_AUTO)
    # 3b) what bands-v1 would have accepted and a bands-v2 guard stopped stays GRAY (never REJECT), with a
    #     reason that names the guard
    v1_text_accept = te_visual | (band_lo & (title_ok | jac_ok)) | (no_visual & text_ok)
    assign(g["code"] & v1_text_accept, GRAY, "GRAY_MODEL_CODE")
    assign(g["generic"] & (te_visual | te_text | (band_lo & jac_ok)), GRAY, "GRAY_GENERIC_TITLE")
    if cfg.get("visual_jaccard_excludes_title_core_equal"):
        # equal title_core with visual in [title_exact_visual_min of v1, of v2): bands-v1 accepted it
        assign(tce & _ge(v, BANDS_V1["title_exact_visual_min"]), GRAY, "GRAY_TITLE_LOW_VISUAL")
    assign((g["pending"] | g["te_pending"]) & no_visual & text_ok, GRAY, "GRAY_TEXT_IMAGE_PENDING")
    if not vt_on:
        assign(band_lo & title_ok, GRAY, "GRAY_VISUAL_TITLE")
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
        _apply_human(d, pt, human_labels, label_sources)
        d.band_initial = _initial_from_signals(d, pt, human_labels)
    recompute_weights(d)
    return d


def _guards(pt: PairTable, cfg: Mapping, tce: np.ndarray, v: np.ndarray) -> dict[str, np.ndarray]:
    """Masks of the bands-v2 guards (all False when the config does not ask for them, i.e. bands-v1).

    * ``generic``: equal ``title_core`` shared by more than ``title_exact_max_core_freq`` catalog listings
      (a template title such as "reloj naviforce original analogo", 19 listings, H-240); TITLE_EXACT then
      needs ``visual >= title_exact_generic_visual_min`` (``generic_visual_ok``) and never applies without
      visual, TEXT_ONLY neither;
    * ``code``: both raw titles carry model codes and share none (``model_code_guard``): no text-based
      ACCEPT rule applies (TITLE_EXACT, VISUAL_TITLE, VISUAL_JACCARD, TEXT_ONLY);
    * ``pending``: no visual cosine although both products have an image URL
      (``text_only_requires_missing_image``): the photos exist but are not embedded, so TEXT_ONLY waits
      (GRAY); ``te_pending`` is the same for the text-only TITLE_EXACT
      (``title_exact_no_visual_requires_missing_image``).
    """
    n = len(pt)
    z = np.zeros(n, dtype=bool)
    if needs_context(cfg) and n and (np.asarray(pt.title_core_freq) < 0).all()             and (np.asarray(pt.both_have_image) < 0).all():
        raise ValueError(f"bands {cfg.get('version')!r} need the catalog context of the pairs: "
                         "call bands.attach_catalog_context(pairs, catalog) first")
    out = {"generic": z, "generic_visual_ok": z, "code": z, "pending": z, "te_pending": z}
    max_freq = cfg.get("title_exact_max_core_freq")
    if max_freq is not None:
        out["generic"] = tce & (np.asarray(pt.title_core_freq) > int(max_freq))
        out["generic_visual_ok"] = _ge(v, float(cfg.get("title_exact_generic_visual_min", 2.0)))
    if cfg.get("model_code_guard"):
        out["code"] = np.asarray(pt.model_conflict, dtype=bool).copy()
    pending = np.asarray(pt.both_have_image) == 1
    if cfg.get("text_only_requires_missing_image"):
        out["pending"] = pending
    if cfg.get("title_exact_no_visual_requires_missing_image"):
        out["te_pending"] = pending
    return out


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


def _apply_human(d: Decisions, pt: PairTable, labels: Mapping[tuple[int, int], str],
                 sources: Mapping[tuple[int, int], str] | None = None) -> None:
    idx = pt.index()
    src_of = {((a, b) if a < b else (b, a)): s for (a, b), s in (sources or {}).items()}
    for key, lab in _canon(labels).items():
        k = idx.get(key)
        if k is None:
            continue
        src = SRC_CLAUDE if src_of.get(key) == SRC_CLAUDE else SRC_HUMAN
        if lab in HUMAN_DIFFERENT_LABELS:
            d.band[k], d.reason[k], d.join_method[k], d.veto[k] = REJECT, "HUMAN_DIFFERENT", None, True
            d.band_source[k] = src
        elif lab in HUMAN_SAME_LABELS:
            if d.same_supplier[k]:
                d.band[k], d.reason[k], d.join_method[k] = SAME_SUPPLIER, "HUMAN_VARIANT", None
            else:
                d.band[k], d.reason[k], d.join_method[k] = ACCEPT, "HUMAN_SAME", J_HUMAN
            d.band_source[k] = src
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
    w[ss & (d.reason == R_SS_MODEL_CODE)] = 0.0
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
            d.band_source[k] = SRC_JUDGE
            changes["accept"] += 1
        elif band == REJECT:
            d.join_method[k] = None
            d.band_source[k] = SRC_JUDGE
            changes["reject"] += 1
        else:
            changes[reason.lower().replace("judge_", "")] += 1
    recompute_weights(d)
    return changes


def scorer_band(p_same, accept_at: float, reject_below: float) -> np.ndarray:
    """Band the calibrated scorer alone gives: ACCEPT if ``p >= accept_at``, REJECT if
    ``p < reject_below``, GRAY in between and None without a score (NaN)."""
    p = np.asarray(p_same, dtype=np.float64)
    out = np.full(len(p), None, dtype=object)
    has = ~np.isnan(p)
    out[has] = GRAY
    out[has & (np.nan_to_num(p, nan=-1.0) >= accept_at)] = ACCEPT
    out[has & (np.nan_to_num(p, nan=2.0) < reject_below)] = REJECT
    return out


def apply_scorer(d: Decisions, p_same, cfg: Mapping) -> Counter:
    """Fold the calibrated P(same product) of ``pair_scores`` into the decisions (D-145/D-147).

    ``p_same`` is recorded for every pair that has a score, but only the cross-supplier pairs
    that are still GRAY after the rules, the human labels and the judge change band (those keep
    precedence): ``p >= cfg["accept"]`` -> ACCEPT (``SCORER_ACCEPT``, ``join_method = SCORER``,
    weight ``max(fused, accept_weight_floor["SCORER"])``); ``p < cfg["reject"]`` -> REJECT
    (``SCORER_REJECT``) **without veto**; the rest stays GRAY. ``band_initial`` is not touched
    (it keeps the band of the signals), so a build can still be audited against the rules.
    """
    p = np.asarray(p_same, dtype=np.float64)
    if len(p) != len(d):
        raise ValueError(f"p_same has {len(p)} values for {len(d)} pairs")
    accept_at, reject_below = float(cfg["accept"]), float(cfg["reject"])
    if not reject_below < accept_at:
        raise ValueError(f"scorer bands need reject < accept (got {reject_below} / {accept_at})")
    has = ~np.isnan(p)
    d.p_same = p.copy()
    d.scorer_version = np.full(len(p), None, dtype=object)
    d.scorer_version[has] = cfg.get("model_version")
    gray = (d.band == GRAY) & ~d.same_supplier
    sb = scorer_band(p, accept_at, reject_below)
    acc = gray & (sb == ACCEPT)
    rej = gray & (sb == REJECT)
    d.band[acc], d.reason[acc], d.join_method[acc], d.band_source[acc] = ACCEPT, R_SCORER_ACCEPT, J_SCORER, SRC_SCORER
    d.band[rej], d.reason[rej], d.band_source[rej] = REJECT, R_SCORER_REJECT, SRC_SCORER
    d.join_method[rej] = None
    recompute_weights(d)  # SCORER_REJECT is not in veto_reasons: no cannot-link
    return Counter({
        "gray_before": int(gray.sum()),
        "gray_with_score": int((gray & has).sum()),
        "accept": int(acc.sum()),
        "reject": int(rej.sum()),
        "gray_after": int((gray & ~acc & ~rej).sum()),
        "gray_without_score": int((gray & ~has).sum()),
    })


def band_counts(d: Decisions) -> dict:
    cross = ~d.same_supplier
    return {
        "band": dict(Counter(d.band.tolist())),
        "cross_supplier_band": dict(Counter(d.band[cross].tolist())),
        "reason": dict(Counter(d.reason.tolist())),
        "band_initial": dict(Counter(d.band_initial.tolist())),
        "band_source_cross_supplier": {("NONE" if k is None else str(k)): v
                                       for k, v in Counter(d.band_source[cross].tolist()).items()},
        "n_pairs": int(len(d)),
        "n_cross_supplier": int(cross.sum()),
        "n_veto": int(d.veto.sum()),
        "n_with_p_same": int((~np.isnan(d.p_same)).sum()),
    }


def iter_edges(d: Decisions, pt: PairTable, bands: Iterable[str] = (ACCEPT, SAME_SUPPLIER)):
    """(pid_a, pid_b, weight) arrays of the pairs that are graph edges."""
    m = np.isin(d.band, list(bands)) & (d.weight > 0)
    return pt.pid_a[m], pt.pid_b[m], d.weight[m]
