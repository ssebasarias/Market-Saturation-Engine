"""ranking-v2: value gate (``is_deliverable``) and value-aware order (``winner_score_v2``, ``rank_v2``).

Proposal of the agente-ranking (D-230…D-239, H-260…H-269; ``docs/winners-v2.md`` §12). The saturation model is not
touched: ``p_low_saturation`` (P(S ≤ 2 | data), S counted in supplier identities, D-221), ``is_candidate`` (Bayesian
FDR) and the v1 ``rank`` / ``winner_score`` stay as ``score_winners_v2`` wrote them. ranking-v2 adds, for the
candidates of a build:

1. **Value gate** (``value_gate``): a candidate is *deliverable* to a dropshipper unless one rule excludes it — not a
   ``PRODUCT`` listing, supplier price below ``sale_price_min_cop``, relative margin below ``margin_rel_min``, zero stock
   in every listing, a generic title (≤ ``generic_title_max_tokens`` informative words) or no valid photo. Every rule
   that fired is recorded (``ranking_breakdown.gate.failed``), not only the first.
2. **Order** (``order_key``): lexicographic, encoded in one float so the API can sort on it:

   ``winner_score_v2 = band + margin_bucket / 10 + established / 100 + margin_fraction / 10**4``

   * ``band`` (1…5): risk band of ``lfdr = 1 − p_low`` on the 1-2-5 series (≤ 0.01, 0.02, 0.05, 0.10, 0.20).
     Saturation stays first: a candidate of a safer band always ranks above one of a riskier band.
   * ``margin_bucket`` (0…``len(edges)``): the bounded absolute margin per sale, in doubling buckets of COP. The
     suggested price is the supplier's; it is trusted only up to ``markup_cap`` × the supplier price (p95 of the
     catalogue's suggested/sale ratio), and the margin is capped at the last edge.
   * ``established`` (0…4): signals of an established listing — VARIABLE with ≥ ``min_variations`` variations,
     supplier ``user_verified``, ≥ ``min_photos`` photos, stock ≥ ``min_stock_units``.
   * ``margin_fraction`` ∈ [0, 1): the bounded margin inside the cap, so two candidates of the same bucket and
     signals are still ordered by value.
   * Ties (same score): ``p_low`` descending, then the oldest ``product_id`` of the cluster first (it has survived
     longer in the catalogue; the id grows with time), then ``cluster_id``. Recorded in
     ``ranking_breakdown.order.tie_break`` — never in the score.

``ranking-v1`` is the current behaviour (no gate, v1 ``rank``); with it ``score_winners_v2`` leaves the new columns
NULL. Everything here is pure except ``load_value_features`` (SQL) and ``persist_ranking`` (writes only the new
columns).

``ranking-v2m`` (D-332) is ``ranking-v2`` whose ``sin_foto`` rule also sees placeholder main photos.
``ranking-v3`` (D-393, D-404, D-405; ``docs/winners-v2.md`` §12.9) is ``ranking-v2m`` with ``sale_price_min_cop``
turned off (a low supplier price alone no longer excludes a candidate; reason ``precio_bajo`` never fires) and a new
gate ``margin_abs_min_cop`` (20,000 COP): the raw median absolute margin (suggested − sale), when known, must reach
it, or reason ``margen_absoluto_bajo`` fires; an unknown margin still gives ``margen_desconocido`` as before.

``ranking-v3`` only (D-468, H-500…H-504; ``docs/winners-v2.md`` §12.9): inside the same ``winner_score_v2``, ties
break first by the cluster's private-inventory demand hint (H-414; ``load_demand_features``, one query per build,
reusing ``tester_export.summarize_private_inventory``) — rotation (Σ max(last_quantity_separed − stock, 0))
descending, then distinct dropshippers with the product in a private inventory descending — before the existing
chain (continuous ``p_low`` = P(S ≤ 2) descending, oldest ``product_id``, ``cluster_id``). ``ranking-v1``,
``ranking-v2`` and ``ranking-v2m`` are untouched: their tie order stays exactly ``p_low`` desc, oldest
``product_id``, ``cluster_id`` (regression, ``test_rank_build_ranks_only_deliverable_candidates_with_tie_breaks``).
Neither the gate nor bands nor deliverables change; only the order among ties.

``ranking-v4`` (D-472 (a), D-500…D-504, H-520…H-524; ``docs/winners-v2.md`` §12.10) never uses the supplier's
**suggested** price to filter or order: the owner (28 sep) and H-520 show it is inflated and not a market price
(between suppliers of the same product it is *more* dispersed than the cost). Value comes from the **cost** (the
supplier price the dropshipper pays, ``sale_price``) and its **price position** among products of the same type —
title neighbours of ``candidate_pairs`` (lanes ``PEER_LANES``) from *other* supplier identities, outside the cluster
(``load_price_peers``). Gate: v2m's kind / stock / generic title / photo rules, no margin rules at all, plus
``costo_desconocido`` (no listing ≥ 1,000 COP), ``costo_alto`` (cost above the typical COD ticket), ``baratija``
(cost + the best-case cost of a delivered COD order > ``max_markup`` × the reference cost: the median of the peers
when they are comparable, else the own cost; waived with demonstrated demand) and ``caro_para_su_tipo`` (cost ≥
``overpriced_ratio`` × the median of ≥ ``min_peers_overpriced`` peers). Peers are *comparable* when there are ≥
``min_peers`` and the cost is ≥ ``comparable_min_ratio`` × their median (a supplier of the very same product is
almost never cheaper than that, H-522): a product far cheaper than its title neighbours is another product (smaller,
other quality, an accessory). Order: ``band + position_bucket/10 + established/100 + position_fraction/10⁴`` (5 =
among the 20 % cheapest of its type … 1 = the 20 % most expensive; no comparable peers = neutral 0.5), with a fifth
established signal ``demand`` (private-inventory rotation ≥ 1 unit) and the ranking-v3 demand tie-break. The suggested price and the margins are still computed and stored in
``gate.values`` as secondary, unverified data («sugerido del proveedor, no verificado»).

``ranking-v4f`` (**proposal**, D-545…D-547, H-537, H-565…H-569) is ``ranking-v4`` whose ``sin_foto`` rule also sees
listings without a real photo of the product: every image of the listing that the SigLIP text-image detector classified
(``photo_content``, ``services/photo_content.py``, filled by ``mark_photo_content``) is a logo, a «PRODUCTO PRIVADO»
sign, a screenshot, text only or blank. Such a listing is skipped like a placeholder; a cluster left without a listing
with a photo gets photo status ``no_producto``. Nothing else changes (same gate, order and tie-break as ranking-v4).
"""

from __future__ import annotations

import copy
import dataclasses
import re
import statistics
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from django.db import connection, transaction

from saturation_engine.services import supplier_identity as si
from saturation_engine.services.image_urls import resolve_image_url
from saturation_engine.services.saturation_metrics import ELIGIBLE_LISTING_KINDS

from . import stats as st

RANKING_V1 = "ranking-v1"
RANKING_V2 = "ranking-v2"
#: ranking-v2 whose ``sin_foto`` rule also sees placeholder main photos (D-332): proposal of the agente-bandas
RANKING_V2M = "ranking-v2m"
#: ranking-v2m without a supplier-price floor, with an absolute-margin floor instead (D-393, D-404, D-405)
RANKING_V3 = "ranking-v3"
#: value by cost and price position, never by the suggested price (D-472 (a), D-500…D-504)
RANKING_V4 = "ranking-v4"
#: ranking-v4 whose ``sin_foto`` rule also sees listings without a real photo of the product (logo, «PRIVADO»,
#: screenshot, text only; SigLIP text-image detector, services/photo_content.py): proposal of the agente-foto (D-545)
RANKING_V4F = "ranking-v4f"

#: Gate and order parameters. Every number is justified in docs/winners-v2.md §12 with the figures of
#: docs/evidencia/2026-09-25-ranking-v2.md (``scripts/ranking_report.py``).
RANKINGS: dict[str, dict | None] = {
    RANKING_V1: None,
    RANKING_V2: {
        "version": RANKING_V2,
        "gate": {
            # Only real products (hygiene listing_kind, docs/hygiene.md). Candidates are PRODUCT by construction
            # (ELIGIBLE_LISTING_KINDS); the rule also checks the representative listing.
            "listing_kinds": list(ELIGIBLE_LISTING_KINDS),
            # Supplier price (cluster median of the sellable listings): p20 of the cv2.3 candidates = 17,000 COP
            # (H-261). The v1 top-50 has a median of 7,250 COP.
            "sale_price_min_cop": 17000.0,
            # (suggested − sale) / suggested, median of the listings (the v1 margin_est): 0.20 = markup 1.25, the p25
            # of suggested/sale over the catalogue's active PRODUCT listings (H-261). Without a plausible suggested
            # price the margin is unknown and the candidate is excluded too (reason margen_desconocido).
            "margin_rel_min": 0.20,
            # Zero stock in every listing = nothing to sell today.
            "require_stock": True,
            # A title with ≤ 1 informative word ("chupo", "navidad 405", "ref857", "promo 695 x 3") does not say
            # what the product is. The brief proposed ≤ 2; in cv2.3 that leaves 1,551 fewer deliverables (report of
            # 11:19), and the seeded sample of them is mostly specific products ("cepillo exfoliante", "ventilador
            # pedestal 10"), H-262 / D-232.
            "generic_title_max_tokens": 1,
            # At least one listing with a resolvable main photo that did not fail to download everywhere.
            "require_photo": True,
            # ranking-v2m (D-332) turns this on: a listing whose main photo is a placeholder ("PRODUCTO PRIVADO",
            # "imagen no disponible", a logo; image_duplicates.placeholder_main_images) has no valid photo
            "exclude_placeholder_photo": False,
        },
        "order": {
            # lfdr = 1 − p_low: bands on the 1-2-5 series; the FDR selection caps candidates at lfdr ≤ 0.20.
            "lfdr_edges": [0.01, 0.02, 0.05, 0.10, 0.20],
            # Suggested price trusted up to markup_cap × supplier price: p95 of suggested/sale over the active
            # PRODUCT listings of the catalogue (3.21, H-260); the v1 top-50 is at 7–10×.
            "markup_cap": 3.2,
            # Doubling buckets of the bounded absolute margin (COP per sale); the last edge is the cap = p95 of the
            # bounded margin of the cv2.3 candidates (80,000 COP, H-260).
            "margin_edges_cop": [5000.0, 10000.0, 20000.0, 40000.0, 80000.0],
            # Established-listing signals (each 0/1). Supplier plan is not one: 98 % of the candidates' suppliers are
            # "SUPPLIER PREMIUM" (H-263). min_stock_units = median stock of the candidates (104 → 100).
            "min_variations": 2,
            "min_photos": 3,
            "min_stock_units": 100,
        },
    },
}

REASON_KIND = "listing_kind"
REASON_PRICE = "precio_bajo"
REASON_MARGIN = "margen_bajo"
REASON_MARGIN_UNKNOWN = "margen_desconocido"
REASON_STOCK = "sin_stock"
REASON_GENERIC = "titulo_generico"
REASON_PHOTO = "sin_foto"
#: ranking-v3 (D-393, D-404, D-405): absolute margin (raw median of suggested − sale) below margin_abs_min_cop.
#: Appended at the end so GATE_REASONS / REASON_LABELS stay backward compatible for ranking-v2 and ranking-v2m.
REASON_MARGIN_ABS = "margen_absoluto_bajo"
#: ranking-v4 (D-472 (a), D-501): cost rules. Appended at the end, like REASON_MARGIN_ABS, for the same reason.
REASON_COST_UNKNOWN = "costo_desconocido"
REASON_COST_HIGH = "costo_alto"
REASON_TRINKET = "baratija"
REASON_OVERPRICED = "caro_para_su_tipo"
GATE_REASONS = (REASON_KIND, REASON_PRICE, REASON_MARGIN, REASON_MARGIN_UNKNOWN, REASON_STOCK, REASON_GENERIC,
                REASON_PHOTO, REASON_MARGIN_ABS, REASON_COST_UNKNOWN, REASON_COST_HIGH, REASON_TRINKET,
                REASON_OVERPRICED)
REASON_LABELS = {
    REASON_KIND: "listado que no es PRODUCT",
    REASON_PRICE: "precio del proveedor bajo",
    REASON_MARGIN: "margen relativo bajo",
    REASON_MARGIN_UNKNOWN: "sin precio sugerido plausible",
    REASON_STOCK: "sin stock en ningún listado",
    REASON_GENERIC: "título genérico",
    REASON_PHOTO: "sin foto válida",
    REASON_MARGIN_ABS: "margen por venta bajo (< 20,000 COP)",
    REASON_COST_UNKNOWN: "sin costo del proveedor",
    REASON_COST_HIGH: "costo alto para contraentrega (> 150,000 COP)",
    REASON_TRINKET: "baratija: al precio que admite su tipo no cubre un pedido contraentrega (≈ 30,500 COP)",
    REASON_OVERPRICED: "caro para su tipo (≥ 2 × lo que cuestan productos parecidos)",
}

PHOTO_OK = "ok"            # a listing has an image hash OK today, or a visual embedding and no failed download
PHOTO_UNCHECKED = "unchecked"  # a resolvable URL, never downloaded by the pipeline
PHOTO_BROKEN = "broken"    # every downloaded image of every listing failed (DOWNLOAD_ERROR / DECODE_ERROR)
PHOTO_NONE = "none"        # no URL at all
PHOTO_PLACEHOLDER = "placeholder"  # every listing with a URL has a placeholder main photo (ranking-v2m, D-332)
#: every listing with a URL has a placeholder main photo or no real photo of the product, and at least one has the
#: latter (ranking-v4f, D-545: logo / «PRIVADO» / screenshot / text only, services/photo_content.py)
PHOTO_NOT_PRODUCT = "no_producto"


#: ranking-v2m (**proposal**, D-332): ranking-v2 with the placeholder photos seen by ``sin_foto``. 240 deliverables of
#: ``cv2.5`` had a "PRODUCTO PRIVADO" / "imagen no disponible" / logo main photo (H-317); the gate did not see them.
RANKINGS[RANKING_V2M] = copy.deepcopy(RANKINGS[RANKING_V2])
RANKINGS[RANKING_V2M]["version"] = RANKING_V2M
RANKINGS[RANKING_V2M]["gate"]["exclude_placeholder_photo"] = True

#: ranking-v3 (D-393, adopts D-404/D-405; research 06, H-414, H-415, H-420…H-429): ranking-v2m with no supplier-price
#: floor and an absolute-margin floor instead. ``sale_price_min_cop`` (17,000 COP) confused "cheap" with "trinket":
#: product 136588 ("medias terapia magnética") cost 6,000 COP with a 43,900 COP absolute margin (P(S≤2) 0.98, 1,534
#: units rotated in private inventory) and was excluded only by the price floor (H-415, H-422). ``margin_abs_min_cop``
#: is a *minimum* ("not a trinket"), not a target: 20,000 COP is the value H-429(E) simulated (20,457 deliverables
#: over the cv2.7 pool that passes every other rule, vs. 22,710 today with ranking-v2m, -9.9 %) — the only one of six
#: alternatives (H-429) that rescues 136588 without also rescuing lower-margin cases (H-422). ``margin_rel_min``
#: stays 0.20, unchanged from ranking-v2m.
RANKINGS[RANKING_V3] = copy.deepcopy(RANKINGS[RANKING_V2M])
RANKINGS[RANKING_V3]["version"] = RANKING_V3
RANKINGS[RANKING_V3]["gate"]["sale_price_min_cop"] = None
RANKINGS[RANKING_V3]["gate"]["margin_abs_min_cop"] = 20000.0

#: ranking-v4 (**proposal**, D-472 (a), D-500…D-504; docs/winners-v2.md §12.10, figures of
#: docs/evidencia/2026-09-28-ranking-v4.md): ranking-v3 without any rule or order term that reads the suggested price.
#: Lanes of ``candidate_pairs`` whose neighbours count as "products of the same type" (title kNN; H-522)
PEER_LANES: tuple[str, ...] = ("title_knn_bge", "title_knn_minilm", "title_core_exact")
#: fewer peers than this: the position is unknown (neutral in the order, own cost as the reference of «baratija»)
MIN_PEERS_POSITION = 5
RANKINGS[RANKING_V4] = copy.deepcopy(RANKINGS[RANKING_V3])
RANKINGS[RANKING_V4]["version"] = RANKING_V4
RANKINGS[RANKING_V4]["gate"].update({
    # no rule reads the suggested price (D-472 (a)): no margin floors, no «margen_desconocido»
    "sale_price_min_cop": None, "margin_rel_min": None, "margin_abs_min_cop": None,
    "cost": {
        # the cost is the only price the dropshipper can trust: without a listing at >= 1,000 COP it is unknown
        "min_known_cop": 1000.0,
        # the typical COD ticket in Colombia tops out at ~150,000 COP (research 06, source 7): a product that costs
        # more cannot be sold inside it at any margin; rotation >= 50 is 2.3x rarer above it (H-521)
        "max_cop": 150000.0,
        # «baratija» (D-501): the product cannot pay for a delivered COD order at the price its type admits. Best-case
        # cost per delivered order 30,500 COP (freight 10,500 + platform 2,000 + COD fee 3,000 + CPA 15,000; research
        # 06 §2.2, H-424); the type admits at most max_markup x its typical cost (3.2 = p95 of the suppliers' own
        # suggested/cost, H-260/H-520: even their inflated suggestions rarely go further). Rule: cost + 30,500 >
        # 3.2 x reference cost (peer median if comparable, else the own cost: then cost < 13,864 COP). Waived when the
        # cluster rotated >= 50 units in private inventories (H-415's «demanda demostrada»): it sells anyway.
        "cod_cost_cop": 30500.0,
        "max_markup": 3.2,
        "demand_exempt_rotation": 50.0,
        # a cost < 0.5 x the peer median: another product, not a cheaper supplier of the same type (only 1.1 % of
        # the suppliers of the very same product are that cheap, H-522)
        "comparable_min_ratio": 0.5,
        # a supplier charging >= 2x the median of >= 10 same-type products from other suppliers; >= 2x the median is
        # rare even among suppliers of the very same product (2.3 %, H-522)
        "overpriced_ratio": 2.0,
        "min_peers": MIN_PEERS_POSITION,
        "min_peers_overpriced": 10,
    },
})
RANKINGS[RANKING_V4]["order"].update({
    # value term of winner_score_v2: price position among the same-type peers, not the (suggested) margin
    "value": "price_position",
    # position = share of peers cheaper than the cluster (+ half the ties): < 0.2 -> bucket 5 … >= 0.8 -> bucket 1
    "position_edges": [0.2, 0.4, 0.6, 0.8],
    "min_peers": MIN_PEERS_POSITION,
    # peers not comparable (see gate.cost.comparable_min_ratio) count as no peers
    "comparable_min_ratio": 0.5,
    # fewer than min_peers or not comparable: neutral position (bucket 3), flagged position_known = False
    "unknown_position": 0.5,
    # fifth established signal: private-inventory rotation (H-414) >= 1 unit
    "demand_min_rotation": 1.0,
    "peer_lanes": list(PEER_LANES),
})

#: ranking-v4f (**proposal**, D-545…D-547, H-537, H-565…H-569; docs/evidencia/2026-09-28-foto-valida.md): ranking-v4
#: plus ``exclude_non_product_photo``: a listing none of whose classified images shows the product (the photo is a
#: logo, a «PRODUCTO PRIVADO» sign, a screenshot, text only or blank; ``photo_content`` of ``photo_detector``) counts
#: as having no photo, like a placeholder; a cluster whose listings with a URL are all like that fails ``sin_foto``
#: (photo status ``no_producto``). Listings with no classified image are not judged by this rule. The other versions
#: never read the key (``gate.get``), so their configs and results are unchanged.
RANKINGS[RANKING_V4F] = copy.deepcopy(RANKINGS[RANKING_V4])
RANKINGS[RANKING_V4F]["version"] = RANKING_V4F
RANKINGS[RANKING_V4F]["gate"]["exclude_non_product_photo"] = True
RANKINGS[RANKING_V4F]["gate"]["photo_detector"] = "foto-siglip-lr-v1"


def get_ranking(name: str | None) -> dict | None:
    """Deep copy of a ranking config (``None`` for ranking-v1); ``ValueError`` on an unknown name."""
    key = (name or RANKING_V1).strip()
    if key not in RANKINGS:
        raise ValueError(f"ranking desconocido {name!r}; use {sorted(RANKINGS)}")
    cfg = RANKINGS[key]
    return None if cfg is None else copy.deepcopy(cfg)


# ── title genericity ─────────────────────────────────────────────────────────
#: Function words, units and marketing words that carry no product identity.
UNINFORMATIVE = frozenset("""
de del la las el los lo en y e o u a al un una unos unas uno su sus tu tus mi mis para por con sin que se como
mas muy tipo x the and for with of to in on by
super nuevo nueva nuevos nuevas original originales premium oferta ofertas promo promocion calidad alta mejor
excelente hermoso hermosa lindo linda bonito bonita producto productos articulo unidad unidades und unds uds pcs
pzs pieza piezas pack referencia ref generico generica importado importada envio gratis
mts mt cms cm mm ml grs gr kg lts lt cc oz mah
""".split())
_TOKEN_RE = re.compile(r"[a-z0-9ñ]+")


def fold(text: str | None) -> str:
    """Lowercase without accents (ñ kept)."""
    s = unicodedata.normalize("NFKD", (text or "").lower().replace("ñ", "\x00"))
    return "".join(ch for ch in s if not unicodedata.combining(ch)).replace("\x00", "ñ")


def informative_tokens(title: str | None) -> list[str]:
    """Distinct informative words of a title, in order: ≥ 3 characters, ≥ 2 letters, not in ``UNINFORMATIVE``."""
    out: list[str] = []
    for tok in _TOKEN_RE.findall(fold(title)):
        if len(tok) < 3 or sum(ch.isalpha() for ch in tok) < 2 or tok in UNINFORMATIVE or tok in out:
            continue
        out.append(tok)
    return out


# ── per-listing and per-cluster features ─────────────────────────────────────
@dataclass(frozen=True)
class Listing:
    product_id: int
    supplier_id: int | None
    is_active: bool
    listing_kind: str
    sale_price: float | None
    suggested_price: float | None
    product_type: str | None
    n_variations: int
    stock: float
    n_photos: int  # product_images rows (≥ 1 when only the main URL is known)
    image_url: str | None  # resolved main photo (image_urls.resolve_image_url, H-216 / D-184)
    photo_ok: bool  # an image hash OK today, or a visual embedding and no failed download
    photo_failed: bool  # every hashed image of the listing failed (even with an old visual embedding)
    supplier_verified: bool
    supplier_plan: str | None
    title: str | None = None
    identity: int | None = None  # supplier identity (supplier_groups.group_id); None = the account itself
    hygiene_version: str | None = "h1"  # None = listing_kind never classified (normalize_products)
    #: the main photo is a placeholder ("PRODUCTO PRIVADO", "imagen no disponible", a logo; D-332). Only read when
    #: the gate has ``exclude_placeholder_photo``
    photo_placeholder: bool = False
    #: none of the listing's classified images shows the product (ranking-v4f, D-545; photo_content). Only read when
    #: the gate has ``exclude_non_product_photo``
    photo_not_product: bool = False

    @property
    def eligible(self) -> bool:
        return bool(self.is_active) and self.listing_kind in ELIGIBLE_LISTING_KINDS and self.supplier_id is not None


@dataclass(frozen=True)
class PricePeers:
    """Cost of the products of the same type (ranking-v4, D-502): title neighbours from other supplier identities.

    Only a summary is kept (no list of peers). ``position`` = (peers cheaper + ½ peers at the same cost) / peers:
    0 = cheaper than every peer, 1 = dearer than every peer."""

    n: int
    median: float | None = None
    p25: float | None = None
    p75: float | None = None
    n_lower: int = 0
    n_equal: int = 0
    own_cost: float | None = None

    @property
    def position(self) -> float | None:
        if not self.n or self.own_cost is None:
            return None
        return (self.n_lower + 0.5 * self.n_equal) / self.n

    @property
    def ratio(self) -> float | None:
        """Own cost / median cost of the peers."""
        if self.own_cost is None or not self.median:
            return None
        return self.own_cost / self.median


NO_PEERS = PricePeers(n=0)


def _quantile(sorted_xs: Sequence[float], q: float) -> float:
    """Linear-interpolation quantile (PostgreSQL ``percentile_cont``) of a sorted non-empty sequence."""
    pos = q * (len(sorted_xs) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_xs) - 1)
    return float(sorted_xs[lo] + (sorted_xs[hi] - sorted_xs[lo]) * (pos - lo))


def price_peers(own_cost: float | None, peer_costs: Iterable[float]) -> PricePeers:
    """:class:`PricePeers` of a cluster from its own cost and the costs of its peers (pure)."""
    xs = sorted(float(c) for c in peer_costs)
    if not xs:
        return PricePeers(n=0, own_cost=own_cost)
    lower = equal = 0
    if own_cost is not None:
        lower = sum(1 for c in xs if c < own_cost)
        equal = sum(1 for c in xs if c == own_cost)
    return PricePeers(n=len(xs), median=_quantile(xs, 0.5), p25=_quantile(xs, 0.25), p75=_quantile(xs, 0.75),
                      n_lower=lower, n_equal=equal, own_cost=own_cost)


@dataclass
class ValueFeatures:
    cluster_id: int
    canonical_title: str | None
    representative_product_id: int | None
    listings: list[Listing] = field(default_factory=list)
    representative_kind: str | None = None
    representative_title_core: str | None = None
    has_concept: bool | None = None  # product_concepts row for the representative (None = table absent)
    concept_sellable: bool | None = None  # product_concepts.es_producto_vendible

    # derived (``finalize``)
    n_listings: int = 0
    sale_price: float | None = None
    suggested_price: float | None = None
    margin_rel: float | None = None
    margin_abs: float | None = None  # raw: median(suggested − sale)
    margin_bounded: float | None = None  # median(min(suggested, markup_cap·sale) − sale)
    markup: float | None = None  # median suggested / sale
    stock_total: float = 0.0
    product_types: tuple = ()
    max_variations: int = 0
    max_photos: int = 0
    any_verified: bool = False
    plans: tuple = ()
    photo_status: str = PHOTO_NONE
    image_url: str | None = None
    image_product_id: int | None = None
    title_tokens: list = field(default_factory=list)
    n_photo_placeholders: int = 0  # listings (of ``base``) whose main photo is a placeholder (D-332)
    #: listings (of ``base``) without a real photo of the product (ranking-v4f); None = the gate does not look
    n_photo_not_product: int | None = None
    min_product_id: int | None = None
    n_accounts: int = 0  # distinct supplier_id of the sellable listings
    n_identities: int = 0  # distinct supplier identities (= accounts without supplier_groups)
    representative: "Listing | None" = None  # the representative listing if sellable, else the oldest sellable one
    # ranking-v4 only (D-472 (a)); None = not loaded (every other ranking)
    peers: "PricePeers | None" = None
    demand_rotation: float | None = None  # private-inventory rotation of the cluster (H-414)
    demand_users: int | None = None

    @property
    def eligible_listings(self) -> list[Listing]:
        return [x for x in self.listings if x.eligible]

    def finalize(self, cfg: Mapping | None = None, price_min_cop: float = 1000.0,
                 margin_max_plausible: float = 0.90) -> "ValueFeatures":
        """Compute the cluster-level values from the listings (sellable ones; all of them if none is sellable)."""
        order = (cfg or RANKINGS[RANKING_V2])["order"]
        cap = float(order["markup_cap"])
        base = self.eligible_listings or self.listings
        self.n_listings = len(self.eligible_listings)
        sales = [x.sale_price for x in base if x.sale_price and x.sale_price >= price_min_cop]
        suggs = [x.suggested_price for x in base if x.suggested_price and x.suggested_price >= price_min_cop]
        self.sale_price = float(statistics.median(sales)) if sales else None
        self.suggested_price = float(statistics.median(suggs)) if suggs else None
        self.margin_rel = st.margin_est(((x.sale_price, x.suggested_price) for x in base),
                                        min_price=price_min_cop, max_margin=margin_max_plausible)
        raw, bounded, ratio = [], [], []
        for x in base:
            s, g = x.sale_price, x.suggested_price
            if not s or not g or s < price_min_cop or g < price_min_cop:
                continue
            raw.append(max(0.0, g - s))
            bounded.append(max(0.0, min(g, cap * s) - s))
            ratio.append(g / s)
        self.margin_abs = float(statistics.median(raw)) if raw else None
        self.margin_bounded = float(statistics.median(bounded)) if bounded else None
        self.markup = float(statistics.median(ratio)) if ratio else None
        self.stock_total = float(sum(max(0.0, x.stock) for x in base))
        self.product_types = tuple(sorted({x.product_type or "?" for x in base}))
        self.max_variations = max((x.n_variations for x in base), default=0)
        self.max_photos = max((x.n_photos for x in base), default=0)
        self.any_verified = any(x.supplier_verified for x in base)
        self.plans = tuple(sorted({x.supplier_plan or "?" for x in base}))
        # photo: the representative first, then the others in product order. ranking-v2m (D-332): a placeholder main
        # photo is not a photo; if every listing with a URL has one, the status is ``placeholder``
        ordered = sorted(base, key=lambda x: (x.product_id != self.representative_product_id, x.product_id))
        gate = (cfg or RANKINGS[RANKING_V2]).get("gate") or {}
        skip_placeholder = bool(gate.get("exclude_placeholder_photo"))
        # ranking-v4f (D-545): a listing none of whose classified images shows the product has no photo either
        skip_not_product = bool(gate.get("exclude_non_product_photo"))
        self.n_photo_placeholders = sum(1 for x in base if x.photo_placeholder)
        self.n_photo_not_product = sum(1 for x in base if x.photo_not_product) if skip_not_product else None
        all_with_url = [x for x in ordered if x.image_url]
        with_url = [x for x in all_with_url if not (skip_placeholder and x.photo_placeholder)
                    and not (skip_not_product and x.photo_not_product)]
        if any(x.photo_ok for x in with_url):
            self.photo_status = PHOTO_OK
        elif with_url and all(x.photo_failed for x in with_url):
            self.photo_status = PHOTO_BROKEN
        elif with_url:
            self.photo_status = PHOTO_UNCHECKED
        elif all_with_url and skip_not_product and any(x.photo_not_product for x in all_with_url):
            self.photo_status = PHOTO_NOT_PRODUCT
        elif all_with_url:
            self.photo_status = PHOTO_PLACEHOLDER
        else:
            self.photo_status = PHOTO_NONE
        best = next((x for x in with_url if x.photo_ok), None) or next(
            (x for x in with_url if not x.photo_failed), None)
        self.image_url = best.image_url if best else None
        self.image_product_id = best.product_id if best else None
        self.title_tokens = informative_tokens(self.representative_title_core or self.canonical_title)
        if len(self.title_tokens) < len(informative_tokens(self.canonical_title)):
            # title_core drops colour/size/quantity words; the canonical title may keep a real word it dropped
            self.title_tokens = informative_tokens(self.canonical_title)
        self.min_product_id = min((x.product_id for x in base), default=None)
        sellable = self.eligible_listings
        self.n_accounts = len({x.supplier_id for x in sellable})
        self.n_identities = len({x.supplier_id if x.identity is None else x.identity for x in sellable})
        self.representative = next((x for x in ordered if x.product_id == self.representative_product_id), None) or (
            ordered[0] if ordered else None)
        return self


# ── gate ─────────────────────────────────────────────────────────────────────
def value_gate(f: ValueFeatures, cfg: Mapping) -> list[str]:
    """Reasons (``GATE_REASONS`` order) that exclude ``f`` from the deliverable list; ``[]`` = passes."""
    g = cfg["gate"]
    out: list[str] = []
    kinds = set(g["listing_kinds"])
    if not f.eligible_listings or (f.representative_kind is not None and f.representative_kind not in kinds):
        out.append(REASON_KIND)
    # ranking-v3 (D-393, D-404) turns this rule off (``sale_price_min_cop`` None): a low supplier price alone no
    # longer excludes a candidate, so REASON_PRICE never fires (not even when the sale price itself is unknown).
    price_min = g.get("sale_price_min_cop")
    if price_min is not None and (f.sale_price is None or f.sale_price < float(price_min)):
        out.append(REASON_PRICE)
    # ranking-v4 (D-472 (a)) turns the relative-margin rule off (``margin_rel_min`` None): no rule reads the
    # suggested price, so neither margen_bajo nor margen_desconocido fires
    margin_rel_min = g.get("margin_rel_min")
    if margin_rel_min is not None:
        if f.margin_rel is None:
            out.append(REASON_MARGIN_UNKNOWN)
        elif f.margin_rel < float(margin_rel_min):
            out.append(REASON_MARGIN)
    # ranking-v3 (D-393, D-404, D-405): absolute margin floor, "not a trinket". Independent of margin_rel: a
    # candidate can have margin_rel unknown/low and still be checked here, or pass margin_rel and fail here.
    margin_abs_min = g.get("margin_abs_min_cop")
    if margin_abs_min is not None and f.margin_abs is not None and f.margin_abs < float(margin_abs_min):
        out.append(REASON_MARGIN_ABS)
    if g.get("cost"):  # ranking-v4 (D-501)
        out.extend(cost_gate(f.sale_price, f.peers, g["cost"], f.demand_rotation))
    if g.get("require_stock") and f.stock_total <= 0:
        out.append(REASON_STOCK)
    if len(f.title_tokens) <= int(g["generic_title_max_tokens"]):
        out.append(REASON_GENERIC)
    if g.get("require_photo") and f.photo_status in (PHOTO_NONE, PHOTO_BROKEN, PHOTO_PLACEHOLDER, PHOTO_NOT_PRODUCT):
        out.append(REASON_PHOTO)
    return out


def comparable(cost: float | None, peers: PricePeers | None, min_peers: int, min_ratio: float) -> bool:
    """The peers describe the cluster's type: ≥ ``min_peers`` of them and a cost ≥ ``min_ratio`` × their median."""
    return (cost is not None and peers is not None and peers.n >= int(min_peers) and bool(peers.median)
            and cost >= float(min_ratio) * peers.median - 1e-9)


def cost_gate(cost: float | None, peers: PricePeers | None, c: Mapping,
              rotation: float | None = None) -> list[str]:
    """ranking-v4 cost rules (pure; D-501). ``cost`` = median supplier price of the sellable listings (``None`` =
    no listing at ≥ ``min_known_cop``); ``peers`` = :class:`PricePeers` (``None`` = not loaded, same as no peers);
    ``rotation`` = private-inventory rotation of the cluster (H-414; ``None`` = unknown, no waiver).

    * ``costo_desconocido``: no cost (nothing else is checked).
    * ``costo_alto``: cost > ``max_cop``.
    * ``baratija``: cost + ``cod_cost_cop`` > ``max_markup`` × reference cost (the peers' median when
      :func:`comparable`, else the own cost), unless rotation ≥ ``demand_exempt_rotation``.
    * ``caro_para_su_tipo``: ≥ ``min_peers_overpriced`` peers and cost ≥ ``overpriced_ratio`` × their median.
    """
    if cost is None or cost < float(c.get("min_known_cop") or 0.0):
        return [REASON_COST_UNKNOWN]
    out: list[str] = []
    if c.get("max_cop") is not None and cost > float(c["max_cop"]):
        out.append(REASON_COST_HIGH)
    if c.get("cod_cost_cop") is not None and c.get("max_markup") is not None:
        ref = peers.median if comparable(cost, peers, c.get("min_peers", MIN_PEERS_POSITION),
                                         c.get("comparable_min_ratio", 0.0)) else cost
        exempt = (c.get("demand_exempt_rotation") is not None and rotation is not None
                  and rotation >= float(c["demand_exempt_rotation"]))
        if cost + float(c["cod_cost_cop"]) > float(c["max_markup"]) * ref + 1e-9 and not exempt:
            out.append(REASON_TRINKET)
    n = peers.n if peers is not None else 0
    ratio = c.get("overpriced_ratio")
    if (ratio is not None and n >= int(c.get("min_peers_overpriced", 10)) and peers.median
            and cost >= float(ratio) * peers.median - 1e-9):
        out.append(REASON_OVERPRICED)
    return out


# ── order ────────────────────────────────────────────────────────────────────
def lfdr_band(p_low: float | None, edges: Sequence[float]) -> int:
    """``len(edges)`` for the safest band (lfdr ≤ edges[0]) … 1 for the last; 0 beyond the last edge / unknown."""
    if p_low is None:
        return 0
    lfdr = 1.0 - float(p_low)
    for i, e in enumerate(edges):
        if lfdr <= float(e) + 1e-12:
            return len(edges) - i
    return 0


def margin_bucket(margin: float | None, edges: Sequence[float]) -> int:
    """Number of edges the bounded margin reaches (0 below the first edge, ``len(edges)`` at the cap)."""
    if margin is None:
        return 0
    return sum(1 for e in edges if margin >= float(e))


def established_signals(f: ValueFeatures, order: Mapping) -> dict[str, bool]:
    out = {
        "variable": "VARIABLE" in f.product_types and f.max_variations >= int(order["min_variations"]),
        "verified_supplier": bool(f.any_verified),
        "photos": f.max_photos >= int(order["min_photos"]),
        "stock": f.stock_total >= float(order["min_stock_units"]),
    }
    if order.get("demand_min_rotation") is not None:  # ranking-v4 (D-503): a fifth signal, demand
        out["demand"] = (f.demand_rotation or 0.0) >= float(order["demand_min_rotation"])
    return out


def position_bucket(position: float, edges: Sequence[float]) -> int:
    """``len(edges) + 1`` (cheapest: position < edges[0]) … 1 (position ≥ edges[-1])."""
    return len(edges) + 1 - sum(1 for e in edges if position >= float(e) - 1e-12)


def _order_key_position(p_low: float | None, f: ValueFeatures, order: Mapping) -> tuple[float, dict]:
    """ranking-v4 (D-502): ``band + position_bucket/10 + established/100 + position_fraction/10⁴``."""
    band = lfdr_band(p_low, order["lfdr_edges"])
    peers = f.peers
    known = comparable(f.sale_price, peers, order["min_peers"], order.get("comparable_min_ratio", 0.0)) and (
        peers.position is not None)
    pos = peers.position if known else float(order["unknown_position"])
    bucket = position_bucket(pos, order["position_edges"])
    signals = established_signals(f, order)
    n_est = sum(signals.values())
    frac = min(max(1.0 - pos, 0.0), 0.999999)  # cheaper = larger; stays below the next established step
    score = band + bucket / 10.0 + n_est / 100.0 + frac / 10**4
    parts = {
        "formula": "band + position_bucket/10 + established/100 + position_fraction/10^4",
        "value": "price_position",
        "band": band, "lfdr": None if p_low is None else round(1.0 - float(p_low), 6),
        "price_position": round(pos, 6) if known else None, "position_known": known,
        "position_note": None if known else (
            "pocos parecidos" if peers is None or peers.n < int(order["min_peers"]) or not peers.median
            else "no comparable: cuesta menos de la mitad que sus parecidos"),
        "n_peers": 0 if peers is None else peers.n,
        "peer_cost_median": None if peers is None or peers.median is None else round(peers.median, 2),
        "price_ratio": None if peers is None or peers.ratio is None else round(peers.ratio, 4),
        "position_bucket": bucket, "position_fraction": round(frac, 6),
        # generic names the explorer reads (value_score), whatever the value term is
        "value_bucket": bucket, "value_fraction": round(frac, 6),
        "established": n_est, "signals": signals,
    }
    return round(score, 9), parts


def order_key(p_low: float | None, f: ValueFeatures, cfg: Mapping) -> tuple[float, dict]:
    """(``winner_score_v2``, parts) — see the module docstring."""
    order = cfg["order"]
    if order.get("value") == "price_position":
        return _order_key_position(p_low, f, order)
    edges = [float(e) for e in order["margin_edges_cop"]]
    band = lfdr_band(p_low, order["lfdr_edges"])
    bucket = margin_bucket(f.margin_bounded, edges)
    signals = established_signals(f, order)
    n_est = sum(signals.values())
    cap = edges[-1]
    frac = 0.0 if f.margin_bounded is None else min(max(f.margin_bounded, 0.0), cap) / cap
    frac = min(frac, 0.999999)  # stays below the next established step
    score = band + bucket / 10.0 + n_est / 100.0 + frac / 10**4
    parts = {
        "formula": "band + margin_bucket/10 + established/100 + margin_fraction/10^4",
        "band": band, "lfdr": None if p_low is None else round(1.0 - float(p_low), 6),
        "margin_bounded": None if f.margin_bounded is None else round(f.margin_bounded, 2),
        "margin_bucket": bucket, "margin_fraction": round(frac, 6),
        "established": n_est, "signals": signals,
    }
    return round(score, 9), parts


# ── build-level ranking (pure) ───────────────────────────────────────────────
@dataclass(frozen=True)
class RankInput:
    cluster_id: int
    is_candidate: bool
    p_low: float | None


@dataclass
class RankRow:
    cluster_id: int
    is_deliverable: bool
    winner_score_v2: float | None
    rank_v2: int | None
    breakdown: dict


def rank_build(inputs: Iterable[RankInput], features: Mapping[int, ValueFeatures], cfg: Mapping,
              demand: Mapping[int, "te.PrivateInventory"] | None = None) -> list[RankRow]:  # noqa: F821 (te: tester_export)
    """Gate + order for every input row.

    Non-candidates: ``is_deliverable = False`` and no score. Candidates: gate, ``winner_score_v2`` for all of them
    (so an excluded candidate can still be inspected) and ``rank_v2`` = 1…M over the deliverable ones by
    (−score, −p_low, oldest product_id, cluster_id) — except ``ranking-v3`` (D-468, H-500…H-504) and ``ranking-v4``,
    which break ties by (−score, −demand_rotation, −demand_users, −p_low, oldest product_id, cluster_id) instead:
    ``demand`` (per cluster, ``load_demand_features`` / ``tester_export.PrivateInventory``) is only read for those two
    versions (ranking-v4 falls back to ``ValueFeatures.demand_rotation`` / ``demand_users`` when ``demand`` is not
    passed). Every other version ignores ``demand`` even if it is passed, so their order
    stays byte-for-byte what it was before D-468 (regression,
    ``test_rank_build_ranks_only_deliverable_candidates_with_tie_breaks``).
    """
    # ranking-v4 (and ranking-v4f, which only adds a photo rule) keep the D-468 tie-break
    use_demand = cfg["version"] in (RANKING_V3, RANKING_V4, RANKING_V4F)
    rows: list[RankRow] = []
    ranked: list[tuple] = []
    for inp in inputs:
        if not inp.is_candidate:
            rows.append(RankRow(inp.cluster_id, False, None, None,
                                {"version": cfg["version"], "candidate": False}))
            continue
        f = features.get(inp.cluster_id)
        if f is None:  # no members loaded: nothing to deliver
            rows.append(RankRow(inp.cluster_id, False, None, None,
                                {"version": cfg["version"], "candidate": True,
                                 "gate": {"passed": False, "failed": [REASON_KIND]}}))
            continue
        failed = value_gate(f, cfg)
        score, parts = order_key(inp.p_low, f, cfg)
        row = RankRow(inp.cluster_id, not failed, score, None, {
            "version": cfg["version"], "candidate": True,
            "gate": {"passed": not failed, "failed": failed, "values": gate_values(f)},
            "order": parts,
        })
        rows.append(row)
        if not failed:
            rotation, n_users = 0.0, 0
            if use_demand:
                inv = (demand or {}).get(inp.cluster_id)
                if inv is not None:
                    rotation, n_users = float(inv.rotation), int(inv.n_users)
                elif f.demand_rotation is not None:  # ranking-v4: loaded with the features (attach_price_value)
                    rotation, n_users = float(f.demand_rotation), int(f.demand_users or 0)
            ranked.append((-score, -rotation, -n_users, -(inp.p_low or 0.0), f.min_product_id or 0,
                          inp.cluster_id, row))
    ranked.sort(key=lambda t: t[:6])
    prev_score = None
    for i, (_neg, neg_rot, neg_users, neg_p, pid, _cid, row) in enumerate(ranked, 1):
        row.rank_v2 = i
        if prev_score is not None and row.winner_score_v2 == prev_score:
            if use_demand:
                row.breakdown["order"]["tie_break"] = {
                    "by": "demand_rotation desc, demand_users desc, p_low desc, product_id asc",
                    "demand_rotation": round(-neg_rot, 2), "demand_users": -neg_users,
                    "p_low": round(-neg_p, 6), "product_id": pid,
                }
            else:
                row.breakdown["order"]["tie_break"] = {"by": "p_low desc, product_id asc",
                                                       "p_low": round(-neg_p, 6), "product_id": pid}
        prev_score = row.winner_score_v2
    return rows


def gate_values(f: ValueFeatures) -> dict:
    """The values the gate looked at (for ``ranking_breakdown`` and the reports)."""
    return {
        "sale_price": None if f.sale_price is None else round(f.sale_price, 2),
        "suggested_price": None if f.suggested_price is None else round(f.suggested_price, 2),
        "margin_rel": None if f.margin_rel is None else round(f.margin_rel, 4),
        "margin_abs": None if f.margin_abs is None else round(f.margin_abs, 2),
        "markup": None if f.markup is None else round(f.markup, 3),
        "stock_total": f.stock_total,
        "title_tokens": f.title_tokens,
        "photo_status": f.photo_status,
        "photo_placeholders": f.n_photo_placeholders,
        # ranking-v4f only (the key is absent otherwise, so the other versions' values stay byte-for-byte the same)
        **({} if f.n_photo_not_product is None else {"photo_not_product": f.n_photo_not_product}),
        "image_url": f.image_url,
        "representative_kind": f.representative_kind,
        "product_types": list(f.product_types),
        "max_variations": f.max_variations,
        "max_photos": f.max_photos,
        "supplier_verified": f.any_verified,
        "n_listings": f.n_listings,
        **_peer_values(f),
    }


def _peer_values(f: ValueFeatures) -> dict:
    """ranking-v4 only (``f.peers`` loaded): the price position the cost gate and the order looked at. Nothing for
    the other rankings, so their ``gate.values`` stay byte-for-byte what they were. ``price_position`` is left out
    when the peers are not :func:`comparable` (fewer than ``MIN_PEERS_POSITION`` or a cost under half their median;
    the API filters on the JSON key: a JSON null would compare as a number)."""
    p = f.peers
    if p is None:
        return {}
    out = {"n_peers": p.n,
           "peer_cost_median": None if p.median is None else round(p.median, 2),
           "peer_cost_p25": None if p.p25 is None else round(p.p25, 2),
           "peer_cost_p75": None if p.p75 is None else round(p.p75, 2),
           "price_ratio": None if p.ratio is None else round(p.ratio, 4),
           "demand_rotation": f.demand_rotation, "demand_users": f.demand_users}
    cmp = RANKINGS[RANKING_V4]["gate"]["cost"]["comparable_min_ratio"]
    out["comparable"] = comparable(f.sale_price, p, MIN_PEERS_POSITION, cmp)
    if p.position is not None and out["comparable"]:
        out["price_position"] = round(p.position, 6)
    return out


# ── SQL ──────────────────────────────────────────────────────────────────────
def _table_exists(name: str) -> bool:
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", [name])
        return bool(cur.fetchone()[0])


def _rows(sql: str, params: list | None = None) -> list[tuple]:
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def _iter_rows(sql: str, params: list | None = None, size: int = 20000):
    """Rows of ``sql`` in batches of ``size`` Python tuples (not one list of every row: the ranking-v4 peers of a
    2,000-cluster chunk are ~300k rows)."""
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        while True:
            batch = cur.fetchmany(size)
            if not batch:
                return
            yield from batch


def _f(x) -> float | None:
    return None if x is None else float(x)


_STOCK_SQL = r"""
    (SELECT COALESCE(SUM(CASE WHEN (w->>'stock') ~ '^-?[0-9]+(\.[0-9]+)?$' THEN (w->>'stock')::numeric ELSE 0 END), 0)
       FROM jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'warehouse_product') = 'array'
                                      THEN p.raw_data->'warehouse_product' ELSE '[]'::jsonb END) w)
  + (SELECT COALESCE(SUM(CASE WHEN (v->>'stock') ~ '^-?[0-9]+(\.[0-9]+)?$' THEN (v->>'stock')::numeric ELSE 0 END), 0)
       FROM jsonb_array_elements(CASE WHEN jsonb_typeof(p.raw_data->'variations') = 'array'
                                      THEN p.raw_data->'variations' ELSE '[]'::jsonb END) v)
"""


def _main_url(url_image_s3: str | None, gallery) -> str | None:
    raw = (url_image_s3 or "").strip()
    if not raw and isinstance(gallery, list):
        for g in gallery:
            if isinstance(g, dict) and (g.get("urlS3") or g.get("url")):
                raw = str(g.get("urlS3") or g.get("url")).strip()
                break
    return resolve_image_url(raw) if raw else None


def load_value_features(build: str, cluster_ids: Sequence[int] | None = None, cfg: Mapping | None = None,
                        *, price_min_cop: float = 1000.0, margin_max_plausible: float = 0.90,
                        identity_version: str | None = "auto") -> dict[int, ValueFeatures]:
    """``{cluster_id: ValueFeatures}`` for the PRODUCT clusters of ``build`` (only ``cluster_ids`` if given).

    Read-only. Stock = ``warehouse_product[].stock`` + ``variations[].stock`` of ``raw_data`` (the rule of the v1
    score); photos = ``product_images`` rows; photo validity from ``product_embeddings`` and ``image_hashes``;
    identities from ``supplier_groups`` (``identity_version`` as in ``supplier_identity.resolve_version``; only to
    report accounts vs identities, the gate and the order do not use them).
    """
    cfg = cfg or RANKINGS[RANKING_V2]
    group_of = si.load_group_map(si.resolve_version(identity_version))
    where_ids, params = "", [build]
    if cluster_ids is not None:
        where_ids = "AND c.cluster_id = ANY(%s)"
        params.append(list(cluster_ids))
    feats: dict[int, ValueFeatures] = {}
    has_pc = _table_exists("product_concepts")
    concept_sql = ("LEFT JOIN product_concepts pc ON pc.product_id = c.representative_product_id" if has_pc else "")
    concept_cols = ("pc.product_id IS NOT NULL, pc.es_producto_vendible" if has_pc else "NULL, NULL")
    for cid, title, rep, kind, core, has_c, sellable in _rows(
        f"""SELECT c.cluster_id, c.canonical_title, c.representative_product_id, rp.listing_kind, rp.title_core,
                   {concept_cols}
            FROM clusters_v2 c LEFT JOIN products rp ON rp.product_id = c.representative_product_id
            {concept_sql}
            WHERE c.build_version = %s AND c.level = 'PRODUCT' {where_ids}""",
        params,
    ):
        feats[int(cid)] = ValueFeatures(
            cluster_id=int(cid), canonical_title=title,
            representative_product_id=None if rep is None else int(rep), representative_kind=kind,
            representative_title_core=core, has_concept=None if not has_pc else bool(has_c),
            concept_sellable=None if sellable is None else bool(sellable))
    has_pe = _table_exists("product_embeddings")
    has_ih = _table_exists("image_hashes")
    visual = ("EXISTS (SELECT 1 FROM product_embeddings e WHERE e.product_id = p.product_id "
              "AND e.embedding_visual IS NOT NULL)" if has_pe else "FALSE")
    hashes = ("LEFT JOIN (SELECT product_id, COUNT(*) FILTER (WHERE status = 'OK') AS ok, "
              "COUNT(*) FILTER (WHERE status <> 'OK') AS bad FROM image_hashes GROUP BY product_id) h "
              "ON h.product_id = p.product_id" if has_ih else "")
    hash_cols = "COALESCE(h.ok, 0), COALESCE(h.bad, 0)" if has_ih else "0, 0"
    # a photo that downloaded today (hash OK), the main one first: shown instead of a main URL that may be gone
    ok_url = ("(SELECT i.url FROM product_images i JOIN image_hashes hh ON hh.image_id = i.id "
              "WHERE i.product_id = p.product_id AND hh.status = 'OK' ORDER BY i.is_main DESC, i.position LIMIT 1)"
              if has_ih else "NULL")
    rows = _rows(
        f"""SELECT m.cluster_id, p.product_id, p.supplier_id, p.is_active, p.listing_kind, p.sale_price,
                   p.suggested_price, p.product_type,
                   CASE WHEN jsonb_typeof(p.raw_data->'variations') = 'array'
                        THEN jsonb_array_length(p.raw_data->'variations') ELSE 0 END,
                   {_STOCK_SQL},
                   COALESCE(pi.n, 0), p.url_image_s3, p.raw_data->'gallery', {visual}, {hash_cols},
                   COALESCE(s.user_verified, FALSE), s.plan_name, p.title, p.hygiene_version, {ok_url}
            FROM cluster_membership_v2 m
            JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
            JOIN products p ON p.product_id = m.product_id
            LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
            LEFT JOIN (SELECT product_id, COUNT(*) AS n FROM product_images GROUP BY product_id) pi
                   ON pi.product_id = p.product_id
            {hashes}
            WHERE c.build_version = %s AND c.level = 'PRODUCT' AND m.level = 'PRODUCT' {where_ids}
            ORDER BY m.cluster_id, p.product_id""",
        params,
    )
    for (cid, pid, sup, active, kind, sale, sugg, ptype, nvar, stock, nimg, url, gallery, vis, h_ok, h_bad,
         verified, plan, ptitle, hyg, good_url) in rows:
        f = feats.get(int(cid))
        if f is None:
            continue
        image = resolve_image_url(good_url) if good_url else _main_url(url, gallery)
        f.listings.append(Listing(
            product_id=int(pid), supplier_id=None if sup is None else int(sup), is_active=bool(active),
            listing_kind=kind, sale_price=_f(sale), suggested_price=_f(sugg), product_type=ptype,
            n_variations=int(nvar or 0), stock=float(stock or 0), n_photos=max(int(nimg or 0), 1 if image else 0),
            # today's downloads (image_hashes) outrank an old visual embedding: 2 of the first 100 deliverables of
            # cv2.3 had an embedding but http_403 on every image (H-266)
            image_url=image, photo_ok=int(h_ok or 0) > 0 or (bool(vis) and int(h_bad or 0) == 0),
            photo_failed=int(h_ok or 0) == 0 and int(h_bad or 0) > 0,
            supplier_verified=bool(verified), supplier_plan=plan, title=ptitle,
            identity=si.identity_of(group_of, sup), hygiene_version=hyg))
    if (cfg.get("gate") or {}).get("exclude_placeholder_photo"):
        # ranking-v2m (D-332): the H-150/H-152 detection of the review queue, over the listings of these clusters
        from saturation_engine.services.image_duplicates import placeholder_main_images

        marked = placeholder_main_images({x.product_id for f in feats.values() for x in f.listings},
                                         small_files=False)  # a file under 3 KB is usually a thumbnail (H-361)
        if marked:
            for f in feats.values():
                f.listings = [dataclasses.replace(x, photo_placeholder=True) if x.product_id in marked else x
                              for x in f.listings]
    if (cfg.get("gate") or {}).get("exclude_non_product_photo"):
        # ranking-v4f (D-545): listings none of whose classified images shows the product (photo_content)
        from saturation_engine.services.photo_content import products_without_real_photo

        no_real = products_without_real_photo({x.product_id for f in feats.values() for x in f.listings},
                                              cfg["gate"].get("photo_detector"))
        if no_real:
            for f in feats.values():
                f.listings = [dataclasses.replace(x, photo_not_product=True) if x.product_id in no_real else x
                              for x in f.listings]
    for f in feats.values():
        f.finalize(cfg, price_min_cop=price_min_cop, margin_max_plausible=margin_max_plausible)
    if (cfg.get("order") or {}).get("value") == "price_position":  # ranking-v4 (D-502, D-503)
        attach_price_value(build, feats, cfg, identity_version=identity_version, price_min_cop=price_min_cop)
    return feats


def load_demand_features(build: str, cluster_ids: Sequence[int] | None = None) -> dict[int, "te.PrivateInventory"]:  # noqa: F821
    """Private-inventory demand hint per cluster (D-468, H-414, H-500…H-504; ``ranking-v3`` tie_break only, §12.9).

    Reuses ``tester_export.summarize_private_inventory`` (rotation = Σ max(last_quantity_separed − stock, 0) per
    entry, distinct Dropi users other than the listing's supplier) instead of duplicating that formula; only the
    join that reaches ``private_product_inventories`` is repeated here (same shape as ``explorer.attach_demand``,
    which computes the same hint for a different cluster set, k ≤ 4). One query for the whole ``build`` (or for
    ``cluster_ids`` of it), never per cluster. Read-only; only counts leave the database.
    """
    from . import tester_export as te

    where_ids, extra = "", []
    if cluster_ids is not None:
        where_ids = "AND m.cluster_id = ANY(%s)"
        extra = [list(cluster_ids)]
    acc: dict[int, "te.PrivateInventory"] = {}
    import json

    for cid, sup, entries in _rows(
        f"""SELECT m.cluster_id, p.supplier_id, p.raw_data->'private_product_inventories'
            FROM cluster_membership_v2 m
            JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
            JOIN products p ON p.product_id = m.product_id
            WHERE c.build_version = %s AND c.level = 'PRODUCT' AND m.level = 'PRODUCT'
              AND p.is_active AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL
              AND jsonb_typeof(p.raw_data->'private_product_inventories') = 'array'
              AND jsonb_array_length(p.raw_data->'private_product_inventories') > 0
              {where_ids}""",
        [build, list(ELIGIBLE_LISTING_KINDS), *extra],
    ):
        cid = int(cid)
        if isinstance(entries, (str, bytes, bytearray)):
            entries = json.loads(entries)
        inv = te.summarize_private_inventory(entries, None if sup is None else int(sup))
        acc[cid] = acc.get(cid, te.EMPTY_PRIVATE) + inv
    return acc


def load_price_peers(build: str, cluster_ids: Sequence[int], *, own_cost: Mapping[int, float | None] | None = None,
                     lanes: Sequence[str] = PEER_LANES, price_min_cop: float = 1000.0,
                     identity_version: str | None = "auto", chunk: int = 1000,
                     group_of: Mapping | None = None) -> dict[int, PricePeers]:
    """Cost of the same-type products of each cluster (ranking-v4, D-502; read-only, ``chunk`` clusters per query).

    Peers of a cluster = the ``candidate_pairs`` neighbours (any build of pairs present: they describe today's
    catalogue) through a lane in ``lanes`` of any of its sellable listings (active, ``ELIGIBLE_LISTING_KINDS``, a
    supplier, cost ≥ ``price_min_cop``) that are sellable too, are not in the cluster and belong to **another**
    supplier identity (``supplier_groups`` of ``identity_version``): what other suppliers charge for products of the
    same type. Each peer product counts once. ``own_cost`` = ``{cluster_id: cost}`` (``ValueFeatures.sale_price``);
    without it, the median cost of the cluster's sellable listings. Clusters without peers get ``n = 0``.
    """
    ids = [int(c) for c in cluster_ids]
    if not ids or not _table_exists("candidate_pairs"):
        return {c: PricePeers(n=0, own_cost=(own_cost or {}).get(c)) for c in ids}
    if group_of is None:
        group_of = si.load_group_map(_peer_identity_version(build, identity_version))
    kinds = list(ELIGIBLE_LISTING_KINDS)
    out: dict[int, PricePeers] = {}
    for i in range(0, len(ids), chunk):
        part = ids[i: i + chunk]
        own_pids: dict[int, set] = {c: set() for c in part}
        own_idents: dict[int, set] = {c: set() for c in part}
        own_costs: dict[int, list] = {c: [] for c in part}
        for cid, pid, sup, cost in _iter_rows(
            """SELECT m.cluster_id, p.product_id, p.supplier_id, p.sale_price::float8
               FROM cluster_membership_v2 m
               JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
               JOIN products p ON p.product_id = m.product_id
               WHERE c.build_version = %s AND m.cluster_id = ANY(%s) AND m.level = 'PRODUCT' AND p.is_active
                 AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL AND p.sale_price >= %s""",
            [build, part, kinds, float(price_min_cop)],
        ):
            cid = int(cid)
            own_pids[cid].add(int(pid))
            own_idents[cid].add(si.identity_of(group_of, int(sup)) or int(sup))
            own_costs[cid].append(float(cost))
        peer_costs: dict[int, dict] = {c: {} for c in part}
        for cid, other, sup, cost in _iter_rows(
            """WITH mem AS (
                   SELECT m.cluster_id, p.product_id
                   FROM cluster_membership_v2 m
                   JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
                   JOIN products p ON p.product_id = m.product_id
                   WHERE c.build_version = %s AND m.cluster_id = ANY(%s) AND m.level = 'PRODUCT' AND p.is_active
                     AND p.listing_kind = ANY(%s) AND p.supplier_id IS NOT NULL AND p.sale_price >= %s
               ), nb AS (
                   SELECT mem.cluster_id, cp.pid_b AS other FROM mem
                   JOIN candidate_pairs cp ON cp.pid_a = mem.product_id WHERE cp.lanes ?| %s
                   UNION
                   SELECT mem.cluster_id, cp.pid_a FROM mem
                   JOIN candidate_pairs cp ON cp.pid_b = mem.product_id WHERE cp.lanes ?| %s
               )
               SELECT nb.cluster_id, q.product_id, q.supplier_id, q.sale_price::float8
               FROM nb JOIN products q ON q.product_id = nb.other
               WHERE q.is_active AND q.listing_kind = ANY(%s) AND q.supplier_id IS NOT NULL
                 AND q.sale_price >= %s""",
            [build, part, kinds, float(price_min_cop), list(lanes), list(lanes), kinds, float(price_min_cop)],
        ):
            cid, other = int(cid), int(other)
            if other in own_pids[cid] or (si.identity_of(group_of, int(sup)) or int(sup)) in own_idents[cid]:
                continue
            peer_costs[cid][other] = float(cost)
        for cid in part:
            if own_cost is not None and cid in own_cost:
                oc = own_cost[cid]
            else:
                oc = float(statistics.median(own_costs[cid])) if own_costs[cid] else None
            out[cid] = price_peers(oc, peer_costs[cid].values())
    return out


def _peer_identity_version(build: str, requested: str | None) -> str | None:
    """Identities that exclude a cluster's own supplier from its peers: ``requested`` unless ``auto``; with ``auto``
    the version the build counted (``clusters_v2.supplier_identity_version``) if ``supplier_groups`` still has it,
    else the default one, else the newest version present (``--replace-version`` keeps only one), else accounts."""
    req = (requested or "auto").strip()
    if req.lower() != "auto":
        return si.resolve_version(req)
    if not si.table_available():
        return None
    tried = [r[0] for r in _rows("SELECT DISTINCT supplier_identity_version FROM clusters_v2 WHERE build_version = %s "
                                 "AND supplier_identity_version IS NOT NULL", [build])]
    for v in [*tried, si.DEFAULT_IDENTITY_VERSION]:
        if v and si.rows_count(v):
            return v
    newest = _rows("SELECT version FROM supplier_groups GROUP BY version ORDER BY max(created_at) DESC LIMIT 1")
    return newest[0][0] if newest else None


def attach_price_value(build: str, feats: Mapping[int, ValueFeatures], cfg: Mapping, *,
                       identity_version: str | None = "auto", price_min_cop: float = 1000.0) -> None:
    """ranking-v4 (D-502, D-503): load the price peers and the private-inventory demand of ``feats`` into each
    :class:`ValueFeatures` (``peers``, ``demand_rotation``, ``demand_users``). Read-only; mutates ``feats``."""
    ids = list(feats)
    if not ids:
        return
    lanes = (cfg.get("order") or {}).get("peer_lanes") or PEER_LANES
    peers = load_price_peers(build, ids, own_cost={c: f.sale_price for c, f in feats.items()}, lanes=lanes,
                             price_min_cop=price_min_cop, identity_version=identity_version)
    demand = load_demand_features(build, ids)
    for cid, f in feats.items():
        f.peers = peers.get(cid, PricePeers(n=0, own_cost=f.sale_price))
        inv = demand.get(cid)
        f.demand_rotation = 0.0 if inv is None else float(inv.rotation)
        f.demand_users = 0 if inv is None else int(inv.n_users)


# ── persistence (only the ranking-v2 columns) ────────────────────────────────
RANKING_FIELDS = ["is_deliverable", "winner_score_v2", "rank_v2", "ranking_version", "ranking_breakdown"]


def persist_ranking(build: str, rows: Sequence[RankRow], version: str, *, batch_size: int = 1000) -> dict:
    """Write ``RANKING_FIELDS`` of the build's ``WinnerV2`` rows; nothing else (not even ``updated_at``)."""
    from saturation_engine.models import WinnerV2

    by_cluster = {r.cluster_id: r for r in rows}
    with transaction.atomic():
        objs = list(WinnerV2.objects.filter(cluster__build_version=build, cluster_id__in=list(by_cluster))
                    .only("id", "cluster_id", *RANKING_FIELDS))
        for w in objs:
            r = by_cluster[w.cluster_id]
            w.is_deliverable = r.is_deliverable
            w.winner_score_v2 = r.winner_score_v2
            w.rank_v2 = r.rank_v2
            w.ranking_version = version
            w.ranking_breakdown = r.breakdown
        WinnerV2.objects.bulk_update(objs, RANKING_FIELDS, batch_size=batch_size)
    return {"updated": len(objs), "deliverable": sum(1 for r in rows if r.is_deliverable),
            "missing_rows": len(by_cluster) - len(objs)}


def clear_ranking(build: str) -> int:
    """NULL the ranking columns of a build (a ranking-v1 rescore invalidates them)."""
    from saturation_engine.models import WinnerV2

    return WinnerV2.objects.filter(build_version=build).exclude(ranking_version=None).update(
        **{f: None for f in RANKING_FIELDS})

