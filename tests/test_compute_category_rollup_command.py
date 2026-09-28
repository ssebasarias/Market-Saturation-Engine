"""Tests for `manage.py compute_category_rollup` (D-472 (b), H-515…H-519)."""

from io import StringIO

import pytest
from django.core.management import call_command


@pytest.fixture
def build(db):
    from saturation_engine.models import ClusterMembershipV2, ClusterV2, Product
    from saturation_engine.models.warehouse import Supplier

    s1 = Supplier.objects.create(supplier_id=911)
    s2 = Supplier.objects.create(supplier_id=912)
    s3 = Supplier.objects.create(supplier_id=913)

    # Cluster A: 2 members voting "Mascotas", 1 voting "Otro" -> mode "Mascotas".
    p1 = Product.objects.create(product_id=201, supplier=s1, title="a", category_primary="Mascotas")
    p2 = Product.objects.create(product_id=202, supplier=s2, title="a", category_primary="Mascotas")
    p3 = Product.objects.create(product_id=203, supplier=s3, title="a", category_primary="Otro")
    cluster_a = ClusterV2.objects.create(level="PRODUCT", build_version="cvtest", canonical_title="A")
    for p in (p1, p2, p3):
        ClusterMembershipV2.objects.create(
            product=p, cluster=cluster_a, level="PRODUCT", join_method="SINGLETON", build_version="cvtest"
        )

    # Cluster B: only member has no category -> stays without one.
    p4 = Product.objects.create(product_id=204, supplier=s1, title="b", category_primary=None)
    cluster_b = ClusterV2.objects.create(level="PRODUCT", build_version="cvtest", canonical_title="B")
    ClusterMembershipV2.objects.create(
        product=p4, cluster=cluster_b, level="PRODUCT", join_method="SINGLETON", build_version="cvtest"
    )

    # Cluster C: member is inactive -> not counted, mode stays None even though category_primary is set.
    p5 = Product.objects.create(
        product_id=205, supplier=s1, title="c", category_primary="Hogar", is_active=False
    )
    cluster_c = ClusterV2.objects.create(level="PRODUCT", build_version="cvtest", canonical_title="C")
    ClusterMembershipV2.objects.create(
        product=p5, cluster=cluster_c, level="PRODUCT", join_method="SINGLETON", build_version="cvtest"
    )

    # A cluster of a different build must never be touched.
    p6 = Product.objects.create(product_id=206, supplier=s1, title="d", category_primary="Juguetes")
    other_build = ClusterV2.objects.create(level="PRODUCT", build_version="other-build", canonical_title="D")
    ClusterMembershipV2.objects.create(
        product=p6, cluster=other_build, level="PRODUCT", join_method="SINGLETON", build_version="other-build"
    )

    return {"a": cluster_a, "b": cluster_b, "c": cluster_c, "other": other_build}


@pytest.mark.django_db
def test_command_rolls_up_the_mode_per_cluster(build):
    out = StringIO()
    call_command("compute_category_rollup", build="cvtest", stdout=out)

    from saturation_engine.models import ClusterV2

    a = ClusterV2.objects.get(cluster_id=build["a"].cluster_id)
    b = ClusterV2.objects.get(cluster_id=build["b"].cluster_id)
    c = ClusterV2.objects.get(cluster_id=build["c"].cluster_id)
    other = ClusterV2.objects.get(cluster_id=build["other"].cluster_id)

    assert a.category_primary == "Mascotas"
    assert b.category_primary is None
    assert c.category_primary is None  # its only member is inactive: not counted
    assert other.category_primary is None  # different build_version: untouched

    log = out.getvalue()
    assert "build=cvtest" in log
    assert "clusters=3" in log


@pytest.mark.django_db
def test_dry_run_writes_nothing(build):
    out = StringIO()
    call_command("compute_category_rollup", build="cvtest", dry_run=True, stdout=out)

    from saturation_engine.models import ClusterV2

    assert set(
        ClusterV2.objects.filter(build_version="cvtest").values_list("category_primary", flat=True)
    ) == {None}
    assert "no se escribió nada" in out.getvalue()


@pytest.mark.django_db
def test_unknown_build_raises(db):
    from django.core.management.base import CommandError

    with pytest.raises(CommandError):
        call_command("compute_category_rollup", build="does-not-exist", stdout=StringIO())
