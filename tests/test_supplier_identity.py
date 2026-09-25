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
