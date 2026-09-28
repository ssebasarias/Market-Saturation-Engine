"""Rows of the winners list for the dropshipper tester (``scripts/export_winners_for_tester.py``, D-235).

Pure helpers (slug, Dropi link, masking) + ``tester_rows`` that joins the persisted ``WinnerV2`` rows of a build with
the value features of ``ranking.load_value_features``. Read-only.

No third-party personal data: only the listing title (runs of ≥ 7 digits — phones, national ids — masked), prices,
counts of suppliers and accounts (never names, phones, cities or descriptions), photo and Dropi link.

``inventario_privado`` (E7, H-281, D-256): entries and units of ``raw_data->'private_product_inventories'`` (stock that
Dropi users other than the supplier hold of the product; semantics inferred, not confirmed with Dropi) of the
representative listing and of the sellable listings of the cluster. Only counts: the users' names never leave the DB.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from saturation_engine.services.image_urls import image_url_candidates

from . import evidence as ev
from . import ranking as rk

DROPI_PRODUCT_URL = "https://app.dropi.co/dashboard/product-details/{pid}/{slug}"
_SLUG_RE = re.compile(r"[^a-z0-9]+")
_LONG_DIGITS_RE = re.compile(r"(?<!\d)\d{7,}(?!\d)")
_EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")


def slugify_title(title: str | None) -> str:
    """Lowercase, no accents (ñ → n), every run of other characters → one hyphen, no leading/trailing hyphen."""
    s = unicodedata.normalize("NFKD", (title or "").lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return _SLUG_RE.sub("-", s).strip("-")


def dropi_url(product_id: int, title: str | None) -> str:
    """Product page on Dropi; the slug drops runs of >= 7 digits and e-mails (see ``mask_personal``)."""
    clean = _LONG_DIGITS_RE.sub(" ", _EMAIL_RE.sub(" ", title or ""))
    return DROPI_PRODUCT_URL.format(pid=int(product_id), slug=slugify_title(clean) or "producto")


def link_url(url: str | None) -> str | None:
    """A resolved image URL as a browser requests it (spaces and other illegal characters encoded, ``%XX`` kept;
    ``image_urls.image_url_candidates``, H-220), so that it survives inside Markdown links and CSV cells."""
    cands = image_url_candidates(url)
    return cands[0] if cands else None


def md_url(url: str | None) -> str | None:
    """``url`` safe inside a Markdown link destination: parentheses percent-encoded (S3/CloudFront decode them)."""
    return None if url is None else url.replace("(", "%28").replace(")", "%29")


def mask_personal(text: str | None) -> str:
    """Title safe to share: e-mails and runs of ≥ 7 digits (phone numbers, national ids) replaced."""
    s = _EMAIL_RE.sub("[correo]", text or "")
    return _LONG_DIGITS_RE.sub("[número]", s)


VERDICT_COLUMN = "veredicto del tester"
COMMENT_COLUMN = "comentario"
PRIVATE_COLUMNS = ["inventario_privado", "inventario_privado_stock", "inventario_privado_usuarios",
                   "inventario_privado_rep", "inventario_privado_rep_stock"]
#: D-474 (ranking-v4): the cost (what the dropshipper pays) and its price position among same-type products lead; the
#: supplier's suggested price and the «ganancia» over it follow, labelled as unverified. D-464 / D-467: the supplier
#: count is what we *observed* in the catalogue we read, and the review column says whether the look-alikes of the
#: cluster were reviewed — neither is a verification that the product has that many suppliers.
CSV_COLUMNS = [
    "n", "cluster_id", "titulo", "foto", "costo", "posicion_precio", "parecidos", "costo_mediana_parecidos",
    "sugerido_no_verificado", "ganancia_sobre_sugerido_cop", "ganancia_sobre_sugerido_pct",
    "ganancia_acotada_cop", "proveedores_observados", "cuentas", "p_low", "revision_parecidos", "base_revision",
    "pares_claude", "tipo", "variaciones", "stock",
    "fotos", *PRIVATE_COLUMNS, "entregable", "compuerta", "ranking", "rank_v1", "rank_v2", "product_id",
    "enlace_dropi", VERDICT_COLUMN, COMMENT_COLUMN,
]

#: ``WinnerV2.verification_status`` in the tester's words (D-464: never «verificado»): whether the look-alikes of the
#: cluster (pending gray pairs) were reviewed, not whether the supplier count is certain.
REVIEW_TEXT = {"VERIFIED": "revisado", "PENDING": "pendiente", "UNVERIFIED": "sin revisar", "REJECTED": "descartado"}


# ── private inventories (E7, H-281) ──────────────────────────────────────────
@dataclass(frozen=True)
class PrivateInventory:
    """``private_product_inventories`` of one listing or of a cluster: entries (one per user and variation), distinct
    users and units (negative stock counts 0). Entries of the listing's own supplier are left out.

    ``rotation`` (saturation explorer, D-425): units that left the private inventories, ``Σ max(last_quantity_separed −
    stock, 0)`` per entry (semantics inferred, not confirmed with Dropi; H-414)."""

    entries: int = 0
    users: frozenset = field(default_factory=frozenset)
    stock: float = 0.0
    rotation: float = 0.0

    @property
    def n_users(self) -> int:
        return len(self.users)

    def __add__(self, other: "PrivateInventory") -> "PrivateInventory":
        return PrivateInventory(self.entries + other.entries, self.users | other.users, self.stock + other.stock,
                                self.rotation + other.rotation)


EMPTY_PRIVATE = PrivateInventory()


def _stock_units(x) -> float:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return 0.0
    return v if v > 0 and v == v else 0.0


def summarize_private_inventory(entries, supplier_id: int | None = None) -> PrivateInventory:
    """Pure: the ``private_product_inventories`` list of one listing -> counts (anything that is not a list = 0)."""
    if not isinstance(entries, list):
        return EMPTY_PRIVATE
    n, users, stock, rotation = 0, set(), 0.0, 0.0
    for e in entries:
        if not isinstance(e, Mapping):
            continue
        uid = e.get("user_id")
        if uid is None and isinstance(e.get("user"), Mapping):
            uid = e["user"].get("id")
        try:
            uid = None if uid is None else int(uid)
        except (TypeError, ValueError):
            uid = None
        if supplier_id is not None and uid == supplier_id:
            continue
        n += 1
        if uid is not None:
            users.add(uid)
        units = _stock_units(e.get("stock"))
        stock += units
        rotation += max(_stock_units(e.get("last_quantity_separed")) - units, 0.0)
    return PrivateInventory(n, frozenset(users), stock, rotation)


def cluster_private_inventory(product_ids: Iterable[int],
                              by_product: Mapping[int, PrivateInventory]) -> PrivateInventory:
    total = EMPTY_PRIVATE
    for pid in product_ids:
        total = total + by_product.get(pid, EMPTY_PRIVATE)
    return total


def load_private_inventory(product_ids: Sequence[int]) -> dict[int, PrivateInventory]:
    """``{product_id: PrivateInventory}`` from ``products.raw_data`` (read-only; only listings that have entries)."""
    import json

    from django.db import connection

    ids = sorted({int(p) for p in product_ids if p is not None})
    out: dict[int, PrivateInventory] = {}
    if not ids:
        return out
    with connection.cursor() as cur:
        cur.execute(
            """SELECT product_id, supplier_id, raw_data->'private_product_inventories'
               FROM products
               WHERE product_id = ANY(%s)
                 AND jsonb_typeof(raw_data->'private_product_inventories') = 'array'
                 AND jsonb_array_length(raw_data->'private_product_inventories') > 0""",
            [ids],
        )
        for pid, sup, entries in cur.fetchall():
            if isinstance(entries, str):
                entries = json.loads(entries)
            inv = summarize_private_inventory(entries, None if sup is None else int(sup))
            if inv.entries:
                out[int(pid)] = inv
    return out


def private_inventory_text(cluster: PrivateInventory, rep: PrivateInventory) -> str:
    """Markdown cell: an em dash, or «entries (users us.) · units u» plus the representative's entries if they differ."""
    if not cluster.entries:
        return "—"
    txt = f"{cluster.entries} ({cluster.n_users} us.) · {cluster.stock:,.0f} u"
    if rep.entries != cluster.entries:
        txt += f" [rep. {rep.entries}]"
    return txt


# ── price position (ranking-v4, D-474 / D-502) ──────────────────────────────
@dataclass(frozen=True)
class PricePosition:
    """Where the cluster's cost sits among its same-type peers (``ranking.load_price_peers``), as ranking-v4 stored it
    in ``WinnerV2.ranking_breakdown``: ``position`` = share of peers cheaper than the cluster (0 = the cheapest), None
    when the peers are too few or not comparable (``note`` says which)."""

    position: float | None = None
    n_peers: int | None = None
    peer_median: float | None = None
    note: str | None = None


def price_position_of(ranking_breakdown) -> PricePosition | None:
    """:class:`PricePosition` from a persisted ``ranking_breakdown`` (``order`` of ranking-v4, else the peer values of
    ``gate.values``); None for rankings that never looked at peers (v1–v3). Pure."""
    if not isinstance(ranking_breakdown, dict):
        return None
    order = ranking_breakdown.get("order") if isinstance(ranking_breakdown.get("order"), dict) else {}
    values = ((ranking_breakdown.get("gate") or {}).get("values") or {}) if isinstance(
        ranking_breakdown.get("gate"), dict) else {}
    src = order if order.get("value") == "price_position" else values
    if "n_peers" not in src:
        return None

    def _f(x):
        try:
            return None if x is None else float(x)
        except (TypeError, ValueError):
            return None

    n = src.get("n_peers")
    return PricePosition(position=_f(src.get("price_position")), n_peers=None if n is None else int(n),
                         peer_median=_f(src.get("peer_cost_median")),
                         note=src.get("position_note") or (None if src.get("price_position") is not None else (
                             "pocos parecidos" if not n or int(n) < rk.MIN_PEERS_POSITION else "no comparable")))


def price_position_text(p: PricePosition | None) -> str:
    """«el 12 % de 34 parecidos cuesta menos · mediana 72,000» (0 % = el más barato de su tipo); «—» without data."""
    if p is None:
        return "—"
    if p.position is None:
        return f"sin posición ({p.note or 'sin parecidos'}; {p.n_peers or 0} parecidos)"
    med = "" if p.peer_median is None else f" · mediana {p.peer_median:,.0f}"
    return f"el {100 * p.position:.0f} % de {p.n_peers} parecidos cuesta menos{med}"


@dataclass
class TesterRow:
    n: int
    cluster_id: int
    title: str
    image_url: str | None
    sale_price: float | None
    suggested_price: float | None
    margin_abs: float | None
    margin_rel: float | None
    margin_bounded: float | None
    n_identities: int
    n_accounts: int
    p_low: float | None
    verification_status: str
    product_type: str
    n_variations: int
    stock: float
    n_photos: int
    is_deliverable: bool | None
    gate_failed: list
    rank_v1: int | None
    rank_v2: int | None
    product_id: int | None
    dropi_link: str | None
    private_cluster: PrivateInventory = EMPTY_PRIVATE
    private_rep: PrivateInventory = EMPTY_PRIVATE
    verification_basis: str | None = None  # judge / scorer / claude / mixed / none (D-321)
    n_pairs_claude: int | None = None  # external pairs decided by a CLAUDE label
    # ranking-v4 (D-474, D-502): price position among same-type peers, from the persisted ranking_breakdown
    price: "PricePosition | None" = None
    ranking_version: str | None = None

    @property
    def verification_text(self) -> str:
        """``VERIFIED (claude)``: the status with the basis when it is VERIFIED (as the UI badge)."""
        if self.verification_status == "VERIFIED" and self.verification_basis:
            return f"{self.verification_status} ({self.verification_basis})"
        return self.verification_status

    @property
    def review_text(self) -> str:
        """``revisado (claude)``: :data:`REVIEW_TEXT` of the status, with the basis when reviewed (D-464)."""
        text = REVIEW_TEXT.get(self.verification_status, self.verification_status.lower())
        if self.verification_status == "VERIFIED" and self.verification_basis:
            return f"{text} ({self.verification_basis})"
        return text

    def as_csv(self) -> dict:
        p = self.price or PricePosition()
        return {
            "n": self.n, "cluster_id": self.cluster_id, "titulo": self.title, "foto": self.image_url or "",
            "costo": _num(self.sale_price),
            "posicion_precio": "" if p.position is None else f"{p.position:.3f}",
            "parecidos": "" if p.n_peers is None else p.n_peers,
            "costo_mediana_parecidos": _num(p.peer_median),
            "sugerido_no_verificado": _num(self.suggested_price),
            "ganancia_sobre_sugerido_cop": _num(self.margin_abs),
            "ganancia_sobre_sugerido_pct": _pct(self.margin_rel),
            "ganancia_acotada_cop": _num(self.margin_bounded),
            "proveedores_observados": self.n_identities, "cuentas": self.n_accounts,
            "p_low": "" if self.p_low is None else f"{self.p_low:.4f}",
            "revision_parecidos": REVIEW_TEXT.get(self.verification_status, self.verification_status.lower()),
            "base_revision": self.verification_basis or "",
            "pares_claude": "" if self.n_pairs_claude is None else self.n_pairs_claude,
            "tipo": self.product_type, "variaciones": self.n_variations, "stock": _num(self.stock),
            "fotos": self.n_photos,
            "inventario_privado": self.private_cluster.entries,
            "inventario_privado_stock": _num(self.private_cluster.stock),
            "inventario_privado_usuarios": self.private_cluster.n_users,
            "inventario_privado_rep": self.private_rep.entries,
            "inventario_privado_rep_stock": _num(self.private_rep.stock),
            "entregable": {True: "sí", False: "no"}.get(self.is_deliverable, ""),
            "compuerta": ", ".join(self.gate_failed), "ranking": self.ranking_version or "",
            "rank_v1": self.rank_v1 or "", "rank_v2": self.rank_v2 or "",
            "product_id": self.product_id or "", "enlace_dropi": self.dropi_link or "",
            VERDICT_COLUMN: "", COMMENT_COLUMN: "",
        }


def _num(x) -> str:
    return "" if x is None else f"{float(x):.0f}"


def _pct(x) -> str:
    return "" if x is None else f"{100 * float(x):.0f}"


@dataclass(frozen=True)
class WinnerInfo:
    cluster_id: int
    p_low: float | None
    verification_status: str
    rank_v1: int | None
    rank_v2: int | None
    is_deliverable: bool | None
    gate_failed: tuple = ()
    verification_basis: str | None = None
    n_pairs_claude: int | None = None
    price: PricePosition | None = None
    ranking_version: str | None = None


def basis_of(breakdown) -> tuple[str | None, int | None]:
    """``(verification_basis, n_pairs_claude)`` of a ``WinnerV2.breakdown``: the stored keys (wv2.4, D-321) or, for
    older rows, the basis derived from the pending counts and no CLAUDE count."""
    if not isinstance(breakdown, dict):
        return None, None
    stored = breakdown.get("verification_basis")
    basis = stored if stored in ev.VERIFICATION_BASES else ev.verification_basis(breakdown.get("pending"))
    n = breakdown.get("n_pairs_claude")
    try:
        n = None if n is None else int(n)
    except (TypeError, ValueError):
        n = None
    return basis, n


def order_winners(winners: Sequence[WinnerInfo], *, deliverable_only: bool) -> list[WinnerInfo]:
    """Deliverable first in ``rank_v2`` order, then (unless ``deliverable_only``) the other candidates by v1 rank.

    A build without ranking-v2 (``rank_v2`` NULL everywhere) falls back to the v1 rank.
    """
    ranked = sorted((w for w in winners if w.rank_v2 is not None), key=lambda w: w.rank_v2)
    if deliverable_only:
        return ranked
    rest = sorted((w for w in winners if w.rank_v2 is None and w.rank_v1 is not None), key=lambda w: w.rank_v1)
    return ranked + rest


def tester_rows(winners: Sequence[WinnerInfo], features: Mapping[int, rk.ValueFeatures],
                private: Mapping[int, PrivateInventory] | None = None) -> list[TesterRow]:
    """``private`` = ``load_private_inventory`` of the listings (None: the private-inventory columns stay at 0)."""
    out: list[TesterRow] = []
    private = private or {}
    for i, w in enumerate(winners, 1):
        f = features.get(w.cluster_id)
        rep = f.representative if f else None
        members = [x.product_id for x in ((f.eligible_listings or f.listings) if f else [])]
        title = mask_personal((f.canonical_title if f else None) or (rep.title if rep else "") or "")
        types = "/".join(t for t in (f.product_types if f else ()) if t != "?") or "?"
        out.append(TesterRow(
            n=i, cluster_id=w.cluster_id, title=title, image_url=link_url(f.image_url) if f else None,
            sale_price=f.sale_price if f else None, suggested_price=f.suggested_price if f else None,
            margin_abs=f.margin_abs if f else None, margin_rel=f.margin_rel if f else None,
            margin_bounded=f.margin_bounded if f else None,
            n_identities=f.n_identities if f else 0, n_accounts=f.n_accounts if f else 0, p_low=w.p_low,
            verification_status=w.verification_status, product_type=types,
            n_variations=f.max_variations if f else 0, stock=f.stock_total if f else 0.0,
            n_photos=f.max_photos if f else 0, is_deliverable=w.is_deliverable, gate_failed=list(w.gate_failed),
            rank_v1=w.rank_v1, rank_v2=w.rank_v2, product_id=rep.product_id if rep else None,
            dropi_link=dropi_url(rep.product_id, rep.title) if rep else None,
            private_cluster=cluster_private_inventory(members, private),
            private_rep=private.get(rep.product_id, EMPTY_PRIVATE) if rep else EMPTY_PRIVATE,
            verification_basis=w.verification_basis, n_pairs_claude=w.n_pairs_claude,
            price=w.price, ranking_version=w.ranking_version,
        ))
    return out
