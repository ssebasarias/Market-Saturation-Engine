"""Training labels of the pairwise scorer, with the provenance of every label.

Label sources (``LABELS_V1``; every threshold defines a source, D-140):

POSITIVE
  * ``pos_phash``  (a) cross-supplier pairs whose photos match (pHash Hamming <= 2) after the
    flat-background and generic-image filters (``image_duplicates.free_positive_pairs``);
  * ``pos_title``  (b) cross-supplier pairs with identical ``title_core`` and ``visual_cos >= 0.70``;
  * ``pos_judge``  (c) the pair's latest trusted judge verdict (qwen3:8b, pj-v1/pjl-v1/pj-v2)
    is SAME/VARIANT with confidence >= 0.7;
  * ``pos_human``  (d) trusted SAME/VARIANT in ``pair_labels``: HUMAN or CLAUDE, HUMAN wins when a pair
    has both (``labels_common``, D-190/D-191); ``stats['human_label_counts']['by_source']`` splits them.

NEGATIVE
  * ``neg_same_cat`` (a) same-supplier pairs with different ``title_core`` and disjoint Dropi
    categories (``raw_data->'categories'`` without generic ones: the similarity study's T4/T7 "CAT"),
    at most ``same_cat_cap_per_supplier`` per supplier and never with the same photo (pHash <= 4
    or visual >= 0.97: a template picture or a re-publication, research 01 §6);
  * ``neg_clear``    (b) cross-supplier pairs with ``visual_cos < 0.60`` and ``title_cos_minilm < 0.50``,
    capped at ``clear_neg_cap_ratio`` x (number of positives) so they cannot dominate;
  * ``neg_judge``    (c) latest pj-v2 verdict DIFFERENT_MODEL with confidence >= 0.8 and a concrete
    conflict (the D-015 veto);
  * ``neg_human``    (d) trusted DIFFERENT (HUMAN > CLAUDE, as ``pos_human``).

A pair with a positive AND a negative source is dropped (counted as a conflict) unless a trusted
(human or Claude) label decides it. Only pairs present in ``candidate_pairs`` are labelled: the scorer only ever
sees those, and their features come from the same build.

Anti-leakage (E2 scheme of the similarity study, D-141): the features that are a deterministic
function of the signal defining a positive are masked (NaN) for that row — the title group for
``pos_title``, the pHash group for ``pos_phash`` (``features.TITLE_GROUP`` / ``PHASH_GROUP``).
``apply_masking(mode="balanced")`` also masks the same groups on a random share of the other
rows at the same rate (per ``has_visual`` stratum), so that "the title is missing" is not itself
a marker of a positive (H-161).
"""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable, Mapping

import numpy as np
import pandas as pd

from .config import LABELS_V1
from .features import PHASH_GROUP, TITLE_GROUP, ProductTable

POS_PHASH, POS_TITLE, POS_JUDGE, POS_HUMAN = "pos_phash", "pos_title", "pos_judge", "pos_human"
NEG_SAME_CAT, NEG_CLEAR, NEG_JUDGE, NEG_HUMAN = "neg_same_cat", "neg_clear", "neg_judge", "neg_human"
POS_SOURCES = (POS_HUMAN, POS_JUDGE, POS_PHASH, POS_TITLE)  # priority order for the primary source
NEG_SOURCES = (NEG_HUMAN, NEG_JUDGE, NEG_SAME_CAT, NEG_CLEAR)
ALL_SOURCES = POS_SOURCES + NEG_SOURCES

_KEY = np.int64(1 << 32)


def pair_keys(pid_a, pid_b) -> np.ndarray:
    a = np.asarray(pid_a, dtype=np.int64)
    b = np.asarray(pid_b, dtype=np.int64)
    return np.minimum(a, b) * _KEY + np.maximum(a, b)


@dataclass
class LabelSet:
    """Labelled rows. ``frame`` columns: ``pair_idx`` (row of the pair frame), ``pid_a``, ``pid_b``,
    ``y``, ``source`` (primary), ``sources`` ("+"-joined), ``mask_title``, ``mask_phash``,
    ``same_supplier``, ``has_visual``."""

    frame: pd.DataFrame
    stats: dict = field(default_factory=dict)

    def __len__(self) -> int:
        return len(self.frame)


# =============================================================================
# Pure pieces
# =============================================================================
def disjoint_categories(products: ProductTable, pid_a: np.ndarray, pid_b: np.ndarray,
                        generic: Iterable[str]) -> np.ndarray:
    """True when both products have >= 1 non-generic category and share none."""
    gen = frozenset(generic)
    ra, rb = products.rows(pid_a), products.rows(pid_b)
    out = np.zeros(len(ra), dtype=bool)
    for k, (i, j) in enumerate(zip(ra.tolist(), rb.tolist())):
        if i < 0 or j < 0:
            continue
        ci = products.categories[i] - gen
        cj = products.categories[j] - gen
        out[k] = bool(ci) and bool(cj) and not (ci & cj)
    return out


def latest_judge_verdicts(judgments: Iterable[Mapping], cfg: Mapping = LABELS_V1) -> dict[int, dict]:
    """Latest trusted verdict per pair key: highest prompt generation, then newest.

    ``judgments`` rows: pid_a, pid_b, model, prompt_version, relation, confidence, conflict
    (pj-v2 ``evidence.conflicto``; None when the prompt did not ask for it), created_ts.
    """
    models = set(cfg["judge_models"])
    prompts = set(cfg["judge_pos_prompts"]) | set(cfg["judge_neg_prompts"])
    rank = cfg.get("judge_prompt_rank", {})
    best: dict[int, tuple] = {}
    for r in judgments:
        if r.get("model") not in models or r.get("prompt_version") not in prompts:
            continue
        a, b = int(r["pid_a"]), int(r["pid_b"])
        if a == b:
            continue
        key = int(pair_keys([a], [b])[0])
        order = (rank.get(r["prompt_version"], 0), float(r.get("created_ts") or 0.0))
        if key not in best or order > best[key][0]:
            best[key] = (order, r)
    return {k: v[1] for k, v in best.items()}


def judge_label(v: Mapping, cfg: Mapping = LABELS_V1) -> int | None:
    """1 / 0 / None for one verdict under the label rules (c)."""
    rel = str(v.get("relation") or "").upper()
    conf = float(v.get("confidence") or 0.0)
    pv = v.get("prompt_version")
    if pv in cfg["judge_pos_prompts"] and rel in cfg["judge_pos_relations"] and conf >= cfg["judge_pos_min_conf"]:
        return 1
    if pv in cfg["judge_neg_prompts"] and rel in cfg["judge_neg_relations"] and conf >= cfg["judge_neg_min_conf"]:
        conflict = str(v.get("conflict") or "").strip()
        if cfg.get("judge_neg_requires_conflict", True) and not conflict:
            return None
        return 0
    return None


def build_labels(
    pairs: pd.DataFrame,
    products: ProductTable,
    phash_pairs: pd.DataFrame | None = None,
    judgments: Iterable[Mapping] = (),
    human: Mapping[tuple[int, int], str] | None = None,
    cfg: Mapping = LABELS_V1,
    human_sources: Mapping[tuple[int, int], str] | None = None,
) -> LabelSet:
    """Label the pairs of ``pairs`` (a ``features.PAIR_COLUMNS`` frame) from every source.

    ``phash_pairs``: columns ``pid_a``, ``pid_b``, ``hamming`` (cross-supplier photo matches).
    ``human``: {(pid_a, pid_b): "SAME" | "VARIANT" | "DIFFERENT" | "UNSURE"}: the trusted label of each
    pair (HUMAN > CLAUDE, ``load_trusted_labels``). ``human_sources``: {(pid_a, pid_b): "HUMAN" | "CLAUDE"}
    of those labels, only for the counts (default HUMAN).
    """
    n = len(pairs)
    pa = pairs["pid_a"].to_numpy(dtype=np.int64)
    pb = pairs["pid_b"].to_numpy(dtype=np.int64)
    keys = pair_keys(pa, pb)
    order = np.argsort(keys, kind="stable")
    skeys = keys[order]

    def locate(k: np.ndarray) -> np.ndarray:
        """Row in ``pairs`` of each key (-1 when the pair is not a candidate pair)."""
        k = np.asarray(k, dtype=np.int64)
        if not len(skeys) or not len(k):
            return np.full(len(k), -1, dtype=np.int64)
        pos = np.clip(np.searchsorted(skeys, k), 0, len(skeys) - 1)
        return np.where(skeys[pos] == k, order[pos], -1).astype(np.int64)

    same = pairs["same_supplier"].to_numpy(dtype=bool)
    cross = ~same
    vis = pairs["visual_cos"].to_numpy(dtype=np.float64)
    tmini = pairs["title_cos_minilm"].to_numpy(dtype=np.float64)
    tce = pairs["title_core_equal"].to_numpy(dtype=bool)
    src = {s: np.zeros(n, dtype=bool) for s in ALL_SOURCES}
    stats: dict = {"config": dict(cfg), "candidate_pairs": int(n), "cross_supplier_pairs": int(cross.sum())}

    # (a) photo matches
    if phash_pairs is not None and len(phash_pairs):
        ph = phash_pairs[phash_pairs["hamming"] <= cfg["phash_max_hamming"]]
        rows = locate(pair_keys(ph["pid_a"], ph["pid_b"]))
        found = rows >= 0
        stats["phash_pairs_total"] = int(len(ph))
        stats["phash_pairs_not_in_candidates"] = int((~found).sum())
        r = rows[found]
        stats["phash_pairs_same_supplier_in_candidates"] = int(same[r].sum())
        src[POS_PHASH][r[cross[r]]] = True
    else:
        stats["phash_pairs_total"] = 0

    # (b) identical title_core + visual
    with np.errstate(invalid="ignore"):
        src[POS_TITLE] = cross & tce & (np.nan_to_num(vis, nan=-1.0) >= cfg["title_core_visual_min"])
    stats["title_core_cross_pairs"] = int((cross & tce).sum())
    stats["title_core_cross_without_visual"] = int((cross & tce & ~np.isfinite(vis)).sum())

    # (c) judge
    verdicts = latest_judge_verdicts(judgments, cfg)
    jc = Counter()
    for key, v in verdicts.items():
        lab = judge_label(v, cfg)
        row = int(locate(np.array([key]))[0])
        tag = "pos" if lab == 1 else "neg" if lab == 0 else "none"
        if row < 0:
            jc[f"{tag}_not_in_candidates"] += 1
            continue
        if not cross[row]:
            jc[f"{tag}_same_supplier_skipped"] += 1
            continue
        jc[tag] += 1
        if lab == 1:
            src[POS_JUDGE][row] = True
        elif lab == 0:
            src[NEG_JUDGE][row] = True
    stats["judge_pairs_with_verdict"] = len(verdicts)
    stats["judge_label_counts"] = dict(jc)

    # (d) human
    human_y = np.full(n, -1, dtype=np.int8)
    hc = Counter()
    by_src: dict[str, Counter] = {}
    src_of = {((a, b) if a < b else (b, a)): s for (a, b), s in (human_sources or {}).items()}
    for (a, b), lab in (human or {}).items():
        lab = str(lab).upper()
        row = int(locate(pair_keys([a], [b]))[0])
        if row < 0:
            hc["not_in_candidates"] += 1
            continue
        who = by_src.setdefault(src_of.get((a, b) if a < b else (b, a), "HUMAN"), Counter())
        if lab in ("SAME", "VARIANT") and cross[row]:
            src[POS_HUMAN][row] = True
            human_y[row] = 1
            who["pos"] += 1
        elif lab == "DIFFERENT":
            src[NEG_HUMAN][row] = True
            human_y[row] = 0
            who["neg"] += 1
        else:
            hc[f"ignored_{lab.lower()}"] += 1
    stats["human_label_counts"] = {"pos": int(src[POS_HUMAN].sum()), "neg": int(src[NEG_HUMAN].sum()), **hc,
                                   "by_source": {k: {"pos": v["pos"], "neg": v["neg"]}
                                                 for k, v in sorted(by_src.items())}}

    # NEGATIVE (a): same supplier, different title_core, disjoint categories
    cand = np.flatnonzero(same & ~tce)
    disj = disjoint_categories(products, pa[cand], pb[cand], cfg["generic_categories"])
    pool = cand[disj]
    stats["same_supplier_pairs"] = int(same.sum())
    stats["same_supplier_diff_title_core"] = int(len(cand))
    stats["same_cat_disjoint"] = int(len(pool))
    ph = pairs["phash_min_hamming"].to_numpy(dtype=np.float64)[pool]
    same_photo = (np.nan_to_num(ph, nan=99.0) <= cfg.get("same_cat_exclude_phash_max", -1)) | (
        np.nan_to_num(vis[pool], nan=-1.0) >= cfg.get("same_cat_exclude_visual_min", 2.0))
    stats["same_cat_excluded_same_photo"] = int(same_photo.sum())
    pool = pool[~same_photo]
    stats["same_cat_pool"] = int(len(pool))
    cap_sup = cfg.get("same_cat_cap_per_supplier")
    if cap_sup and len(pool):
        rng_s = np.random.default_rng(int(cfg.get("seed", 42)) + 1)
        sup = pairs["supplier_a"].to_numpy(dtype=np.int64)[pool]
        keep = []
        for s_id in np.unique(sup):
            members = pool[sup == s_id]
            if len(members) > cap_sup:
                members = np.sort(rng_s.choice(members, size=int(cap_sup), replace=False))
            keep.append(members)
        pool = np.sort(np.concatenate(keep))
        stats["same_cat_top_suppliers_before_cap"] = {
            int(k): int(v) for k, v in pd.Series(sup).value_counts().head(5).items()}
    stats["same_cat_used"] = int(len(pool))
    stats["same_cat_suppliers"] = int(len(np.unique(pairs["supplier_a"].to_numpy()[pool]))) if len(pool) else 0
    src[NEG_SAME_CAT][pool] = True

    # NEGATIVE (b): clear cross-supplier negatives (capped below)
    with np.errstate(invalid="ignore"):
        clear = cross & np.isfinite(vis) & (vis < cfg["clear_neg_visual_below"]) \
            & np.isfinite(tmini) & (tmini < cfg["clear_neg_title_below"])
    src[NEG_CLEAR] = clear
    stats["clear_negative_pool"] = int(clear.sum())

    pos_any = np.zeros(n, dtype=bool)
    for s in POS_SOURCES:
        pos_any |= src[s]
    neg_any = np.zeros(n, dtype=bool)
    for s in NEG_SOURCES:
        neg_any |= src[s]
    has_human = human_y >= 0
    conflict = pos_any & neg_any & ~has_human
    conflict_combos = Counter()
    for i in np.flatnonzero(conflict):
        conflict_combos["+".join(s for s in ALL_SOURCES if src[s][i])] += 1
    stats["conflicts_dropped"] = int(conflict.sum())
    stats["conflict_combos"] = dict(conflict_combos)

    y = np.full(n, -1, dtype=np.int8)
    y[pos_any & ~neg_any] = 1
    y[neg_any & ~pos_any] = 0
    y[has_human] = human_y[has_human]

    # cap the clear negatives that no other negative source supports
    n_pos = int((y == 1).sum())
    other_neg = src[NEG_SAME_CAT] | src[NEG_JUDGE] | src[NEG_HUMAN]
    only_clear = np.flatnonzero((y == 0) & src[NEG_CLEAR] & ~other_neg)
    cap = int(math.ceil(cfg["clear_neg_cap_ratio"] * n_pos))
    if len(only_clear) > cap:
        rng = np.random.default_rng(int(cfg.get("seed", 42)))
        drop = rng.choice(only_clear, size=len(only_clear) - cap, replace=False)
        y[drop] = -1
    stats["clear_negative_cap"] = cap
    stats["clear_negative_used"] = int(min(len(only_clear), cap))

    idx = np.flatnonzero(y >= 0)
    rows_src = {s: src[s][idx] for s in ALL_SOURCES}
    yy = y[idx].astype(np.int8)
    # the sources that support the final label (e.g. a human label hides the others)
    sources, primary = [], []
    for k in range(len(idx)):
        pool = POS_SOURCES if yy[k] == 1 else NEG_SOURCES
        if has_human[idx[k]]:
            pool = (POS_HUMAN,) if yy[k] == 1 else (NEG_HUMAN,)
        present = [s for s in pool if rows_src[s][k]]
        sources.append("+".join(present))
        primary.append(present[0] if present else "")
    sources_arr = np.array(sources, dtype=object)
    frame = pd.DataFrame({
        "pair_idx": idx.astype(np.int64),
        "pid_a": pa[idx],
        "pid_b": pb[idx],
        "y": yy,
        "source": np.array(primary, dtype=object),
        "sources": sources_arr,
        "mask_title": (yy == 1) & np.array([POS_TITLE in s.split("+") for s in sources], dtype=bool),
        "mask_phash": (yy == 1) & np.array([POS_PHASH in s.split("+") for s in sources], dtype=bool),
        "same_supplier": same[idx],
        "has_visual": np.isfinite(vis[idx]),
    })
    stats["n_labels"] = int(len(frame))
    stats["n_pos"] = int((yy == 1).sum())
    stats["n_neg"] = int((yy == 0).sum())
    stats["by_source_any"] = {s: int(sum(s in x.split("+") for x in sources)) for s in ALL_SOURCES}
    stats["by_primary_source"] = dict(Counter(primary))
    stats["by_sources_combo"] = dict(Counter(sources))
    stats["mask_title_rows"] = int(frame["mask_title"].sum())
    stats["mask_phash_rows"] = int(frame["mask_phash"].sum())
    return LabelSet(frame=frame, stats=stats)


def drop_pairs(frame: pd.DataFrame, keys) -> tuple[pd.DataFrame, int]:
    """Label rows whose (pid_a, pid_b) is not in ``keys`` (any order), and how many were dropped. Pure.

    Held-out evaluation (``scripts/calib_scorer_cv.py``): every row of a test pair leaves the training set,
    its trusted label **and** any free label of the same pair (pHash, title_core, judge...)."""
    ks = {(min(int(a), int(b)), max(int(a), int(b))) for a, b in keys}
    if not ks or not len(frame):
        return frame.reset_index(drop=True), 0
    drop = np.array([(min(int(a), int(b)), max(int(a), int(b))) in ks
                     for a, b in zip(frame["pid_a"], frame["pid_b"])], dtype=bool)
    return frame[~drop].reset_index(drop=True), int(drop.sum())


def apply_masking(X: pd.DataFrame, labels: pd.DataFrame, mode: str = "balanced", seed: int = 42,
                  title_group: Iterable[str] = TITLE_GROUP,
                  phash_group: Iterable[str] = PHASH_GROUP) -> tuple[pd.DataFrame, dict]:
    """Copy of ``X`` (rows aligned with ``labels``) with the anti-leakage masks applied.

    * ``none``: unchanged;
    * ``naive``: NaN in the title group of ``mask_title`` rows and in the pHash group of
      ``mask_phash`` rows (positives only);
    * ``balanced``: naive + every NEGATIVE row receives a mask *pattern* (none / title / pHash /
      both) drawn without replacement from the patterns of the positives of its ``has_visual``
      stratum, so that P(pattern | y, has_visual) does not depend on y. Balancing the two groups
      one at a time is not enough: positives are almost never unmasked (only the judge's), so
      "nothing masked" would still mean "negative" (H-161).
    """
    if mode not in ("none", "naive", "balanced"):
        raise ValueError(f"unknown masking mode {mode!r}")
    out = X.copy()
    info: dict = {"mode": mode}
    if mode == "none":
        return out, info
    y = labels["y"].to_numpy()
    strata = labels["has_visual"].to_numpy(dtype=bool)
    mt = labels["mask_title"].to_numpy(dtype=bool).copy()
    mp = labels["mask_phash"].to_numpy(dtype=bool).copy()
    if mode == "balanced":
        rng = np.random.default_rng(seed)
        extra = 0
        for s in (False, True):
            pos = np.flatnonzero((y == 1) & (strata == s))
            neg = np.flatnonzero((y == 0) & (strata == s))
            if not len(pos) or not len(neg):
                continue
            pattern = mt[pos].astype(np.int64) + 2 * mp[pos].astype(np.int64)  # 0 none, 1 title, 2 phash, 3 both
            share = np.bincount(pattern, minlength=4) / len(pos)
            counts = np.floor(share * len(neg)).astype(np.int64)
            rest = len(neg) - counts.sum()  # largest remainders
            if rest > 0:
                frac = share * len(neg) - counts
                counts[np.argsort(-frac, kind="stable")[:rest]] += 1
            assigned = np.repeat(np.arange(4), counts)
            rng.shuffle(assigned)
            mt[neg] = (assigned & 1) > 0
            mp[neg] = (assigned & 2) > 0
            extra += int((assigned > 0).sum())
        info["negatives_masked"] = extra
    for name, m, group in (("title", mt, tuple(title_group)), ("phash", mp, tuple(phash_group))):
        cols = [c for c in group if c in out.columns]
        if cols and m.any():
            out.loc[out.index[m], cols] = np.nan
        info[f"{name}_rows_masked"] = int(m.sum())
        info[f"{name}_rate_pos"] = float(m[y == 1].mean()) if (y == 1).any() else 0.0
        info[f"{name}_rate_neg"] = float(m[y == 0].mean()) if (y == 0).any() else 0.0
    patt = mt.astype(int) + 2 * mp.astype(int)
    for c, cname in ((1, "pos"), (0, "neg")):
        if (y == c).any():
            info[f"pattern_share_{cname}"] = {
                k: float((patt[y == c] == v).mean()) for k, v in (("none", 0), ("title", 1), ("phash", 2), ("both", 3))}
    return out, info


# =============================================================================
# Database loaders (read-only)
# =============================================================================
def load_phash_pairs(max_hamming: int = 2) -> pd.DataFrame:
    """Cross-supplier photo matches after the generic-image filter (``free_positive_pairs``)."""
    from saturation_engine.services.image_duplicates import free_positive_pairs

    hits = free_positive_pairs(max_hamming=max_hamming)
    return pd.DataFrame({
        "pid_a": np.array([h.product_a for h in hits], dtype=np.int64),
        "pid_b": np.array([h.product_b for h in hits], dtype=np.int64),
        "hamming": np.array([h.hamming for h in hits], dtype=np.int64),
    })


def load_judgments() -> list[dict]:
    """Every ``pair_judgments`` row with the pj-v2 conflict text (None for prompts without it)."""
    from .features import table_exists

    if not table_exists("pair_judgments"):
        return []
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(
            "SELECT pid_a, pid_b, model, prompt_version, mode, relation, confidence, "
            "evidence->>'conflicto', EXTRACT(EPOCH FROM created_at) FROM pair_judgments"
        )
        rows = cur.fetchall()
    return [
        {"pid_a": r[0], "pid_b": r[1], "model": r[2], "prompt_version": r[3], "mode": r[4], "relation": r[5],
         "confidence": r[6], "conflict": r[7], "created_ts": float(r[8] or 0.0)}
        for r in rows
    ]


def load_human_labels() -> dict[tuple[int, int], str]:
    """Trusted label per pair (HUMAN > CLAUDE): same loader as the clusterizer."""
    from saturation_engine.services.clustering_v2.data import load_human_labels as _load

    return _load()


def load_trusted_labels() -> dict[tuple[int, int], tuple[str, str]]:
    """``{(a, b): (label, source)}`` with HUMAN > CLAUDE (``labels_common``, D-190/D-191)."""
    from saturation_engine.services.labels_common import load_trusted_labels as _load

    return _load()
