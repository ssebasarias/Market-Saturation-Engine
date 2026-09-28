"""Assemble v2 response dicts from model rows with a constant number of queries."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from saturation_engine.models import ClusterV2, WinnerV2
from saturation_engine.services.winners_v2 import evidence as ev_basis
from saturation_engine.services.winners_v2 import ranking as rk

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


def verified_suppliers(w: WinnerV2 | None) -> int | None:
    """``n_suppliers_verified`` of the last ``result`` step of the verification log.

    ``score_winners_v2`` writes it for VERIFIED and REJECTED clusters; the clusterizer's
    ``ClusterV2.n_suppliers_verified`` is NULL in almost every cluster (H-154).
    """
    log = w.verification_log if w is not None else None
    if not isinstance(log, list):
        return None
    for e in reversed(log):
        if isinstance(e, dict) and e.get("step") == "result":
            v = e.get("n_suppliers_verified")
            try:
                return None if v is None else int(v)
            except (TypeError, ValueError):
                return None
    return None


def _n_verified(c: ClusterV2, w: WinnerV2 | None) -> int | None:
    return c.n_suppliers_verified if c.n_suppliers_verified is not None else verified_suppliers(w)


def verification_entries(log) -> list[dict]:
    """The steps of a verification log that the UI can render: objects only.

    ``ClusterDrawer``'s ``LogEntry`` reads ``e.verdict``; a ``null`` entry (or a JSON ``null``
    log wrapped as ``[null]``) threw and, without an ErrorBoundary, blanked the whole app
    (review 2, H-186).
    """
    if isinstance(log, dict):
        return [log]
    if not isinstance(log, list):
        return []
    return [e for e in log if isinstance(e, dict)]


#: How the doubtful cross-supplier pairs of a cluster were resolved (D-149 (1), D-321): by the judge or a
#: human label, by the calibrated scorer (``SCORER_*`` bands, D-147), by CLAUDE labels (any band, e.g. the
#: ``verif`` queue), by more than one of them (``mixed``), or none (no doubtful pair left to resolve).
BASIS_JUDGE, BASIS_SCORER, BASIS_CLAUDE, BASIS_MIXED, BASIS_NONE = (
    ev_basis.BASIS_JUDGE, ev_basis.BASIS_SCORER, ev_basis.BASIS_CLAUDE, ev_basis.BASIS_MIXED, ev_basis.BASIS_NONE)
VERIFICATION_BASES = ev_basis.VERIFICATION_BASES


def verification_basis(w: WinnerV2 | None) -> str | None:
    """``judge`` / ``scorer`` / ``claude`` / ``mixed`` / ``none`` of the winner row.

    Builds scored with wv2.4 store it in ``breakdown.verification_basis`` (computed with the verdict sources,
    D-321); older rows derive it from ``breakdown.pending`` (``gray_judged``: gray pairs with a judge or human
    verdict; ``gray_scored``: gray pairs the scorer decided; absent = 0, as in builds scored before wv2.3) with
    ``winners_v2.evidence.verification_basis``. The ``?basis=`` filter of ``/api/v2/winners/`` does the same in
    SQL. It does not change ``verification_status``: a VERIFIED cluster whose gray pairs were all rejected by ps1
    is VERIFIED with basis ``scorer`` (1,455 candidates of cv2.2, H-175).
    """
    if w is None:
        return None
    breakdown = w.breakdown if isinstance(w.breakdown, dict) else {}
    stored = breakdown.get("verification_basis")
    if stored in VERIFICATION_BASES:
        return stored
    counts = breakdown.get("pending") if isinstance(breakdown.get("pending"), dict) else {}
    return ev_basis.verification_basis(counts)


def winner_claude_pairs(w: WinnerV2 | None) -> int | None:
    """External pairs of the winner decided by a CLAUDE label (``breakdown.n_pairs_claude``, wv2.4; None before)."""
    breakdown = w.breakdown if w is not None and isinstance(w.breakdown, dict) else {}
    v = breakdown.get("n_pairs_claude")
    try:
        return None if v is None else int(v)
    except (TypeError, ValueError):
        return None


def winner_mini(w: WinnerV2 | None) -> dict | None:
    if w is None:
        return None
    return {
        "winner_id": w.pk,
        "verification_status": w.verification_status,
        "verification_basis": verification_basis(w),
        "n_pairs_claude": winner_claude_pairs(w),
        "winner_score": float(w.winner_score or 0.0),
        "p_low_saturation": w.p_low_saturation,
        "s_upper90": w.s_upper90,
        "rank": w.rank,
        "is_candidate": bool(w.is_candidate),
        "is_deliverable": w.is_deliverable,
        "rank_v2": w.rank_v2,
    }


def gate_failed(w: WinnerV2 | None) -> list[str]:
    """Rules of the ranking-v2 value gate that excluded the winner (``ranking_breakdown.gate.failed``; [] if none)."""
    rb = w.ranking_breakdown if w is not None and isinstance(w.ranking_breakdown, dict) else {}
    failed = (rb.get("gate") or {}).get("failed") or []
    return [str(x) for x in failed]


def winner_ranking(w: WinnerV2 | None) -> dict | None:
    """ranking-v2 block of the winner detail (None when the build was not ranked with ranking-v2)."""
    if w is None or w.ranking_version is None:
        return None
    return {
        "version": w.ranking_version,
        "is_deliverable": w.is_deliverable,
        "winner_score_v2": w.winner_score_v2,
        "rank_v2": w.rank_v2,
        "breakdown": w.ranking_breakdown if isinstance(w.ranking_breakdown, dict) else None,
    }


def winner_accounts(w: WinnerV2 | None, c: ClusterV2 | None = None) -> int | None:
    """Accounts behind the winner's ``n_suppliers`` (``breakdown.n_accounts``, scored with wv2 + D-221), else the
    clusterizer's ``ClusterV2.n_accounts``; None for builds before migration 0023."""
    breakdown = w.breakdown if w is not None and isinstance(w.breakdown, dict) else {}
    v = breakdown.get("n_accounts")
    if v is None and c is not None:
        v = c.n_accounts
    try:
        return None if v is None else int(v)
    except (TypeError, ValueError):
        return None


def winner_identity_version(w: WinnerV2 | None, c: ClusterV2 | None = None) -> str | None:
    breakdown = w.breakdown if w is not None and isinstance(w.breakdown, dict) else {}
    if "supplier_identity_version" in breakdown:
        return breakdown.get("supplier_identity_version")
    return c.supplier_identity_version if c is not None else None


#: Risk bands of the explorer order (ranking-v2 §12.3): lfdr = 1 − P(S ≤ m) ≤ 0.01 … 0.20 → 5 … 1
EXPLORER_LFDR_EDGES: tuple[float, ...] = tuple(rk.RANKINGS[rk.RANKING_V2]["order"]["lfdr_edges"])
EXPLORER_M = (1, 2, 3, 4)
#: D-395: a suggested price above this multiple of the supplier price is not excluded but flagged on every card
#: («sugerido > 5 × el costo: verifique el precio de mercado»)
MARKUP_WARNING_RATIO = 5.0


def markup_warning(markup) -> bool | None:
    """``markup`` (median suggested / sale of the gate) above ``MARKUP_WARNING_RATIO``; None when unknown."""
    try:
        return None if markup is None else float(markup) > MARKUP_WARNING_RATIO
    except (TypeError, ValueError):
        return None


def card_markup_warning(w: WinnerV2 | None) -> bool | None:
    """D-395 flag of a card: the explorer's gate values, else the ranking's (candidates of a ranked build)."""
    if w is None:
        return None
    for bd in (getattr(w, "explorer_breakdown", None), w.ranking_breakdown):
        if isinstance(bd, dict):
            m = ((bd.get("gate") or {}).get("values") or {}).get("markup")
            if m is not None:
                return markup_warning(m)
    return None


def winner_explorer(w: WinnerV2 | None, m: int | None = None) -> dict | None:
    """Saturation explorer block of a winner (``sat-v1``, D-420): P(S ≤ m) for m = 1…4, the credible interval of S,
    the smallest view, the value gate and its values, the demand hint and, for a chosen ``m``, the explorer score
    ``band(P(S ≤ m)) + value_score``. None when the build was not scored with the explorer."""
    if w is None or getattr(w, "explorer_version", None) is None:
        return None
    xb = w.explorer_breakdown if isinstance(w.explorer_breakdown, dict) else {}
    gate = xb.get("gate") or {}
    vals = gate.get("values") or {}
    p = {str(k): getattr(w, f"p_le{k}") for k in EXPLORER_M}
    score_m = None
    if m is not None and p.get(str(m)) is not None:
        score_m = round(rk.lfdr_band(p[str(m)], EXPLORER_LFDR_EDGES) + float(w.value_score or 0.0), 6)
    order = xb.get("order") or {}
    return {
        "version": w.explorer_version,
        "p_le": p,
        "s_ci90": xb.get("s_ci90"),
        "p_source": xb.get("p_source"),
        "view_m": w.sat_view_m,
        "not_eligible": xb.get("not_eligible") or {},
        "gate_passed": w.gate_passed,
        "gate_failed": [str(x) for x in (gate.get("failed") or [])],
        "sale_price": w.value_sale_price,
        "suggested_price": vals.get("suggested_price"),
        "margin_abs": w.value_margin_abs,
        "margin_rel": w.value_margin_rel,
        "margin_bounded": order.get("margin_bounded"),
        "markup": vals.get("markup"),
        "markup_warning": markup_warning(vals.get("markup")),
        # D-472 (a): what the value rests on — the price position (ranking-v4 gate) or the supplier's margin (older)
        "value_basis": "price_position" if order.get("value") == "price_position" else ("margin" if order else None),
        "n_peers": vals.get("n_peers"),
        "peer_cost_median": vals.get("peer_cost_median"),
        "price_position": vals.get("price_position"),
        "price_ratio": vals.get("price_ratio"),
        "stock": vals.get("stock_total"),
        "established": order.get("established"),
        "signals": order.get("signals"),
        "value_score": w.value_score,
        "score_m": score_m,
        "demand_users": w.demand_users,
        "demand_units": w.demand_units,
        "image": vals.get("image_url"),
    }


def winner_type(w: WinnerV2 | None) -> dict | None:
    """Competencia del tipo ``tipo-v1`` of a winner (D-505): identities selling the same product type (own included),
    its listings, the level (low / mid / high), the head noun, the identities of the whole noun and up to 5 listings of
    other suppliers of the type. None when the build was not measured (``score_type_competition``)."""
    if w is None or getattr(w, "type_version", None) is None:
        return None
    tb = w.type_breakdown if isinstance(w.type_breakdown, dict) else {}
    return {
        "version": w.type_version,
        "suppliers": w.type_suppliers,
        "listings": w.type_listings,
        "level": w.type_level,
        "noun": tb.get("noun"),
        "noun_suppliers": tb.get("noun_suppliers"),
        "own_identities": tb.get("own_identities"),
        "nearest_other_sim": tb.get("nearest_other_sim"),
        "examples": [e for e in (tb.get("examples") or []) if isinstance(e, dict)],
        # D-473: type group («de catálogo» / «héroe») and, with ?group_catalog=1, how many rows of the group the list has
        "kind": getattr(w, "type_kind", None),
        "group": _type_group(tb.get("group"), getattr(w, "x_grp_n", None)),
    }


def _type_group(g, in_list: int | None) -> dict | None:
    if not isinstance(g, dict):
        return None
    keep = ("id", "noun", "label", "medoid_cluster_id", "models", "identities", "mpi", "kind")
    return {**{k: g.get(k) for k in keep}, "in_list": in_list}


def winner_detail(w: WinnerV2 | None) -> dict | None:
    if w is None:
        return None
    return {
        **winner_mini(w),
        "n_suppliers": w.n_suppliers,
        "n_accounts": winner_accounts(w),
        "margin_est": w.margin_est,
        "breakdown": w.breakdown if isinstance(w.breakdown, dict) else {"value": w.breakdown},
        "verification_log": verification_entries(w.verification_log),
        "build_version": w.build_version,
        "ranking": winner_ranking(w),
        "explorer": winner_explorer(w),
        "type_competition": winner_type(w),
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
                "n_suppliers_verified": _n_verified(c, wins.get(c.cluster_id)),
                "n_accounts": c.n_accounts,
                "supplier_identity_version": c.supplier_identity_version,
                "competition_tier": tier_for(c),
                "price_min": to_float(c.price_min),
                "price_median": to_float(c.price_median),
                "price_max": to_float(c.price_max),
                "dominio_uso": c.dominio_uso,
                "category_primary": c.category_primary,
                "concept_key": c.concept_key,
                "concept_name": names.get(c.concept_key) if c.concept_key else None,
                "supplier_names": sup.get("names", [])[:3],
                "build_version": c.build_version,
                "winner": winner_mini(wins.get(c.cluster_id)),
            }
        )
    return out


def winner_cards(winners: Sequence[WinnerV2], ot: OptionalTables, *, m: int | None = None) -> list[dict]:
    """Winner cards; ``winners`` must be fetched with ``select_related('cluster', 'cluster__parent')``.

    ``m`` (``?max_suppliers=``): the explorer block carries ``score_m`` for that view."""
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
        xp = winner_explorer(w, m)
        cards.append(
            {
                "winner_id": w.pk,
                "cluster_id": c.cluster_id,
                "canonical_title": c.canonical_title,
                "image": s["image"],
                "n_suppliers": w.n_suppliers,
                "n_suppliers_verified": _n_verified(c, w),
                "n_accounts": winner_accounts(w, c),
                "supplier_identity_version": winner_identity_version(w, c),
                "competition_tier": s["competition_tier"],
                "p_low_saturation": w.p_low_saturation,
                "s_upper90": w.s_upper90,
                "verification_status": w.verification_status,
                "verification_basis": verification_basis(w),
                "n_pairs_claude": winner_claude_pairs(w),
                "price_min": s["price_min"],
                "price_median": s["price_median"],
                "price_max": s["price_max"],
                "margin_est": w.margin_est,
                "winner_score": float(w.winner_score or 0.0),
                "rank": w.rank,
                "is_candidate": bool(w.is_candidate),
                "is_deliverable": w.is_deliverable,
                "winner_score_v2": w.winner_score_v2,
                "rank_v2": w.rank_v2,
                "ranking_version": w.ranking_version,
                "gate_failed": gate_failed(w),
                "dominio_uso": c.dominio_uso,
                "category_primary": c.category_primary,
                "concept_key": c.concept_key,
                "concept_name": s["concept_name"],
                "n_listings": c.n_listings or 0,
                "supplier_names": s["supplier_names"],
                "family_id": parent.cluster_id if parent else None,
                "family_title": parent.canonical_title if parent else None,
                "build_version": c.build_version,
                "explorer": xp,
                "type_competition": winner_type(w),
                "markup_warning": card_markup_warning(w),
            }
        )
        if xp is not None and not cards[-1]["image"] and xp.get("image"):
            cards[-1]["image"] = xp["image"]
    return cards
