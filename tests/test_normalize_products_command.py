"""Tests for `manage.py normalize_products`."""

from decimal import Decimal
from io import StringIO

import pytest
from django.core.management import call_command

from saturation_engine.management.commands.normalize_products import (
    HYGIENE_VERSION,
    compute_hygiene_fields,
)


def test_hygiene_version_is_h3():
    # h3 (H-415/H-462): "prueba N duplicación", "prueba no pedir" and
    # "prueba (de) envío…" -> TEST_OR_PLACEHOLDER in listing_filter.py.
    assert HYGIENE_VERSION == "h3"


def test_compute_hygiene_fields_is_pure_and_complete():
    out = compute_hygiene_fields(
        title="JOGGER HOMBRE NEGRO S",
        description="<p>Jogger&nbsp;en algodón</p>",
        sku=None,
        sale_price=Decimal("39900"),
        raw_data={},
        weight=Decimal("250"),
        length=Decimal("30"),
        width=Decimal("20"),
        height=Decimal("5"),
    )
    assert out == {
        "title_clean": "jogger hombre negro s",
        "title_core": "jogger hombre",
        "description_clean": "Jogger en algodón",
        "title_signals": {
            "quantity": None,
            "is_combo": False,
            "size_tokens": ["s"],
            "color_tokens": ["negro"],
            "variant_tokens": ["s", "negro"],
        },
        "listing_kind": "PRODUCT",
        "listing_kind_reason": None,
        "weight_kg_norm": Decimal("0.250"),
        "volume_cm3_norm": Decimal("3000.00"),
        "hygiene_version": "h3",
    }


def test_compute_hygiene_fields_placeholders_become_null():
    out = compute_hygiene_fields(
        title="ENVIO PRIORITARIO",
        description=None,
        sku=None,
        sale_price=Decimal("1"),
        raw_data=None,
        weight=Decimal("1.00"),
        length=Decimal("10"),
        width=Decimal("10"),
        height=Decimal("10"),
    )
    assert out["listing_kind"] == "SHIPPING_FEE"
    assert out["listing_kind_reason"].startswith("shipping_keyword")
    assert out["weight_kg_norm"] is None
    assert out["volume_cm3_norm"] is None
    assert out["description_clean"] is None


@pytest.fixture
def products(db):
    from saturation_engine.models import Product
    from saturation_engine.models.warehouse import Supplier

    s = Supplier.objects.create(supplier_id=501)
    Product.objects.create(
        product_id=11, supplier=s, title="DI Bolso Peluche Stitch Monedero",
        description="<p>Bolso</p>", sale_price=Decimal("25000"),
        weight=Decimal("1.00"), length=Decimal("10"), width=Decimal("10"), height=Decimal("10"),
    )
    Product.objects.create(product_id=12, supplier=s, title="ENVIO PRIORITARIO", sale_price=Decimal("1"))
    Product.objects.create(
        product_id=13, supplier=s, title="JOGGER HOMBRE NEGRO S", sale_price=Decimal("39900"),
        weight=Decimal("250"), length=Decimal("30"), width=Decimal("20"), height=Decimal("5"),
    )
    return Product


@pytest.mark.django_db
def test_command_fills_all_products(products):
    out = StringIO()
    call_command("normalize_products", batch=2, stdout=out)
    p11, p12, p13 = (products.objects.get(product_id=i) for i in (11, 12, 13))

    assert p11.title_clean == "bolso peluche stitch monedero"
    assert p11.description_clean == "Bolso"
    assert p11.weight_kg_norm is None and p11.volume_cm3_norm is None
    assert p11.listing_kind == "PRODUCT"

    assert p12.listing_kind == "SHIPPING_FEE"
    assert p12.listing_kind_reason.startswith("shipping_keyword")

    assert p13.title_core == "jogger hombre"
    assert p13.title_signals["color_tokens"] == ["negro"]
    assert p13.weight_kg_norm == Decimal("0.250")
    assert p13.volume_cm3_norm == Decimal("3000.00")

    assert set(products.objects.values_list("hygiene_version", flat=True)) == {"h3"}
    log = out.getvalue()
    assert "3/3" in log
    assert "SHIPPING_FEE" in log


@pytest.mark.django_db
def test_command_only_missing_touches_only_unprocessed_rows(products):
    call_command("normalize_products", stdout=StringIO())
    products.objects.filter(product_id=13).update(hygiene_version=None, title_core="stale")
    products.objects.filter(product_id=11).update(title_core="manual edit kept")

    out = StringIO()
    call_command("normalize_products", only_missing=True, stdout=out)
    assert products.objects.get(product_id=13).title_core == "jogger hombre"
    assert products.objects.get(product_id=11).title_core == "manual edit kept"
    assert "1/1" in out.getvalue()


@pytest.mark.django_db
def test_command_is_idempotent(products):
    fields = ["title_clean", "title_core", "description_clean", "title_signals", "listing_kind",
              "listing_kind_reason", "weight_kg_norm", "volume_cm3_norm", "hygiene_version"]
    call_command("normalize_products", stdout=StringIO())
    first = list(products.objects.order_by("product_id").values(*fields))
    call_command("normalize_products", stdout=StringIO())
    second = list(products.objects.order_by("product_id").values(*fields))
    assert first == second
