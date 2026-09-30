"""Identidad de proveedor ``sg-v3`` (propuesta D-595…D-599, H-615…H-619): el catálogo espejo de cuentas gemelas.
Piezas puras; la lectura de la BD está en ``tests/test_supplier_groups_v3_db.py``."""

from __future__ import annotations

import itertools
import random

import pytest

from saturation_engine.management.commands.build_supplier_groups import k_transitions
from saturation_engine.services import supplier_identity as si

V3 = si.GROUPINGS["sg-v3"]


def lst(pid, sid, title, price, stock=None, phashes=()):
    return si.ListingRecord(pid, sid, title, price, stock, tuple(phashes))


def rec(i, store=None, person=None, phone=None, url=None, cities=()):
    return si.SupplierRecord(i, store, person, phone, url, tuple(cities))


# --------------------------------------------------------------------------- stock informativo
@pytest.mark.parametrize("stock,expected", [
    (265, True), (364.0, True), (980, True), (20, True), (4497, True),
    (100, False), (200.0, False), (1000, False), (4500, False), (10000, False),  # redondos: relleno
    (19, False), (3, False), (0, False),  # casi agotado: frecuente
    (None, False), (12.5, False),
])
def test_informative_stock(stock, expected):
    assert si.informative_stock(stock) is expected


# --------------------------------------------------------------------------- listados espejo
def test_mirror_candidate_pairs_title_and_price():
    L = [
        lst(1, 10, "COSAMIN ASU JOINT HEALT", 26000),
        lst(2, 20, "Cosamin ASU joint healt", 26000),  # misma cuenta distinta, mismo título: espejo
        lst(3, 20, "COSAMIN ASU JOINT HEALT", 30000),  # otro precio (> 3 %): no
        lst(4, 10, "COSAMIN ASU JOINT HEALT", 26000),  # misma cuenta que 1: no se empareja con 1
        lst(5, 30, "Kit Destornillador De Reloj X6", 11000),
        lst(6, 40, "Kit Destornillador De Reloj", 11200),  # Jaccard 4/5 = 0.8 y 1.8 %: espejo
        lst(7, 50, "Kit Destornillador", 11000),  # Jaccard 2/5: no
        lst(8, 60, "COSAMIN ASU JOINT HEALT", None),  # sin precio: no
    ]
    got = {(L[i].product_id, L[j].product_id) for i, j in si.mirror_candidate_pairs(L)}
    assert got == {(1, 2), (2, 4), (5, 6)}


def test_mirror_candidate_pairs_is_exact_against_brute_force():
    rng = random.Random(7)
    words = ["gel", "reductor", "faja", "colageno", "x60", "capsulas", "vitamina", "c", "d3", "zinc", "kit", "pro"]
    L = []
    for pid in range(1, 160):
        n = rng.randint(1, 5)
        title = " ".join(rng.sample(words, n))
        L.append(lst(pid, rng.randint(1, 6), title, rng.choice([10000, 10200, 10400, 12000, 20000])))
    fast = set(si.mirror_candidate_pairs(L, 0.8, 0.03))
    slow = set()
    for i, j in itertools.combinations(range(len(L)), 2):
        a, b = L[i], L[j]
        if a.supplier_id == b.supplier_id:
            continue
        ta, tb = set(si._tokens(a.title)), set(si._tokens(b.title))
        if len(ta & tb) / len(ta | tb) >= 0.8 and abs(a.price - b.price) / max(a.price, b.price) <= 0.03:
            slow.add((i, j))
    assert fast == slow and slow


def test_mirror_evidence_counts_the_smaller_side_stock_and_photo():
    L = [
        # accounts 1 and 2: three mirrored listings; product 11 duplicated on account 2 (21, 24)
        lst(11, 1, "Nutricost colostrum", 26000, 354, [0b1111]),
        lst(21, 2, "NUTRICOST COLOSTRUM", 26000, 354, [0b1110]),  # Hamming 1: same photo; stock twin
        lst(24, 2, "Nutricost colostrum", 26000, 100),  # same product listed twice on account 2
        lst(12, 1, "Gain life digestive support", 24000, 100),
        lst(22, 2, "Gain life digestive support", 24000, 100),  # stock equal but round: not a twin
        lst(13, 1, "Toplux liposomal vitamin c", 25000, 314, [0]),
        lst(23, 2, "Toplux liposomal vitamin c", 25500, 310, [0xFFFF]),  # other photo, stock differs
        lst(14, 1, "Otro producto", 9000),
    ]
    ev = si.mirror_evidence(L, V3)
    e = ev[(1, 2)]
    assert (e.n_mirror, e.n_same_photo, e.n_stock_known, e.n_stock_equal, e.n_stock_twin) == (3, 1, 3, 2, 1)
    assert (e.catalog_a, e.catalog_b) == (4, 4) and e.frac == pytest.approx(0.75)
    assert e.as_dict()["frac"] == 0.75


def test_mirror_evidence_drops_common_listings():
    # «mini shaver» at 15,000 in six stores: a common product, not twin evidence
    L = [lst(100 + s, s, "Mini shaver", 15000) for s in range(1, 7)]
    L += [lst(200, 1, "Faja colombiana", 50000), lst(201, 2, "Faja colombiana", 50000)]
    ev = si.mirror_evidence(L, V3)
    assert ev[(1, 2)].n_mirror == 1 and ev[(1, 2)].n_common == 1
    assert ev[(3, 4)].n_mirror == 0 and ev[(3, 4)].n_common == 1
    loose = si.mirror_evidence(L, {**V3, "mirror_max_listing_share": None})
    assert loose[(1, 2)].n_mirror == 2 and loose[(3, 4)].n_mirror == 1


# --------------------------------------------------------------------------- nombre en común
def test_shared_name():
    tf = {"mubarak": 2, "todo": 40}
    assert si.shared_name(rec(1, "Todonovedad", "GUSTAVO"), rec(2, "Todo Novedad Centro", "Gustavo")) == "gustavo"
    assert si.shared_name(rec(1, "Todonovedad", "Carlos"), rec(2, "Todo Novedad Centro", "Luis")) == "todonovedad"
    assert si.shared_name(rec(1, "DISTRIDROP", "x1"), rec(2, "DISTRIDROP LATAM", "x2")) == "distridrop"
    assert si.shared_name(rec(1, "MUBARAK PROVEEDOR", "a"), rec(2, "Mubarak Perfum", "b"), tf) == "mubarak"
    # a first name alone is not a shared name; nor a word used by many accounts
    assert si.shared_name(rec(1, "Tienda A", "Juan"), rec(2, "Tienda B", "JUAN")) == ""
    assert si.shared_name(rec(1, "Todo Hogar", "a"), rec(2, "Todo Casa", "b"), tf) == ""
    # a short name contained in another does not count (< 6 letters)
    assert si.shared_name(rec(1, "Axe", "a"), rec(2, "Axe Store Bogota", "b")) == ""


def test_name_tokens():
    assert si.name_tokens(rec(1, "MUBARAK PROVEEDOR", "Juan")) == {"mubarak"}
    assert si.name_tokens(rec(1, "Stockeado + Andrey Business", "Helmunt")) == {"stockeado", "andrey", "business",
                                                                                 "helmunt"}


# --------------------------------------------------------------------------- decisión y agrupación
def mp(n, twin=0, catalog=(10, 10)):
    ca, cb = catalog
    return si.MirrorPair(n_mirror=n, n_stock_twin=twin, catalog_a=ca, catalog_b=cb)


def test_mirror_decision():
    assert si.mirror_decision(mp(2, catalog=(3, 3)), ["stock"], V3) == "weak"  # < 3 mirrored listings
    assert si.mirror_decision(mp(5, catalog=(10, 10)), ["stock"], V3) == "link"  # 50 % + support
    assert si.mirror_decision(mp(5, catalog=(10, 10)), [], V3) == "no_support"  # espejo sin apoyo (H-453)
    assert si.mirror_decision(mp(5, catalog=(40, 50)), ["co_upload"], V3) == "weak"  # 12 %: needs a name
    assert si.mirror_decision(mp(5, catalog=(40, 50)), ["name"], V3) == "link"  # 12 % with a distinctive name
    assert si.mirror_decision(mp(5, catalog=(40, 50)), ["person"], V3) == "weak"  # a first name needs 30 %
    assert si.mirror_decision(mp(5, catalog=(60, 50)), ["name"], V3) == "link"  # 5/50 = 10 %: the floor
    assert si.mirror_decision(mp(4, catalog=(60, 50)), ["name"], V3) == "weak"  # 8 %


def test_mirror_support():
    co1 = si.CatalogPair(n_co_upload=1)
    assert si.mirror_support(mp(5, twin=3), None, "", V3) == ["stock"]
    assert si.mirror_support(mp(5, twin=2), co1, "", V3) == ["co_upload"]
    assert si.mirror_support(mp(5), None, "xapitec", V3, person="juan") == ["name"]
    assert si.mirror_support(mp(5), None, "", V3, person="omar") == ["person"]
    assert si.mirror_support(mp(5), None, "", {**V3, "mirror_support_person": False}, person="omar") == []


RECS = [
    rec(651177, "VitalEcoms Prov", "KARLA", "3001116839"),
    rec(844431, "Botania", "paola", "3001110035"),
    rec(527312, "Perfumeria & Tenis Trebol Style", "jose", "3001119344"),
    rec(645088, "Mundo Lociones", "Michael", "3001114742"),
    rec(197931, "Todonovedad", "GUSTAVO", "3001117788", cities=["CALI"]),
    rec(250051, "Todo Novedad Centro", "Gustavo", "3001110061", cities=["CALI"]),
    rec(606227, "TENISET", "JOSE", "3001118016"),
    rec(645402, "DISTRIDROP LATAM", "OMAR", "3001117563"),
    rec(991864, None, "omar"),
    rec(37945, "MejorOnline", "Luis", "3001112171"),
    rec(796149, None, "Luis"),
]
MIRROR = {
    (651177, 844431): si.MirrorPair(n_mirror=171, n_stock_twin=108, catalog_a=204, catalog_b=436),  # stock
    (527312, 645088): si.MirrorPair(n_mirror=156, n_stock_twin=0, catalog_a=253, catalog_b=166),  # sin apoyo
    (527312, 606227): si.MirrorPair(n_mirror=46, catalog_a=253, catalog_b=95),  # persona común «jose», 48 %
    (197931, 250051): si.MirrorPair(n_mirror=48, catalog_a=507, catalog_b=368),  # nombre, 13 %
    (645402, 991864): si.MirrorPair(n_mirror=53, catalog_a=71, catalog_b=61),  # «omar» (aquí no es común), 87 %
}


def test_sg_v3_links_by_mirror_with_support_only():
    g = si.group_suppliers(RECS, V3, {}, MIRROR)
    grp = g.group_of
    assert grp[844431] == 651177 and grp[250051] == 197931 and grp[991864] == 645402 and grp[606227] == 527312
    assert grp[645088] == 645088  # perfumerías: espejo sin apoyo, no enlaza (H-453)
    assert g.excluded.get("mirror_no_support") == 1
    kinds = {(a, b): (k, key) for a, b, k, key in g.links}
    assert kinds[(651177, 844431)] == (si.LINK_CATALOG_MIRROR, "171 espejo (84 %): stock 108")
    assert kinds[(197931, 250051)][1] == "48 espejo (13 %): nombre «gustavo»"
    assert kinds[(645402, 991864)][1] == "53 espejo (87 %): nombre «omar»"
    assert kinds[(527312, 606227)][1] == "46 espejo (48 %): persona «jose»"
    rows = {r["supplier_id"]: r for r in si.identity_rows(g)}
    assert rows[844431]["reason"] == si.LINK_CATALOG_MIRROR and rows[645088]["reason"] == si.REASON_SELF
    assert g.counts["links_by_kind"][si.LINK_CATALOG_MIRROR] == 4
    # the same first name alone at 13 % does not link (the person support needs 30 %)
    low = {(527312, 606227): si.MirrorPair(n_mirror=12, catalog_a=253, catalog_b=95)}
    assert si.group_suppliers(RECS, V3, {}, low).group_of[606227] == 606227


def test_sg_v3_keeps_sg_v2_and_ignores_mirror_in_older_versions():
    cat = {(37945, 796149): si.CatalogPair(n_shared_photo=300, n_same_listing=300, n_co_upload=372)}
    v2 = si.group_suppliers(RECS, si.GROUPINGS["sg-v2"], cat, MIRROR)
    assert v2.group_of[796149] == 37945 and v2.group_of[844431] == 844431  # sg-v2 does not read the mirror
    v3 = si.group_suppliers(RECS, V3, cat, MIRROR)
    assert v3.group_of[796149] == 37945 and v3.group_of[844431] == 651177
    # without mirror evidence sg-v3 is sg-v2
    assert si.group_suppliers(RECS, V3, cat, None).group_of == v2.group_of
    # mirror evidence of accounts that are not in the records is ignored
    assert si.group_suppliers(RECS, V3, cat, {(1, 2): mp(50, twin=50)}).group_of == v2.group_of


def test_grouping_v3_keeps_v2_rules():
    for k, v in si.GROUPING_V2.items():
        if k != "version":
            assert V3[k] == v
    assert si.needs_mirror(V3) and not si.needs_mirror(si.GROUPING_V2) and si.needs_catalog(V3)
    assert si.DEFAULT_IDENTITY_VERSION == "sg-v1"
    assert si.LINK_PRIORITY[si.LINK_NAME_CATALOG] < si.LINK_PRIORITY[si.LINK_CATALOG_MIRROR]
    assert len(si.LINK_CATALOG_MIRROR) <= 16  # supplier_groups.reason is varchar(16)


# --------------------------------------------------------------------------- efecto sobre un build
def test_k_transitions_counts_deliverables_and_accepts_old_rows():
    base = {1: 1, 2: 2, 3: 3}
    new = {1: 1, 2: 1, 3: 3}
    rows = [(10, 2, True, [1, 2], True), (11, 2, True, [1, 2], False), (12, 3, False, [1, 2, 3], False),
            (13, 1, True, [3], True)]
    tr = k_transitions(rows, new, base)
    assert tr["rows"]["2"]["deliverables"] == 1 and tr["rows"]["2"]["lower_deliverables"] == 1
    assert tr["totals"]["deliverables"] == 2 and tr["totals"]["lower"] == 3
    assert tr["deliverable_examples"] == [(10, 2, 1, [1, 2])]
    old = k_transitions([r[:4] for r in rows], new, base)  # 4-tuple rows (scripts/analysis) still work
    assert old["totals"]["lower"] == 3 and old["totals"].get("deliverables", 0) == 0
