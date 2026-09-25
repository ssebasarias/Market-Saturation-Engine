"""Pure tests for the FAMILY level (concept grouping + bge average-linkage)."""

from __future__ import annotations

import numpy as np

from saturation_engine.services.clustering_v2 import families as fam
from saturation_engine.services.clustering_v2.data import ConceptInfo


def _unit(v):
    v = np.asarray(v, dtype=np.float32)
    return v / np.linalg.norm(v)


def test_majority_concept():
    c = {1: ConceptInfo("a", "a", "d", "x"), 2: ConceptInfo("b", "b", "d", "y"), 3: ConceptInfo("a", "a", "d", "x")}
    assert fam.majority_concept([1, 2, 3], c).key == "a"
    assert fam.majority_concept([4], c) is None
    # tie -> smallest key
    assert fam.majority_concept([1, 2], c).key == "a"


def test_knn_edges_threshold_and_self_excluded():
    m = np.stack([_unit([1, 0]), _unit([1, 0.1]), _unit([0, 1])])
    si, sj, sw = fam.knn_edges(m, k=2, min_sim=0.9)
    pairs = set(zip(si.tolist(), sj.tolist()))
    assert (0, 1) in pairs and (1, 0) in pairs
    assert all(a != b for a, b in pairs)
    assert not any(2 in p for p in pairs)


def test_families_by_concept_and_bge():
    # clusters: 0,1 share concept "peluche"; 2 has no concept but a title vector close to 3;
    # 3 has no concept; 4 is alone
    members = [[10], [11], [12], [13], [14]]
    reps = [10, 11, 12, 13, 14]
    concepts = {10: ConceptInfo("peluche", "peluche", "juguetes", "peluche"),
                11: ConceptInfo("peluche", "peluche", "juguetes", "peluche")}
    rep_ids = np.array([10, 11, 12, 13, 14])
    mat = np.stack([_unit([1, 0, 0]), _unit([0.2, 1, 0]), _unit([0, 0, 1]), _unit([0, 0.05, 1]), _unit([1, 1, 1])])
    res = fam.build_families(members, reps, concepts, rep_ids, mat,
                             {"cut": 0.8, "knn_k": 5, "edge_min": 0.5, "max_size": 100, "tighten_step": 0.01,
                              "min_children_without_concept": 2})
    f = res.family_of_cluster
    assert f[0] == f[1] >= 0  # same concept even though their vectors differ
    assert f[2] == f[3] >= 0 and f[2] != f[0]  # bge
    assert f[4] == -1  # single cluster without concept -> no FAMILY row
    vias = {x["via"] for x in res.families}
    assert vias == {"concept", "bge"}


def test_family_never_mixes_two_concepts():
    members = [[1], [2], [3]]
    concepts = {1: ConceptInfo("a", "a", None, "a"), 2: ConceptInfo("b", "b", None, "b")}
    mat = np.stack([_unit([1, 0]), _unit([1, 0.01]), _unit([1, 0.02])])
    res = fam.build_families(members, [1, 2, 3], concepts, np.array([1, 2, 3]), mat,
                             {"cut": 0.8, "knn_k": 5, "edge_min": 0.5, "max_size": 100, "tighten_step": 0.01,
                              "min_children_without_concept": 2})
    f = res.family_of_cluster
    assert f[0] != f[1]
    # the concept-less cluster joins one of them
    assert f[2] in (f[0], f[1])
    assert res.stats["n_disallowed_concept_merges"] >= 1


def test_single_cluster_with_concept_gets_family():
    res = fam.build_families([[1]], [1], {1: ConceptInfo("a", None, "d", "a")}, np.array([1]),
                             np.stack([_unit([1, 0])]))
    assert res.family_of_cluster.tolist() == [0]
    assert res.families[0]["concept"].key == "a"
