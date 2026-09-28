"""Competencia del tipo de producto ``tipo-v1`` (D-472 (c), D-505…D-509): sustantivo principal, vecindario (mismo
sustantivo y coseno ≥ tau_noun, o coseno ≥ tau_any), conteo de identidades y escritura de las columnas ``type_*``.

Las pruebas puras usan matrices de similitud hechas a mano; la de BD monta un build pequeño con vectores bge sintéticos.
"""

from __future__ import annotations

from decimal import Decimal

import numpy as np
import pytest
from django.core.management import CommandError, call_command

from saturation_engine.services.winners_v2 import type_competition as tc


# ── head noun ────────────────────────────────────────────────────────────────
TITLES = [
    ("reloj kairos dama pulso en acero", 1), ("reloj q q dama acero", 2), ("relojes de pulso dama", 3),
    ("reloj pared gato", 4), ("bolso para dama", 1), ("bolsos de mano charol", 2), ("bolso viajero", 5),
    ("gaban formal", 6), ("gaban pano paris", 7), ("gabanes largos", 8), ("cepillo desenredante", 1),
    ("cepillo para perros", 2), ("cepillo facial", 3), ("knot out cepillo desenredante perros", 9),
    ("combo shilajit gold", 1), ("shilajit resina", 2), ("shilajit gomas", 3), ("cables usb", 4), ("cable tipo c", 5),
    ("cable hdmi", 6),
]


@pytest.fixture
def vocab():
    return tc.build_vocabulary([t for t, _ in TITLES], [i for _, i in TITLES])


def test_singular_uses_the_catalogue_words():
    known = {"reloj", "bolso", "cable", "luz", "papel"}
    assert tc.singular("relojes", known) == "reloj"
    assert tc.singular("bolsos", known) == "bolso"
    assert tc.singular("cables", known) == "cable"  # not "cabl"
    assert tc.singular("papeles", known) == "papel"
    assert tc.singular("luces", known) == "luz"
    assert tc.singular("tenis", known) == "tenis"  # singular unknown: unchanged
    assert tc.singular("gas", known) == "gas"  # too short


def test_vocabulary_needs_three_identities(vocab):
    assert {"reloj", "bolso", "gaban", "cepillo", "shilajit", "cable"} <= vocab.nouns
    assert vocab.identities["reloj"] == 4 and vocab.identities["gaban"] == 3
    # "knot" opens one title only; "pared", "dama" never open one
    assert "knot" not in vocab.nouns and "dama" not in vocab.nouns


def test_head_noun_skips_generic_words_codes_and_brands(vocab):
    assert tc.head_noun("2 combo reloj + perfume", vocab) == "reloj"
    assert tc.head_noun("RELOJES Dama Acero", vocab) == "reloj"
    assert tc.head_noun("semi gabán formal grecia", vocab) == "gaban"
    assert tc.head_noun("Elegante bolso de hombro", vocab) == "bolso"
    assert tc.head_noun("K5 reloj matrix + linterna", vocab) == "reloj"  # a model code first
    assert tc.head_noun("knot out cepillo desenredante perros", vocab) == "cepillo"  # brand first
    assert tc.head_noun("combo shilajit + 21 vitamins", vocab) == "shilajit"
    assert tc.head_noun("smarth g force", vocab) is None
    assert tc.head_noun("", vocab) is None
    assert tc.majority(["reloj", None, "bolso", "reloj"]) == "reloj" and tc.majority([None]) is None


def test_level_and_config():
    cfg = tc.get_config()
    assert [tc.level_of(x, cfg) for x in (1, 10, 11, 40, 41, None)] == ["low", "low", "mid", "mid", "high", None]
    assert tc.type_level_for(3, "reloj", cfg) == "low" and tc.type_level_for(3, None, cfg) is None
    assert cfg["tau_noun"] in cfg["tau_grid"]
    with pytest.raises(ValueError):
        tc.get_config(low_max=50, mid_max=40)
    with pytest.raises(ValueError):
        tc.get_config(tau_noun=0.9, tau_any=0.8)


# ── type groups (D-473) ───────────────────────────────────────────────────────
def test_group_by_noun_splits_the_senses_of_a_noun():
    e = np.eye(8, dtype=np.float32)
    watch_a, watch_b = tc.l2_normalize(np.vstack([e[0] + 0.3 * e[1], e[0] + 0.3 * e[2]]))
    wall = e[3]  # same noun, other sense
    cent = np.vstack([watch_a, watch_b, wall, e[4], e[5], np.zeros(8)]).astype(np.float16)
    nouns = ["reloj", "reloj", "reloj", "peluche", None, "peluche"]  # the last one has no vector
    group, label = tc.group_by_noun(nouns, cent, 0.60)
    assert group[0] == group[1] != group[2]  # wrist watches together, the wall clock apart
    assert len(set(group.tolist())) == 5 and label[int(group[3])] == "peluche" and label[int(group[4])] is None
    assert group[5] not in (group[3],)  # without a vector: its own group
    # deterministic ids: nouns in alphabetical order ("peluche" < "reloj")
    assert group[3] == 0 and group[0] == 1


def test_group_stats_and_catalog_kind():
    group = np.array([0, 0, 0, 1, 1])
    idents = [{1}, {1, 2}, {1}, {3}, {4}]
    st = tc.group_stats(group, idents)
    # group 0: 3 models; identity 1 sells 3 of them, identity 2 one -> mpi (3 + 1) / 2 = 2
    assert st[0] == {"models": 3, "identities": 2, "mpi": 2.0, "share2": 0.5, "share3": 0.5}
    assert st[1]["mpi"] == 1.0 and st[1]["share2"] == 0.0
    cfg = tc.get_config()
    assert tc.catalog_kind({"models": 12, "identities": 8, "mpi": 1.7}, "reloj", cfg) == tc.KIND_CATALOG
    # one model per supplier, few models, a brand line of a handful of suppliers, type not recognised
    assert tc.catalog_kind({"models": 12, "identities": 8, "mpi": 1.5}, "reloj", cfg) == tc.KIND_HERO
    assert tc.catalog_kind({"models": 9, "identities": 8, "mpi": 4.0}, "reloj", cfg) == tc.KIND_HERO
    assert tc.catalog_kind({"models": 10, "identities": 5, "mpi": 2.4}, "chao", cfg) == tc.KIND_HERO
    # ... unless the few suppliers have dozens of models (a shop with 42 watches is a catalogue)
    assert tc.catalog_kind({"models": 42, "identities": 3, "mpi": 14.0}, "reloj", cfg) == tc.KIND_CATALOG
    assert tc.catalog_kind({"models": 50, "identities": 20, "mpi": 3.0}, None, cfg) == tc.KIND_HERO


# ── neighbourhood ────────────────────────────────────────────────────────────
def test_best_per_key_keeps_the_most_similar_listing():
    q = np.array([0, 0, 0, 1])
    ident = np.array([5, 5, 6, 5])
    sim = np.array([0.7, 0.9, 0.8, 0.95], dtype=np.float32)
    pid = np.array([10, 11, 12, 13])
    bq, bi, bs, bp = tc.best_per_key(q, ident, sim, pid)
    assert list(zip(bq, bi, bp)) == [(0, 5, 11), (0, 6, 12), (1, 5, 13)]


def _accumulate(sim, q_noun, b_noun, b_ident, b_pid, own_q, own_ident, taus=(0.62, 0.70)):
    acc = tc.NeighbourAccumulator(len(q_noun), taus, tau_any=0.80)
    acc.add(0, np.asarray(sim, dtype=np.float32), np.asarray(b_ident), np.asarray(b_pid),
            q_noun=np.asarray(q_noun), b_noun=np.asarray(b_noun))
    return acc, tc.count_identities(len(q_noun), acc.finish(), acc.taus, acc.listings, own_q, own_ident,
                                    tau_examples=0.62, n_examples=2)


def test_same_noun_above_tau_noun_or_any_noun_above_tau_any():
    # query 0 has noun 7, query 1 has no noun. Listings (identity, noun):
    #   L0 (1, 7) own listing of query 0, L1 (2, 7), L2 (3, 7), L3 (4, 8), L4 (5, 8), L5 (2, 7)
    b_ident, b_noun, b_pid = [1, 2, 3, 4, 5, 2], [7, 7, 7, 8, 8, 7], [100, 101, 102, 103, 104, 105]
    sim = [
        [1.00, 0.65, 0.60, 0.79, 0.85, 0.75],  # q0: L1 (same noun .65) yes, L2 (.60) no, L3 (other noun .79) no,
                                                #     L4 (other noun .85) yes, L5 (identity 2 again) yes
        [0.10, 0.70, 0.90, 0.81, 0.30, 0.20],  # q1 (no noun): only ≥ 0.80 → L2, L3
    ]
    acc, c = _accumulate(sim, [7, -1], b_noun, b_ident, b_pid, own_q=[0, 1], own_ident=[1, 9])
    ident62, list62 = c.at(0.62)
    assert list(list62) == [4, 2]  # q0: L0, L1, L4, L5; q1: L2, L3
    assert list(ident62) == [3 + 0, 3]  # q0: {1, 2, 5}; q1: own 9 + {3, 4}
    ident70, list70 = c.at(0.70)
    assert list(ident70) == [3, 3] and list(list70) == [3, 2]  # q0 at .70: L1 (.65) out, L5 (.75) keeps identity 2
    assert list(c.own) == [1, 1]
    # examples: other identities only, most similar first; identity 2 appears once (its best listing, L5 .75)
    assert c.examples[0] == [(104, 0.85), (105, 0.75)]
    assert c.nearest_other[0] == pytest.approx(0.85) and c.nearest_other[1] == pytest.approx(0.90)


def test_neighbourhood_streams_chunks_and_skips_queries_without_vector():
    rng = np.random.default_rng(0)
    base = tc.l2_normalize(rng.normal(size=(6, 8)))
    queries = np.vstack([base[0], base[3], np.zeros(8)]).astype(np.float16)
    valid = np.array([True, True, False])
    chunks = [(np.array([10, 11, 12]), np.array([1, 2, 3]), np.array([0, 0, 1]), base[:3]),
              (np.array([13, 14, 15]), np.array([4, 5, 6]), np.array([1, 0, 0]), base[3:])]
    acc = tc.neighbourhood(queries, valid, np.array([0, 1, 0]), iter(chunks), (0.62,), 0.80, query_chunk=2)
    q, ident, s, pid = acc.finish()
    # every query finds itself; the invalid one finds nothing
    assert (0, 1, 10) in set(zip(q.tolist(), ident.tolist(), pid.tolist()))
    assert (1, 4, 13) in set(zip(q.tolist(), ident.tolist(), pid.tolist()))
    assert 2 not in set(q.tolist())
    assert tc.noun_identities([0, 0, 1, -1], [1, 2, 1, 3]) == {0: 2, 1: 1}


# ── database ─────────────────────────────────────────────────────────────────
BUILD = "tipo-test"


def _vec(*pairs) -> list[float]:
    v = np.zeros(1024, dtype=np.float32)
    for i, x in pairs:
        v[i] = x
    return (v / np.linalg.norm(v)).tolist()


@pytest.fixture
def type_build(db):
    from saturation_engine.models import ClusterMembershipV2, ClusterV2, Product, ProductTitleEmbedding, WinnerV2
    from saturation_engine.models.warehouse import Supplier

    for s in range(1, 8):
        Supplier.objects.create(supplier_id=s)
    rows = [  # pid, supplier, title, vector
        (201, 1, "Reloj kairos dama acero", _vec((0, 1.0))),
        (202, 2, "Reloj dama acero inoxidable", _vec((0, 1.0))),                  # same noun, cos 1.0
        (203, 3, "Relojes de pulso dama", _vec((0, 0.72), (3, 0.694))),           # same noun, cos 0.72
        (204, 4, "Reloj pared gato", _vec((0, 0.5), (1, 0.866))),                 # same noun, cos 0.50: out
        (205, 5, "Lampara led escritorio", _vec((2, 1.0))),
        (206, 6, "Lampara de mesa", _vec((2, 0.9), (4, 0.436))),                  # same noun, cos 0.90
        (207, 2, "Lampara led noche", _vec((2, 0.3), (5, 0.954))),                # same noun, cos 0.30: out
        (208, 4, "Luminaria led escritorio", _vec((2, 0.85), (6, 0.527))),        # other noun, cos 0.85: in
        (209, 7, "Reloj dama", _vec((0, 1.0))),                                   # inactive: out of the universe
        (210, 7, "Homepod mini", _vec((7, 1.0))),                                 # no head noun: level undetermined
    ]
    clusters = {}
    for pid, sup, title, vec in rows:
        p = Product.objects.create(product_id=pid, supplier_id=sup, title=title, title_core=title.lower(),
                                   is_active=pid != 209, listing_kind="PRODUCT", hygiene_version="h1",
                                   sale_price=Decimal(50000), suggested_price=Decimal(90000), raw_data={})
        ProductTitleEmbedding.objects.create(product=p, emb_minilm=[0.1] * 384, emb_bge=vec, text_used=title)
        c = ClusterV2.objects.create(level=ClusterV2.LEVEL_PRODUCT, canonical_title=title.lower(),
                                     representative_product=p, n_listings=1, n_suppliers=1, build_version=BUILD)
        ClusterMembershipV2.objects.create(product=p, cluster=c, level=ClusterV2.LEVEL_PRODUCT,
                                           join_method="SINGLETON", build_version=BUILD)
        clusters[pid] = c
    for pid in (201, 205, 204, 210):  # four clusters in explorer views
        WinnerV2.objects.create(cluster=clusters[pid], n_suppliers=1, build_version=BUILD, sat_view_m=1,
                                gate_passed=pid != 204, explorer_version="sat-v1")
    WinnerV2.objects.create(cluster=clusters[206], n_suppliers=1, build_version=BUILD)  # in no view
    return clusters


def test_command_writes_only_type_columns(type_build):
    from saturation_engine.models import WinnerV2

    call_command("score_type_competition", "--build", BUILD, "--dry-run", "--identity-version", "none")
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(type_version=None).exists()
    call_command("score_type_competition", "--build", BUILD, "--identity-version", "none")
    w = {x.cluster.representative_product_id: x for x in WinnerV2.objects.filter(build_version=BUILD)}
    k = w[201]
    # reloj: own (1) + 202 (2, cos 1.0) + 203 (3, cos .70); 204 (.50) out; 209 inactive
    assert (k.type_suppliers, k.type_listings, k.type_level, k.type_version) == (3, 3, "low", tc.TYPE_VERSION)
    bd = k.type_breakdown
    assert bd["noun"] == "reloj" and bd["noun_suppliers"] == 4 and bd["own_identities"] == 1
    assert [e["product_id"] for e in bd["examples"]] == [202, 203] and bd["examples"][0]["title"].startswith("Reloj")
    assert bd["grid"]["0.70"][0] == 3 and bd["grid"]["0.66"][0] == 3
    lamp = w[205]
    # lampara: own (5) + 206 (6, same noun .90) + 208 (4, other noun .85); 207 (.30) out
    assert lamp.type_suppliers == 3 and lamp.type_breakdown["noun"] == "lampara"
    assert w[206].type_version is None  # not in a view
    assert w[204].type_suppliers >= 1  # measured (in a view), even without the value gate
    # type groups: 201 and 202 (same noun, cosine 1.0) share a group; 204 (wall clock, .50) does not; one model per
    # supplier and < 10 models: «héroe»
    assert k.type_group is not None and k.type_group == bd["group"]["id"] and k.type_kind == "hero"
    assert bd["group"]["models"] >= 2 and bd["group"]["noun"] == "reloj" and w[204].type_group != k.type_group
    # no head noun: the count is measured (cosine ≥ 0.80 only) but the level stays undetermined (H-528)
    assert w[210].type_suppliers == 1 and w[210].type_level is None and w[210].type_breakdown["noun"] is None
    # v1 / explorer columns untouched
    assert w[201].sat_view_m == 1 and w[201].explorer_version == "sat-v1"
    call_command("score_type_competition", "--build", BUILD, "--clear")
    assert not WinnerV2.objects.filter(build_version=BUILD).exclude(type_version=None).exists()


def test_command_errors(type_build):
    with pytest.raises(CommandError):
        call_command("score_type_competition", "--build", "no-such-build")
    with pytest.raises(CommandError):
        call_command("score_type_competition", "--build", BUILD, "--low-max", "50", "--mid-max", "40")
