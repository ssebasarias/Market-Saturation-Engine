"""Rows of the winners list for the dropshipper tester (``scripts/export_winners_for_tester.py``, D-235).

Pure helpers (slug, Dropi link, masking) + ``tester_rows`` that joins the persisted ``WinnerV2`` rows of a build with
the value features of ``ranking.load_value_features``. Read-only.

No third-party personal data: only the listing title (runs of ≥ 7 digits — phones, national ids — masked), prices,
counts of suppliers and accounts (never names, phones, cities or descriptions), photo and Dropi link.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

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
CSV_COLUMNS = [
    "n", "cluster_id", "titulo", "foto", "precio_venta", "precio_sugerido", "margen_cop", "margen_pct",
    "margen_acotado_cop", "proveedores_identidades", "cuentas", "p_low", "verificacion", "base_verificacion",
    "pares_claude", "tipo", "variaciones", "stock",
    "fotos", "entregable", "compuerta", "rank_v1", "rank_v2", "product_id", "enlace_dropi", VERDICT_COLUMN,
    COMMENT_COLUMN,
]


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
    verification_basis: str | None = None  # judge / scorer / claude / mixed / none (D-321)
    n_pairs_claude: int | None = None  # external pairs decided by a CLAUDE label

    @property
    def verification_text(self) -> str:
        """``VERIFIED (claude)``: the status with the basis when it is VERIFIED (as the UI badge)."""
        if self.verification_status == "VERIFIED" and self.verification_basis:
            return f"{self.verification_status} ({self.verification_basis})"
        return self.verification_status

    def as_csv(self) -> dict:
        return {
            "n": self.n, "cluster_id": self.cluster_id, "titulo": self.title, "foto": self.image_url or "",
            "precio_venta": _num(self.sale_price), "precio_sugerido": _num(self.suggested_price),
            "margen_cop": _num(self.margin_abs), "margen_pct": _pct(self.margin_rel),
            "margen_acotado_cop": _num(self.margin_bounded),
            "proveedores_identidades": self.n_identities, "cuentas": self.n_accounts,
            "p_low": "" if self.p_low is None else f"{self.p_low:.4f}", "verificacion": self.verification_status,
            "base_verificacion": self.verification_basis or "",
            "pares_claude": "" if self.n_pairs_claude is None else self.n_pairs_claude,
            "tipo": self.product_type, "variaciones": self.n_variations, "stock": _num(self.stock),
            "fotos": self.n_photos, "entregable": {True: "sí", False: "no"}.get(self.is_deliverable, ""),
            "compuerta": ", ".join(self.gate_failed), "rank_v1": self.rank_v1 or "", "rank_v2": self.rank_v2 or "",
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


def tester_rows(winners: Sequence[WinnerInfo], features: Mapping[int, rk.ValueFeatures]) -> list[TesterRow]:
    out: list[TesterRow] = []
    for i, w in enumerate(winners, 1):
        f = features.get(w.cluster_id)
        rep = f.representative if f else None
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
            verification_basis=w.verification_basis, n_pairs_claude=w.n_pairs_claude,
        ))
    return out
