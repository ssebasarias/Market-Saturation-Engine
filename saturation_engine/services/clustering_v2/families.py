"""FAMILY level: group PRODUCT clusters into concept families (plan-v2 principle 4, D-065).

* A PRODUCT cluster whose members have a concept (``product_concepts``, branch
  ``feat/concept-v2``) takes the majority concept; clusters with the same concept
  start in the same family.
* Everything is then average-linked on the bge-m3 cosine between the cluster
  *representatives* (cut 0.80, missing edge = 0), so concept-less clusters join a
  family by title similarity. A family never mixes two different concepts
  (``allow_merge`` predicate).
* A FAMILY row is created for groups of >= 2 PRODUCT clusters, or for any group
  that has a concept; the other PRODUCT clusters keep ``parent = NULL``.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Mapping, Sequence

import numpy as np

from .agglomerative import average_linkage
from .config import FAMILY_V1


@dataclass
class FamilyResult:
    family_of_cluster: np.ndarray  # int64 per PRODUCT cluster, -1 = no FAMILY row
    families: list = field(default_factory=list)  # [{"clusters": [...], "concept": key|None, "via": ...}]
    stats: dict = field(default_factory=dict)


def majority_concept(member_pids: Sequence[int], concept_of: Mapping[int, object]) -> object | None:
    """Most common concept among members that have one (ties -> smallest key)."""
    keys = [concept_of[p] for p in member_pids if p in concept_of]
    if not keys:
        return None
    counts = Counter(getattr(k, "key", k) for k in keys)
    best = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]
    for k in keys:
        if getattr(k, "key", k) == best:
            return k
    return None


def knn_edges(mat: np.ndarray, k: int, min_sim: float, chunk: int = 1024) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Exact top-k cosine neighbours (rows of an L2-normalised matrix) with sim >= min_sim."""
    n = len(mat)
    if n < 2:
        z = np.zeros(0, dtype=np.int64)
        return z, z.copy(), np.zeros(0)
    k = min(k, n - 1)
    src, dst, sim = [], [], []
    for s in range(0, n, chunk):
        block = mat[s:s + chunk] @ mat.T
        rows = np.arange(s, min(s + chunk, n))
        block[np.arange(len(rows)), rows] = -np.inf
        idx = np.argpartition(-block, k - 1, axis=1)[:, :k] if k < n else np.argsort(-block, axis=1)[:, :k]
        vals = np.take_along_axis(block, idx, axis=1)
        keep = vals >= min_sim
        r = np.repeat(rows, k).reshape(len(rows), k)
        src.append(r[keep])
        dst.append(idx[keep])
        sim.append(vals[keep])
    return np.concatenate(src).astype(np.int64), np.concatenate(dst).astype(np.int64), np.concatenate(sim)


def build_families(
    cluster_members: Sequence[Sequence[int]],
    rep_pids: Sequence[int],
    concept_of: Mapping[int, object],
    rep_ids: np.ndarray,
    rep_mat: np.ndarray,
    cfg: Mapping = FAMILY_V1,
) -> FamilyResult:
    """Family label per PRODUCT cluster.

    ``cluster_members``: product ids of each PRODUCT cluster; ``rep_pids``: its
    representative; ``concept_of``: product id -> ConceptInfo (or key string);
    ``rep_ids``/``rep_mat``: bge vectors (L2-normalised) available for representatives.
    """
    n = len(cluster_members)
    concepts = [majority_concept(m, concept_of) for m in cluster_members]
    ckey = [getattr(c, "key", c) if c is not None else None for c in concepts]
    # initial partition: same concept -> same group
    init = np.arange(n, dtype=np.int64)
    first: dict[str, int] = {}
    for i, key in enumerate(ckey):
        if key is not None:
            init[i] = first.setdefault(key, i)
    # rep-rep graph on bge
    row_of = {int(p): r for r, p in enumerate(np.asarray(rep_ids).tolist())}
    have = np.array([row_of.get(int(p), -1) for p in rep_pids], dtype=np.int64)
    nodes = np.flatnonzero(have >= 0)
    ei = ej = np.zeros(0, dtype=np.int64)
    w = np.zeros(0)
    if len(nodes) > 1:
        sub = rep_mat[have[nodes]]
        si, sj, sw = knn_edges(sub, int(cfg["knn_k"]), float(cfg["edge_min"]))
        ei, ej, w = nodes[si], nodes[sj], sw

    def allow(a: list, b: list) -> bool:
        ka = {ckey[i] for i in a if ckey[i] is not None}
        kb = {ckey[i] for i in b if ckey[i] is not None}
        return not (ka and kb and ka != kb)

    res = average_linkage(n, ei, ej, w, float(cfg["cut"]), init_labels=init, max_size=cfg.get("max_size"),
                          tighten_step=cfg.get("tighten_step", 0.01), allow_merge=allow, record_merges=False)
    labels = res.labels
    groups: dict[int, list[int]] = {}
    for i, lab in enumerate(labels.tolist()):
        groups.setdefault(lab, []).append(i)
    fam_of = np.full(n, -1, dtype=np.int64)
    families = []
    min_children = int(cfg.get("min_children_without_concept", 2))
    via = Counter()
    for lab, cl in sorted(groups.items(), key=lambda kv: kv[1][0]):
        keys = [ckey[i] for i in cl if ckey[i] is not None]
        concept = None
        if keys:
            key = Counter(keys).most_common(1)[0][0]
            concept = next(concepts[i] for i in cl if ckey[i] == key)
        if concept is None and len(cl) < min_children:
            continue
        fid = len(families)
        for i in cl:
            fam_of[i] = fid
        how = "concept" if concept is not None and all(ckey[i] is not None for i in cl) else (
            "concept+bge" if concept is not None else "bge")
        via[how] += 1
        families.append({"clusters": cl, "concept": concept, "via": how})
    stats = {
        "n_product_clusters": n,
        "n_with_concept": int(sum(k is not None for k in ckey)),
        "n_with_bge": int(len(nodes)),
        "n_rep_edges": int(len(ei)),
        "n_families": len(families),
        "families_by_source": dict(via),
        "product_clusters_in_family": int((fam_of >= 0).sum()),
        "n_disallowed_concept_merges": res.n_disallowed,
        "tightened": res.tightened[:10],
    }
    return FamilyResult(fam_of, families, stats)
