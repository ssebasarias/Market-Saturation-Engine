"""Assemble v2 response dicts from model rows with a constant number of queries."""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from saturation_engine.models import ClusterV2, WinnerV2
from saturation_engine.services.meta import probe as mpr
from saturation_engine.services.competition import service as cms
from saturation_engine.services.trends import queries as trq
from saturation_engine.services.trends import service as trs
from saturation_engine.services.winners_v2 import brand_search as bs
from saturation_engine.services.winners_v2 import evidence as ev_basis
from saturation_engine.services.winners_v2 import price_anomaly as pa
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


# ── D-530…D-534 (propuesta, agente-lista): niveles de saturación de la vista "todos, de menos a más
# saturados" (H-550…H-554; docs/ui-v2.md, docs/winners-v2.md §15) ────────────────────────────────────────────
LEVEL_MUY_BAJA = "muy_baja"
LEVEL_BAJA = "baja"
LEVEL_MEDIA = "media"
LEVEL_ALTA = "alta"
LEVEL_DESCARTABLE = "descartable"
#: De menos a más saturado — el orden que pidió el dueño (28 sep, 10:20): "primero los mejores, y de ahí vaya
#: bajando ... hasta llegar a los que ya son descartables".
LEVEL_ORDER: tuple[str, ...] = (LEVEL_MUY_BAJA, LEVEL_BAJA, LEVEL_MEDIA, LEVEL_ALTA, LEVEL_DESCARTABLE)
LEVEL_LABEL: dict[str, str] = {
    LEVEL_MUY_BAJA: "Muy baja (casi seguro 1 proveedor)",
    LEVEL_BAJA: "Baja (hasta 2 proveedores)",
    LEVEL_MEDIA: "Media (hasta 3–4 proveedores)",
    LEVEL_ALTA: "Alta (probablemente más de 4 proveedores)",
    LEVEL_DESCARTABLE: "Descartable (compuerta de valor fallida o ya muy saturado)",
}
#: 1…5 en el orden de arriba: la clave que ordena y cuenta en SQL (``winners.py:_level_expr``).
LEVEL_RANK: dict[str, int] = {key: i + 1 for i, key in enumerate(LEVEL_ORDER)}


def saturation_level_sat(w: WinnerV2) -> str:
    """El nivel de la vista «todos» solo con el explorador ``sat-v1`` (la regla de D-530, sin la marca)."""
    if w.gate_passed:
        if w.sat_view_m == 1:
            return LEVEL_MUY_BAJA
        if w.sat_view_m == 2:
            return LEVEL_BAJA
        if w.sat_view_m in (3, 4):
            return LEVEL_MEDIA
        return LEVEL_ALTA
    return LEVEL_DESCARTABLE


#: D-561 (propuesta, agente-marca): identidades con el mismo nombre propio (``marca-v1``) desde las que el nivel no
#: puede bajar de «media» / «alta»: la saturación efectiva es el máximo de ``n_suppliers`` y la marca.
BRAND_FLOOR_MEDIA = int(bs.BRAND_V1["floor_media"])
BRAND_FLOOR_ALTA = int(bs.BRAND_V1["floor_alta"])


def brand_floor(w: WinnerV2) -> str | None:
    """«media» / «alta» cuando la compuerta de valor pasó y ≥ 3 / ≥ 5 identidades venden el producto con su nombre
    propio (``brand_suppliers``, ya con las guardas de coherencia, tipo y uso); None si no hay piso."""
    n = getattr(w, "brand_suppliers", None)
    if not w.gate_passed or n is None:
        return None
    return LEVEL_ALTA if n >= BRAND_FLOOR_ALTA else LEVEL_MEDIA if n >= BRAND_FLOOR_MEDIA else None


def saturation_level(w: WinnerV2) -> str:
    """Nivel de saturación de la vista «todos, de menos a más saturados» (propuesta D-530).

    Se deriva de columnas que el explorador ``sat-v1`` ya persiste (``gate_passed``, ``sat_view_m``,
    ``explorer_version``) — sin columnas nuevas ni recálculo. ``winners.py:_level_expr`` hace la misma regla
    en SQL para ordenar y contar sin traer filas a Python (una prueba compara las dos por fila).

    - compuerta de valor aprobada (``gate_passed`` True) y ``sat_view_m`` = 1 → **muy_baja**: la FDR bayesiana ya
      lo seleccionó en la vista «1 proveedor» (P(S≤1) alta).
    - ``sat_view_m`` = 2 → **baja** (la vista del tester, D-397); ``sat_view_m`` en {3, 4} → **media**.
    - ``gate_passed`` True pero ``sat_view_m`` nulo → **alta**: pasa la compuerta de valor pero ni P(S≤4)
      alcanzó la selección de la FDR (muy probablemente hay más de 4 proveedores).
    - cualquier otro caso → **descartable**: la compuerta de valor lo rechazó (``gate_passed`` False, con motivo
      en ``gate_failed``) o el explorador nunca lo evaluó (``explorer_version`` nulo: 0 o ≥ 5 proveedores
      observados — ``sat-v1`` solo puntúa 1 ≤ k ≤ 4, docs/winners-v2.md §14).

    D-561 (propuesta, agente-marca): con ``brand_suppliers`` ≥ 3 el nivel es al menos «media» y con ≥ 5 al menos
    «alta» (:func:`brand_floor`); ``winners.py:_level_expr`` hace lo mismo con ``GREATEST``. La competencia por
    concepto no mueve el nivel (D-562).
    """
    lvl = saturation_level_sat(w)
    floor = brand_floor(w)
    if floor is not None and LEVEL_RANK[floor] > LEVEL_RANK[lvl]:
        return floor
    return lvl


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


def winner_concept(w: WinnerV2 | None) -> dict | None:
    """Competencia por concepto ``concepto-v1`` of a winner (D-535, D-540…D-544): the searches a dropshipper would type
    («pasta dental hidroxiapatita»), the supplier identities selling that concept in today's catalogue (own included),
    its listings, the level (low ≤ 3 / mid 4–6 / high 7–12 / saturated > 12; None = the concept could not be
    determined: the title is only a name or a brand), how the concept was chosen, how many clusters of the build sell
    it and up to 5 listings of other suppliers. None when the build was not measured (``score_concept_competition``)."""
    if w is None or getattr(w, "concept_version", None) is None:
        return None
    bd = w.concept_breakdown if isinstance(w.concept_breakdown, dict) else {}
    return {
        "version": w.concept_version,
        "suppliers": w.concept_suppliers,
        "listings": w.concept_listings,
        "level": w.concept_level,
        "queries": [str(q) for q in (w.concept_queries or [])],
        "kind": bd.get("kind"),
        "method": bd.get("method"),
        "noun": bd.get("noun"),
        "hook": bd.get("hook"),
        "clusters": bd.get("clusters"),
        "own_suppliers": bd.get("own_suppliers"),
        "examples": [e for e in (bd.get("examples") or []) if isinstance(e, dict)],
        "use_words": [str(u) for u in (bd.get("use_needed") or [])],
        "use_suppliers": bd.get("use_suppliers"),
        "use_mismatch": bool(bd.get("use_mismatch")),
    }


def winner_brand(w: WinnerV2 | None) -> dict | None:
    """Competencia por marca o nombre propio ``marca-v1`` of a winner (D-524, D-560…D-564): the name in the title
    («truly», «rainbow light»), the supplier identities selling the product with that name in today's catalogue (own
    included; coherent listings of the same product type and use), every identity with the name (any product), whether
    a guard (use or type) protected the card, whether the name raised its level and from which one, and up to 5
    listings of other suppliers. None when the build was not measured (``score_brand_competition``)."""
    if w is None or getattr(w, "brand_version", None) is None:
        return None
    bd = w.brand_breakdown if isinstance(w.brand_breakdown, dict) else {}
    base = saturation_level_sat(w)
    return {
        "version": w.brand_version,
        "phrase": w.brand_phrase,
        "suppliers": w.brand_suppliers,
        "listings": w.brand_listings,
        "lexical_suppliers": bd.get("lexical_suppliers"),
        "use_words": [str(u) for u in (bd.get("use_needed") or [])],
        "protected": bool(bd.get("use_blocked") or bd.get("type_blocked")),
        "raises_level": saturation_level(w) != base,
        "level_without": base,
        "clusters": bd.get("clusters"),
        "examples": [e for e in (bd.get("examples") or []) if isinstance(e, dict)],
    }


def winner_sellability(w: WinnerV2 | None) -> dict | None:
    """Vendibilidad ``vend-v1`` of a winner (agente-senales, H-630…H-634, propuesta): the combined score (0–100), one
    0–1 value per signal (stock rotation between scraper passes, private inventory, cost band, category affinity) and
    the raw values behind them. Only exposed: it does not change the order or the filters of the API. None when the
    build was not measured (``score_sellability``)."""
    if w is None or getattr(w, "sellability_version", None) is None:
        return None
    return {
        "version": w.sellability_version,
        "score": w.sellability_score,
        "stock": w.sellability_stock,
        "private": w.sellability_private,
        "price": w.sellability_price,
        "category": w.sellability_category,
        "breakdown": w.sellability_breakdown if isinstance(w.sellability_breakdown, dict) else None,
    }


def winner_exito(w: WinnerV2 | None) -> dict | None:
    """Orden «éxito» ``exito-v0`` (agente-exito, propuesta): 0–100 = 100·P(sí del dueño) estimada con los votos del
    «Tinder de productos», y el comentario «por qué». Solo ordena con ``?orden=exito``. None = build no medido
    (``score_exito``)."""
    if w is None or getattr(w, "exito_version", None) is None:
        return None
    bd = w.exito_breakdown if isinstance(w.exito_breakdown, dict) else {}
    return {"version": w.exito_version, "score": w.exito_score, "por_que": bd.get("por_que"), "breakdown": bd}


def winner_invima(w: WinnerV2 | None) -> dict | None:
    """Señal INVIMA ``invima-v0`` (agente-invima, propuesta): registro sanitario o notificación que declara el listado de
    Dropi y su verificación en datos.gov.co. ``nivel``: verificado (número vigente) | vencido | probable (marca con
    registro vigente) | declarado (sin número o no hallado) | None (medido, sin señal). Solo informativa: no cambia
    el orden por defecto ni los filtros (la usa el orden «éxito» ``exito-v0.1``). None = build no medido
    (``mark_invima``)."""
    if w is None or getattr(w, "invima_version", None) is None:
        return None
    d = w.invima_detail if isinstance(w.invima_detail, dict) else {}
    return {"version": w.invima_version, "nivel": d.get("nivel"), "declarado": w.invima_declared,
            "verificado": w.invima_verified, "numero": w.invima_number, "titular": w.invima_holder,
            "vence": w.invima_expires, "por_que": d.get("por_que"), "fuente": d.get("fuente"), "detalle": d}


def _trend_options(w: WinnerV2, title: str | None) -> tuple[list[str], bool]:
    """(consultas de Trends del ganador, tiene concepto): ver ``services/trends/queries.trend_queries``."""
    concept = [str(q) for q in (getattr(w, "concept_queries", None) or [])]
    return trq.trend_queries(concept, title), bool(concept)


def winner_trends_map(winners: Sequence[WinnerV2], ot: OptionalTables | None) -> dict[int, dict | None]:
    """Bloque ``trends`` (Google Trends ``tr-v1``, agente-tendencias; D-620…D-624) de cada ganador, por ``pk``, con
    una sola consulta a ``concept_trends``: la consulta principal del concepto o, si no está medida o no tiene datos, el
    título limpio. {} si la tabla no existe o está vacía. No cambia el orden ni el nivel (D-623)."""
    if not winners or ot is None or not ot.has_rows("concept_trends"):
        return {}
    opts = {}
    for w in winners:
        title = w.cluster.canonical_title if getattr(w, "cluster", None) is not None else None
        opts[w.pk] = _trend_options(w, title)
    found = trs.trends_by_query([q for qs, _ in opts.values() for q in qs])
    out = {}
    for pk, (qs, has_concept) in opts.items():
        row, i = trs.pick_trend(qs, found)
        out[pk] = trs.trend_block(row, trs.option_role(i, has_concept))
    return out


def winner_meta_map(winners: Sequence[WinnerV2], ot: OptionalTables | None) -> dict[int, dict | None]:
    """Bloque ``meta`` (sonda de pauta ``meta-v0``, agente-meta-2; D-670…D-674, propuestas) de cada ganador, por ``pk``:
    la consulta (la de Google Trends), la URL de la Biblioteca de anuncios (CO, activos, frase exacta) y la sonda más
    reciente anotada por una persona (``ad_probes``), si la hay. Siempre trae la URL aunque la tabla no exista. Solo
    informa: no cambia el orden ni los filtros."""
    if not winners:
        return {}
    opts = {}
    for w in winners:
        title = w.cluster.canonical_title if getattr(w, "cluster", None) is not None else None
        opts[w.pk] = mpr.winner_query(getattr(w, "concept_queries", None), title)
    found = mpr.probes_by_query([q for q, _ in opts.values() if q]) if ot is not None and ot.has_rows("ad_probes") else {}
    return {pk: mpr.meta_block(q, role, found.get(q)) for pk, (q, role) in opts.items()}


def winner_market_map(winners: Sequence[WinnerV2], ot: OptionalTables | None) -> dict[int, dict | None]:
    """Bloque ``market`` (competidores reales ``comp-v0``, agente-competencia; D-660…D-669, propuestas) de cada ganador,
    por ``pk``: tiendas que ya venden el producto representativo del clúster en Colombia, rango de precios y precio
    sugerido con margen al costo actual del proveedor (``value_sale_price``). Dos consultas por página; {} si la tabla
    no existe o está vacía. Informativo: no cambia el orden ni los filtros."""
    if not winners or ot is None or not ot.has_rows("market_scans"):
        return {}
    reps = {}
    for w in winners:
        c = getattr(w, "cluster", None)
        rep = getattr(c, "representative_product_id", None) if c is not None else None
        if rep is not None:
            reps[w.pk] = (rep, w.value_sale_price)
    blocks = cms.market_blocks({rep: cost for rep, cost in reps.values()})
    return {pk: blocks.get(rep) for pk, (rep, _) in reps.items()}


def _type_group(g, in_list: int | None) -> dict | None:
    if not isinstance(g, dict):
        return None
    keep = ("id", "noun", "label", "medoid_cluster_id", "models", "identities", "mpi", "kind")
    return {**{k: g.get(k) for k in keep}, "in_list": in_list}


def winner_detail(w: WinnerV2 | None, ot: OptionalTables | None = None) -> dict | None:
    if w is None:
        return None
    ot = ot if ot is not None else OptionalTables()
    trends = winner_trends_map([w], ot).get(w.pk)
    meta = winner_meta_map([w], ot).get(w.pk)
    market = winner_market_map([w], ot).get(w.pk)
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
        "concept_competition": winner_concept(w),
        "vigencia": w.vigencia,
        "last_seen_max": w.last_seen_max,
        "brand_competition": winner_brand(w),
        "sellability": winner_sellability(w),
        "exito": winner_exito(w),
        "invima": winner_invima(w),
        "trends": trends,
        "meta": meta,
        "market": market,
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


def winner_cards(winners: Sequence[WinnerV2], ot: OptionalTables, *, m: int | None = None,
                 effective_m: bool = False) -> list[dict]:
    """Winner cards; ``winners`` must be fetched with ``select_related('cluster', 'cluster__parent')``.

    ``m`` (``?max_suppliers=``): the explorer block carries ``score_m`` for that view. ``effective_m`` (vista
    «todos», ``scope=todos``, propuesta D-530): each card uses **its own** ``sat_view_m`` (or 4 when it was not
    selected in any view) instead of a single ``m`` — there is no one view for a list that spans every level."""
    if not winners:
        return []
    clusters = [w.cluster for w in winners]
    summaries = {
        s["cluster_id"]: s
        for s in cluster_summaries(clusters, ot, winners={w.cluster_id: w for w in winners})
    }
    trends = winner_trends_map(winners, ot)
    metas = winner_meta_map(winners, ot)
    market = winner_market_map(winners, ot)
    cards = []
    for w in winners:
        c = w.cluster
        s = summaries[c.cluster_id]
        parent = c.parent
        row_m = (w.sat_view_m if w.sat_view_m is not None else 4) if effective_m else m
        xp = winner_explorer(w, row_m)
        lvl = saturation_level(w)
        cards.append(
            {
                "nivel": lvl,
                "nivel_label": LEVEL_LABEL[lvl],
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
                "concept_competition": winner_concept(w),
                "brand_competition": winner_brand(w),
                "markup_warning": card_markup_warning(w),
                # precio anómalo precio-v1 (agente-insumos-2, H-672, propuesta): solo aviso, no cambia orden ni filtros
                "price_anomaly": pa.assess(c.canonical_title, w.value_sale_price,
                                           n_peers=(xp or {}).get("n_peers"),
                                           peer_median=(xp or {}).get("peer_cost_median")),
                # vigencia del censo vig-v1 (H-544, agente-vigencia); None = build no medido (mark_vigencia)
                "vigencia": w.vigencia,
                "last_seen_max": w.last_seen_max,
                # vendibilidad vend-v1 (agente-senales, propuesta); None = build no medido (score_sellability)
                "sellability": winner_sellability(w),
                # orden «éxito» exito-v0 (agente-exito, propuesta); None = build no medido (score_exito)
                "exito": winner_exito(w),
                "invima": winner_invima(w),
                # Google Trends tr-v1 (agente-tendencias, D-620…D-624); None = sin consulta medida. No cambia el orden
                "trends": trends.get(w.pk),
                # sonda de pauta en Meta meta-v0 (agente-meta-2, D-670…D-674); informativa, no cambia el orden
                "meta": metas.get(w.pk),
                # competidores reales comp-v0 (agente-competencia, propuesta); None = nunca buscado. No cambia el orden
                "market": market.get(w.pk),
            }
        )
        if xp is not None and not cards[-1]["image"] and xp.get("image"):
            cards[-1]["image"] = xp["image"]
    return cards
