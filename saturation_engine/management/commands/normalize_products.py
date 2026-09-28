"""Fill the data-hygiene columns of `products` (migration 0003_hygiene_fields).

    py manage.py normalize_products [--batch 2000] [--only-missing]

For every product it computes, from the raw columns (never modified):

* title_clean / title_core / title_signals   (services/text_normalizer.py)
* description_clean                          (strip_html)
* listing_kind / listing_kind_reason         (services/listing_filter.py)
* weight_kg_norm / volume_cm3_norm           (services/physical_normalizer.py)
* hygiene_version = HYGIENE_VERSION

Idempotent: the output depends only on the raw columns and the rules version,
so re-running yields identical values. ``--only-missing`` processes only rows
whose ``hygiene_version`` is NULL or older than ``HYGIENE_VERSION``. Bump
``HYGIENE_VERSION`` whenever a rule changes so ``--only-missing`` re-processes.

``updated_at`` is intentionally not touched (bulk_update skips auto_now): the
hygiene columns are derived data, not a change of the source listing.
"""

from __future__ import annotations

import time
from collections import Counter
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from saturation_engine.models import Product
from saturation_engine.services.listing_filter import ListingKind, classify_listing
from saturation_engine.services.physical_normalizer import normalize_physical
from saturation_engine.services.text_normalizer import analyze_title, strip_html

#: Rules version written to products.hygiene_version.
# h2 (H-415/H-460/H-461): listing_filter added "despacho express|asegurado"
# (SHIPPING_FEE), a bare "pedido" title (SERVICE_OR_ADJUSTMENT) and the new
# DIGITAL kind.
# h3 (H-415/H-462, D-470 (2)): "prueba N duplicación", "prueba no pedir" and
# "prueba (de) envío…" -> TEST_OR_PLACEHOLDER.
HYGIENE_VERSION = "h3"

HYGIENE_FIELDS = [
    "title_clean",
    "title_core",
    "description_clean",
    "title_signals",
    "listing_kind",
    "listing_kind_reason",
    "weight_kg_norm",
    "volume_cm3_norm",
    "hygiene_version",
]

_SOURCE_FIELDS = [
    "product_id",
    "title",
    "description",
    "sku",
    "sale_price",
    "raw_data",
    "weight",
    "length",
    "width",
    "height",
]


def _dec(value: float | None, places: int) -> Decimal | None:
    if value is None:
        return None
    return Decimal(str(value)).quantize(Decimal(1).scaleb(-places))


def compute_hygiene_fields(
    *, title, description, sku, sale_price, raw_data, weight, length, width, height
) -> dict:
    """Pure: raw listing values -> hygiene column values."""
    analysis = analyze_title(title, sku=sku)
    kind, reason = classify_listing(title, description, sale_price, raw_data)
    phys = normalize_physical(weight, length, width, height)
    return {
        "title_clean": analysis.clean or None,
        "title_core": analysis.core or None,
        "description_clean": strip_html(description) or None,
        "title_signals": analysis.signals,
        "listing_kind": kind.value,
        "listing_kind_reason": (reason[:255] or None) if kind is not ListingKind.PRODUCT else None,
        "weight_kg_norm": _dec(phys.weight_kg, 3),
        "volume_cm3_norm": _dec(phys.volume_cm3, 2),
        "hygiene_version": HYGIENE_VERSION,
    }


class Command(BaseCommand):
    help = "Compute title/description/physical/listing-kind hygiene columns for products."

    def add_arguments(self, parser):
        parser.add_argument("--batch", type=int, default=2000, help="rows per bulk_update (default 2000)")
        parser.add_argument(
            "--only-missing",
            action="store_true",
            help=f"only rows whose hygiene_version is NULL or != {HYGIENE_VERSION}",
        )

    def handle(self, *args, **opts):
        batch = max(1, int(opts["batch"]))
        qs = Product.objects.all()
        if opts["only_missing"]:
            qs = qs.exclude(hygiene_version=HYGIENE_VERSION)
        ids = list(qs.order_by("product_id").values_list("product_id", flat=True))
        total = len(ids)
        self.stdout.write(
            f"[normalize_products] version={HYGIENE_VERSION} rows={total} batch={batch} "
            f"only_missing={bool(opts['only_missing'])}"
        )

        kinds: Counter[str] = Counter()
        weight_null = volume_null = 0
        done = 0
        t0 = time.monotonic()
        for start in range(0, total, batch):
            chunk = ids[start : start + batch]
            objs = list(Product.objects.filter(product_id__in=chunk).only(*_SOURCE_FIELDS))
            for p in objs:
                values = compute_hygiene_fields(
                    title=p.title,
                    description=p.description,
                    sku=p.sku,
                    sale_price=p.sale_price,
                    raw_data=p.raw_data,
                    weight=p.weight,
                    length=p.length,
                    width=p.width,
                    height=p.height,
                )
                for field, value in values.items():
                    setattr(p, field, value)
                kinds[values["listing_kind"]] += 1
                weight_null += values["weight_kg_norm"] is None
                volume_null += values["volume_cm3_norm"] is None
            with transaction.atomic():
                Product.objects.bulk_update(objs, HYGIENE_FIELDS, batch_size=batch)
            done += len(objs)
            elapsed = time.monotonic() - t0
            rate = done / elapsed if elapsed else 0.0
            self.stdout.write(
                f"[normalize_products] {done}/{total} ({100.0 * done / total:.1f}%) "
                f"elapsed={elapsed:.1f}s rate={rate:.0f} rows/s"
            )

        elapsed = time.monotonic() - t0
        self.stdout.write(
            f"[normalize_products] done: {done}/{total} rows in {elapsed:.1f}s | "
            f"listing_kind={dict(sorted(kinds.items()))} | "
            f"weight_kg_norm NULL={weight_null} | volume_cm3_norm NULL={volume_null}"
        )
