"""DB test: migration 0003_hygiene_fields adds the hygiene columns to products."""

from decimal import Decimal

import pytest

from saturation_engine.models import Product
from saturation_engine.models.warehouse import Supplier


@pytest.mark.django_db
def test_product_persists_hygiene_fields():
    supplier = Supplier.objects.create(supplier_id=9001, store_name="S")
    Product.objects.create(
        product_id=9001,
        supplier=supplier,
        title="ENVIO PRIORITARIO",
        title_clean="envio prioritario",
        title_core="envio prioritario",
        description_clean="pago del envio",
        title_signals={"quantity": None, "is_combo": False, "size_tokens": [], "color_tokens": [], "variant_tokens": []},
        listing_kind="SHIPPING_FEE",
        listing_kind_reason="shipping_keyword: 'envio'",
        weight_kg_norm=Decimal("0.250"),
        volume_cm3_norm=Decimal("1234.50"),
        hygiene_version="h1",
    )
    p = Product.objects.get(product_id=9001)
    assert p.title_core == "envio prioritario"
    assert p.title_signals["is_combo"] is False
    assert p.listing_kind == "SHIPPING_FEE"
    assert p.weight_kg_norm == Decimal("0.250")
    assert p.volume_cm3_norm == Decimal("1234.50")
    assert p.hygiene_version == "h1"


@pytest.mark.django_db
def test_new_fields_default_to_unprocessed_product():
    p = Product.objects.create(product_id=9002, title="Audífonos F9")
    p.refresh_from_db()
    assert p.listing_kind == "PRODUCT"
    assert p.hygiene_version is None
    assert p.title_core is None
    assert p.weight_kg_norm is None


def test_hygiene_indexes_are_declared():
    fields = {f.name: f for f in Product._meta.get_fields() if hasattr(f, "db_index")}
    assert fields["title_core"].db_index is True
    assert fields["listing_kind"].db_index is True
    assert fields["listing_kind"].max_length == 32


@pytest.mark.django_db
def test_raw_sql_insert_without_listing_kind_gets_db_default():
    # The loader (SQLAlchemy insert) and the import script (psql copy) do not
    # know the new column; PostgreSQL must fill it.
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(
            "INSERT INTO products (product_id, title, created_at, updated_at, is_active) "
            "VALUES (9003, 'raw insert', now(), now(), true)"
        )
        cur.execute("SELECT listing_kind, hygiene_version FROM products WHERE product_id = 9003")
        assert cur.fetchone() == ("PRODUCT", None)
