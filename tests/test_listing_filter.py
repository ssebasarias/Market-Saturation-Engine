"""Unit tests for saturation_engine.services.listing_filter (pure, no DB).

Every title below exists in mse_dev (or is a minimal variant of one). The filter
is deliberately conservative: a listing is flagged only when it is clearly not
a sellable product; anything ambiguous stays PRODUCT.
"""

import pytest

from saturation_engine.services.listing_filter import (
    ListingClassification,
    ListingKind,
    classify_listing,
)


def kind(title, price=50000, description=None, raw_data=None):
    return classify_listing(title, description, price, raw_data).kind


# ── API shape ──


def test_returns_kind_and_reason():
    out = classify_listing("ENVIO PRIORITARIO", None, 1, {})
    assert isinstance(out, ListingClassification)
    assert out.kind is ListingKind.SHIPPING_FEE
    assert out.reason
    k, reason = out  # unpackable
    assert k == "SHIPPING_FEE"


def test_product_reason_is_empty():
    out = classify_listing("Audífonos F9", "<p>Audífonos</p>", 45000, {})
    assert out.kind is ListingKind.PRODUCT
    assert out.reason == ""


# ── shipping fees ──


@pytest.mark.parametrize(
    "title, price",
    [
        ("ENVIO PRIORITARIO", 1),
        ("Envío prioritario", None),
        ("ENVÍO PRIORITARIO", 43900),
        ("ENVIO PRIORITARIO ASEGURADO", 1000),
        ("Envio express", 500),
        ("ENVÍO EXPRESS ASEGURADO", 1500),
        ("x Envio prioritario CALI DP", 1),
        ("ENVIO NACIONAL 30*30*30", 1),
        ("ENVIO CONTRAENTREGA", 5),
        ("FLETE GLINT", 5000),
        ("ORDEN PRIORITARIA", 100),
        ("Costo de envío", 8000),
        ("Guía de transporte", 12000),
    ],
)
def test_shipping_fee(title, price):
    assert kind(title, price) is ListingKind.SHIPPING_FEE


# ── services / adjustments ──


@pytest.mark.parametrize(
    "title, price",
    [
        ("GARANTÍA EXTENDIDA", 100),
        ("Garantia extendida 2 MESES", 1),
        ("GARANTIA", 500),
        ("Cambios Y Garantias", 1),
        ("Diferencia de precio", 3000),
        ("Ajuste de pedido", 2000),
        ("Pago contraentrega", 1),
        ("Recaudo", 1),
        ("Muestra gratis", 1),
        ("Servicio de instalación", 30000),
        ("OBSEQUIO CAFE + COLAGENO", 1),
    ],
)
def test_service_or_adjustment(title, price):
    assert kind(title, price) is ListingKind.SERVICE_OR_ADJUSTMENT


# ── tests / placeholders ──


@pytest.mark.parametrize(
    "title, price",
    [
        ("prueba", 10000),
        ("prueba 2", 1000),
        ("test 2", 20000),
        ("Producto test 1", 1000),
        ("Producto prueba 1", 30000),
        ("Sin nombre", 20000),
        ("Varios", 1),
        ("VARIOS", 500000),
        ("PRODUCTO GENERAL", 1),
        ("PAKA STORE", 1),
        ("BODEGA MARYI", 1),
        ("TU COMPRA", 1),
        ("", 1000),
    ],
)
def test_test_or_placeholder(title, price):
    assert kind(title, price) is ListingKind.TEST_OR_PLACEHOLDER


# ── counter-examples: must stay PRODUCT ──


@pytest.mark.parametrize(
    "title, price",
    [
        ("Envío gratis incluido – Audífonos F9", 45000),
        ("✨ Kit Manifestador 7 en 1 + Envío Gratis", 20000),
        ("7 BOXERS CALVIN KLEIN + ENVIO", 63000),
        ("CAJA DE TRANSPORTE", 100000),
        ("Maleta Transporte Mascota Morral Capsula", 76900),
        ("EMPAQUE BURBUJAS BOLSA DE ENVÍO BUBBLE", 80000),
        ("Guia Peine Corte Profesional Graduador", 13900),
        ("Reloj Curren 8363 Más Tarjet de Garantía", 98000),
        ("Parlante Charge 5 Portátil A Prueba Agua", 43000),
        ("glucometro + lancetas + tiras de prueba", 70000),
        ("bicicleta prueba", 250000),
        ("Tester Probador De Circuito Corriente", 14300),
        ("TESTOLONE 60 CAP 10 MG", 185000),
        ("Creatina monohidrato pura 72 servicios", 45900),
        ("Carrito De Servicios Múltiples", 45000),
        ("Codera de ajuste", 6900),
        ("Maletin Muestras Perfumes x 48", 142000),
        ("OBSEQUIO EREXQMAX SACHET", 1000),
        ("Taza Mezcladora Recargable", 1),
        ("General", 1000),
        ("Diferencial de Cadena GLOBALMEQ 2 T", 420000),
        ("REGALO PARA NAVIDAD CHIMENEA PORTATIL", 59900),
    ],
)
def test_counter_examples_stay_product(title, price):
    assert kind(title, price) is ListingKind.PRODUCT


# ── raw_data fallbacks and description ──


def test_uses_raw_data_name_and_price_when_columns_are_empty():
    raw = {"name": "ENVIO PRIORITARIO", "sale_price": 1}
    assert classify_listing(None, None, None, raw).kind is ListingKind.SHIPPING_FEE


def test_description_confirms_a_generic_low_price_listing():
    out = classify_listing("PRIORITARIO", "Pago del envío prioritario de tu pedido", 1, {})
    assert out.kind is ListingKind.SHIPPING_FEE


def test_description_alone_never_flags_a_real_product():
    out = classify_listing(
        "Audífonos F9", "Envío prioritario a todo el país. Garantía extendida.", 45000, {}
    )
    assert out.kind is ListingKind.PRODUCT


@pytest.mark.parametrize(
    "title, price, expected",
    [
        ("REF 3050", 62000, ListingKind.PRODUCT),
        ("Ref787S", 85000, ListingKind.PRODUCT),
        ("2190", 100000, ListingKind.PRODUCT),
        ("1000", 1, ListingKind.TEST_OR_PLACEHOLDER),
    ],
)
def test_code_only_titles_are_products_unless_symbolic_price(title, price, expected):
    assert kind(title, price) is expected


@pytest.mark.parametrize("price", [float("nan"), "NaN", "nan", float("inf"), "-Infinity"])
def test_non_finite_price_is_unknown_not_a_crash(price):
    # H-125: Decimal('NaN') <= 100 raised InvalidOperation inside classify_listing
    assert classify_listing("Audífonos F9", None, price, None).kind is ListingKind.PRODUCT
    assert classify_listing("Obsequio", None, price, {"sale_price": 50}).kind is ListingKind.SERVICE_OR_ADJUSTMENT
