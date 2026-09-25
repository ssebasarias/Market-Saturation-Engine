"""Agrupación propuesta de cuentas de proveedor (H-212, D-214): normalización y componentes conexas."""

from __future__ import annotations

import pytest

from saturation_engine.services import supplier_identity as si


@pytest.mark.parametrize("raw,norm", [
    ("Distribuidora Alma Verde Naturals", "alma verde naturals"),
    ("Alma Verde Naturals", "alma verde naturals"),
    ("IPBK_MOTORS", "ipbk motors"),
    ("IPBK MOTORS", "ipbk motors"),
    ("Alimentos Nutricionales Natural Health SAS", "alimentos nutricionales natural health"),
    ("LIFE & NATURA", "life natura"),
    ("Tienda Store", ""),
    ("null", ""),
    (None, ""),
    ("Fantasías New York", "fantasias new york"),
])
def test_normalize_name(raw, norm):
    assert si.normalize_name(raw) == norm


@pytest.mark.parametrize("raw,norm", [
    ("3243085388", "3243085388"),
    ("+57 324 308 5388", "3243085388"),
    ("314 3356362", "3143356362"),
    ("0000000000", ""),
    ("1234567890", ""),
    ("12345", ""),
    ("", ""),
    (None, ""),
])
def test_normalize_phone(raw, norm):
    assert si.normalize_phone(raw) == norm


@pytest.mark.parametrize("raw,norm", [
    ("https://www.gloint.com.co/", "gloint.com.co"),
    ("www.cycjeans.co", "cycjeans.co"),
    ("https://www.facebook.com/profile.php?id=61566123212875&locale=es_LA", "facebook.com/profile/61566123212875"),
    ("https://instagram.com/mi.tienda/", "instagram.com/mi.tienda"),
    ("https://instagram.com/", ""),
    ("null", ""),
    ("undefined", ""),
])
def test_normalize_url(raw, norm):
    assert si.normalize_url(raw) == norm


def rec(i, store=None, person=None, phone=None, url=None, cities=()):
    return si.SupplierRecord(i, store, person, phone, url, tuple(cities))


def test_group_by_phone_url_and_name():
    recs = [
        rec(5076, "GRAVIFLY", "ANDREW", "3243085388", cities=["LA UNION"]),
        rec(167740, "GRAVIFLY", "Andrew", "3243085388", cities=["LA UNION"]),
        rec(355798, "Distribuidora Alma Verde Naturals", "Sandra", "3222512263", cities=["VILLAVICENCIO"]),
        rec(350805, "Alma Verde Naturals", "Sandra", None, cities=["VILLAVICENCIO"]),  # name + city
        rec(10, "Sokany", "Ana", None, cities=["CALI"]),
        rec(11, "Sokany", "Luis", None, cities=["BOGOTA"]),  # same name, nothing else in common
        rec(20, "A", "x", None, url="https://www.tienda-x.com/"),
        rec(21, "B", "y", None, url="tienda-x.com"),
    ]
    g = si.group_suppliers(recs)
    assert g.group_of[167740] == g.group_of[5076] == 5076
    assert g.group_of[350805] == g.group_of[355798] == 350805
    assert g.group_of[10] != g.group_of[11]  # strict: a name alone does not link
    assert g.group_of[20] == g.group_of[21] == 20
    assert g.counts["multi_groups"] == 3 and g.counts["redundant_accounts"] == 3
    broad = si.group_suppliers(recs, dict(si.GROUPING_V1, link_name="any"))
    assert broad.group_of[10] == broad.group_of[11]
    hard = si.group_suppliers(recs, dict(si.GROUPING_V1, link_name=False))
    assert hard.group_of[350805] != hard.group_of[355798]  # no phone on 350805


def test_hub_keys_do_not_link():
    recs = [rec(i, f"S{i}", f"P{i}", "3001112233") for i in range(1, 7)]  # one phone, 6 accounts
    g = si.group_suppliers(recs)
    assert g.counts["multi_groups"] == 0
    assert g.hubs["phone"] == {"3001112233": 6}
    assert set(g.members()) == {1, 2, 3, 4, 5, 6}


# ── sg-v1 materializada (D-220): exclusiones, persona genérica, determinismo, transitividad ──────────────────
@pytest.mark.parametrize("raw,norm", [
    ("https://app.dropi.co/auth/register?afl=4286", ""),  # afiliado de Dropi: la propia cuenta, no una tienda
    ("https://app.seventyblock.com/auth/register?afl=418066", ""),
    ("https://otra.plataforma.co/auth/register?afl=1", ""),
    ("https://nasebinternational.dropi.co", "nasebinternational.dropi.co"),  # tienda propia en un subdominio
    ("https://admin.shopify.com/store/extractos-magicos-2", "admin.shopify.com/store/extractos-magicos-2"),
    ("https://admin.shopify.com/", ""),
    ("https://linktr.ee/bozzperfumes", "linktr.ee/bozzperfumes"),
    # wa.me/message/<code>: the code identifies the account, "message" alone does not (a false link found in mse_dev)
    ("https://wa.me/message/F4Z7X4MLM6CTJ1", "wa.me/message/f4z7x4mlm6ctj1"),
    ("https://wa.me/message/", ""),
    ("https://wa.me/573001234567", "wa.me/573001234567"),
    ("https://app.rocketfy.co/perfil/monkeystoreonline/productos", "app.rocketfy.co/perfil/monkeystoreonline"),
    ("https://drive.google.com/drive/folders/1rp9a_oRPF?usp=sharing", "drive.google.com/drive/folders/1rp9a_orpf"),
    ("https://www.instagram.com/kersoncouture?igsh=MTc0OG1x&utm_source=qr", "instagram.com/kersoncouture"),
    ("ww.accesorioslachic.com", "accesorioslachic.com"),
    ("Dhstore", ""),
    ("3332876577", ""),
])
def test_normalize_url_exclusions_and_platforms(raw, norm):
    assert si.normalize_url(raw) == norm


@pytest.mark.parametrize("raw,norm,generic", [
    ("JUAN", "juan", True),
    ("Juan Carlos", "juan carlos", True),  # solo nombres de pila comunes
    ("Helmunt", "helmunt", False),
    ("Importadora", "", True),  # razón social en el campo de persona
    ("Roman S.A.S", "roman", False),
    (None, "", True),
])
def test_person_normalization_and_generic(raw, norm, generic):
    p = si.normalize_person(raw)
    assert p == norm
    assert si.generic_person(p) is generic


def test_generic_person_by_frequency():
    freq = {"helmunt": 11, "yan": 3}
    assert si.generic_person("helmunt", freq, 10) and not si.generic_person("yan", freq, 10)


@pytest.mark.parametrize("norm,ok", [("novedades", False), ("belleza", False), ("belleza pro", True),
                                     ("gravifly", True), ("", False)])
def test_distinctive_name(norm, ok):
    assert si.distinctive_name(norm) is ok


def test_excluded_url_never_links():
    recs = [rec(i, f"Tienda {i}x", f"P{i}", None, url=f"https://app.dropi.co/auth/register?afl={i}")
            for i in range(1, 4)]
    recs += [rec(10, "A", "p", None, url="https://app.dropi.co/"), rec(11, "B", "q", None, url="app.dropi.co")]
    g = si.group_suppliers(recs)
    assert g.counts["multi_groups"] == 0
    assert g.hubs["url"] == {}  # excluded before counting, not a hub


def test_generic_first_name_does_not_support_a_name_link():
    recs = [
        rec(1, "Casa Luna Import", "JUAN", None, cities=["CALI"]),
        rec(2, "Casa Luna", "Juan", None, cities=["PASTO"]),  # same name, generic person, no common city
        rec(3, "Casa Luna", "Helmunt", None, cities=["TUNJA"]),
        rec(4, "Casa Luna", "helmunt", None, cities=["NEIVA"]),  # specific person -> name_person
    ]
    g = si.group_suppliers(recs)
    assert g.group_of[3] == g.group_of[4] == 3
    assert g.group_of[1] == 1 and g.group_of[2] == 2
    assert [x[2] for x in g.links] == ["name_person"]
    assert g.excluded.get("name_links_generic_person", 0) >= 1


def test_generic_single_word_store_name_needs_more_than_a_city():
    recs = [rec(1, "Novedades", "Anlly", None, cities=["CALI"]), rec(2, "NOVEDADES", "Christian", None, cities=["CALI"]),
            rec(3, "Novedades Pepe", "Ana", None, cities=["CALI"]), rec(4, "novedades pepe", "Luis", None, cities=["CALI"])]
    g = si.group_suppliers(recs)
    assert g.group_of[1] != g.group_of[2]  # a single generic word + a city is not an identity
    assert g.group_of[3] == g.group_of[4] == 3  # two words: name + city links
    assert g.excluded["name_links_generic_store_name"] == 1


def test_transitive_phone_then_url_is_one_group_with_min_id():
    recs = [rec(30, "Alfa", "Uno", "3001234567"), rec(12, "Beta", "Dos", "300 123 4567", url="https://beta.co/"),
            rec(25, "Gama", "Tres", None, url="www.beta.co")]
    g = si.group_suppliers(recs)
    assert {g.group_of[s] for s in (30, 12, 25)} == {12}
    rows = {r["supplier_id"]: r for r in si.identity_rows(g)}
    assert rows[30]["reason"] == "phone" and rows[30]["evidence"]["key"] == "3001234567"
    assert rows[12]["reason"] == "phone"  # its strongest link (it also has the url one)
    assert rows[25]["reason"] == "url" and rows[25]["evidence"] == {
        "key": "beta.co", "with": 12, "links": [["url", "beta.co", 12]], "n_links": 1}
    assert all(r["group_id"] == 12 for r in rows.values())


def test_identity_rows_singletons_and_determinism():
    import random

    recs = [
        rec(5076, "GRAVIFLY", "ANDREW", "3243085388", cities=["LA UNION"]),
        rec(167740, "GRAVIFLY", "Andrew", "3243085388", cities=["LA UNION"]),
        rec(207761, "Gravifly", "Andrew", None, cities=["LA UNION"]),
        rec(9, "Sola", "Maria", None),
        rec(20, "A", "x", None, url="https://www.tienda-x.com/"),
        rec(21, "B", "y", None, url="tienda-x.com"),
    ]
    base = si.identity_rows(si.group_suppliers(recs))
    for seed in range(5):
        shuffled = recs[:]
        random.Random(seed).shuffle(shuffled)
        assert si.identity_rows(si.group_suppliers(shuffled)) == base
    rows = {r["supplier_id"]: r for r in base}
    assert rows[9] == {"supplier_id": 9, "group_id": 9, "reason": "self", "evidence": {}}
    assert rows[207761]["group_id"] == 5076 and rows[207761]["reason"] == "name_person"
    assert rows[20]["reason"] == rows[21]["reason"] == "url"


def test_mask_phone_and_key():
    assert si.mask_phone("+57 324 308 5388") == "···5388"
    assert si.mask_key("phone", "3243085388") == "···5388"
    assert si.mask_key("url", "beta.co") == "beta.co"
