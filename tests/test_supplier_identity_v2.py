"""Identidad de proveedor ``sg-v2`` (H-450…H-459, D-430): enlaces por catálogo compartido (co-subidas y nombre +
catálogo). Piezas puras; la lectura de la BD está en ``tests/test_supplier_groups_db.py``."""

from __future__ import annotations

import pytest

from saturation_engine.services import supplier_identity as si


@pytest.mark.parametrize("url,expected", [
    ("colombia/products/916378/1718472231X8 2.jpg", (1718472231, "x8 2.jpg")),
    ("colombia/products/1/17030805381.jpg", (1703080538, "1.jpg")),  # a file copied from Dropi: "1.jpg"
    ("colombia/products/1110080/912fd4b4-a5da-4cf6-b9d3-89665bb9204f.jpeg", (None, "")),
    ("colombia/products/848520/INFANTIL-RELIGIOSO-18.jpg", (None, "")),
    ("", (None, "")),
    (None, (None, "")),
])
def test_parse_upload_name(url, expected):
    assert si.parse_upload_name(url) == expected


@pytest.mark.parametrize("name,generic", [
    ("1.jpg", True), ("02.png", True), ("1 (2).jpg", True), ("1234.jpeg", True), ("image.png", True),
    ("portada.png", True), ("", True), (None, True), ("abc.webp", True),
    ("x8 2.jpg", True), ("reloj x8 2.jpg", False), ("turke1.jpeg", False), ("whatsapp image 2026-04-24 at 12.26.46 pm.jpeg", False),
    ("calostro amarantta.jpg", False), ("17216660164.jpg", False),
])
def test_generic_upload_name(name, generic):
    assert si.generic_upload_name(name) is generic


def test_title_similarity():
    assert si.title_similarity("Reloj Smartwatch Ultra  8 accesorios X8", "Reloj Smartwatch Ultra 8 Accesorios X8") == 1
    assert si.title_similarity("Kit Aseo Bebe 13 Pzas", "DI Kit Aseo Bebe 13 Pzas") == pytest.approx(5 / 6)
    assert si.title_similarity("", "") == 0.0
    assert si.title_similarity("Zapatero 10 niveles", "Proyector HY300") == 0.0


def pp(pa, pb, sa, sb, photo=True, file=None, ts=(1000, 1030), price=(10.0, 10.0), title=("reloj x8", "reloj x8")):
    return si.ProductPair(pa, pb, sa, sb, photo, file, ts[0], ts[1], price[0], price[1], title[0], title[1])


def test_catalog_evidence_counts_products_of_the_smaller_side():
    pairs = [
        # 3 co-uploads between accounts 1 and 2 (the pair order does not matter)
        pp(10, 20, 1, 2), pp(11, 21, 1, 2, ts=(5000, 5400)), pp(22, 12, 2, 1, ts=(9000, 9001)),
        # product 10 matches a second product of account 2: still 1 product on account 1's side
        pp(10, 23, 1, 2),
        # same photo but uploaded 2 days apart and at another price: shared photo only
        pp(13, 24, 1, 2, ts=(0, 172800), price=(10.0, 12.0)),
    ]
    ev = si.catalog_evidence(pairs, window_s=600)
    e = ev[(1, 2)]
    assert e.n_shared_photo == 4  # products 10, 11, 12, 13 of account 1 (account 2 has 5)
    assert e.n_same_listing == 3  # 13 has another price
    assert e.n_co_upload == 3  # 10, 11, 12 (13 is 48 h apart); 10 counts once
    assert e.median_co_dts == pytest.approx(30.0)


def test_catalog_evidence_file_names_need_a_specific_name_and_window():
    pairs = [
        pp(1, 2, 7, 8, photo=False, file="reloj x8 2.jpg", ts=(100, 110)),  # same specific file: co-upload
        pp(3, 4, 7, 8, photo=False, file="1.jpg", ts=(100, 110)),  # generic "1.jpg": ignored
        pp(5, 6, 7, 8, photo=False, file="turke1.jpeg", ts=(100, 1000)),  # 900 s > window: nothing
        pp(9, 9, 7, 7),  # same account: ignored
    ]
    ev = si.catalog_evidence(pairs, window_s=600)
    assert set(ev) == {(7, 8)}
    e = ev[(7, 8)]
    assert (e.n_shared_photo, e.n_same_listing, e.n_co_upload) == (0, 0, 1)
    # without upload times there is no co-upload
    ev2 = si.catalog_evidence([pp(1, 2, 7, 8, ts=(None, 110))])
    assert ev2[(7, 8)].n_co_upload == 0 and ev2[(7, 8)].n_shared_photo == 1


def rec(i, store=None, person=None, phone=None, url=None, cities=()):
    return si.SupplierRecord(i, store, person, phone, url, tuple(cities))


def cp(photo=0, listing=0, co=0):
    return si.CatalogPair(n_shared_photo=photo, n_same_listing=listing, n_co_upload=co,
                          median_co_dts=30.0 if co else None)


RECS = [
    rec(39512, "De Compras", "MARIA", "3001118574"),
    rec(125258, "Shop Colombia", "Andres", "3001119192"),
    rec(78620, "Colombia Hogar", "Ana", "3001115775"),
    rec(22984, "UNMERCO", "UNMERCO", "3001115262", cities=["BOGOTA"]),
    rec(556521, None, "Unmerco"),
    rec(114790, "king Jackets COL", "King Jackets", "3001115122", cities=["MOSQUERA"]),
    rec(268744, None, "King  Jackets", cities=["MOSQUERA"]),
    rec(513124, "Perfumeria Mayorista", "Duvian", "3001113779"),
    rec(537023, "Perfumeria Imperio", "duvian", "3001116913"),
    rec(5, "Tienda A", "Carlos", "3001110005"),  # factory photo shared with 6: different businesses
    rec(6, "Tienda B", "Luis", "3001110006"),
    rec(7, "Fenix store", "Mateo"),
    rec(8, "Fenix", "Andrea"),
]


def test_sg_v2_links_by_co_upload_and_name_plus_catalog():
    catalog = {
        (39512, 125258): cp(photo=177, listing=152, co=103),
        (39512, 78620): cp(photo=190, listing=164, co=144),
        (22984, 556521): cp(photo=16, listing=12),  # same name (store / person), no co-upload
        (114790, 268744): cp(photo=3, co=1),
        (513124, 537023): cp(photo=46, listing=10),  # same person only: needs an identical listing
        (5, 6): cp(photo=1),  # one factory photo: nothing
        (7, 8): cp(),  # same distinctive name ("fenix") but nothing in common: no link
    }
    g = si.group_suppliers(RECS, si.GROUPINGS["sg-v2"], catalog)
    grp = g.group_of
    assert grp[125258] == grp[78620] == grp[39512] == 39512
    assert grp[556521] == 22984 and grp[268744] == 114790 and grp[537023] == 513124
    assert grp[6] == 6 and grp[8] == 8
    kinds = {(a, b): k for a, b, k, _key in g.links}
    assert kinds[(39512, 125258)] == si.LINK_CO_UPLOAD
    assert kinds[(22984, 556521)] == si.LINK_NAME_CATALOG
    assert kinds[(114790, 268744)] == si.LINK_NAME_CATALOG  # 1 co-upload < 3, but the name is shared
    assert g.counts["links_by_kind"][si.LINK_CO_UPLOAD] == 2
    rows = {r["supplier_id"]: r for r in si.identity_rows(g)}
    assert rows[125258]["reason"] == si.LINK_CO_UPLOAD and rows[125258]["evidence"]["key"] == "103 co-subidas"
    assert rows[556521]["reason"] == si.LINK_NAME_CATALOG and rows[556521]["evidence"]["key"] == "unmerco"
    assert rows[5]["reason"] == si.REASON_SELF


def test_sg_v2_thresholds():
    # two co-uploads are not enough (link_co_upload = 3); a same-person pair without an identical listing neither
    catalog = {(39512, 125258): cp(photo=5, co=2), (513124, 537023): cp(photo=46, listing=0)}
    g = si.group_suppliers(RECS, si.GROUPINGS["sg-v2"], catalog)
    assert g.group_of[125258] == 125258 and g.group_of[537023] == 537023
    assert g.excluded.get("name_catalog_without_catalog", 0) >= 1
    g3 = si.group_suppliers(RECS, {**si.GROUPINGS["sg-v2"], "link_co_upload": 2}, catalog)
    assert g3.group_of[125258] == 39512


def test_sg_v2_without_catalog_is_sg_v1():
    v1 = si.group_suppliers(RECS, si.GROUPINGS["sg-v1"])
    v2 = si.group_suppliers(RECS, si.GROUPINGS["sg-v2"], None)
    assert v1.group_of == v2.group_of
    # catalog evidence of accounts that are not in the records is ignored
    v2b = si.group_suppliers(RECS, si.GROUPINGS["sg-v2"], {(1, 2): cp(co=50)})
    assert v2b.group_of == v1.group_of and set(v2b.group_of) == {r.supplier_id for r in RECS}
    # sg-v1 ignores catalog evidence even if given
    assert si.group_suppliers(RECS, si.GROUPINGS["sg-v1"], {(39512, 125258): cp(co=50)}).group_of == v1.group_of


def test_name_keys_and_hub_names():
    pf = {"king jackets": 1}
    assert si.name_keys(rec(1, "king Jackets COL", "King Jackets"), pf, 10) == {"king jackets": {"store", "person"}}
    assert si.name_keys(rec(2, None, "Juan Carlos"), {}, 10) == {}  # generic first names
    assert si.name_keys(rec(3, "Novedades", "Unmerco"), {}, 10) == {"unmerco": {"person"}}  # generic store word
    # a name shared by more than max_name_share (4) accounts is a hub: no name_catalog link
    recs = [rec(i, "Sokany", "x") for i in range(10, 16)]
    catalog = {(10, 11): cp(photo=3)}
    g = si.group_suppliers(recs, si.GROUPINGS["sg-v2"], catalog)
    assert len(set(g.group_of.values())) == 6
    assert g.excluded.get("name_catalog_hub_keys") == 1


def test_grouping_v2_keeps_v1_rules():
    for k, v in si.GROUPING_V1.items():
        if k != "version":
            assert si.GROUPING_V2[k] == v
    assert si.needs_catalog(si.GROUPING_V2) and not si.needs_catalog(si.GROUPING_V1)
    assert si.DEFAULT_IDENTITY_VERSION == "sg-v1"


# --------------------------------------------------------------------------- D-434 (D-451): migración de diciembre de 2023
@pytest.mark.parametrize("pid,ts,expected", [
    (310178, 1701883085, True),  # 2023-12-06 12:18 Bogotá, product rewritten by the migration
    (78055, 1703021684, True),  # 2023-12-19
    (520000, 1701883085, False),  # a product created after the migration: its hour is real
    (404_010, 1701883085, True), (404_011, 1701883085, False),
    (310178, 1702000000, True),  # 2023-12-08 01:46 UTC = 2023-12-07 20:46 Bogotá: a migration day
    (310178, 1702598400, False),  # 2023-12-14: not a migration day
    (310178, None, False),
])
def test_migration_time(pid, ts, expected):
    assert si.migration_time(pid, ts) is expected


def test_migration_time_uses_bogota_days():
    # 2023-12-08 04:00 UTC is still the 7th (23:00) in Bogotá: migration day
    assert si.migration_time(1, 1702008000) is True
    # 2023-12-13 04:00 UTC = the 12th, 23:00 in Bogotá; 2023-12-13 06:00 UTC = the 13th, 01:00: not a migration day
    assert si.migration_time(1, 1702440000) is True and si.migration_time(1, 1702447200) is False


def _real(pa, pb, sa, sb, ta, tb, price=(10.0, 10.0), title=("x", "x"), photo=True, file=None):
    return si.ProductPair(pa, pb, sa, sb, photo, file, ta, tb, price[0], price[1], title[0], title[1])


#: co-uploads of mse_dev (2026-09-27 23:55): 65024/65102 are migration hours with product_id 1,263–1,371 apart
#: (DIFFERENT for the agente-cuentas, H-470); 15048/22728 and 19953/30954 are migration hours too, but with contiguous
#: IDs (SAME); 24933/32477 keeps 1 contiguous co-upload of 3; 24933/29544 keeps 3 of 4 (plus one outside the migration)
MIGRATION_PAIRS = [
    _real(310178, 311441, 65024, 65102, 1701883085, 1701882952, (89900.0, 89900.0),
          ("DIESEL CAPSULA ROJA", "cedrat boise-mancera")),
    _real(310204, 311575, 65024, 65102, 1701883082, 1701882941),
    _real(310211, 311580, 65024, 65102, 1701883080, 1701882941),
    _real(257275, 257266, 15048, 22728, 1701899337, 1701899337),
    _real(257309, 257321, 15048, 22728, 1701899337, 1701899337, photo=False, file="1701899337photo1683808307.jpeg"),
    _real(361626, 361617, 15048, 22728, 1701875718, 1701875722),
    _real(189946, 189950, 19953, 30954, 1702304087, 1702304086),
    _real(260167, 260168, 19953, 30954, 1701899116, 1701899116),
    _real(283707, 283700, 19953, 30954, 1701894965, 1701894967),
    _real(157951, 156974, 24933, 32477, 1702308513, 1702308582),
    _real(203699, 203809, 24933, 32477, 1702303233, 1702303225),
    _real(227963, 227953, 24933, 32477, 1701984409, 1701984412),
    _real(131126, 136572, 24933, 29544, 1702345221, 1702344774),
    _real(138349, 138356, 24933, 29544, 1702322463, 1702322462),
    _real(139473, 139472, 24933, 29544, 1702322356, 1702322356),
    _real(227963, 227960, 24933, 29544, 1701984409, 1701984410),
    _real(627149, 627141, 24933, 29544, 1706734939, 1706734527),  # 2024-01-31: outside the migration
]


def test_catalog_evidence_ignores_migration_co_uploads_unless_ids_are_contiguous():
    before = si.catalog_evidence(MIGRATION_PAIRS)  # without the rule (the sg-v2 of 2026-09-27)
    after = si.catalog_evidence(MIGRATION_PAIRS, migration_max_id_gap=20)
    assert {k: v.n_co_upload for k, v in before.items()} == {
        (65024, 65102): 3, (15048, 22728): 3, (19953, 30954): 3, (24933, 32477): 3, (24933, 29544): 5}
    assert {k: v.n_co_upload for k, v in after.items()} == {
        (65024, 65102): 0, (15048, 22728): 3, (19953, 30954): 3, (24933, 32477): 1, (24933, 29544): 4}
    # shared photos and identical listings do not change
    assert all(before[k].n_shared_photo == after[k].n_shared_photo for k in before)
    assert all(before[k].n_same_listing == after[k].n_same_listing for k in before)
    # outside the migration nothing changes, whatever the ID gap
    far = [_real(900000 + i, 1900000 + i, 1, 2, 1750000000 + i, 1750000030 + i) for i in range(0, 3000, 1000)]
    assert si.catalog_evidence(far, migration_max_id_gap=20)[(1, 2)].n_co_upload == 3


def test_sg_v2_drops_the_migration_link_and_keeps_contiguous_ones():
    recs = [rec(i) for i in (65024, 65102, 15048, 22728, 19953, 30954, 24933, 29544, 32477)]
    cfg = si.GROUPINGS["sg-v2"]
    assert cfg["migration_max_id_gap"] == 20
    cat = si.catalog_evidence(MIGRATION_PAIRS, cfg["co_upload_window_s"], cfg["min_title_similarity"],
                              migration_max_id_gap=cfg["migration_max_id_gap"])
    g = si.group_suppliers(recs, cfg, cat)
    grp = g.group_of
    assert grp[65102] == 65102 and grp[65024] == 65024  # the DIFFERENT pair of H-470 is gone
    assert grp[22728] == 15048 and grp[30954] == 19953  # legitimate co-uploads with contiguous IDs stay
    links = {(a, b) for a, b, k, _ in g.links if k == si.LINK_CO_UPLOAD}
    assert (24933, 32477) not in links and (24933, 29544) in links
    assert grp[29544] == 24933  # the group of 24933 is not split
    # the sg-v2 of 2026-09-27 (no migration rule) linked 65024/65102
    old = si.group_suppliers(recs, cfg, si.catalog_evidence(MIGRATION_PAIRS))
    assert old.group_of[65102] == 65024
