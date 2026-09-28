"""Exact sparse average-linkage (UPGMA) with vetoes — never connected components.

The similarity between two clusters is the *average* of the edge weights over
all member pairs, a missing edge counting as 0 (research 02 §1.2, Shopify's
sparse UPGMA; similarity study T12). Two clusters merge while that average is
>= ``cut``. Because a single strong edge is diluted by the missing ones, chains
A-B-C never collapse into one cluster (the failure of connected components, H-046).

Implementation: a max-heap over cluster pairs that share at least one edge,
with lazy invalidation through per-cluster version counters. Each cluster keeps
``{neighbour: sum of edge weights}``; merging A and B sums their neighbour maps,
so the average link to any X is ``(S_AX + S_BX) / ((|A|+|B|)·|X|)`` — exact UPGMA
on the sparse graph (verified against scipy's dense ``linkage(method="average")``
in the tests). Vetoes are counted the same way: a merged cluster that would
contain a vetoed pair is never formed.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from typing import Callable, Sequence

import numpy as np

EPS = 1e-12


@dataclass
class LinkageResult:
    labels: np.ndarray  # int64 per node, contiguous, ordered by the first node of each cluster
    merges: list = field(default_factory=list)  # (first node A, first node B, link, merged size)
    n_veto_blocked: int = 0
    n_disallowed: int = 0
    tightened: list = field(default_factory=list)  # (size before, cut that split it)


def _dedupe(ei, ej, w, n):
    ei = np.asarray(ei, dtype=np.int64)
    ej = np.asarray(ej, dtype=np.int64)
    w = np.asarray(w, dtype=np.float64)
    keep = (ei != ej) & (w > 0)
    ei, ej, w = ei[keep], ej[keep], w[keep]
    if len(ei) == 0:
        return ei, ej, w
    lo, hi = np.minimum(ei, ej), np.maximum(ei, ej)
    key = lo * np.int64(max(n, 1)) + hi
    order = np.lexsort((-w, key))  # per key, the largest weight first
    key, lo, hi, w = key[order], lo[order], hi[order], w[order]
    first = np.r_[True, key[1:] != key[:-1]]
    return lo[first], hi[first], w[first]


def _relabel(labels: np.ndarray) -> np.ndarray:
    """Contiguous labels ordered by the first node of each cluster."""
    _, first_idx, inv = np.unique(labels, return_index=True, return_inverse=True)
    order = np.argsort(first_idx, kind="stable")
    rank = np.empty_like(order)
    rank[order] = np.arange(len(order))
    return rank[inv].astype(np.int64)


def average_linkage(
    n: int,
    ei: Sequence[int],
    ej: Sequence[int],
    w: Sequence[float],
    cut: float,
    *,
    veto_i: Sequence[int] | None = None,
    veto_j: Sequence[int] | None = None,
    init_labels: Sequence[int] | None = None,
    max_size: int | None = None,
    tighten_step: float = 0.01,
    allow_merge: Callable[[list, list], bool] | None = None,
    record_merges: bool = True,
    tighten_keeps_init: bool = False,
    denominator: str = "all",
    obs_i: Sequence[int] | None = None,
    obs_j: Sequence[int] | None = None,
    min_coverage: float = 0.0,
) -> LinkageResult:
    """Average-linkage clustering of ``n`` nodes over weighted edges (missing = 0).

    ``tighten_keeps_init`` (D-526, must-link groups): the re-clustering of an oversized cluster starts from the
    ``init_labels`` groups instead of singletons, so a must-link group is never split by the size cap. Off by
    default: the families step passes concept groups as ``init_labels`` and keeps splitting them as before.

    ``denominator`` (D-527): ``"all"`` (default, UPGMA) divides the summed weights by ``|A|·|B|``, so a pair the
    retrieval never produced counts as a 0. ``"observed"`` divides by the number of *observed* pairs between the two
    clusters — the edges plus ``obs_i/obs_j`` (pairs decided REJECT / GRAY: weight 0) — so only a pair nobody looked at
    is left out of the average; ``min_coverage`` then asks that the observed pairs cover at least that share of
    ``|A|·|B|``. Observed pairs whose ends can never share a cluster (different connected components of the edges and
    the ``init_labels`` groups) are dropped first: they can never enter a link.
    """
    if denominator not in ("all", "observed"):
        raise ValueError(f"denominator must be 'all' or 'observed', got {denominator!r}")
    observed = denominator == "observed"
    init_arr = None if init_labels is None else np.asarray(init_labels, dtype=np.int64)
    ei, ej, w = _dedupe(ei, ej, w, n)
    vi = np.asarray(veto_i if veto_i is not None else [], dtype=np.int64)
    vj = np.asarray(veto_j if veto_j is not None else [], dtype=np.int64)

    if init_labels is None:
        lab = np.arange(n, dtype=np.int64)
    else:
        lab = _relabel(np.asarray(init_labels, dtype=np.int64))
    n_clusters = int(lab.max()) + 1 if n else 0
    members: list[list[int] | None] = [[] for _ in range(n_clusters)]
    for node, c in enumerate(lab.tolist()):
        members[c].append(node)
    size = [len(m) for m in members]
    nbr: list[dict[int, float] | None] = [dict() for _ in range(n_clusters)]
    veto: list[dict[int, int] | None] = [dict() for _ in range(n_clusters)]
    # observed pairs between clusters (edges + observed non-edges), only with denominator="observed"
    cnt: list[dict[int, int] | None] | None = [dict() for _ in range(n_clusters)] if observed else None

    ci, cj = lab[ei], lab[ej]
    for a, b, x in zip(ci.tolist(), cj.tolist(), w.tolist()):
        if a == b:
            continue
        nbr[a][b] = nbr[a].get(b, 0.0) + x
        nbr[b][a] = nbr[b].get(a, 0.0) + x
    if observed:
        oi, oj = observed_pairs_in_reach(n, ei, ej, obs_i, obs_j, lab)
        for a, b in zip(np.r_[ci, lab[oi]].tolist(), np.r_[cj, lab[oj]].tolist()):
            if a == b:
                continue
            cnt[a][b] = cnt[a].get(b, 0) + 1
            cnt[b][a] = cnt[b].get(a, 0) + 1
    else:
        oi = oj = np.zeros(0, dtype=np.int64)
    if len(vi):
        for a, b in zip(lab[vi].tolist(), lab[vj].tolist()):
            if a == b:
                continue
            veto[a][b] = veto[a].get(b, 0) + 1
            veto[b][a] = veto[b].get(a, 0) + 1

    def link_of(a: int, b: int, s: float) -> float:
        full = size[a] * size[b]
        if not observed:
            return s / full
        c = cnt[a].get(b, 0)
        if c <= 0 or c < min_coverage * full - EPS:
            return -1.0
        return s / c

    ver = [0] * n_clusters
    heap: list = []
    for a in range(n_clusters):
        for b, s in nbr[a].items():
            if a < b:
                link = link_of(a, b, s)
                if link >= cut - EPS:
                    heap.append((-link, a, b, 0, 0))
    heapq.heapify(heap)

    res = LinkageResult(labels=lab)
    while heap:
        negl, a, b, va, vb = heapq.heappop(heap)
        if members[a] is None or members[b] is None or ver[a] != va or ver[b] != vb:
            continue
        if veto[a].get(b):
            res.n_veto_blocked += 1
            continue
        if allow_merge is not None and not allow_merge(members[a], members[b]):
            res.n_disallowed += 1
            continue
        if size[a] < size[b] or (size[a] == size[b] and a > b):
            a, b = b, a  # a survives
        if record_merges:
            res.merges.append((min(members[a]), min(members[b]), -negl, size[a] + size[b]))
        members[a].extend(members[b])
        size[a] += size[b]
        for x, s in nbr[b].items():
            if x == a:
                continue
            nbr[a][x] = nbr[a].get(x, 0.0) + s
            dx = nbr[x]
            dx[a] = dx.get(a, 0.0) + s
            del dx[b]
        nbr[a].pop(b, None)
        if observed:
            for x, c in cnt[b].items():
                if x == a:
                    continue
                cnt[a][x] = cnt[a].get(x, 0) + c
                dx = cnt[x]
                dx[a] = dx.get(a, 0) + c
                del dx[b]
            cnt[a].pop(b, None)
            cnt[b] = None
        for x, c in veto[b].items():
            if x == a:
                continue
            veto[a][x] = veto[a].get(x, 0) + c
            dx = veto[x]
            dx[a] = dx.get(a, 0) + c
            del dx[b]
        veto[a].pop(b, None)
        members[b] = None
        nbr[b] = None
        veto[b] = None
        ver[a] += 1
        ver[b] += 1
        for x, s in nbr[a].items():
            link = link_of(a, x, s)
            if link >= cut - EPS:
                lo, hi = (a, x) if a < x else (x, a)
                heapq.heappush(heap, (-link, lo, hi, ver[lo], ver[hi]))

    out = np.empty(n, dtype=np.int64)
    for c, mem in enumerate(members):
        if mem is not None:
            out[mem] = c
    res.labels = _relabel(out) if n else out

    if max_size is not None and n:
        res = _tighten(res, n, ei, ej, w, vi, vj, cut, max_size, tighten_step, allow_merge, record_merges,
                       init=init_arr if tighten_keeps_init else None,
                       denominator=denominator, oi=oi, oj=oj, min_coverage=min_coverage)
    return res


def observed_pairs_in_reach(n: int, ei, ej, obs_i, obs_j, init_labels=None) -> tuple[np.ndarray, np.ndarray]:
    """The observed non-edge pairs that can ever sit between two clusters that share an edge (D-527).

    A link is only evaluated between clusters joined by an edge, and clusters only grow along edges (and the
    ``init_labels`` groups), so a pair whose ends lie in two different connected components of that graph never
    enters a denominator. Dropping them keeps the ``"observed"`` linkage from holding millions of REJECT pairs in
    memory. Pairs that are also edges, self-pairs and duplicates are dropped too.
    """
    oi = np.asarray(obs_i if obs_i is not None else [], dtype=np.int64)
    oj = np.asarray(obs_j if obs_j is not None else [], dtype=np.int64)
    ei = np.asarray(ei, dtype=np.int64)
    ej = np.asarray(ej, dtype=np.int64)
    keep = (oi != oj) & (oi >= 0) & (oj >= 0)
    oi, oj = oi[keep], oj[keep]
    if len(oi) == 0 or n == 0:
        return oi, oj
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    gi, gj = [ei], [ej]
    if init_labels is not None:  # every node tied to the first node of its group
        _, first_idx, inv = np.unique(np.asarray(init_labels, dtype=np.int64), return_index=True, return_inverse=True)
        gi.append(np.arange(n, dtype=np.int64))
        gj.append(first_idx[inv].astype(np.int64))
    gi, gj = np.concatenate(gi), np.concatenate(gj)
    g = coo_matrix((np.ones(len(gi)), (gi, gj)), shape=(n, n))
    _, comp = connected_components(g, directed=False)
    reach = comp[oi] == comp[oj]
    oi, oj = oi[reach], oj[reach]
    lo, hi = np.minimum(oi, oj), np.maximum(oi, oj)
    key = lo * np.int64(n) + hi
    ekey = np.minimum(ei, ej) * np.int64(n) + np.maximum(ei, ej)
    key, first_idx = np.unique(key, return_index=True)
    lo, hi = lo[first_idx], hi[first_idx]
    new = ~np.isin(key, ekey)
    return lo[new], hi[new]


def _tighten(res, n, ei, ej, w, vi, vj, cut, max_size, step, allow_merge, record_merges,
             init: np.ndarray | None = None, denominator: str = "all", oi=None, oj=None,
             min_coverage: float = 0.0) -> LinkageResult:
    """Re-cluster every cluster above ``max_size`` with a stricter cut until all fit (from the ``init`` groups when
    given: a must-link group is at most ``max_size`` by construction, so the loop still ends)."""
    labels = res.labels.copy()
    counts = np.bincount(labels)
    big = np.flatnonzero(counts > max_size)
    if len(big) == 0:
        return res
    oi = np.zeros(0, dtype=np.int64) if oi is None else oi
    oj = np.zeros(0, dtype=np.int64) if oj is None else oj
    next_label = int(labels.max()) + 1
    for c in big.tolist():
        nodes = np.flatnonzero(labels == c)
        local = np.full(n, -1, dtype=np.int64)
        local[nodes] = np.arange(len(nodes))
        m = (local[ei] >= 0) & (local[ej] >= 0)
        mv = (local[vi] >= 0) & (local[vj] >= 0) if len(vi) else np.zeros(0, bool)
        mo = (local[oi] >= 0) & (local[oj] >= 0) if len(oi) else np.zeros(0, bool)
        new_cut = cut + step
        while True:
            sub = average_linkage(
                len(nodes), local[ei[m]], local[ej[m]], w[m], new_cut,
                veto_i=local[vi[mv]] if len(vi) else None, veto_j=local[vj[mv]] if len(vj) else None,
                init_labels=None if init is None else init[nodes],
                allow_merge=None if allow_merge is None else (
                    lambda A, B, _nodes=nodes: allow_merge([int(_nodes[i]) for i in A], [int(_nodes[i]) for i in B])
                ),
                record_merges=False,
                denominator=denominator, obs_i=local[oi[mo]] if len(oi) else None,
                obs_j=local[oj[mo]] if len(oj) else None, min_coverage=min_coverage,
            )
            if np.bincount(sub.labels).max() <= max_size or new_cut > 1.0 + EPS:
                break
            new_cut += step
        res.tightened.append((int(len(nodes)), round(float(new_cut), 4)))
        for sl in np.unique(sub.labels).tolist():
            labels[nodes[sub.labels == sl]] = next_label
            next_label += 1
    # ``res.merges`` still lists the merges of the loose pass (informative only);
    # ``res.tightened`` records which clusters were split and at which cut.
    res.labels = _relabel(labels)
    return res


def component_sizes(n: int, ei, ej) -> np.ndarray:
    """Connected-component sizes of the edge graph (diagnostic only, never the clustering)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    ei = np.asarray(ei, dtype=np.int64)
    ej = np.asarray(ej, dtype=np.int64)
    if n == 0:
        return np.zeros(0, dtype=np.int64)
    g = coo_matrix((np.ones(len(ei)), (ei, ej)), shape=(n, n))
    _, comp = connected_components(g, directed=False)
    return np.bincount(comp)


# =============================================================================
# Must-links (D-526): trusted SAME/VARIANT labels and judge SAME verdicts
# =============================================================================
def merge_must_links(
    labels: np.ndarray,
    ei: np.ndarray,
    ej: np.ndarray,
    w: np.ndarray | None = None,
    *,
    veto_i: np.ndarray | None = None,
    veto_j: np.ndarray | None = None,
    max_size: int | None = None,
) -> tuple[np.ndarray, dict]:
    """Put the two ends of every must-link pair in one cluster, unless a veto or the size cap forbids it (D-526).

    ``ei/ej`` are pairs a trusted label (HUMAN or CLAUDE SAME/VARIANT) or a judge SAME verdict decided. The average
    linkage counts a missing edge as 0, so such a pair can end in two clusters (in ``cv2.8`` 211 of the 407 pairs
    labelled SAME and 87 of the 181 judged SAME, H-545). Here the two clusters holding its ends become one — unless a
    vetoed pair (DIFFERENT label, confident judge DIFFERENT) would end inside or the merged cluster would exceed
    ``max_size``. Pairs go by weight (a label, 0.95, before the judge, 0.90), then by node ids; clusters are
    union-found and their veto counts summed, so a later must-link never brings a vetoed pair together.

    With ``labels = arange(n)`` it builds the must-link groups an average linkage can start from (``init_labels``).
    Returns the new labels (contiguous, by first node; the input labels untouched when nothing merges) and the counts
    ``{"pairs", "merged", "already_together", "veto_blocked", "size_blocked"}``.
    """
    labels = np.asarray(labels, dtype=np.int64)
    ei = np.asarray(ei, dtype=np.int64)
    ej = np.asarray(ej, dtype=np.int64)
    info = {"pairs": int(len(ei)), "merged": 0, "already_together": 0, "veto_blocked": 0, "size_blocked": 0}
    if len(ei) == 0 or len(labels) == 0:
        return labels.copy(), info
    w = np.ones(len(ei)) if w is None else np.nan_to_num(np.asarray(w, dtype=np.float64), nan=0.0)
    k = int(labels.max()) + 1
    parent = np.arange(k, dtype=np.int64)
    size = np.bincount(labels, minlength=k).astype(np.int64)
    veto: dict[int, dict[int, int]] = {}
    if veto_i is not None and len(veto_i):
        for a, b in zip(labels[np.asarray(veto_i, dtype=np.int64)].tolist(),
                        labels[np.asarray(veto_j, dtype=np.int64)].tolist()):
            if a != b:
                veto.setdefault(a, {})[b] = veto.setdefault(a, {}).get(b, 0) + 1
                veto.setdefault(b, {})[a] = veto.setdefault(b, {}).get(a, 0) + 1

    def find(x: int) -> int:
        root = x
        while parent[root] != root:
            root = int(parent[root])
        while parent[x] != root:
            parent[x], x = root, int(parent[x])
        return root

    order = np.lexsort((np.maximum(ei, ej), np.minimum(ei, ej), -w))
    for a, b in zip(ei[order].tolist(), ej[order].tolist()):
        ra, rb = find(int(labels[a])), find(int(labels[b]))
        if ra == rb:
            info["already_together"] += 1
            continue
        if veto.get(ra, {}).get(rb):
            info["veto_blocked"] += 1
            continue
        if max_size is not None and size[ra] + size[rb] > max_size:
            info["size_blocked"] += 1
            continue
        if size[ra] < size[rb] or (size[ra] == size[rb] and ra > rb):
            ra, rb = rb, ra  # ra survives
        parent[rb] = ra
        size[ra] += size[rb]
        vb = veto.pop(rb, {})
        va = veto.setdefault(ra, {}) if vb else veto.get(ra, {})
        for x, c in vb.items():
            if x == ra:
                continue
            va[x] = va.get(x, 0) + c
            dx = veto[x]
            dx[ra] = dx.get(ra, 0) + c
            dx.pop(rb, None)
        va.pop(rb, None)
        info["merged"] += 1
    if not info["merged"]:
        return labels.copy(), info
    roots = np.array([find(c) for c in range(k)], dtype=np.int64)
    return _relabel(roots[labels]), info


# =============================================================================
# Same-supplier variants (D-063)
# =============================================================================
def attach_same_supplier_variants(
    labels: np.ndarray,
    suppliers: np.ndarray,
    ei: np.ndarray,
    ej: np.ndarray,
    fused: np.ndarray,
    *,
    min_fused: float,
    veto_i: np.ndarray | None = None,
    veto_j: np.ndarray | None = None,
    max_size: int | None = None,
) -> tuple[np.ndarray, dict[int, tuple[str, float]]]:
    """Co-cluster same-supplier near-duplicates without adding any supplier.

    ``ei/ej/fused`` are the SAME_SUPPLIER pairs (full fused score, not the halved
    graph weight). After the main clustering every multi-member cluster has >= 2
    suppliers (accepted edges are cross-supplier), so single-supplier clusters are
    singletons. Two steps, both of which leave every cluster's supplier set as is:

    1. **attach**: a singleton whose near-duplicate (fused >= ``min_fused``) of the
       same supplier sits in a multi-member cluster joins that cluster (best edge
       wins; decided on the pre-attach state, so attached nodes never bridge);
    2. **group**: the remaining singletons are average-linked among themselves on
       those edges at cut ``min_fused`` (a supplier's variant listings, no chaining).

    Returns the new labels and ``{node: ("attach" | "group", best fused)}``.
    """
    labels = np.asarray(labels, dtype=np.int64).copy()
    n = len(labels)
    ei = np.asarray(ei, dtype=np.int64)
    ej = np.asarray(ej, dtype=np.int64)
    fused = np.nan_to_num(np.asarray(fused, dtype=np.float64), nan=0.0)
    strong = fused >= min_fused
    ei, ej, fused = ei[strong], ej[strong], fused[strong]
    same = suppliers[ei] == suppliers[ej]
    ei, ej, fused = ei[same], ej[same], fused[same]
    info: dict[int, tuple[str, float]] = {}
    if len(ei) == 0:
        return labels, info

    counts = np.bincount(labels, minlength=int(labels.max()) + 1)
    single = counts[labels] == 1
    vetoed: set[tuple[int, int]] = set()
    if veto_i is not None and len(veto_i):
        vetoed = {(min(a, b), max(a, b)) for a, b in zip(np.asarray(veto_i).tolist(), np.asarray(veto_j).tolist())}
    members_of: dict[int, list[int]] = {}
    if vetoed:
        for node, c in enumerate(labels.tolist()):
            members_of.setdefault(c, []).append(node)

    # --- 1) attach singletons to multi-member clusters --------------------------
    best: dict[int, tuple[float, int, int]] = {}  # node -> (fused, target size, target label)
    for a, b, f in zip(ei.tolist(), ej.tolist(), fused.tolist()):
        for s, t in ((a, b), (b, a)):
            if single[s] and not single[t]:
                cand = (f, int(counts[labels[t]]), -int(labels[t]))
                if s not in best or cand > best[s]:
                    best[s] = cand
    grown = np.zeros(len(counts), dtype=np.int64)
    for s in sorted(best, key=lambda k: (-best[k][0], k)):
        f, _sz, neg_t = best[s]
        t = -neg_t
        if max_size is not None and counts[t] + grown[t] + 1 > max_size:
            continue
        if vetoed and any((min(s, m), max(s, m)) in vetoed for m in members_of.get(t, [])):
            continue
        labels[s] = t
        grown[t] += 1
        info[s] = ("attach", float(f))
        if vetoed:  # later attaches to t must also respect a veto against s (review 2, H-192)
            members_of.setdefault(t, []).append(s)

    # --- 2) group the remaining same-supplier singletons ------------------------
    counts2 = np.bincount(labels, minlength=len(counts))
    single2 = counts2[labels] == 1
    m = single2[ei] & single2[ej]
    if m.any():
        nodes = np.unique(np.r_[ei[m], ej[m]])
        local = np.full(n, -1, dtype=np.int64)
        local[nodes] = np.arange(len(nodes))
        vi_l = vj_l = None
        if vetoed:
            pairs = [(a, b) for a, b in vetoed if local[a] >= 0 and local[b] >= 0]
            if pairs:
                vi_l = np.array([local[a] for a, _ in pairs])
                vj_l = np.array([local[b] for _, b in pairs])
        sub = average_linkage(len(nodes), local[ei[m]], local[ej[m]], fused[m], min_fused,
                              veto_i=vi_l, veto_j=vj_l, max_size=max_size, record_merges=False)
        sub_counts = np.bincount(sub.labels)
        best_f: dict[int, float] = {}
        for a, b, f in zip(ei[m].tolist(), ej[m].tolist(), fused[m].tolist()):
            if sub.labels[local[a]] == sub.labels[local[b]]:
                best_f[a] = max(best_f.get(a, 0.0), f)
                best_f[b] = max(best_f.get(b, 0.0), f)
        base = int(labels.max()) + 1
        for k, node in enumerate(nodes.tolist()):
            sl = int(sub.labels[k])
            if sub_counts[sl] > 1:
                labels[node] = base + sl
                info[node] = ("group", best_f.get(node, 0.0))
    return _relabel(labels), info


def attach_accepted_clusters(
    labels: np.ndarray,
    ei: np.ndarray,
    ej: np.ndarray,
    w: np.ndarray,
    *,
    max_source_size: int = 1,
    min_member_share: float = 0.5,
    veto_i: np.ndarray | None = None,
    veto_j: np.ndarray | None = None,
    max_size: int | None = None,
) -> tuple[np.ndarray, dict[int, tuple[int, int, float]]]:
    """Attach a small cluster to the cluster its strong ACCEPT edges point to (D-511, bands-v5).

    Average linkage counts a missing edge as 0, so a listing accepted against one or two members of a cluster of 8
    never reaches the cut (4 × 0.88 / 8 = 0.44 < 0.85): in ``cv2.8`` 486,248 of the 653,555 ACCEPT pairs joined two
    different PRODUCT clusters (docs/evidencia/2026-09-28-sobreparticion.md §4). ``ei/ej/w`` are those strong ACCEPT
    edges (reasons chosen by the caller). A source cluster of at most ``max_source_size`` nodes joins the target with
    the most edges to it (then the larger target, then the heaviest edge, then the higher label) when at least
    ``ceil(min_member_share × size)`` of its nodes have an edge to that target, the target is larger than the source,
    no vetoed pair would end up inside and ``max_size`` holds. Decided on the pre-attach state: a cluster that moves
    is never a target and a cluster that receives is never moved, so nothing chains. Returns the new labels and
    ``{source label: (target label, edges, best weight)}`` (labels of the input partition).
    """
    labels = np.asarray(labels, dtype=np.int64).copy()
    ei = np.asarray(ei, dtype=np.int64)
    ej = np.asarray(ej, dtype=np.int64)
    w = np.nan_to_num(np.asarray(w, dtype=np.float64), nan=0.0)
    info: dict[int, tuple[int, int, float]] = {}
    if len(ei) == 0 or len(labels) == 0:
        return labels, info
    counts = np.bincount(labels, minlength=int(labels.max()) + 1)
    la, lb = labels[ei], labels[ej]
    cross = la != lb
    ei, ej, w, la, lb = ei[cross], ej[cross], w[cross], la[cross], lb[cross]
    # (source label, target label) -> [n edges, best weight, set of source nodes with an edge]
    links: dict[tuple[int, int], list] = {}
    for a, b, x, ca, cb in zip(ei.tolist(), ej.tolist(), w.tolist(), la.tolist(), lb.tolist()):
        for s_node, s, t in ((a, ca, cb), (b, cb, ca)):
            if counts[s] > max_source_size:
                continue
            rec = links.setdefault((s, t), [0, 0.0, set()])
            rec[0] += 1
            rec[1] = max(rec[1], x)
            rec[2].add(s_node)
    if not links:
        return labels, info
    best: dict[int, tuple] = {}
    for (s, t), (n_e, bw, nodes) in links.items():
        if counts[t] <= counts[s]:  # a small cluster joins a larger one; two singletons are the linkage's business
            continue
        need = int(np.ceil(min_member_share * counts[s] - 1e-9))
        if len(nodes) < max(1, need):
            continue
        key = (n_e, int(counts[t]), bw, -t)
        if s not in best or key > best[s][0]:
            best[s] = (key, t)
    vetoed: set[tuple[int, int]] = set()
    if veto_i is not None and len(veto_i):
        vetoed = {(min(a, b), max(a, b)) for a, b in zip(np.asarray(veto_i).tolist(), np.asarray(veto_j).tolist())}
    members: dict[int, list[int]] = {}
    for node, c in enumerate(labels.tolist()):
        members.setdefault(c, []).append(node)
    moved: set[int] = set()
    received: set[int] = set()
    grown = np.zeros(len(counts), dtype=np.int64)
    for s in sorted(best, key=lambda k: (tuple(-v for v in best[k][0][:3]), best[k][0][3], k)):
        key, t = best[s]
        if s in received or t in moved:
            continue
        if max_size is not None and counts[t] + grown[t] + counts[s] > max_size:
            continue
        if vetoed and any((min(a, b), max(a, b)) in vetoed for a in members[s] for b in members[t]):
            continue
        for node in members[s]:
            labels[node] = t
        members[t] = members[t] + members[s]
        grown[t] += counts[s]
        moved.add(s)
        received.add(t)
        info[s] = (t, key[0], float(key[2]))
    return _relabel(labels), info
