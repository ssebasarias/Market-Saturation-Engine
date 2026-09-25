"""Pure tests for the sparse exact average-linkage engine (tiny synthetic graphs)."""

from __future__ import annotations

import numpy as np
import pytest

from saturation_engine.services.clustering_v2 import agglomerative as ag


def _run(n, edges, cut=0.85, **kw):
    ei = np.array([e[0] for e in edges], dtype=np.int64)
    ej = np.array([e[1] for e in edges], dtype=np.int64)
    w = np.array([e[2] for e in edges], dtype=np.float64)
    return ag.average_linkage(n, ei, ej, w, cut, **kw)


def _groups(labels):
    out = {}
    for node, lab in enumerate(labels.tolist()):
        out.setdefault(lab, []).append(node)
    return sorted(sorted(g) for g in out.values())


def test_no_edges_all_singletons():
    res = _run(3, [])
    assert _groups(res.labels) == [[0], [1], [2]]


def test_single_edge_above_cut_merges():
    res = _run(2, [(0, 1, 0.9)])
    assert _groups(res.labels) == [[0, 1]]
    assert res.merges[0][2] == pytest.approx(0.9)


def test_edge_below_cut_does_not_merge():
    res = _run(2, [(0, 1, 0.84)])
    assert _groups(res.labels) == [[0], [1]]


def test_two_triangles_bridged_by_one_edge_stay_apart():
    # connected components would give one cluster of 6
    tri = [(0, 1, 0.95), (1, 2, 0.95), (0, 2, 0.95), (3, 4, 0.95), (4, 5, 0.95), (3, 5, 0.95)]
    res = _run(6, tri + [(2, 3, 0.99)])
    # UPGMA merges the strongest edge first (2-3), after which neither triangle can
    # absorb the pair (average 0.475): no cluster ever spans both triangles
    assert max(len(g) for g in _groups(res.labels)) <= 3
    res = _run(6, tri + [(2, 3, 0.90)])
    assert _groups(res.labels) == [[0, 1, 2], [3, 4, 5]]


def test_chain_does_not_chain():
    # a-b-c-d path: missing edges count as 0, so no cluster grows beyond 2
    res = _run(4, [(0, 1, 0.95), (1, 2, 0.96), (2, 3, 0.95)])
    sizes = sorted(len(g) for g in _groups(res.labels))
    assert max(sizes) == 2


def test_clique_merges_fully():
    edges = [(i, j, 0.9) for i in range(4) for j in range(i + 1, 4)]
    res = _run(4, edges)
    assert _groups(res.labels) == [[0, 1, 2, 3]]


def test_veto_blocks_merge():
    edges = [(0, 1, 0.95), (1, 2, 0.95), (0, 2, 0.95)]
    res = _run(3, edges, veto_i=np.array([0]), veto_j=np.array([2]))
    groups = _groups(res.labels)
    assert [0, 1, 2] not in groups
    assert any(len(g) == 2 for g in groups)
    assert res.n_veto_blocked >= 1


def test_veto_propagates_through_merges():
    # 0-1 merge first; then {0,1} vs 2 is blocked because (0,2) is vetoed
    edges = [(0, 1, 0.99), (1, 2, 0.95), (0, 2, 0.95)]
    res = _run(3, edges, veto_i=np.array([2]), veto_j=np.array([0]))
    assert _groups(res.labels) == [[0, 1], [2]]


def test_allow_merge_predicate():
    edges = [(0, 1, 0.95)]
    res = _run(2, edges, allow_merge=lambda a, b: False)
    assert _groups(res.labels) == [[0], [1]]
    assert res.n_disallowed == 1


def test_init_labels_start_from_groups():
    # nodes 0,1 pre-grouped; node 2 has 0.9 to both -> average 0.9 -> joins
    res = _run(3, [(0, 2, 0.9), (1, 2, 0.9)], init_labels=np.array([0, 0, 1]))
    assert _groups(res.labels) == [[0, 1, 2]]
    # only one edge to the group of 2 -> average 0.45 -> stays out
    res = _run(3, [(0, 2, 0.9)], init_labels=np.array([0, 0, 1]))
    assert _groups(res.labels) == [[0, 1], [2]]


def test_max_size_tightens():
    # two dense halves (0.99 inside) joined by 0.9 across: at 0.85 one cluster of 6,
    # with max_size 3 the cut is raised until the halves separate
    a, b = [0, 1, 2], [3, 4, 5]
    edges = [(i, j, 0.99) for g in (a, b) for i in g for j in g if i < j]
    edges += [(i, j, 0.9) for i in a for j in b]
    res = _run(6, edges, max_size=3)
    assert _groups(res.labels) == [[0, 1, 2], [3, 4, 5]]
    assert res.tightened and res.tightened[0][0] == 6


def test_parallel_edges_are_summed_once_per_pair():
    # duplicate listing of the same edge must not double its weight
    res = _run(2, [(0, 1, 0.5), (1, 0, 0.5)])
    assert _groups(res.labels) == [[0], [1]]


def test_matches_scipy_average_linkage_on_dense_random_graph():
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform

    rng = np.random.default_rng(7)
    n = 40
    base = rng.normal(size=(n, 6))
    base /= np.linalg.norm(base, axis=1, keepdims=True)
    sim = np.clip(base @ base.T, 0, 1)
    # sparsify: keep only sims above 0.3 (missing = 0 in both implementations)
    sim[sim < 0.3] = 0.0
    np.fill_diagonal(sim, 1.0)
    iu = np.triu_indices(n, 1)
    keep = sim[iu] > 0
    edges = [(int(i), int(j), float(sim[i, j])) for i, j, k in zip(iu[0], iu[1], keep) if k]
    cut = 0.6
    ours = _run(n, edges, cut=cut)
    dist = 1.0 - sim
    np.fill_diagonal(dist, 0.0)
    Z = linkage(squareform(dist, checks=False), method="average")
    ref = fcluster(Z, t=1.0 - cut, criterion="distance")
    assert _groups(ours.labels) == _groups(ref - 1)


def test_labels_are_contiguous_and_ordered_by_first_node():
    res = _run(4, [(2, 3, 0.9)])
    assert res.labels.tolist() == [0, 1, 2, 2]


def test_component_sizes_diagnostic():
    sizes = ag.component_sizes(5, np.array([0, 1]), np.array([1, 2]))
    assert sorted(sizes.tolist(), reverse=True)[:2] == [3, 1]


# --------------------------------------------------------------------------- variants
def test_attach_variants_to_multi_supplier_cluster():
    # nodes: 0 (s1), 1 (s2) clustered together; 2 (s1) singleton near-duplicate of 0
    labels = np.array([0, 0, 1])
    suppliers = np.array([1, 2, 1])
    out, info = ag.attach_same_supplier_variants(
        labels, suppliers, np.array([0]), np.array([2]), np.array([0.95]), min_fused=0.92
    )
    assert out[2] == out[0]
    assert info[2][0] == "attach"


def test_variants_below_threshold_stay_apart():
    labels = np.array([0, 0, 1])
    suppliers = np.array([1, 2, 1])
    out, info = ag.attach_same_supplier_variants(
        labels, suppliers, np.array([0]), np.array([2]), np.array([0.90]), min_fused=0.92
    )
    assert out[2] != out[0]
    assert not info


def test_variant_singletons_group_by_average_linkage():
    # 3 singletons of supplier 5: 0-1 0.95, 1-2 0.95, 0-2 missing -> no chain of 3
    labels = np.array([0, 1, 2])
    suppliers = np.array([5, 5, 5])
    out, info = ag.attach_same_supplier_variants(
        labels, suppliers, np.array([0, 1]), np.array([1, 2]), np.array([0.95, 0.95]), min_fused=0.92
    )
    sizes = sorted(np.bincount(out).tolist(), reverse=True)
    assert sizes[0] == 2
    assert all(v[0] == "group" for v in info.values())


def test_variant_attach_respects_veto():
    labels = np.array([0, 0, 1])
    suppliers = np.array([1, 2, 1])
    out, _ = ag.attach_same_supplier_variants(
        labels, suppliers, np.array([0]), np.array([2]), np.array([0.95]), min_fused=0.92,
        veto_i=np.array([1]), veto_j=np.array([2]),
    )
    assert out[2] != out[0]


def test_variant_attach_picks_best_target():
    # 0(s1)+1(s2) and 2(s1)+3(s3); singleton 4 (s1) is closer to 2
    labels = np.array([0, 0, 1, 1, 2])
    suppliers = np.array([1, 2, 1, 3, 1])
    out, _ = ag.attach_same_supplier_variants(
        labels, suppliers, np.array([0, 2]), np.array([4, 4]), np.array([0.93, 0.97]), min_fused=0.92
    )
    assert out[4] == out[2]


def test_variant_attach_never_co_clusters_two_attached_nodes_with_a_veto():
    """Review 2 (H-192): the veto check looked only at the members BEFORE the attach pass, so two
    singletons with a judge/human veto between them could both attach to the same cluster
    (docs/cluster-v2.md §4: a cluster never holds a REJECT pair of the judge or a human)."""
    labels = np.array([0, 0, 1, 2])  # {0 (s1), 1 (s2)}; singletons 2 (s1) and 3 (s2)
    suppliers = np.array([1, 2, 1, 2])
    out, info = ag.attach_same_supplier_variants(
        labels, suppliers, np.array([0, 1]), np.array([2, 3]), np.array([0.96, 0.95]), min_fused=0.92,
        veto_i=np.array([2]), veto_j=np.array([3]),
    )
    assert out[2] == out[0] and info[2][0] == "attach"  # the stronger variant attaches
    assert out[3] != out[2]  # ... and the vetoed one is kept out
