"""Listing-kind classifier: is this Dropi listing a sellable product at all?

Suppliers publish pseudo-products to charge extras through the catalogue:
"ENVIO PRIORITARIO" (published by 16+ suppliers, H-005), "GARANTÍA EXTENDIDA",
"Cambios y garantías", "prueba 2", "PAKA STORE" at 1 COP… Counted as products
they create false competitors, a fake "saturated" cluster and polluted
clusters (audit: cluster #232 contained "ENVIO PRIORITARIO").

``classify_listing`` is regex-based and **conservative**: it only flags a
listing when the title itself clearly names a fee, a service, a test or a
placeholder. Keywords must lead the title (``^envio…``), so "7 BOXERS + ENVIO",
"Envío gratis incluido – Audífonos F9" or "Reloj … Tarjeta de Garantía" stay
``PRODUCT``. The description is only used to *confirm* a short, ambiguous title
(e.g. "PRIORITARIO"), never to flag a product on its own.

Kinds
-----
PRODUCT                 sellable item (default)
SHIPPING_FEE            envío / flete / guía / orden prioritaria / despacho express|asegurado
SERVICE_OR_ADJUSTMENT   garantía, diferencia de precio, ajuste, pago, recaudo,
                        muestra gratis, servicio, obsequio at a symbolic price,
                        and a bare "pedido" (order) placeholder title
TEST_OR_PLACEHOLDER     prueba / test / sin nombre / "varios", "prueba N duplicación",
                        "prueba no pedir", "prueba (de) envío…" (H-415, H-462), and
                        generic or store-name titles priced <= 100 COP
DIGITAL                 ebook / libro digital|electrónico / curso online|virtual /
                        audiolibro / infoproducto (H-415, H-46x): not excluded for
                        being a "non-product" but because it competes on a different
                        axis (infinite stock, no physical supply chain) than the
                        physical-goods saturation this pipeline measures.
"""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from enum import Enum
from typing import Any, NamedTuple

from saturation_engine.services.text_normalizer import fold_accents, normalize_title

__all__ = ["LOW_PRICE_COP", "ListingClassification", "ListingKind", "classify_listing"]

#: Listings priced at or below this (COP) with a generic title are placeholders.
LOW_PRICE_COP = 100


class ListingKind(str, Enum):
    PRODUCT = "PRODUCT"
    SHIPPING_FEE = "SHIPPING_FEE"
    SERVICE_OR_ADJUSTMENT = "SERVICE_OR_ADJUSTMENT"
    TEST_OR_PLACEHOLDER = "TEST_OR_PLACEHOLDER"
    DIGITAL = "DIGITAL"

    def __str__(self) -> str:  # so f"{kind}" == "PRODUCT"
        return self.value


class ListingClassification(NamedTuple):
    kind: ListingKind
    reason: str


# All patterns run on fold_accents(normalize_title(title)): lowercase, no
# accents, no emojis, punctuation collapsed. "x"/"+" prefixes are allowed
# because suppliers write "x Envio prioritario CALI DP".
_LEAD = r"^(?:x\s+|\+\s*)?"

_SHIPPING_RULES: list[tuple[str, re.Pattern]] = [
    (
        "shipping_keyword",
        re.compile(
            _LEAD + r"(?:(?:costo|cobro|valor|pago|tarifa)\s+(?:de\s+|del\s+)?)?"
            r"(?:envio|envios|flete|fletes|domicilio|domicilios)\b(?!.*\bgratis\b)"
        ),
    ),
    ("priority_order", re.compile(_LEAD + r"(?:orden|pedido|despacho)\s+prioritari[oa]\b")),
    (
        # "DESPACHO EXPRESS & PRIORITARIO" (156592), "DESPACHO ASEGURADO" (577848),
        # "Despacho Express" (188091, 359407, 2077132): a paid dispatch/shipping fee,
        # not "Despacho Gafas" (989878, a real product) because that title doesn't
        # continue with any of these three words (H-415).
        "dispatch_service_combo",
        re.compile(_LEAD + r"despacho(?:\s+(?:y\s+)?(?:express|prioritari[oa]|asegurado))+\b"),
    ),
    ("shipping_guide", re.compile(_LEAD + r"guias?\s+(?:de\s+)?(?:envio|transporte|despacho)\b")),
    (
        "transport_fee",
        re.compile(_LEAD + r"(?:(?:costo|cobro|valor|servicio)\s+(?:de\s+|del\s+)?transporte\b|transporte$)"),
    ),
]
#: Short ambiguous titles that are shipping fees only if price or description confirm.
_SHIPPING_SHORT_RE = re.compile(_LEAD + r"(?:prioritari[oa]|express|urgente|asegurado)(?:\s+\S+){0,2}$")
_SHIPPING_DESC_RE = re.compile(r"\b(?:envio|flete|despacho|transportadora|guia)\b")

_SERVICE_RULES: list[tuple[str, re.Pattern]] = [
    ("warranty", re.compile(_LEAD + r"(?:garantias?\b|cambios?\s+y\s+garantias?\b)")),
    (
        "price_adjustment",
        re.compile(
            _LEAD + r"(?:diferencia\s+(?:de\s+|en\s+(?:el\s+)?)?"
            r"(?:precio|valor|pago|flete|envio|saldo|cobro)\b"
            r"|ajustes?\s+(?:de|del|por|al)\s+(?:precio|valor|pedido|saldo|flete|envio|cobro|diferencia|pago|guia)\b"
            r"|ajustes?$)"
        ),
    ),
    (
        "payment_or_collection",
        re.compile(_LEAD + r"(?:pagos?|abonos?|anticipo|saldo|recaudos?|reembolsos?|cobros?|comision|recargos?)\b"),
    ),
    ("free_sample", re.compile(_LEAD + r"muestras?\s+(?:gratis|gratuitas?|sin\s+costo)\b")),
    ("service", re.compile(_LEAD + r"(?:servicios?\s+(?:de|tecnico|adicional|express)\b|servicios?$)")),
    (
        # A bare "PEDIDO" (order) title, optionally with a number ("PEDIDO #123" ->
        # normalize_title turns "#" into a space): 1909466 is the only one in
        # mse_dev (H-415). Anchored both ends so it never eats "Ajuste de pedido"
        # (already a price_adjustment) or a real product that merely mentions it.
        "order_placeholder",
        re.compile(r"^(?:x\s+|\+\s*)?pedidos?(?:\s+\d+)?$"),
    ),
]
_GIFT_RE = re.compile(_LEAD + r"(?:obsequios?|regalos?|bono)\b")

_DIGITAL_RULES: list[tuple[str, re.Pattern]] = [
    ("ebook", re.compile(_LEAD + r"e-?book\b")),
    ("digital_book", re.compile(_LEAD + r"libro\s+(?:digital|electronico)\b")),
    ("online_course", re.compile(_LEAD + r"curso\s+(?:online|virtual|digital|en\s+linea)\b")),
    ("audiobook", re.compile(_LEAD + r"audio\s?libro\b")),
    ("infoproduct", re.compile(_LEAD + r"infoproducto\b")),
]

_TEST_RE = re.compile(
    r"^(?:producto\s+(?:de\s+)?)?(?:prueba|pruebas|test|testing|demo|ejemplo)(?:\s+\d+)?(?:\s+duplicacion)?$"
)
#: "PRUEBA NO PEDIR" (1639224): an internal note, not a product name (H-462).
_TEST_NO_PEDIR_RE = re.compile(_LEAD + r"prueba\s+no\s+pedir$")
#: "Prueba de ENVIO" / "Prueba Envió" (1669245, 1696213): testing the shipping flow, not a
#: shipping fee itself (that's _SHIPPING_RULES) nor a real product (H-462). Doesn't collide with
#: "PRUEBA DE DIABETES 757" or "prueba Base moisture", which don't say "envio" at all.
_TEST_SHIPPING_RE = re.compile(_LEAD + r"prueba\s+(?:de\s+)?envio\b")
_UNTITLED_RE = re.compile(r"^(?:sin\s+nombre|sin\s+titulo|untitled|n\s*a|null|none|x{3,})$")
_GENERIC_ANY_PRICE_RE = re.compile(
    r"^(?:varios(?:\s+productos)?|productos\s+varios|tu\s+compra|mi\s+compra)$"
)
_GENERIC_LOW_PRICE_RE = re.compile(
    r"^(?:productos?(?:\s+(?:general|privado|privatizado|generico))?|general|articulo|item|otros?)\b"
    r"|^\d+$"  # number-only title ("1000") at a symbolic price
)
_STORE_NAME_RE = re.compile(r"\b(?:tienda|store|shop|bodega)\b")


def _to_price(value: Any) -> Decimal | None:
    """Price as Decimal; ``None`` when missing, not numeric or not finite.

    ``Decimal('NaN') <= 100`` raises InvalidOperation, so a NaN price (numeric
    'NaN' in PostgreSQL, float('nan'), "nan" in raw_data) used to crash
    ``normalize_products`` (review H-125).
    """
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        price = Decimal(str(value).strip())
    except (InvalidOperation, ValueError):
        return None
    return price if price.is_finite() else None


def _key(text: str | None) -> str:
    return fold_accents(normalize_title(text or ""))


def _reason(code: str, match: re.Match | None) -> str:
    if match is None:
        return code
    return f"{code}: '{match.group(0).strip()[:80]}'"


def classify_listing(
    title: str | None,
    description: str | None,
    sale_price: Any,
    raw_data: dict | None,
) -> ListingClassification:
    """Classify a listing; returns ``(kind, reason)`` (reason is '' for PRODUCT)."""
    raw = raw_data if isinstance(raw_data, dict) else {}
    if not (title or "").strip():
        title = raw.get("name") or ""
    price = _to_price(sale_price)
    if price is None:
        price = _to_price(raw.get("sale_price"))
    low_price = price is not None and price <= LOW_PRICE_COP

    t = _key(title)
    if not t:
        return ListingClassification(ListingKind.TEST_OR_PLACEHOLDER, "empty_title")

    for code, rx in _SHIPPING_RULES:
        m = rx.search(t)
        if m:
            return ListingClassification(ListingKind.SHIPPING_FEE, _reason(code, m))
    m = _SHIPPING_SHORT_RE.search(t)
    if m:
        desc = fold_accents((description or "").lower())
        if low_price or _SHIPPING_DESC_RE.search(desc):
            return ListingClassification(ListingKind.SHIPPING_FEE, _reason("shipping_short_confirmed", m))

    for code, rx in _SERVICE_RULES:
        m = rx.search(t)
        if m:
            return ListingClassification(ListingKind.SERVICE_OR_ADJUSTMENT, _reason(code, m))
    m = _GIFT_RE.search(t)
    if m and low_price:
        return ListingClassification(
            ListingKind.SERVICE_OR_ADJUSTMENT, _reason(f"gift_symbolic_price<={LOW_PRICE_COP}", m)
        )

    for code, rx in _DIGITAL_RULES:
        m = rx.search(t)
        if m:
            return ListingClassification(ListingKind.DIGITAL, _reason(code, m))

    for code, rx in (
        ("test_listing", _TEST_RE),
        ("test_no_pedir", _TEST_NO_PEDIR_RE),
        ("test_shipping", _TEST_SHIPPING_RE),
        ("untitled", _UNTITLED_RE),
        ("generic_title", _GENERIC_ANY_PRICE_RE),
    ):
        m = rx.search(t)
        if m:
            return ListingClassification(ListingKind.TEST_OR_PLACEHOLDER, _reason(code, m))
    if low_price:
        m = _GENERIC_LOW_PRICE_RE.search(t)
        if m:
            return ListingClassification(
                ListingKind.TEST_OR_PLACEHOLDER, _reason(f"generic_title_price<={LOW_PRICE_COP}", m)
            )
        m = _STORE_NAME_RE.search(t)
        if m and len(t.split()) <= 3:
            return ListingClassification(
                ListingKind.TEST_OR_PLACEHOLDER, _reason(f"store_name_price<={LOW_PRICE_COP}", m)
            )

    return ListingClassification(ListingKind.PRODUCT, "")
