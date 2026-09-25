"""Assemble v2 response dicts from model rows with a constant number of queries."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from saturation_engine.models import ClusterV2, WinnerV2

from .common import (
    OptionalTables,
    cluster_suppliers,
    concept_names,
    product_briefs,
    tier_for,
    to_float,
    winners_by_cluster,
)


class V2Pagination(PageNumberPagination):
    """24 per page (a 4×6 / 6×4 grid); ``page_size`` up to 96 for scripts."""

    page_size = 24
    page_size_query_param = "page_size"
    max_page_size = 96

    def __init__(self, meta: dict | None = None) -> None:
        super().__init__()
        self.meta = meta or {}

    def get_paginated_response(self, data):
        return Response(
            {
                "count": self.page.paginator.count,
                "page": self.page.number,
                "num_pages": self.page.paginator.num_pages,
                "page_size": self.get_page_size(self.request),
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                **self.meta,
                "results": data,
            }
        )


def winner_mini(w: WinnerV2 | None) -> dict | None:
    if w is None:
        return None
    return {
        "winner_id": w.pk,
        "verification_status": w.verification_status,
        "winner_score": float(w.winner_score or 0.0),
        "p_low_saturation": w.p_low_saturation,
        "s_upper90": w.s_upper90,
        "rank": w.rank,
        "is_candidate": bool(w.is_candidate),
    }


def winner_detail(w: WinnerV2 | None) -> dict | None:
    if w is None:
        return None
    return {
        **winner_mini(w),
        "n_suppliers": w.n_suppliers,
        "margin_est": w.margin_est,
        "breakdown": w.breakdown if isinstance(w.breakdown, dict) else {"value": w.breakdown},
        "verification_log": w.verification_log if isinstance(w.verification_log, list) else [w.verification_log],
        "build_version": w.build_version,
    }


def _rep_images(clusters: Iterable[ClusterV2]) -> dict[int, str | None]:
    rep_ids = [c.representative_product_id for c in clusters if c.representative_product_id]
    briefs = product_briefs(rep_ids)
    return {pid: b["image"] for pid, b in briefs.items()}


def cluster_summaries(
    clusters: Sequence[ClusterV2],
    ot: OptionalTables,
    *,
    winners: dict[int, WinnerV2] | None = None,
) -> list[dict]:
    if not clusters:
        return []
    ids = [c.cluster_id for c in clusters]
    suppliers = cluster_suppliers(ids)
    names = concept_names(ot, (c.concept_key for c in clusters))
    wins = winners if winners is not None else winners_by_cluster(ids)
    images = _rep_images(clusters)
    out = []
    for c in clusters:
        sup = suppliers.get(c.cluster_id, {})
        image = images.get(c.representative_product_id) or sup.get("image")
        out.append(
            {
                "cluster_id": c.cluster_id,
                "level": c.level,
                "canonical_title": c.canonical_title,
                "image": image,
                "n_listings": c.n_listings or 0,
                "n_suppliers": c.n_suppliers or 0,
                "n_suppliers_verified": c.n_suppliers_verified,
                "competition_tier": tier_for(c),
                "price_min": to_float(c.price_min),
                "price_median": to_float(c.price_median),
                "price_max": to_float(c.price_max),
                "dominio_uso": c.dominio_uso,
                "concept_key": c.concept_key,
                "concept_name": names.get(c.concept_key) if c.concept_key else None,
                "supplier_names": sup.get("names", [])[:3],
                "build_version": c.build_version,
                "winner": winner_mini(wins.get(c.cluster_id)),
            }
        )
    return out


def winner_cards(winners: Sequence[WinnerV2], ot: OptionalTables) -> list[dict]:
    """Winner cards; ``winners`` must be fetched with ``select_related('cluster', 'cluster__parent')``."""
    if not winners:
        return []
    clusters = [w.cluster for w in winners]
    summaries = {
        s["cluster_id"]: s
        for s in cluster_summaries(clusters, ot, winners={w.cluster_id: w for w in winners})
    }
    cards = []
    for w in winners:
        c = w.cluster
        s = summaries[c.cluster_id]
        parent = c.parent
        cards.append(
            {
                "winner_id": w.pk,
                "cluster_id": c.cluster_id,
                "canonical_title": c.canonical_title,
                "image": s["image"],
                "n_suppliers": w.n_suppliers,
                "n_suppliers_verified": c.n_suppliers_verified,
                "competition_tier": s["competition_tier"],
                "p_low_saturation": w.p_low_saturation,
                "s_upper90": w.s_upper90,
                "verification_status": w.verification_status,
                "price_min": s["price_min"],
                "price_median": s["price_median"],
                "price_max": s["price_max"],
                "margin_est": w.margin_est,
                "winner_score": float(w.winner_score or 0.0),
                "rank": w.rank,
                "is_candidate": bool(w.is_candidate),
                "dominio_uso": c.dominio_uso,
                "concept_key": c.concept_key,
                "concept_name": s["concept_name"],
                "n_listings": c.n_listings or 0,
                "supplier_names": s["supplier_names"],
                "family_id": parent.cluster_id if parent else None,
                "family_title": parent.canonical_title if parent else None,
                "build_version": c.build_version,
            }
        )
    return cards
