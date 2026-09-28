"""Cola ``verif`` (D-282, D-320): verificación de la cabeza de la lista con el anotador Claude.

* Pura: ``select_verif_pairs`` (topes, huecos reservados del texto, identidad, par visual, repetidos, total).
* Con BD: build sintético ``vq-test`` con dos entregables, identidades ``sg-v1``, ``pair_decisions``,
  ``candidate_pairs``, títulos bge/MiniLM y centroides SigLIP; la cola, el script de exportación (sin red) y la API.

Build ``vq-test`` (proveedores 1..9; el 9 es la misma identidad que el 1):

* A = [1] (s1), entregable ``rank_v2`` 1; B = [2] (s2), entregable ``rank_v2`` 2.
* Decisiones: (1,2) GRAY entre los dos candidatos; (1,3) GRAY; (1,4) REJECT ``PRICE_GAP`` con visual 0.96 (fuerte);
  (2,4) REJECT ``LOW_SIGNAL`` débil; (1,5) GRAY con la misma identidad (s9 ~ s1); (1,10) GRAY con etiqueta CLAUDE;
  (2,3) ACCEPT sin fusionar.
* Títulos: 6 y 7 son vecinos de 1 (coseno 0.90), 7 con la misma foto (par visual); 8 (fuera del build) es vecino de 2.
"""

from __future__ import annotations

import importlib.util
import json
import math
import tempfile
from decimal import Decimal
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from saturation_engine.models import (
    CandidatePair, ClusterMembershipV2, ClusterV2, PairDecision, PairLabel, Product, ProductEmbedding,
    ProductTitleEmbedding, SupplierGroup, WinnerV2,
)
from saturation_engine.models.warehouse import Supplier
from saturation_engine.services import labels_common as lc
from saturation_engine.views.v2 import verif_queue as vq
from saturation_engine.views.v2.common import OptionalTables

ROOT = Path(__file__).resolve().parents[1]
BUILD = "vq-test"


# =============================================================================
# Pura
# =============================================================================
def _cand(cid, rank, idents=(1,), members=(1,)):
    return {"cluster_id": cid, "winner_rank": rank, "title": f"c{cid}", "idents": set(idents), "members": set(members)}


def _top(cid, me, other, *, band="GRAY", p=0.1, vis=0.9, ident=None, other_cluster=None, tmini=None, tbge=None):
    a, b = min(me, other), max(me, other)
    return {"cluster_id": cid, "me": me, "pid_a": a, "pid_b": b, "other": other, "band": band, "p_same": p,
            "visual_cos": vis, "title_cos_minilm": tmini, "title_cos_bge": tbge, "reason": "GRAY_VISUAL",
            "other_ident": ident if ident is not None else other + 100, "other_cluster": other_cluster or other + 1000,
            "fused": vis}


def _text(cid, me, other, cos, *, vis=None, ident=None, in_build=True):
    return {"cluster_id": cid, "me": me, "other": other, "cos": cos, "cp_visual": None, "centroid_visual": vis,
            "other_ident": ident if ident is not None else other + 100, "other_cluster": other + 1000 if in_build else None,
            "other_in_build": in_build, "in_candidate_pairs": False, "band": None}


def _nbr(cid, me, other, cos, *, lane="visual"):
    """(c) verif:nbr (D-475): fila de :func:`vq.nbr_neighbours` ya con ``cluster_id`` añadido."""
    return {"cluster_id": cid, "me": me, "other": other, "cos": cos, "lane": lane}


def test_select_orders_caps_and_reserves_text_slots():
    c = _cand(1, 1)
    tops = [_top(1, 1, 10 + i, p=0.1 * i) for i in range(5)] + [_top(1, 1, 30, band="REJECT", p=0.99)]
    texts = [_text(1, 1, 50, 0.95), _text(1, 1, 51, 0.90), _text(1, 1, 52, 0.85)]
    stats = vq.new_stats()
    out = vq.select_verif_pairs([c], tops, texts, vq.VerifOptions(per_candidate=4, text_k=2), stats=stats)
    assert [(p["origin"], max(p["pid_a"], p["pid_b"])) for p in out] == [
        ("verif:top", 14), ("verif:top", 13), ("verif:text", 50), ("verif:text", 51)]  # REJECT goes last
    assert stats["candidates_capped"] == 1 and stats["by_origin"] == {"verif:top": 2, "verif:text": 2}
    text = out[2]
    assert text["signals_fallback"]["title_cos_bge"] == 0.95 and text["signals_fallback"]["lanes"] == ["verif_text_knn"]
    assert set(text["signals_fallback"]) >= {"visual_cos", "title_core_equal", "mutual_title"}
    # without text neighbours the candidate uses every slot for (a)
    out = vq.select_verif_pairs([c], tops, [], vq.VerifOptions(per_candidate=4, text_k=2))
    assert len(out) == 4 and {p["origin"] for p in out} == {"verif:top"}


def test_select_filters_identity_visual_pair_duplicates_and_total():
    a = _cand(1, 1, idents=(1,), members=(1,))
    b = _cand(2, 2, idents=(2,), members=(2,))
    tops = [
        _top(1, 1, 2, ident=2, other_cluster=2),  # A-B: belongs to A (better rank)
        _top(1, 1, 9, ident=1),  # same identity as A: never
        _top(2, 2, 1, ident=1, other_cluster=1),  # the same A-B pair seen from B: repeated
        _top(2, 2, 7, ident=107),
    ]
    texts = [
        _text(1, 1, 60, 0.9, vis=0.95),  # has a visual pair: that is (a)'s job
        _text(1, 1, 61, 0.9, ident=500), _text(1, 1, 62, 0.85, ident=500),  # one per identity
        _text(2, 2, 70, 0.9, in_build=False),
    ]
    stats = vq.new_stats()
    out = vq.select_verif_pairs([a, b], tops, texts, vq.VerifOptions(), exclude={(2, 7)}, stats=stats)
    keys = [(p["pid_a"], p["pid_b"], p["origin"]) for p in out]
    assert keys == [(1, 2, "verif:top"), (1, 61, "verif:text"), (2, 70, "verif:text")]
    assert out[0]["winner_rank"] == 1 and out[2]["winner_rank"] == 2 and out[2]["other_in_build"] is False
    assert stats["duplicates_other_candidate"] == 1 and stats["excluded_labeled_or_exported"] == 1
    assert stats["text_with_visual_pair"] == 1 and stats["text_other_outside_build"] == 1
    # total cap
    stats = vq.new_stats()
    out = vq.select_verif_pairs([a, b], tops, texts, vq.VerifOptions(total=2), stats=stats)
    assert len(out) == 2 and stats["total_cap_hit"] and stats["candidates_after_total_cap"] == 1


def test_select_reserves_nbr_slots_and_dedups_lanes():
    """(D-475) (c) reserva sus propios huecos (como (b)) y, si el mismo par aparece por foto y por título, se
    elige una sola vez (queda la de mayor coseno)."""
    c = _cand(1, 1)
    tops = [_top(1, 1, 20, ident=50, p=0.9, vis=0.95, tmini=0.95),
            _top(1, 1, 21, ident=51, p=0.5, vis=0.60, tmini=0.60)]
    nbrs = [_nbr(1, 1, 7, 1.0, lane="visual"), _nbr(1, 1, 6, 0.9, lane="title"),
            _nbr(1, 1, 7, 0.9, lane="title"), _nbr(1, 1, 6, 0.0, lane="visual")]
    stats = vq.new_stats()
    out = vq.select_verif_pairs([c], tops, [], vq.VerifOptions(per_candidate=10, nbr_visual=2, nbr_title=2),
                                nbr_rows=nbrs, stats=stats)
    nbr_out = [p for p in out if p["origin"] == "verif:nbr"]
    assert [(p["pid_a"], p["pid_b"], p["nbr_lane"]) for p in nbr_out] == [(1, 7, "visual"), (1, 6, "title")]
    assert nbr_out[0]["signals_fallback"]["visual_cos"] == 1.0 and nbr_out[0]["band"] is None
    assert nbr_out[1]["signals_fallback"]["title_cos_bge"] == 0.9
    assert stats["nbr_by_lane"] == {"visual": 1, "title": 1} and stats["by_origin"]["verif:nbr"] == 2
    top_out = [p for p in out if p["origin"] == "verif:top"]
    assert len(top_out) == 2  # (a) no perdió huecos: 10 - reserva de (c) (2) le alcanza para sus 2


def test_select_nbr_dedups_against_top_text_and_exclude():
    """(D-475) verif:nbr excluye lo que ya es par verif:top/verif:text del mismo candidato y lo etiquetado/omitido."""
    c = _cand(1, 1)
    tops = [_top(1, 1, 7, ident=6, p=0.9, vis=0.95)]  # (1,7) ya sale por verif:top
    texts = [_text(1, 1, 6, 0.9, ident=5)]  # (1,6) ya sale por verif:text
    nbrs = [_nbr(1, 1, 7, 1.0, lane="visual"), _nbr(1, 1, 6, 0.9, lane="title"), _nbr(1, 1, 30, 0.5, lane="visual")]
    out = vq.select_verif_pairs([c], tops, texts, vq.VerifOptions(per_candidate=10, text_k=5, nbr_visual=2,
                                                                   nbr_title=2),
                                nbr_rows=nbrs, exclude={(1, 30)})
    assert [(p["pid_a"], p["pid_b"], p["origin"]) for p in out] == [
        (1, 7, "verif:top"), (1, 6, "verif:text")]  # nada de verif:nbr: (1,7)/(1,6) repetidos, (1,30) excluido


def test_select_nbr_default_is_a_no_op():
    """(D-475) Con nbr_visual=nbr_title=0 (por defecto), pasar nbr_rows no cambia el resultado (como D-455)."""
    c = _cand(1, 1)
    tops = [_top(1, 1, 20, ident=50, p=0.9, vis=0.95, tmini=0.95)]
    nbrs = [_nbr(1, 1, 7, 1.0, lane="visual")]
    out = vq.select_verif_pairs([c], tops, [], vq.VerifOptions(per_candidate=10), nbr_rows=nbrs)
    assert [p["origin"] for p in out] == ["verif:top"]


def test_options_validate():
    vq.VerifOptions().validate()
    for bad in (dict(top=0), dict(per_candidate=0), dict(text_model="clip"), dict(text_min=0), dict(total=0)):
        with pytest.raises(ValueError):
            vq.VerifOptions(**bad).validate()


def test_options_validate_nbr_fields():
    """(D-475) nbr_visual/nbr_title por defecto (0) no cambian el comportamiento; validan su propio rango."""
    vq.VerifOptions(nbr_visual=0, nbr_title=0).validate()
    vq.VerifOptions(nbr_visual=3, nbr_title=3).validate()
    for bad in (dict(nbr_visual=-1), dict(nbr_title=-1), dict(nbr_visual=51), dict(nbr_title=51)):
        with pytest.raises(ValueError):
            vq.VerifOptions(**bad).validate()


def test_options_validate_narrow_queue_fields():
    """D-455: max_per_identity/min_title/min_visual por defecto (0 / 0.0) no cambian el comportamiento; validan sus
    propios rangos."""
    vq.VerifOptions(max_per_identity=0, min_title=0.0, min_visual=0.0).validate()
    vq.VerifOptions(max_per_identity=2, min_title=0.65, min_visual=0.28).validate()
    for bad in (dict(max_per_identity=-1), dict(min_title=-0.1), dict(min_title=1.1),
                dict(min_visual=-0.1), dict(min_visual=1.1)):
        with pytest.raises(ValueError):
            vq.VerifOptions(**bad).validate()


def test_select_narrow_queue_defaults_are_a_no_op():
    """Con las opciones por defecto (0 / 0.0), el resultado es idéntico al de antes de D-455 (mismo candidato del
    test de arriba, con 3 pares contra la misma identidad rival y uno débil de otra)."""
    c = _cand(1, 1)
    tops = [_top(1, 1, 20, ident=50, p=0.9, vis=0.95, tmini=0.95),
            _top(1, 1, 21, ident=50, p=0.5, vis=0.60, tmini=0.60),
            _top(1, 1, 22, ident=50, p=0.1, vis=0.20, tmini=0.20),
            _top(1, 1, 23, ident=60, p=0.05, vis=0.10, tmini=0.10)]
    out = vq.select_verif_pairs([c], tops, [], vq.VerifOptions(per_candidate=10))
    assert {max(p["pid_a"], p["pid_b"]) for p in out} == {20, 21, 22, 23}  # sin tope ni pisos: los 4 sobreviven


def test_select_max_per_identity_caps_repeats_of_the_same_rival():
    """(D-455, H-477) Un candidato con una serie numerada puede traer varios pares contra el mismo proveedor rival;
    el tope conserva los más fuertes (ya vienen ordenados: no-REJECT primero, luego p_same y fuerza) y no toca a un
    rival distinto."""
    c = _cand(1, 1)
    tops = [_top(1, 1, 20, ident=50, p=0.9, vis=0.95, tmini=0.95),  # identidad 50: la más fuerte
            _top(1, 1, 21, ident=50, p=0.5, vis=0.60, tmini=0.60),  # identidad 50: segunda
            _top(1, 1, 22, ident=50, p=0.1, vis=0.20, tmini=0.20),  # identidad 50: la más débil, se recorta
            _top(1, 1, 23, ident=60, p=0.05, vis=0.10, tmini=0.10)]  # otra identidad: nunca se toca por el tope
    stats = vq.new_stats()
    out = vq.select_verif_pairs([c], tops, [], vq.VerifOptions(per_candidate=10, max_per_identity=2), stats=stats)
    assert {max(p["pid_a"], p["pid_b"]) for p in out} == {20, 21, 23}
    assert stats["dropped_by_identity_cap"] == 1


def test_select_min_title_and_min_visual_floors():
    """(D-455, H-476) Un par sin visual conocido nunca se descarta por ``min_visual``; el piso de título usa el
    mayor de MiniLM/bge."""
    c = _cand(1, 1)
    tops = [
        _top(1, 1, 20, ident=10, vis=0.90, tmini=0.90),  # pasa los dos pisos
        _top(1, 1, 21, ident=11, vis=0.10, tmini=0.90),  # visual bajo: lo tumba min_visual
        _top(1, 1, 22, ident=12, vis=0.90, tmini=0.10),  # título bajo (MiniLM), pero bge alto: pasa
        _top(1, 1, 23, ident=13, vis=0.90, tmini=0.10, tbge=0.10),  # los dos títulos bajos: lo tumba min_title
        _top(1, 1, 24, ident=14, vis=None, tmini=0.90),  # visual desconocido: nunca lo tumba min_visual
    ]
    tops[2]["title_cos_bge"] = 0.90
    stats = vq.new_stats()
    out = vq.select_verif_pairs([c], tops, [], vq.VerifOptions(per_candidate=10, min_title=0.5, min_visual=0.5),
                                stats=stats)
    assert {max(p["pid_a"], p["pid_b"]) for p in out} == {20, 22, 24}
    assert stats["dropped_by_floor"] == 2


def test_select_floor_applies_to_text_neighbours_too():
    """(D-455) ``min_visual``/``min_title`` también filtran (b): usan el visual de los centroides/``candidate_pairs``
    y el coseno del kNN (``cos``) como «título»."""
    c = _cand(1, 1)
    texts = [_text(1, 1, 60, 0.90, ident=200),  # pasa (sin par visual: no lo excluye strong_cos)
             _text(1, 1, 61, 0.55, ident=201)]  # coseno de texto bajo: lo tumba min_title
    stats = vq.new_stats()
    out = vq.select_verif_pairs([c], [], texts, vq.VerifOptions(per_candidate=10, text_k=10, min_title=0.6),
                                stats=stats)
    assert {max(p["pid_a"], p["pid_b"]) for p in out} == {60}
    assert stats["dropped_by_floor"] == 1


# =============================================================================
# Con BD
# =============================================================================
def _unit(dim, spec):
    """Unit vector of ``dim`` with ``{index: weight}``."""
    v = [0.0] * dim
    for i, w in spec.items():
        v[i] = w
    n = math.sqrt(sum(x * x for x in v))
    return [x / n for x in v]


def _title(pid, spec):
    ProductTitleEmbedding.objects.create(product_id=pid, emb_minilm=_unit(384, spec), emb_bge=_unit(1024, spec),
                                         text_used=f"producto {pid}")


def _cluster(title, pids, build=BUILD):
    members = [Product.objects.get(pk=p) for p in pids]
    c = ClusterV2.objects.create(level=ClusterV2.LEVEL_PRODUCT, canonical_title=title, representative_product=members[0],
                                 n_listings=len(members), n_suppliers=len({m.supplier_id for m in members}),
                                 build_version=build, supplier_identity_version="sg-v1")
    for m in members:
        ClusterMembershipV2.objects.create(product=m, cluster=c, level=ClusterV2.LEVEL_PRODUCT,
                                           join_method="AUTO_ACCEPT", build_version=build)
    return c


def _decision(a, b, band, reason, *, p_same=None, band_source="RULES"):
    a, b = min(a, b), max(a, b)
    PairDecision.objects.create(pid_a=a, pid_b=b, band=band, band_initial="GRAY" if band == "GRAY" else band,
                                reason=reason, band_source=band_source, p_same=p_same, build_version=BUILD)


def _cp(a, b, vis, title=None):
    a, b = min(a, b), max(a, b)
    sa, sb = Product.objects.get(pk=a).supplier_id, Product.objects.get(pk=b).supplier_id
    CandidatePair.objects.create(pid_a=a, pid_b=b, supplier_a=sa, supplier_b=sb, same_supplier=sa == sb,
                                 visual_cos=vis, title_cos_minilm=title, build_version="rv-test")


@pytest.fixture
def vq_build(db):
    for s in range(1, 10):
        Supplier.objects.create(supplier_id=s, store_name=f"Tienda {s}")
    SupplierGroup.objects.create(supplier_id=1, group_id=1, version="sg-v1", reason="self")
    SupplierGroup.objects.create(supplier_id=9, group_id=1, version="sg-v1", reason="phone")
    sup = {1: 1, 2: 2, 3: 3, 4: 4, 5: 9, 6: 5, 7: 6, 8: 7, 10: 8}
    for pid, s in sup.items():
        Product.objects.create(product_id=pid, supplier_id=s, title=f"Producto {pid}", title_core=f"producto {pid}",
                               is_active=True, listing_kind="PRODUCT", sale_price=Decimal(20000),
                               suggested_price=Decimal(40000), url_image_s3=f"https://cdn.example/{pid}.jpg",
                               raw_data={})
    cl = {name: _cluster(name, pids) for name, pids in
          {"A": [1], "B": [2], "X": [3], "Y": [4], "Z": [5], "W": [6], "V": [7], "T": [10]}.items()}
    for name, rank in (("A", 1), ("B", 2)):
        WinnerV2.objects.create(cluster=cl[name], n_suppliers=1, winner_score=0.9, rank=rank, is_candidate=True,
                                is_deliverable=True, rank_v2=rank, verification_status="PENDING", build_version=BUILD,
                                breakdown={})
    for name in ("X", "Y", "Z", "W", "V", "T"):
        WinnerV2.objects.create(cluster=cl[name], n_suppliers=1, winner_score=0.1, is_candidate=False,
                                verification_status="VERIFIED", build_version=BUILD, breakdown={})
    _decision(1, 2, "GRAY", "GRAY_VISUAL", p_same=0.1)
    _decision(1, 3, "GRAY", "GRAY_VISUAL", p_same=0.3)
    _decision(1, 4, "REJECT", "PRICE_GAP", p_same=0.9)
    _decision(2, 4, "REJECT", "LOW_SIGNAL", p_same=0.001)
    _decision(1, 5, "GRAY", "GRAY_VISUAL", p_same=0.5)
    _decision(1, 10, "GRAY", "GRAY_VISUAL", p_same=0.2)
    _decision(2, 3, "ACCEPT", "VISUAL_TITLE", p_same=0.6)
    _cp(1, 3, 0.88, 0.5)
    _cp(1, 4, 0.96, 0.4)
    _cp(2, 4, 0.50, 0.3)
    PairLabel.objects.create(pid_a=1, pid_b=10, label="DIFFERENT", source="CLAUDE", labeled_by=lc.CLAUDE_LABELER)
    _title(1, {0: 1.0})
    _title(6, {0: 0.9, 1: math.sqrt(1 - 0.81)})
    _title(7, {0: 0.9, 2: math.sqrt(1 - 0.81)})
    _title(2, {10: 1.0})
    _title(8, {10: 0.85, 11: math.sqrt(1 - 0.85 ** 2)})
    _title(3, {20: 1.0})
    for pid, spec in ((1, {0: 1.0}), (7, {0: 1.0}), (6, {1: 1.0})):
        ProductEmbedding.objects.create(product_id=pid, embedding_visual=_unit(1152, spec))
    return cl


def _pairs(out):
    return [(p["pid_a"], p["pid_b"], p["origin"], p["winner_rank"]) for p in out]


@pytest.mark.django_db
def test_verif_pairs_on_a_build(vq_build):
    out, source, info = vq.verif_pairs(OptionalTables(), BUILD, 100, [], vq.VerifOptions(top=5),
                                       label_sources=("HUMAN", "CLAUDE"))
    assert source == "pair_decisions" and info["order"] == "rank_v2" and info["identity_version"] == "sg-v1"
    assert _pairs(out) == [
        (1, 3, "verif:top", 1), (1, 2, "verif:top", 1), (1, 4, "verif:top", 1),  # REJECT strong, last
        (1, 6, "verif:text", 1),  # 7 has the same photo; 5 is the same identity; 10 is labelled
        (2, 3, "verif:top", 2),  # ACCEPT unmerged; (2, 4) is a weak REJECT; (1, 2) already went with A
        (2, 8, "verif:text", 2),  # outside the build
    ]
    st = info["stats"]
    assert st["candidates"] == 2 and st["candidates_with_pairs"] == 2
    assert st["by_origin"] == {"verif:top": 4, "verif:text": 2} and st["text_other_outside_build"] == 1
    assert st["text_with_visual_pair"] == 1 and st["duplicates_other_candidate"] == 1
    assert out[3]["signals_fallback"]["title_cos_bge"] == pytest.approx(0.9, abs=1e-4)
    # the API excludes only HUMAN labels: the CLAUDE-labelled (1, 10) comes back
    api, _, _ = vq.verif_pairs(OptionalTables(), BUILD, 100, [], vq.VerifOptions(top=1, text_k=0))
    assert (1, 10, "verif:top", 1) in _pairs(api) and all(p["origin"] == "verif:top" for p in api)
    # MiniLM kNN finds the same neighbours; top=1 and the total cap
    mini, _, _ = vq.verif_pairs(OptionalTables(), BUILD, 2, [(1, 3)], vq.VerifOptions(top=1, text_model="minilm"),
                                label_sources=("HUMAN", "CLAUDE"))
    assert _pairs(mini) == [(1, 2, "verif:top", 1), (1, 4, "verif:top", 1)]  # (1, 3) skipped; the total cuts at 2
    mini, _, info = vq.verif_pairs(OptionalTables(), BUILD, 100, [], vq.VerifOptions(top=1, text_model="minilm"),
                                   label_sources=("HUMAN", "CLAUDE"))
    assert (1, 6, "verif:text", 1) in _pairs(mini) and info["stats"]["total_cap_hit"] is False


@pytest.mark.django_db
def test_nbr_neighbours_excludes_identity_inactive_no_photo_and_same_cluster(vq_build):
    """(D-475) La consulta de (c) excluye la misma identidad, lo inactivo, lo sin foto y lo del mismo clúster del
    build, sin piso de coseno (producto 6, coseno 0.0, sigue saliendo)."""
    for sid, name in ((50, "Tienda 50"), (51, "Tienda 51"), (52, "Tienda 52")):
        Supplier.objects.create(supplier_id=sid, store_name=name)
    Product.objects.create(product_id=11, supplier_id=1, title="Producto 11", title_core="producto 11",
                           is_active=True, listing_kind="PRODUCT", sale_price=Decimal(20000),
                           suggested_price=Decimal(40000), url_image_s3="https://cdn.example/11.jpg", raw_data={})
    ProductEmbedding.objects.create(product_id=11, embedding_visual=_unit(1152, {0: 1.0}))  # misma identidad (g1)
    Product.objects.create(product_id=12, supplier_id=50, title="Producto 12", title_core="producto 12",
                           is_active=False, listing_kind="PRODUCT", sale_price=Decimal(20000),
                           suggested_price=Decimal(40000), url_image_s3="https://cdn.example/12.jpg", raw_data={})
    ProductEmbedding.objects.create(product_id=12, embedding_visual=_unit(1152, {0: 1.0}))  # inactivo
    Product.objects.create(product_id=13, supplier_id=51, title="Producto 13", title_core="producto 13",
                           is_active=True, listing_kind="PRODUCT", sale_price=Decimal(20000),
                           suggested_price=Decimal(40000), url_image_s3="", raw_data={})
    ProductEmbedding.objects.create(product_id=13, embedding_visual=_unit(1152, {0: 1.0}))  # sin foto
    Product.objects.create(product_id=14, supplier_id=52, title="Producto 14", title_core="producto 14",
                           is_active=True, listing_kind="PRODUCT", sale_price=Decimal(20000),
                           suggested_price=Decimal(40000), url_image_s3="https://cdn.example/14.jpg", raw_data={})
    ProductEmbedding.objects.create(product_id=14, embedding_visual=_unit(1152, {0: 1.0}))
    ClusterMembershipV2.objects.create(product_id=14, cluster=vq_build["A"], level=ClusterV2.LEVEL_PRODUCT,
                                       join_method="AUTO_ACCEPT", build_version=BUILD)
    out = vq.nbr_neighbours(OptionalTables(), BUILD, [1], {1: vq_build["A"].pk}, {vq_build["A"].pk: {1}},
                            "sg-v1", 5, 0)
    assert [(r["other"], round(r["cos"], 4)) for r in out] == [(7, 1.0), (6, 0.0)]
    # sin la identidad (idents vacío para ese clúster) no consulta nada
    assert vq.nbr_neighbours(OptionalTables(), BUILD, [1], {1: vq_build["A"].pk}, {}, "sg-v1", 5, 0) == []
    # apagado (0/0) no consulta nada
    assert vq.nbr_neighbours(OptionalTables(), BUILD, [1], {1: vq_build["A"].pk}, {vq_build["A"].pk: {1}},
                             "sg-v1", 0, 0) == []


@pytest.mark.django_db
def test_verif_pairs_nbr_lane(vq_build):
    """(D-475) La cola completa: (1,7) por foto (misma foto que 1, excluido de verif:text) y (1,6) por título bge
    (empatado con 7 mismo lente, pero (1,7) ya se llevó ese par por foto: no se repite)."""
    out, source, info = vq.verif_pairs(OptionalTables(), BUILD, 100, [],
                                       vq.VerifOptions(top=1, text_k=0, nbr_visual=2, nbr_title=2),
                                       label_sources=("HUMAN", "CLAUDE"))
    nbr = [p for p in out if p["origin"] == "verif:nbr"]
    assert [(p["pid_a"], p["pid_b"], p["nbr_lane"]) for p in nbr] == [(1, 7, "visual"), (1, 6, "title")]
    assert nbr[0]["signals_fallback"]["visual_cos"] == pytest.approx(1.0, abs=1e-4)
    assert nbr[1]["signals_fallback"]["title_cos_bge"] == pytest.approx(0.9, abs=1e-4)
    assert info["stats"]["nbr_by_lane"] == {"visual": 1, "title": 1}
    # default (0/0): no consulta ni aparece nada de verif:nbr
    off, _, info_off = vq.verif_pairs(OptionalTables(), BUILD, 100, [], vq.VerifOptions(top=1, text_k=0),
                                      label_sources=("HUMAN", "CLAUDE"))
    assert all(p["origin"] != "verif:nbr" for p in off) and info_off["stats"]["nbr_by_lane"] == {}


def _script(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.django_db
def test_export_script_verif_queue(vq_build):
    mod = _script("export_review_pairs")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        rc = mod.main(["--batch-id", "v1", "--out-dir", str(out), "--queues", "verif", "--build", BUILD,
                       "--top", "2", "--no-images"])
        assert rc == 0
        recs = json.loads((out / "v1" / "pairs.json").read_text(encoding="utf-8"))
        assert [(r["pair_id"], r["origin"], r["context"]["winner_rank"]) for r in recs] == [
            ("1-3", "verif:top", 1), ("1-2", "verif:top", 1), ("1-4", "verif:top", 1), ("1-6", "verif:text", 1),
            ("2-3", "verif:top", 2), ("2-8", "verif:text", 2)]
        assert {r["queue"] for r in recs} == {"verif"}
        assert recs[0]["context"]["winner_cluster_id"] == vq_build["A"].pk and recs[0]["context"]["band"] == "GRAY"
        assert recs[3]["signals"]["title_cos_bge"] == pytest.approx(0.9, abs=1e-4)
        assert "p_same" not in json.dumps(recs)  # D-193: no scorer output for the annotator
        manifest = (out / "v1" / "manifest.md").read_text(encoding="utf-8")
        assert "| verif | 1600 | 6 |" in manifest
        assert "## Cola `verif`" in manifest and "Candidatos: **2**" in manifest
        assert "`verif:top` 4, `verif:text` 2" in manifest and "| `PRICE_GAP` | 1 |" in manifest
        # a second batch skips the pairs of the first one
        assert mod.main(["--batch-id", "v2", "--out-dir", str(out), "--queues", "verif", "--build", BUILD,
                         "--top", "2", "--no-images"]) == 0
        assert json.loads((out / "v2" / "pairs.json").read_text(encoding="utf-8")) == []
        with pytest.raises(SystemExit):
            mod.parse_args(["--batch-id", "x", "--queues", "verif", "--verif-text-model", "clip"])


def test_export_script_narrow_queue_flags():
    """(D-455) ``--verif-max-per-identity``/``--verif-min-title``/``--verif-min-visual`` llegan a ``VerifOptions``;
    sin pasarlas, sigue siendo 0 / 0.0 (sin cambio de comportamiento)."""
    mod = _script("export_review_pairs")
    args = mod.parse_args(["--batch-id", "x", "--queues", "verif"])
    assert (args.verif.max_per_identity, args.verif.min_title, args.verif.min_visual) == (0, 0.0, 0.0)
    args = mod.parse_args(["--batch-id", "x", "--queues", "verif", "--verif-max-per-identity", "2",
                           "--verif-min-title", "0.65", "--verif-min-visual", "0.28"])
    assert (args.verif.max_per_identity, args.verif.min_title, args.verif.min_visual) == (2, 0.65, 0.28)
    with pytest.raises(SystemExit):
        mod.parse_args(["--batch-id", "x", "--queues", "verif", "--verif-max-per-identity", "-1"])


def test_export_script_nbr_flags():
    """(D-475) ``--verif-nbr-visual``/``--verif-nbr-title`` (y el atajo ``--verif-nbr``) llegan a ``VerifOptions``;
    sin pasarlas, siguen en 0/0 (sin cambio de comportamiento)."""
    mod = _script("export_review_pairs")
    args = mod.parse_args(["--batch-id", "x", "--queues", "verif"])
    assert (args.verif.nbr_visual, args.verif.nbr_title) == (0, 0)
    args = mod.parse_args(["--batch-id", "x", "--queues", "verif", "--verif-nbr"])  # atajo sin valor: 3 y 3
    assert (args.verif.nbr_visual, args.verif.nbr_title) == (3, 3)
    args = mod.parse_args(["--batch-id", "x", "--queues", "verif", "--verif-nbr", "5"])  # atajo con valor
    assert (args.verif.nbr_visual, args.verif.nbr_title) == (5, 5)
    args = mod.parse_args(["--batch-id", "x", "--queues", "verif", "--verif-nbr-visual", "4"])  # solo foto
    assert (args.verif.nbr_visual, args.verif.nbr_title) == (4, 0)
    # una opción explícita gana sobre el atajo
    args = mod.parse_args(["--batch-id", "x", "--queues", "verif", "--verif-nbr", "--verif-nbr-title", "7"])
    assert (args.verif.nbr_visual, args.verif.nbr_title) == (3, 7)
    with pytest.raises(SystemExit):
        mod.parse_args(["--batch-id", "x", "--queues", "verif", "--verif-nbr-visual", "-1"])


@pytest.mark.django_db
def test_export_script_verif_nbr_queue(vq_build):
    """(D-475) Con ``--verif-nbr-visual``/``--verif-nbr-title`` activados, el lote trae ``verif:nbr``: (1,7) por foto
    (mismo par que ya excluía verif:text por «misma foto»); (1,6) por título ya lo trae verif:text por defecto, así
    que verif:nbr no lo repite."""
    mod = _script("export_review_pairs")
    with tempfile.TemporaryDirectory() as d:
        out = Path(d)
        rc = mod.main(["--batch-id", "n1", "--out-dir", str(out), "--queues", "verif", "--build", BUILD,
                       "--top", "1", "--no-images", "--verif-nbr-visual", "2", "--verif-nbr-title", "2"])
        assert rc == 0
        recs = json.loads((out / "n1" / "pairs.json").read_text(encoding="utf-8"))
        nbr = [r for r in recs if r["origin"] == "verif:nbr"]
        assert [(r["pair_id"], r["context"]["relation"]) for r in nbr] == [("1-7", "verif_nbr")]
        assert nbr[0]["signals"]["visual_cos"] == pytest.approx(1.0, abs=1e-4) and nbr[0]["context"]["band"] is None
        assert any(r["pair_id"] == "1-6" and r["origin"] == "verif:text" for r in recs)  # ya cubierto por (b)
        manifest = (out / "n1" / "manifest.md").read_text(encoding="utf-8")
        assert "verif:nbr" in manifest


@pytest.mark.django_db
def test_api_verif_strategy(vq_build):
    client = APIClient()
    client.force_authenticate(get_user_model().objects.create_user("owner", password="x", is_staff=True))
    r = client.get(f"/api/v2/review/pairs/?strategy=verif&build={BUILD}&text_k=0&limit=10")
    assert r.status_code == 200, r.content[:300]
    d = r.json()
    assert d["strategy"] == "verif" and d["source"] == "pair_decisions"
    assert [p["key"] for p in d["pairs"]][:3] == ["1-3", "1-10", "1-2"]  # HUMAN only is excluded in the API
    assert {p["origin"] for p in d["pairs"]} == {"verif:top"} and d["verif"]["stats"]["candidates"] == 2
    assert d["pairs"][0]["context"]["relation"] == "verif_top" and d["pairs"][0]["context"]["winner_rank"] == 1
    r = client.get(f"/api/v2/review/pairs/?strategy=verif&build={BUILD}&limit=10")  # API default: no title kNN
    assert r.json()["verif"]["options"]["text_k"] == 0 and "1-6" not in [p["key"] for p in r.json()["pairs"]]
    r = client.get(f"/api/v2/review/pairs/?strategy=verif&build={BUILD}&limit=10&text_k=5")
    assert "1-6" in [p["key"] for p in r.json()["pairs"]]
    assert client.get("/api/v2/review/pairs/?strategy=verif&top=0").status_code == 400
