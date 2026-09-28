"""bands-v5 (propuesta D-511, agente-fusion) contra la sobre-partición de ``cv2.8`` y dos opciones de laboratorio medidas
y NO adoptadas (D-512).

``attach_accepted`` (en bands-v5): tras el enlace promedio, un clúster de 1-2 listados se une al clúster mayor al que
apuntan sus aristas ACCEPT fuertes. Opciones de laboratorio (apagadas en toda configuración con nombre): ``TOP_VISUAL``
(GRAY_VISUAL con visual >= 0.93 entre los 3 primeros vecinos visuales -> ACCEPT; 13/17 en el detalle ciego) y
``scorer_region_accept`` (umbral de ACCEPT del scorer 0.20 en GRAY_VISUAL con visual >= 0.90 y puesto <= 5; 26/47).

Los pares son reales de la muestra de sobre-partición de ``cv2.8`` con sus señales de ``candidate_pairs`` ``rv2.3``
(docs/evidencia/2026-09-28-sobreparticion.md).
"""

from __future__ import annotations

import numpy as np
import pytest

from saturation_engine.services.clustering_v2 import agglomerative as ag
from saturation_engine.services.clustering_v2 import bands as bd
from saturation_engine.services.clustering_v2.config import (BANDS_CONFIGS, BANDS_V4PG, BANDS_V5, CLUSTER_V1,
                                                             merged)
from saturation_engine.services.clustering_v2.data import Catalog
from saturation_engine.services.clustering_v2.products import attach_config, cluster_products, describe_clusters

from .test_bands_v4 import CASCO, MARKER, PLACEHOLDERS, TITLES as V4_TITLES


def rec(pid_a, pid_b, v, t, bge, jac, pr, ph, rank, sa=1, sb=2, price_lo=30000.0):
    return {"pid_a": pid_a, "pid_b": pid_b, "supplier_a": sa, "supplier_b": sb, "visual_cos": v,
            "title_cos_minilm": t, "title_cos_bge": bge, "token_jaccard": jac, "price_ratio": pr,
            "phash_min_hamming": ph, "rank_visual": rank, "price_lo": price_lo}


TITLES = {
    **V4_TITLES,
    256979: "Kit Rotuladores doble Colores x60", 671061: "Estuche de marcadores x60 unidades",
    40267: "RODILLERA AJUSTABLE NEGRA", 7059: "RODILLERA NEOPRENO CON FERULA X UNIDAD",
    834920: "Difusor De Aromas 115-010.", 2163744: "Difusor de aromas led redondo color made",
    1018965: "Difusor De Aromas Ambientador De Hogares",
    900001: "Reloj Naviforce NF9250 original", 900002: "Reloj Naviforce NF8070 original",
}
# --- muestra de sobre-partición de cv2.8 (señales rv2.3; etiqueta del detalle ciego) -------------------------------
MARCADORES = rec(256979, 671061, 0.9354, 0.5959, 0.6638, 0.0, 0.9167, 28, 2)  # SAME: estuche Touch 60 (GRAY en cv2.8)
RODILLERA = rec(7059, 40267, 0.9472, 0.7219, 0.6697, 0.1429, 0.4444, 26, 2)  # SAME: misma foto recortada
DIFUSOR_SAME = rec(834920, 1018965, 0.9412, 0.638, 0.7151, 0.5, 0.8596, 32, 1)  # SAME: jarrón de madera
DIFUSOR_DIFF = rec(834920, 2163744, 0.9365, 0.7893, 0.6269, 0.375, 0.9, 20, 4)  # DIFFERENT: esfera LED, puesto 4
#: la opción de laboratorio D-512 (no adoptada: en el detalle ciego 4 de 17 pares de esta zona eran otro producto)
LAB = merged(BANDS_V5, top_visual_accept={"visual_min": 0.93, "max_rank": 3})
# --- guardas: siguen GRAY aunque el puesto sea 1 ----------------------------------------------------------------
CASCO_R1 = {**CASCO, "rank_visual": 1}  # PRICE_GAP con la misma foto y sin palabra: GRAY_SAME_PHOTO_PRICE
MARKER_R1 = {**MARKER, "rank_visual": 1, "price_ratio": 1.0}  # foto principal marcador: GRAY_PLACEHOLDER_PHOTO
CODES_R1 = rec(900001, 900002, 0.94, 0.95, 0.9, 0.6, 1.0, 20, 1)  # NF9250 frente a NF8070: GRAY_MODEL_CODE


def table(records):
    pt = bd.PairTable.from_records(list(records))
    pids = np.array(sorted(TITLES), dtype=np.int64)
    titles = np.array([TITLES[p] for p in pids.tolist()], dtype=object)
    cores = np.array([t.lower() for t in titles], dtype=object)
    ph = np.array([p in PLACEHOLDERS for p in pids.tolist()], dtype=bool)
    return bd.attach_context(pt, pids, titles, cores, np.ones(len(pids), dtype=bool), ph)


def classify(records, cfg):
    d = bd.classify_pairs(table(records), cfg)
    return list(zip(d.band.tolist(), d.reason.tolist()))


def test_bands_v5_is_bands_v4pg_plus_the_attach_step_only():
    assert BANDS_CONFIGS["bands-v5"] is BANDS_V5 and BANDS_V5["version"] == "bands-v5"
    extra = {k for k in BANDS_V5 if k not in BANDS_V4PG}
    assert extra == {"attach_accepted"}
    assert all(BANDS_V5[k] == BANDS_V4PG[k] for k in BANDS_V4PG if k != "version")
    assert "VISUAL_TITLE" not in BANDS_V5["attach_accepted"]["reasons"]  # 43 % precision (H-390)
    # the two lab options of D-512 stay off in every named config
    assert not any(c.get("top_visual_accept") or c.get("scorer_region_accept") for c in BANDS_CONFIGS.values())


def test_bands_v5_classifies_exactly_like_bands_v4pg():
    records = [MARCADORES, RODILLERA, DIFUSOR_SAME, DIFUSOR_DIFF, CASCO_R1, MARKER_R1, CODES_R1]
    assert classify(records, BANDS_V5) == classify(records, BANDS_V4PG)


def test_lab_top_visual_accepts_near_identical_top_ranked_neighbours():
    got = classify([MARCADORES, RODILLERA, DIFUSOR_SAME, DIFUSOR_DIFF], LAB)
    assert got[:3] == [("ACCEPT", "TOP_VISUAL")] * 3
    assert got[3] == ("GRAY", "GRAY_VISUAL")  # puesto 4: fuera
    # bands-v4pg (cv2.8): los cuatro quedan GRAY
    assert [b for b, _ in classify([MARCADORES, RODILLERA, DIFUSOR_SAME, DIFUSOR_DIFF], BANDS_V4PG)] == ["GRAY"] * 4


def test_lab_top_visual_needs_the_rank_and_the_visual_floor():
    no_rank = {**MARCADORES, "rank_visual": None}  # no es vecino visual (o rv2 sin puestos)
    low = {**MARCADORES, "visual_cos": 0.9299}
    assert classify([no_rank, low], LAB) == [("GRAY", "GRAY_VISUAL"), ("GRAY", "GRAY_VISUAL")]
    wider = merged(BANDS_V5, top_visual_accept={"visual_min": 0.92, "max_rank": 4})
    assert classify([low, DIFUSOR_DIFF], wider) == [("ACCEPT", "TOP_VISUAL"), ("ACCEPT", "TOP_VISUAL")]


def test_lab_top_visual_never_overrides_a_guard():
    got = dict(zip(("casco", "marker", "codes"), classify([CASCO_R1, MARKER_R1, CODES_R1], LAB)))
    assert got["casco"] == ("GRAY", "GRAY_SAME_PHOTO_PRICE")
    assert got["marker"] == ("GRAY", "GRAY_PLACEHOLDER_PHOTO")
    assert got["codes"] == ("GRAY", "GRAY_MODEL_CODE")


def test_rank_visual_survives_take_and_concat():
    pt = bd.PairTable.from_records([MARCADORES, DIFUSOR_DIFF])
    assert pt.rank_visual.tolist() == [2, 4]
    assert pt.take(np.array([1])).rank_visual.tolist() == [4]
    assert pt.concat(bd.PairTable.from_records([])).rank_visual.tolist() == [2, 4]
    assert bd.PairTable.from_records([{"pid_a": 1, "pid_b": 2}]).rank_visual.tolist() == [0]


# =============================================================================
# (b) attach_accepted_clusters
# =============================================================================
def test_singleton_joins_the_cluster_its_accept_points_to():
    """cv2.8: a listing accepted (VISUAL_TITLE, VISUAL_HIGH...) against 1-4 members of a cluster of 8 or 15 never
    reaches the average-linkage cut; the attach step joins it."""
    labels = np.array([0] * 8 + [1])
    out, info = ag.attach_accepted_clusters(labels, np.array([0, 3]), np.array([8, 8]), np.array([0.96, 0.9]))
    assert out[8] == out[0] and info == {1: (0, 2, 0.96)}
    assert np.bincount(out).tolist() == [9]


def test_attach_prefers_more_edges_then_the_larger_target_then_the_heavier_edge():
    labels = np.array([0, 0, 0, 1, 1, 2])  # singleton 5: 1 edge to cluster 0 (0.99), 2 edges to cluster 1 (0.9)
    out, _ = ag.attach_accepted_clusters(labels, np.array([0, 3, 4]), np.array([5, 5, 5]),
                                         np.array([0.99, 0.9, 0.9]))
    assert out[5] == out[3] != out[0]
    # one edge each: the larger cluster wins over the heavier edge (the knee brace of the sample: 0.958 to a cluster of
    # 2 listings of another model, 0.955 to a cluster of 7 of the same one)
    labels = np.array([0] * 7 + [1, 1, 2])
    out, _ = ag.attach_accepted_clusters(labels, np.array([0, 7]), np.array([9, 9]), np.array([0.955, 0.958]))
    assert out[9] == out[0]


def test_attach_respects_veto_max_size_and_source_size():
    labels = np.array([0, 0, 0, 1])
    out, info = ag.attach_accepted_clusters(labels, np.array([0]), np.array([3]), np.array([0.95]),
                                            veto_i=np.array([1]), veto_j=np.array([3]))
    assert out[3] != out[0] and not info
    out, info = ag.attach_accepted_clusters(labels, np.array([0]), np.array([3]), np.array([0.95]), max_size=3)
    assert out[3] != out[0] and not info
    pair = np.array([0, 0, 0, 1, 1])  # a 2-listing cluster moves only when max_source_size allows it
    out, _ = ag.attach_accepted_clusters(pair, np.array([0]), np.array([3]), np.array([0.95]))
    assert out[3] != out[0]
    out, _ = ag.attach_accepted_clusters(pair, np.array([0]), np.array([3]), np.array([0.95]), max_source_size=2)
    assert out[3] == out[4] == out[0]
    # ... and with min_member_share 1 both of its listings need an edge to the target
    out, _ = ag.attach_accepted_clusters(pair, np.array([0]), np.array([3]), np.array([0.95]), max_source_size=2,
                                         min_member_share=1.0)
    assert out[3] != out[0]


def test_attach_never_chains_and_keeps_vetoes_between_two_sources():
    # singleton 4 -> singleton 3 -> cluster {0,1,2}: 3 moves, 4 cannot follow it through 3 (no chaining)
    labels = np.array([0, 0, 0, 1, 2])
    out, info = ag.attach_accepted_clusters(labels, np.array([0, 3]), np.array([3, 4]), np.array([0.95, 0.97]))
    assert out[3] == out[0] and out[4] != out[0] and len(info) == 1
    # two singletons attach to one cluster unless a veto joins them (review 2, H-192)
    labels = np.array([0, 0, 1, 2])
    out, info = ag.attach_accepted_clusters(labels, np.array([0, 1]), np.array([2, 3]), np.array([0.96, 0.95]),
                                            veto_i=np.array([2]), veto_j=np.array([3]))
    assert out[2] == out[0] and out[3] != out[0] and len(info) == 1


def test_attach_config_reads_cluster_then_bands_config():
    assert attach_config(CLUSTER_V1, BANDS_V4PG) is None
    assert attach_config(CLUSTER_V1, BANDS_V5)["max_source_size"] == 2
    own = {**CLUSTER_V1, "attach_accepted": {"reasons": ["PHASH"], "max_source_size": 1}}
    assert attach_config(own, BANDS_V5)["reasons"] == ["PHASH"]


def _catalog():
    rows = [(1, 10), (2, 20), (3, 30), (4, 40), (5, 50), (6, 60)]
    return Catalog.from_records([{"product_id": p, "supplier_id": s, "title": f"p{p}", "price": 10000}
                                 for p, s in rows])


def _pairs(reason_edge_to_4: str = "VISUAL_HIGH"):
    # {1,2,3,4} is a clique of ACCEPT (visual 0.97); 5 is accepted only against 4 (visual 0.96 -> VISUAL_HIGH);
    # 6 is accepted against 1 through VISUAL_TITLE only (visual 0.85, MiniLM 0.9)
    clique = [(a, b) for a in (1, 2, 3, 4) for b in (1, 2, 3, 4) if a < b]
    recs = [{"pid_a": a, "pid_b": b, "supplier_a": a * 10, "supplier_b": b * 10, "visual_cos": 0.97,
             "title_cos_minilm": 0.9} for a, b in clique]
    recs.append({"pid_a": 4, "pid_b": 5, "supplier_a": 40, "supplier_b": 50,
                 "visual_cos": 0.96 if reason_edge_to_4 == "VISUAL_HIGH" else 0.85, "title_cos_minilm": 0.9})
    recs.append({"pid_a": 1, "pid_b": 6, "supplier_a": 10, "supplier_b": 60, "visual_cos": 0.85,
                 "title_cos_minilm": 0.9})
    return bd.PairTable.from_records(recs)


def test_cluster_products_attaches_only_through_strong_reasons():
    cat, pt = _catalog(), _pairs()
    cfg = merged(BANDS_V5)
    for k in ("model_code_guard", "title_exact_max_core_freq", "text_only_requires_missing_image",
              "price_gap_pack_aware", "placeholder_photo_guard", "price_gap_same_photo_needs_text",
              "same_supplier_model_code_guard"):
        cfg[k] = None  # sin contexto de catálogo en esta prueba: solo se miden las dos piezas nuevas
    d = bd.classify_pairs(pt, cfg)
    assert dict(zip(zip(pt.pid_a.tolist(), pt.pid_b.tolist()), d.reason.tolist()))[(1, 6)] == "VISUAL_TITLE"
    n = cat.node_of([1, 2, 3, 4, 5, 6])
    base = cluster_products(cat, pt, bd.classify_pairs(pt, {**cfg, "attach_accepted": None}), cfg=CLUSTER_V1)
    assert base.labels[n[4]] != base.labels[n[0]]  # 5: one edge of 4 possible -> 0.96/4 < 0.85, left out
    part = cluster_products(cat, pt, d, cfg=CLUSTER_V1)
    assert part.labels[n[4]] == part.labels[n[0]]  # attached through VISUAL_HIGH
    assert part.labels[n[5]] != part.labels[n[0]]  # VISUAL_TITLE is not a strong reason
    assert part.diag["n_attached_accepted"] == 1
    pc = describe_clusters(cat, pt, d, part)
    big = part.labels[n[0]]
    assert pc.n_suppliers[big] == 5


# =============================================================================
# (c) scorer_region_accept (D-514): ps2 accepts from a lower p_same in the near-identical top-visual GRAY zone
# =============================================================================
def test_scorer_accepts_from_the_region_threshold_only_inside_the_region():
    from saturation_engine.services.clustering_v2.config import SCORER_V2

    region_cfg = merged(BANDS_V4PG, scorer_region_accept={"visual_min": 0.90, "max_rank": 5, "accept": 0.20})
    inside = {**DIFUSOR_DIFF, "visual_cos": 0.91, "rank_visual": 5}  # GRAY_VISUAL, visual 0.91, puesto 5
    outside_rank = {**inside, "pid_b": 1018965, "rank_visual": 6}
    outside_vis = {**inside, "pid_b": 7059, "visual_cos": 0.89}
    low = {**inside, "pid_a": 256979, "pid_b": 671061}
    rej = {**inside, "pid_a": 40267, "pid_b": 7059}
    d = bd.classify_pairs(table([inside, outside_rank, outside_vis, low, rej]), region_cfg)
    assert d.reason.tolist() == ["GRAY_VISUAL"] * 5
    assert d.scorer_accept_at[0] == pytest.approx(0.2) and np.isnan(d.scorer_accept_at[1:3]).all()
    ch = bd.apply_scorer(d, np.array([0.25, 0.25, 0.25, 0.10, 0.003]), SCORER_V2)
    assert list(zip(d.band.tolist(), d.reason.tolist())) == [
        ("ACCEPT", "SCORER_ACCEPT"), ("GRAY", "GRAY_VISUAL"), ("GRAY", "GRAY_VISUAL"), ("GRAY", "GRAY_VISUAL"),
        ("REJECT", "SCORER_REJECT")]
    assert ch["accept_region"] == 1 and ch["accept"] == 1
    # sin la opción (bands-v4pg), nada cambia y el contador no aparece
    d0 = bd.classify_pairs(table([inside]), BANDS_V4PG)
    assert np.isnan(d0.scorer_accept_at).all()
    assert "accept_region" not in bd.apply_scorer(d0, np.array([0.25]), SCORER_V2)
    assert d0.band[0] == "GRAY"


def test_scorer_region_respects_the_no_accept_guards_and_labels():
    from saturation_engine.services.clustering_v2.config import SCORER_V2

    region_cfg = merged(BANDS_V4PG, scorer_region_accept={"visual_min": 0.90, "max_rank": 5, "accept": 0.20})
    casco = {**CASCO, "rank_visual": 1}  # GRAY_SAME_PHOTO_PRICE: not GRAY_VISUAL, the scorer may not accept it
    d = bd.classify_pairs(table([casco]), region_cfg)
    assert d.reason[0] == "GRAY_SAME_PHOTO_PRICE" and np.isnan(d.scorer_accept_at[0])
    bd.apply_scorer(d, np.array([0.3]), SCORER_V2)
    assert d.band[0] == "GRAY"
