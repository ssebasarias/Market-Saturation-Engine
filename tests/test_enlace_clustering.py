"""Enlace del clustering PRODUCT (agente-enlace, D-516 → D-525…D-529): uniones obligatorias por etiqueta o juez SAME y
variantes del enlace promedio que no cuentan como 0 las aristas ausentes. Todo apagado en ``CLUSTER_V1``.

Casos pequeños con la forma de los de ``cv2.8`` (docs/evidencia/2026-09-28-enlace-clustering.md): un listado aceptado
contra 1 de los 8 miembros de un clúster queda con enlace 0.11 < 0.85 aunque el par esté etiquetado SAME.
"""

from __future__ import annotations

import numpy as np
import pytest

from saturation_engine.services.clustering_v2 import agglomerative as ag


def _groups(labels):
    out = {}
    for node, lab in enumerate(np.asarray(labels).tolist()):
        out.setdefault(lab, []).append(node)
    return sorted(sorted(g) for g in out.values())


def _arr(pairs):
    return (np.array([p[0] for p in pairs], dtype=np.int64), np.array([p[1] for p in pairs], dtype=np.int64))


# =============================================================================
# merge_must_links
# =============================================================================
def test_must_link_merges_the_two_clusters_of_a_labelled_pair():
    labels = np.array([0, 0, 0, 1, 1, 2])
    ei, ej = _arr([(2, 3)])
    new, info = ag.merge_must_links(labels, ei, ej)
    assert _groups(new) == [[0, 1, 2, 3, 4], [5]]
    assert info["merged"] == 1 and info["pairs"] == 1


def test_must_link_respects_a_veto_between_the_clusters():
    labels = np.array([0, 0, 1, 1])
    ei, ej = _arr([(1, 2)])
    vi, vj = _arr([(0, 3)])  # DIFFERENT label between two other members
    new, info = ag.merge_must_links(labels, ei, ej, veto_i=vi, veto_j=vj)
    assert _groups(new) == [[0, 1], [2, 3]]
    assert info["veto_blocked"] == 1 and info["merged"] == 0


def test_must_link_vetoes_accumulate_through_merges():
    # A-B merge first (heavier), then (A∪B)-C is blocked by the veto between A and C
    labels = np.array([0, 1, 2])
    ei, ej = _arr([(0, 1), (1, 2)])
    w = np.array([0.95, 0.90])
    vi, vj = _arr([(0, 2)])
    new, info = ag.merge_must_links(labels, ei, ej, w, veto_i=vi, veto_j=vj)
    assert _groups(new) == [[0, 1], [2]]
    assert (info["merged"], info["veto_blocked"]) == (1, 1)


def test_must_link_respects_the_size_cap():
    labels = np.array([0, 0, 0, 1, 1])
    ei, ej = _arr([(0, 3)])
    new, info = ag.merge_must_links(labels, ei, ej, max_size=4)
    assert _groups(new) == [[0, 1, 2], [3, 4]]
    assert info["size_blocked"] == 1


def test_must_link_already_together_and_no_pairs_leave_labels_untouched():
    labels = np.array([3, 3, 7])
    new, info = ag.merge_must_links(labels, *_arr([(0, 1)]))
    assert new.tolist() == [3, 3, 7] and info["already_together"] == 1
    new, info = ag.merge_must_links(labels, np.array([], dtype=np.int64), np.array([], dtype=np.int64))
    assert new.tolist() == [3, 3, 7] and info["pairs"] == 0


def test_must_link_order_is_by_weight_then_nodes():
    # the label (0.95) goes before the judge (0.90): with a cap of 2 only the label pair merges
    labels = np.arange(3)
    ei, ej = _arr([(1, 2), (0, 1)])
    new, _ = ag.merge_must_links(labels, ei, ej, np.array([0.90, 0.95]), max_size=2)
    assert _groups(new) == [[0, 1], [2]]


def test_must_link_groups_as_init_labels_survive_the_size_cap():
    # must-link group {0, 1} (no edge between them); at 0.85 all five nodes form one cluster, above max_size 3. The
    # tightening re-clusters from the groups at a stricter cut: {0, 1, 2} at 0.96, never splitting {0, 1}
    groups, _ = ag.merge_must_links(np.arange(5), *_arr([(0, 1)]))
    edges = [(0, 2, 0.99), (1, 2, 0.99), (0, 3, 0.95), (1, 3, 0.95), (2, 3, 0.95),
             (0, 4, 0.9), (1, 4, 0.9), (2, 4, 0.9), (3, 4, 0.9)]
    ei, ej = _arr(edges)
    w = np.array([e[2] for e in edges])
    res = ag.average_linkage(5, ei, ej, w, 0.85, init_labels=groups, max_size=3, tighten_keeps_init=True)
    assert _groups(res.labels) == [[0, 1, 2], [3], [4]]
    # without tighten_keeps_init the size cap re-clusters from singletons and splits the group (the families step
    # relies on that behaviour, so it stays the default)
    res2 = ag.average_linkage(5, ei, ej, w, 0.85, init_labels=groups, max_size=3)
    assert not any({0, 1} <= set(x) for x in _groups(res2.labels))


# =============================================================================
# denominator="observed" (D-527)
# =============================================================================
def _link(n, edges, cut=0.85, obs=(), **kw):
    ei, ej = _arr(edges)
    w = np.array([e[2] for e in edges], dtype=np.float64)
    oi, oj = _arr(obs) if obs else (None, None)
    return ag.average_linkage(n, ei, ej, w, cut, obs_i=oi, obs_j=oj, **kw)


CLIQUE4 = [(i, j, 0.95) for i in range(4) for j in range(i + 1, 4)]


def test_observed_denominator_joins_a_listing_accepted_against_one_member():
    # node 4 accepted (0.90) against 1 of the 4 members; the other 3 pairs were never retrieved
    edges = CLIQUE4 + [(3, 4, 0.90)]
    assert _groups(_link(5, edges).labels) == [[0, 1, 2, 3], [4]]  # UPGMA: 0.90 / 4 = 0.225
    assert _groups(_link(5, edges, denominator="observed").labels) == [[0, 1, 2, 3, 4]]


def test_observed_denominator_counts_rejected_pairs_as_zero():
    edges = CLIQUE4 + [(3, 4, 0.90)]
    res = _link(5, edges, obs=[(0, 4)], denominator="observed")  # (0, 4) REJECT: 0.90 / 2 = 0.45
    assert _groups(res.labels) == [[0, 1, 2, 3], [4]]


def test_observed_denominator_min_coverage():
    edges = CLIQUE4 + [(3, 4, 0.90)]  # 1 observed pair of 4 = coverage 0.25
    assert _groups(_link(5, edges, denominator="observed", min_coverage=0.5).labels) == [[0, 1, 2, 3], [4]]
    assert _groups(_link(5, edges, denominator="observed", min_coverage=0.25).labels) == [[0, 1, 2, 3, 4]]


def test_observed_denominator_chains_only_through_unobserved_pairs():
    path = [(0, 1, 0.95), (1, 2, 0.96), (2, 3, 0.95)]
    assert max(len(g) for g in _groups(_link(4, path, denominator="observed").labels)) == 4
    closed = _link(4, path, obs=[(0, 2), (1, 3), (0, 3)], denominator="observed")  # every other pair REJECT
    assert max(len(g) for g in _groups(closed.labels)) == 2


def test_observed_equals_average_when_every_pair_is_observed():
    rng = np.random.default_rng(11)
    n = 30
    x = rng.normal(size=(n, 5))
    x /= np.linalg.norm(x, axis=1, keepdims=True)
    sim = x @ x.T
    edges, obs = [], []
    for i in range(n):
        for j in range(i + 1, n):
            (edges if sim[i, j] > 0.3 else obs).append((i, j, float((sim[i, j] + 1) / 2)))
    a = _link(n, edges, cut=0.8)
    b = _link(n, edges, cut=0.8, obs=[(i, j) for i, j, _ in obs], denominator="observed")
    assert _groups(a.labels) == _groups(b.labels)


def test_observed_respects_vetoes_and_the_size_cap():
    edges = CLIQUE4 + [(3, 4, 0.90)]
    res = _link(5, edges, denominator="observed", veto_i=np.array([4]), veto_j=np.array([0]))
    assert _groups(res.labels) == [[0, 1, 2, 3], [4]]
    res = _link(5, edges, denominator="observed", max_size=4)
    assert max(len(g) for g in _groups(res.labels)) <= 4


def test_observed_pairs_in_reach_drops_unreachable_duplicate_and_edge_pairs():
    ei, ej = _arr([(0, 1), (2, 3)])
    oi, oj = _arr([(0, 1), (1, 0), (0, 2), (0, 0), (2, 3), (3, 2), (1, 4)])
    lo, hi = ag.observed_pairs_in_reach(5, ei, ej, oi, oj)
    assert list(zip(lo.tolist(), hi.tolist())) == []  # (0,1),(2,3) are edges; (0,2),(1,4) unreachable
    lo, hi = ag.observed_pairs_in_reach(5, ei, ej, *_arr([(0, 2), (4, 1)]), init_labels=np.array([0, 0, 0, 0, 1]))
    assert list(zip(lo.tolist(), hi.tolist())) == [(0, 2)]  # the init group {0..3} makes (0, 2) reachable


def test_bad_denominator_is_an_error():
    with pytest.raises(ValueError):
        _link(2, [(0, 1, 0.9)], denominator="median")


# =============================================================================
# cluster_products con las opciones nuevas (bandas bands-v1: sin contexto de catálogo)
# =============================================================================
from saturation_engine.services.clustering_v2 import bands as bd  # noqa: E402
from saturation_engine.services.clustering_v2.config import BANDS_V1, CLUSTER_V1  # noqa: E402
from saturation_engine.services.clustering_v2.data import Catalog  # noqa: E402
from saturation_engine.services.clustering_v2.products import cluster_products  # noqa: E402


def _cat():
    return Catalog.from_records([{"product_id": p, "supplier_id": p * 10, "title": f"p{p}", "price": 10000}
                                 for p in (1, 2, 3, 4, 5)])


def _pt(extra):
    # {1,2,3,4}: clique ACCEPT (visual and title 0.99: weight 0.99, above a label's 0.95, so the clique forms first);
    # 5 only paired with the members listed in ``extra``
    recs = [{"pid_a": a, "pid_b": b, "supplier_a": a * 10, "supplier_b": b * 10, "visual_cos": 0.99,
             "title_cos_minilm": 0.99} for a in (1, 2, 3, 4) for b in (1, 2, 3, 4) if a < b]
    for a, b, v, t in extra:
        recs.append({"pid_a": a, "pid_b": b, "supplier_a": a * 10, "supplier_b": b * 10, "visual_cos": v,
                     "title_cos_minilm": t})
    return bd.PairTable.from_records(recs)


def _same(part, cat, a, b):
    n = cat.node_of([a, b])
    return part.labels[n[0]] == part.labels[n[1]]


ML_CFG = {**CLUSTER_V1, "must_link": {"mode": "post", "reasons": ["HUMAN_SAME", "HUMAN_VARIANT", "JUDGE_SAME"]}}


def test_cluster_products_must_link_joins_a_labelled_pair_the_average_leaves_out():
    cat, pt = _cat(), _pt([(4, 5, 0.80, 0.5)])  # GRAY by the signals, labelled SAME
    d = bd.classify_pairs(pt, BANDS_V1, human_labels={(4, 5): "SAME"})
    assert d.reason[-1] == "HUMAN_SAME"
    assert not _same(cluster_products(cat, pt, d, cfg=CLUSTER_V1), cat, 4, 5)  # 0.95 / 4 < 0.85
    part = cluster_products(cat, pt, d, cfg=ML_CFG)
    assert _same(part, cat, 4, 5) and _same(part, cat, 1, 5)
    assert part.diag["must_link"]["merged"] == 1
    pre = cluster_products(cat, pt, d, cfg={**ML_CFG, "must_link": {**ML_CFG["must_link"], "mode": "pre"}})
    assert _same(pre, cat, 4, 5)  # the group {4, 5} is kept; 4's clique mates may then stay apart
    assert cluster_products(cat, pt, d, cfg=CLUSTER_V1).diag["must_link"] is None


def test_cluster_products_must_link_never_overrides_a_different_label():
    cat, pt = _cat(), _pt([(4, 5, 0.80, 0.5), (1, 5, 0.80, 0.5)])
    d = bd.classify_pairs(pt, BANDS_V1, human_labels={(4, 5): "SAME", (1, 5): "DIFFERENT"})
    part = cluster_products(cat, pt, d, cfg=ML_CFG)
    assert not _same(part, cat, 4, 5)
    assert part.diag["must_link"]["veto_blocked"] == 1


def test_cluster_products_observed_linkage_counts_rejects_not_missing_pairs():
    cat = _cat()
    obs = {**CLUSTER_V1, "linkage": {"denominator": "observed", "observed_bands": ["REJECT"]}}
    pt = _pt([(4, 5, 0.96, 0.5)])  # VISUAL_HIGH against 1 of 4; the other 3 pairs never retrieved
    d = bd.classify_pairs(pt, BANDS_V1)
    assert not _same(cluster_products(cat, pt, d, cfg=CLUSTER_V1), cat, 4, 5)
    part = cluster_products(cat, pt, d, cfg=obs)
    assert _same(part, cat, 4, 5) and part.diag["linkage"]["denominator"] == "observed"
    pt = _pt([(4, 5, 0.96, 0.5), (1, 5, 0.50, 0.3)])  # (1, 5) LOW_SIGNAL: a REJECT counts as 0
    d = bd.classify_pairs(pt, BANDS_V1)
    assert d.reason[-1] == "LOW_SIGNAL"
    assert not _same(cluster_products(cat, pt, d, cfg=obs), cat, 4, 5)  # 0.96 / 2 < 0.85
    # with GRAY as unknown too, a GRAY pair (visual 0.85, title 0.5) does not dilute; with GRAY observed it does
    pt = _pt([(4, 5, 0.96, 0.5), (1, 5, 0.85, 0.5)])
    d = bd.classify_pairs(pt, BANDS_V1)
    assert d.band[-1] == "GRAY"
    assert _same(cluster_products(cat, pt, d, cfg=obs), cat, 4, 5)
    rg = {**CLUSTER_V1, "linkage": {"denominator": "observed", "observed_bands": ["REJECT", "GRAY"]}}
    assert not _same(cluster_products(cat, pt, d, cfg=rg), cat, 4, 5)


def test_cluster_v1_has_no_must_link_and_the_average_denominator():
    assert CLUSTER_V1.get("must_link") is None and CLUSTER_V1.get("linkage") is None


def test_must_link_left_out_of_the_linkage_does_not_pull_a_member_out_of_its_cluster():
    # clique at visual 0.97 / title 0.9 (weight 0.942) and a SAME label (4, 5) that weighs 0.95: the average linkage
    # merges 4-5 first and {4, 5} never reaches the rest (0.942 / 2): the clique loses 4 (UPGMA order effect, H-545)
    recs = [{"pid_a": a, "pid_b": b, "supplier_a": a * 10, "supplier_b": b * 10, "visual_cos": 0.97,
             "title_cos_minilm": 0.9} for a in (1, 2, 3, 4) for b in (1, 2, 3, 4) if a < b]
    recs.append({"pid_a": 4, "pid_b": 5, "supplier_a": 40, "supplier_b": 50, "visual_cos": 0.80,
                 "title_cos_minilm": 0.5})
    cat, pt = _cat(), bd.PairTable.from_records(recs)
    d = bd.classify_pairs(pt, BANDS_V1, human_labels={(4, 5): "SAME"})
    v1 = cluster_products(cat, pt, d, cfg=CLUSTER_V1)
    assert _same(v1, cat, 4, 5) and not _same(v1, cat, 1, 4)
    post = cluster_products(cat, pt, d, cfg=ML_CFG)
    assert not _same(post, cat, 1, 4)  # post alone: 4 and 5 are already together, nothing to merge
    excl = {**ML_CFG, "must_link": {**ML_CFG["must_link"], "exclude_from_linkage": True}}
    part = cluster_products(cat, pt, d, cfg=excl)
    assert all(_same(part, cat, 1, x) for x in (2, 3, 4, 5))
    assert part.diag["must_link"]["merged"] == 1 and part.diag["must_link"]["exclude_from_linkage"]


# =============================================================================
# configuraciones con nombre y comando
# =============================================================================
from saturation_engine.services.clustering_v2.config import (CLUSTER_CONFIGS, CLUSTER_LAB_OBS,  # noqa: E402
                                                             CLUSTER_LAB_OBS_R75, CLUSTER_V2, MUST_LINK_REASONS)


def test_cluster_v2_is_cluster_v1_plus_must_links_only():
    assert CLUSTER_CONFIGS["cluster-v1"] is CLUSTER_V1 and CLUSTER_CONFIGS["cluster-v2"] is CLUSTER_V2
    assert {k for k in CLUSTER_V2 if k not in CLUSTER_V1} == {"must_link"}
    assert all(CLUSTER_V2[k] == CLUSTER_V1[k] for k in CLUSTER_V1 if k != "version")
    assert CLUSTER_V2["must_link"] == {"mode": "post", "reasons": MUST_LINK_REASONS}
    assert not CLUSTER_V2["must_link"].get("exclude_from_linkage")  # measured, not adopted (18/30)
    assert set(MUST_LINK_REASONS) == {"HUMAN_SAME", "HUMAN_VARIANT", "JUDGE_SAME"}


def test_lab_linkages_only_change_the_denominator():
    for cfg, bands in ((CLUSTER_LAB_OBS, ["REJECT", "GRAY"]), (CLUSTER_LAB_OBS_R75, ["REJECT"])):
        assert {k for k in cfg if k not in CLUSTER_V1} == {"linkage"}
        assert cfg["linkage"]["denominator"] == "observed" and cfg["linkage"]["observed_bands"] == bands
        assert "must_link" not in cfg


@pytest.mark.django_db
def test_command_cluster_v2_joins_a_labelled_pair(world):
    from saturation_engine.models import PairLabel

    from .test_cluster_v2_db import _clusters, _run

    # 9-11 is a REJECT pair of the fixture; a SAME label makes it an ACCEPT edge and a must-link
    PairLabel.objects.create(pid_a=9, pid_b=11, label="SAME", source="CLAUDE", labeled_by="test")
    text = _run("--build", "t-ml", "--no-judge", "--no-scorer", "--cluster", "cluster-v2")
    assert "uniones obligatorias (post)" in text
    assert any({9, 11} <= set(g) for g in _clusters("t-ml"))
    from saturation_engine.models import BuildRegistry

    reg = BuildRegistry.objects.get(build_version="t-ml")
    assert reg.summary["clusters"]["options"]["cluster_version"] == "cluster-v2"


from .test_cluster_v2_db import world  # noqa: E402,F401  (fixture)
