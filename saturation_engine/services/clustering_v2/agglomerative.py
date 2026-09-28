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
) -> LinkageResult:
    """Average-linkage clustering of ``n`` nodes over weighted edges (missing = 0)."""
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

    ci, cj = lab[ei], lab[ej]
    for a, b, x in zip(ci.tolist(), cj.tolist(), w.tolist()):
        if a == b:
            continue
        nbr[a][b] = nbr[a].get(b, 0.0) + x
        nbr[b][a] = nbr[b].get(a, 0.0) + x
    if len(vi):
        for a, b in zip(lab[vi].tolist(), lab[vj].tolist()):
            if a == b:
                continue
            veto[a][b] = veto[a].get(b, 0) + 1
            veto[b][a] = veto[b].get(a, 0) + 1

    ver = [0] * n_clusters
    heap: list = []
    for a in range(n_clusters):
        for b, s in nbr[a].items():
            if a < b:
                link = s / (size[a] * size[b])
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
            link = s / (size[a] * size[x])
            if link >= cut - EPS:
                lo, hi = (a, x) if a < x else (x, a)
                heapq.heappush(heap, (-link, lo, hi, ver[lo], ver[hi]))

    out = np.empty(n, dtype=np.int64)
    for c, mem in enumerate(members):
        if mem is not None:
            out[mem] = c
    res.labels = _relabel(out) if n else out

    if max_size is not None and n:
        res = _tighten(res, n, ei, ej, w, vi, vj, cut, max_size, tighten_step, allow_merge, record_merges)
    return res


def _tighten(res, n, ei, ej, w, vi, vj, cut, max_size, step, allow_merge, record_merges) -> LinkageResult:
    """Re-cluster every cluster above ``max_size`` with a stricter cut until all fit."""
    labels = res.labels.copy()
    counts = np.bincount(labels)
    big = np.flatnonzero(counts > max_size)
    if len(big) == 0:
        return res
    next_label = int(labels.max()) + 1
    for c in big.tolist():
        nodes = np.flatnonzero(labels == c)
        local = np.full(n, -1, dtype=np.int64)
        local[nodes] = np.arange(len(nodes))
        m = (local[ei] >= 0) & (local[ej] >= 0)
        mv = (local[vi] >= 0) & (local[vj] >= 0) if len(vi) else np.zeros(0, bool)
        new_cut = cut + step
        while True:
            sub = average_linkage(
                len(nodes), local[ei[m]], local[ej[m]], w[m], new_cut,
                veto_i=local[vi[mv]] if len(vi) else None, veto_j=local[vj[mv]] if len(vj) else None,
                allow_merge=None if allow_merge is None else (
                    lambda A, B, _nodes=nodes: allow_merge([int(_nodes[i]) for i in A], [int(_nodes[i]) for i in B])
                ),
                record_merges=False,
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
