"""Tests for saturation_engine.services.saturation_metrics.

Audit root cause #7: competitors were counted as *listings*, so one supplier
with 40 size/colour variants looked like 40 competitors (cluster #232: 52
"competitors", almost all supplier 13296). Competition is counted as distinct
active suppliers of real products.
"""

import pytest

from saturation_engine.services.saturation_metrics import (
    COMPETITION_TIER_CUTPOINTS,
    competition_tier,
    distinct_active_suppliers,
    distinct_active_suppliers_by_cluster,
)

# ── competition_tier (pure) ──


@pytest.mark.parametrize(
    "n, tier",
    [
        (1, "UNIQUE"),
        (2, "LOW"),
        (3, "MEDIUM"),
        (5, "MEDIUM"),
        (6, "HIGH"),
        (10, "HIGH"),
        (11, "SATURATED"),
        (52, "SATURATED"),
    ],
)
def test_competition_tier_default_cutpoints(n, tier):
    assert competition_tier(n) == tier


@pytest.mark.parametrize("n", [0, -1, None])
def test_competition_tier_without_suppliers_is_none(n):
    assert competition_tier(n) == "NONE"


def test_cutpoints_live_in_one_tunable_dict():
    assert COMPETITION_TIER_CUTPOINTS == {"UNIQUE": 1, "LOW": 2, "MEDIUM": 5, "HIGH": 10}


def test_competition_tier_accepts_custom_cutpoints():
    custom = {"UNIQUE": 1, "LOW": 4, "MEDIUM": 6, "HIGH": 8}
    assert competition_tier(4, cutpoints=custom) == "LOW"
    assert competition_tier(9, cutpoints=custom) == "SATURATED"


# ── distinct_active_suppliers (DB) ──


@pytest.fixture
def market(db):
    from saturation_engine.models import Product, ProductClusterMembership, UniqueProductCluster
    from saturation_engine.models.warehouse import Supplier

    s1, s2, s3, s4 = (Supplier.objects.create(supplier_id=i) for i in (101, 102, 103, 104))
    rows = [
        (1, s1, True, "PRODUCT"),  # s1
        (2, s1, True, "PRODUCT"),  # same supplier, another variant -> still 1
        (3, s2, False, "PRODUCT"),  # inactive -> excluded
        (4, s3, True, "SHIPPING_FEE"),  # not a product -> excluded
        (5, s4, True, "PRODUCT"),  # s4
        (6, None, True, "PRODUCT"),  # no supplier -> excluded
    ]
    for pid, sup, active, kind in rows:
        Product.objects.create(
            product_id=pid, supplier=sup, title=f"p{pid}", is_active=active, listing_kind=kind
        )
    a = UniqueProductCluster.objects.create()
    b = UniqueProductCluster.objects.create()
    empty = UniqueProductCluster.objects.create()
    for pid in (1, 2, 5):
        ProductClusterMembership.objects.create(product_id=pid, cluster=a)
    for pid in (3, 4):
        ProductClusterMembership.objects.create(product_id=pid, cluster=b)
    return {"a": a.cluster_id, "b": b.cluster_id, "empty": empty.cluster_id}


@pytest.mark.django_db
def test_distinct_active_suppliers_counts_suppliers_not_listings(market):
    assert distinct_active_suppliers([1, 2, 3, 4, 5, 6]) == 2


@pytest.mark.django_db
def test_distinct_active_suppliers_accepts_any_iterable(market):
    assert distinct_active_suppliers(pid for pid in (1, 2)) == 1
    assert distinct_active_suppliers({5, 1}) == 2


@pytest.mark.django_db
def test_distinct_active_suppliers_excludes_inactive_and_non_products(market):
    assert distinct_active_suppliers([3, 4, 6]) == 0


@pytest.mark.django_db
def test_distinct_active_suppliers_empty_input(market):
    assert distinct_active_suppliers([]) == 0


@pytest.mark.django_db
def test_distinct_active_suppliers_by_cluster(market):
    counts = distinct_active_suppliers_by_cluster([market["a"], market["b"], market["empty"]])
    assert counts == {market["a"]: 2, market["b"]: 0, market["empty"]: 0}


@pytest.mark.django_db
def test_distinct_active_suppliers_by_cluster_all(market):
    counts = distinct_active_suppliers_by_cluster()
    assert counts[market["a"]] == 2
    assert counts[market["b"]] == 0
