"""Supply-side saturation metrics: competitors = distinct active suppliers.

Audit root cause #7 (docs/evidencia/2026-09-24-auditoria-pipeline.md): the
clusterizer set ``total_competitors = len(member listings)``. One supplier that
publishes every size/colour as its own listing (cluster #232: 52 listings from
4 suppliers, almost all supplier 13296) looked like 52 competitors, and
"ENVIO PRIORITARIO" pseudo-listings were counted as competition.

Here competition is the number of **distinct suppliers** that have at least one
**active** listing whose ``listing_kind`` is ``PRODUCT`` (see
``services/listing_filter.py``; run ``manage.py normalize_products`` first so
``listing_kind`` is populated).

``competition_tier`` maps that number to a tier. The cutpoints live in a single
dict so they can be tuned (decision D-035); they are *supply-side* only and say
nothing about demand.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from django.db import connection

__all__ = [
    "COMPETITION_TIER_CUTPOINTS",
    "ELIGIBLE_LISTING_KINDS",
    "NO_COMPETITION_TIER",
    "SATURATED_TIER",
    "competition_tier",
    "distinct_active_suppliers",
    "distinct_active_suppliers_by_cluster",
]

#: Inclusive upper bound of distinct suppliers for each tier, in ascending
#: order. Anything above the last bound is SATURATED.
#:   UNIQUE 1 · LOW 2 · MEDIUM 3–5 · HIGH 6–10 · SATURATED > 10
COMPETITION_TIER_CUTPOINTS: dict[str, int] = {"UNIQUE": 1, "LOW": 2, "MEDIUM": 5, "HIGH": 10}
SATURATED_TIER = "SATURATED"
NO_COMPETITION_TIER = "NONE"

#: Listing kinds that count as a competing offer.
ELIGIBLE_LISTING_KINDS: tuple[str, ...] = ("PRODUCT",)


def competition_tier(n_suppliers: int | None, cutpoints: Mapping[str, int] | None = None) -> str:
    """Tier for a number of distinct active suppliers ("NONE" for 0 / None)."""
    if n_suppliers is None or n_suppliers <= 0:
        return NO_COMPETITION_TIER
    bounds = COMPETITION_TIER_CUTPOINTS if cutpoints is None else cutpoints
    for tier, upper in sorted(bounds.items(), key=lambda kv: kv[1]):
        if n_suppliers <= upper:
            return tier
    return SATURATED_TIER


def _int_ids(ids: Iterable[int] | None) -> list[int]:
    return sorted({int(x) for x in ids}) if ids is not None else []


def distinct_active_suppliers(product_ids: Iterable[int]) -> int:
    """Distinct ``supplier_id`` among active PRODUCT listings in ``product_ids``."""
    ids = _int_ids(product_ids)
    if not ids:
        return 0
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(DISTINCT p.supplier_id)
            FROM products p
            WHERE p.product_id = ANY(%s)
              AND p.is_active
              AND p.listing_kind = ANY(%s)
              AND p.supplier_id IS NOT NULL
            """,
            [ids, list(ELIGIBLE_LISTING_KINDS)],
        )
        return int(cur.fetchone()[0])


def distinct_active_suppliers_by_cluster(cluster_ids: Iterable[int] | None = None) -> dict[int, int]:
    """``{cluster_id: distinct active PRODUCT suppliers}`` via cluster memberships.

    With ``cluster_ids=None`` every cluster that has members is returned;
    requested clusters without eligible members map to 0.
    """
    ids = _int_ids(cluster_ids) if cluster_ids is not None else None
    if ids is not None and not ids:
        return {}
    sql = """
        SELECT m.cluster_id,
               COUNT(DISTINCT p.supplier_id) FILTER (
                   WHERE p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL
               )
        FROM product_cluster_membership m
        JOIN products p ON p.product_id = m.product_id
    """
    params: list = [list(ELIGIBLE_LISTING_KINDS)]
    if ids is not None:
        sql += " WHERE m.cluster_id = ANY(%s)"
        params.append(ids)
    sql += " GROUP BY m.cluster_id"
    with connection.cursor() as cur:
        cur.execute(sql, params)
        counts = {int(cid): int(n) for cid, n in cur.fetchall()}
    if ids is not None:
        for cid in ids:
            counts.setdefault(cid, 0)
    return counts
