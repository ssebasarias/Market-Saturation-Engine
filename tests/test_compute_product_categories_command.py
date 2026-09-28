"""Tests for `manage.py compute_product_categories` (D-472 (b), H-515…H-519)."""

from io import StringIO

import pytest
from django.core.management import call_command

from saturation_engine.management.commands.compute_product_categories import category_frequency
from saturation_engine.services.product_categories import CATEGORY_VERSION


def _cats(*names):
    return {"categories": [{"name": n} for n in names]}


@pytest.fixture
def products(db):
    from saturation_engine.models import Product
    from saturation_engine.models.warehouse import Supplier

    s1 = Supplier.objects.create(supplier_id=901)
    s2 = Supplier.objects.create(supplier_id=902)
    # 1 category: trivial, always assigned.
    Product.objects.create(product_id=101, supplier=s1, title="Tensiometro Digital", raw_data=_cats("Salud"))
    # 2 categories, no keyword hit: rarest wins (freq built from these two rows + the filler row below).
    Product.objects.create(
        product_id=102, supplier=s1, title="Cámara Gps 2k Auto/camioneta",
        raw_data=_cats("Tecnologia", "Vehiculos"),
    )
    # 0 categories: stays without one.
    Product.objects.create(product_id=103, supplier=s1, title="Sin categoria", raw_data={})
    # Filler (> SMALL_N_THRESHOLD=3) with no keyword hit: needs the supplier mode of s2 (product 105).
    Product.objects.create(
        product_id=104, supplier=s2, title="Perfume XYZ combo",
        raw_data=_cats("Moda", "Belleza", "Salud", "Aseo", "Bienestar", "Otro"),
    )
    Product.objects.create(product_id=105, supplier=s2, title="Crema Facial", raw_data=_cats("Belleza"))
    # A second "Tecnologia"-only listing so 102's tie (Tecnologia vs. Vehiculos, both n=1 otherwise)
    # breaks toward "Vehículos" being the strictly rarer (more specific) pick.
    Product.objects.create(product_id=106, supplier=s1, title="Parlante Bluetooth", raw_data=_cats("Tecnologia"))
    return Product


@pytest.mark.django_db
def test_category_frequency_counts_active_listings_per_canonical_category(products):
    freq = category_frequency()
    # "Vehiculos" (no accent) folds to the same key as the canonical "Vehículos".
    assert freq["vehiculos"] == 1
    assert freq["tecnologia"] == 2  # product 102 + product 106
    assert freq["salud"] == 2  # product 101 (Salud) + product 104 (Salud, part of the filler list)
    assert freq["belleza"] == 2  # product 104 + product 105


@pytest.mark.django_db
def test_command_fills_trivial_pairs_and_supplier_mode_fallback(products):
    out = StringIO()
    call_command("compute_product_categories", stdout=out)
    p = {p.product_id: p for p in products.objects.all()}

    assert p[101].category_primary == "Salud"
    assert p[101].category_version == CATEGORY_VERSION

    # 2 categories, no title hint: the rarer one ("Vehículos", freq=1) over "Tecnologia" (freq=2,
    # thanks to product 106's standalone "Tecnologia" listing).
    assert p[102].category_primary == "Vehículos"

    assert p[103].category_primary is None
    assert p[103].category_version == CATEGORY_VERSION  # still marked processed (idempotent skip)

    # Filler listing (104): no keyword hit -> falls back to supplier 902's mode, which is "Belleza"
    # (its only other listing, 105).
    assert p[104].category_primary == "Belleza"
    assert p[105].category_primary == "Belleza"

    log = out.getvalue()
    assert "rows=6" in log


@pytest.mark.django_db
def test_dry_run_writes_nothing(products):
    out = StringIO()
    call_command("compute_product_categories", dry_run=True, stdout=out)
    assert set(products.objects.values_list("category_version", flat=True)) == {None}
    assert "no se escribió nada" in out.getvalue()


@pytest.mark.django_db
def test_only_missing_reprocesses_only_stale_rows_and_keeps_manual_edits(products):
    call_command("compute_product_categories", stdout=StringIO())
    products.objects.filter(product_id=101).update(category_version=None, category_primary="manual edit")

    out = StringIO()
    call_command("compute_product_categories", only_missing=True, stdout=out)
    assert products.objects.get(product_id=101).category_primary == "Salud"  # recomputed
    assert "rows=1" in out.getvalue()


@pytest.mark.django_db
def test_command_is_idempotent(products):
    call_command("compute_product_categories", stdout=StringIO())
    first = list(products.objects.order_by("product_id").values("category_primary", "category_version"))
    call_command("compute_product_categories", stdout=StringIO())
    second = list(products.objects.order_by("product_id").values("category_primary", "category_version"))
    assert first == second
