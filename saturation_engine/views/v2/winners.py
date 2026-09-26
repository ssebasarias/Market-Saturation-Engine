"""GET /api/v2/winners/ — paginated winner cards of the selected build."""

from __future__ import annotations

from django.db.models import F, IntegerField, Q, Value
from django.db.models.fields.json import KeyTextTransform, KeyTransform
from django.db.models.functions import Cast, Coalesce
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine.models import WinnerV2

from .builders import (
    BASIS_CLAUDE,
    BASIS_JUDGE,
    BASIS_MIXED,
    BASIS_NONE,
    BASIS_SCORER,
    VERIFICATION_BASES,
    V2Pagination,
    winner_cards,
)
from .common import (
    TIER_ORDER,
    OptionalTables,
    concept_keys_matching,
    fold,
    resolve_build,
    search_words,
    split_param,
    tier_supplier_range,
)
from .serializers import WINNER_STATUSES, WinnerCardSerializer

#: ``?ordering=`` → ORDER BY. A leading ``-`` flips the default direction.
ORDERINGS = {
    "score": (F("winner_score").desc(nulls_last=True), F("rank").asc(nulls_last=True)),
    "p_low": (F("p_low_saturation").desc(nulls_last=True), F("winner_score").desc(nulls_last=True)),
    "rank": (F("rank").asc(nulls_last=True), F("winner_score").desc(nulls_last=True)),
    "suppliers": (F("n_suppliers").asc(nulls_last=True), F("winner_score").desc(nulls_last=True)),
    "margin": (F("margin_est").desc(nulls_last=True), F("winner_score").desc(nulls_last=True)),
    "price": (F("cluster__price_median").asc(nulls_last=True), F("winner_score").desc(nulls_last=True)),
    # ranking-v2 (D-230): rank among the deliverable candidates; rows without rank_v2 go last
    "rank_v2": (F("rank_v2").asc(nulls_last=True), F("winner_score_v2").desc(nulls_last=True)),
    "score_v2": (F("winner_score_v2").desc(nulls_last=True), F("rank_v2").asc(nulls_last=True)),
}


def _flip(expr):
    return F(expr.expression.name).asc(nulls_last=True) if expr.descending else F(expr.expression.name).desc(nulls_last=True)


def _tier_q(tiers: list[str]) -> Q:
    """Tier stored on the cluster, or derived from ``n_suppliers`` when the column is NULL."""
    q = Q(cluster__competition_tier__in=tiers)
    for t in tiers:
        lo, hi = tier_supplier_range(t)
        rng = Q(cluster__competition_tier__isnull=True)
        if lo is not None:
            rng &= Q(cluster__n_suppliers__gte=lo)
        if hi is not None:
            rng &= Q(cluster__n_suppliers__lte=hi)
        q |= rng
    return q


def _pending_count(key: str):
    """``breakdown.pending.<key>`` as an integer (0 when absent: builds scored before wv2.3)."""
    return Coalesce(Cast(KeyTextTransform(key, KeyTransform("pending", "breakdown")), IntegerField()), Value(0))


def _basis_q(bases: list[str]) -> Q:
    """``?basis=`` as ``builders.verification_basis`` (D-149 (1), D-321): the stored ``breakdown.verification_basis``
    (wv2.4) or, for older rows, the legacy counts (their CLAUDE counts are absent = 0, so never ``claude``)."""
    legacy = {
        BASIS_JUDGE: Q(basis_judged__gt=0, basis_scored=0),
        BASIS_SCORER: Q(basis_judged=0, basis_scored__gt=0),
        BASIS_CLAUDE: Q(pk__in=[]),
        BASIS_MIXED: Q(basis_judged__gt=0, basis_scored__gt=0),
        BASIS_NONE: Q(basis_judged=0, basis_scored=0),
    }
    q = Q(pk__in=[])
    for b in bases:
        q |= Q(basis_stored=b) | (Q(basis_stored__isnull=True) & legacy[b])
    return q


class WinnersV2View(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        params = request.query_params
        ot = OptionalTables()
        build = resolve_build(request)
        errors: dict[str, str] = {}

        qs = WinnerV2.objects.select_related("cluster", "cluster__parent")
        qs = qs.filter(cluster__build_version=build) if build else qs.none()

        statuses = split_param(params.get("status"), upper=True)
        bad = [s for s in statuses if s not in WINNER_STATUSES]
        if bad:
            errors["status"] = f"Valores inválidos {bad}; use {WINNER_STATUSES}."
        elif statuses:
            qs = qs.filter(verification_status__in=statuses)

        tiers = split_param(params.get("tier"), upper=True)
        bad = [t for t in tiers if t not in TIER_ORDER]
        if bad:
            errors["tier"] = f"Valores inválidos {bad}; use {list(TIER_ORDER)}."
        elif tiers:
            qs = qs.filter(_tier_q(tiers))

        dominios = split_param(params.get("dominio"))
        if dominios:
            qs = qs.filter(cluster__dominio_uso__in=dominios)

        q = (params.get("q") or "").strip()
        if q:
            # Every word must match (in any order) the title, the concept key or the
            # representative listing: "astronauta proyector" == "proyector astronauta" (H-154).
            text_q = Q()
            for word in search_words(q):
                folded = fold(word)
                text_q &= (
                    Q(cluster__canonical_title__icontains=word)
                    | Q(cluster__concept_key__icontains=folded)
                    | Q(cluster__representative_product__title_core__icontains=folded)
                    | Q(cluster__representative_product__title__icontains=word)
                )
            keys = concept_keys_matching(ot, q)
            if keys:
                text_q |= Q(cluster__concept_key__in=keys)
            qs = qs.filter(text_q)

        raw_min_p = params.get("min_p")
        if raw_min_p not in (None, ""):
            try:
                min_p = float(raw_min_p)
                if not 0.0 <= min_p <= 1.0:
                    raise ValueError
                qs = qs.filter(p_low_saturation__gte=min_p)
            except ValueError:
                errors["min_p"] = "Debe ser un número entre 0 y 1."

        bases = [b.lower() for b in split_param(params.get("basis"))]
        bad = [b for b in bases if b not in VERIFICATION_BASES]
        if bad:
            errors["basis"] = f"Valores inválidos {bad}; use {list(VERIFICATION_BASES)}."
        elif bases:
            qs = qs.annotate(basis_stored=KeyTextTransform("verification_basis", "breakdown"),
                             basis_judged=_pending_count("gray_judged"),
                             basis_scored=_pending_count("gray_scored")).filter(_basis_q(bases))

        candidate = (params.get("candidate") or "").strip().lower()
        if candidate in ("1", "true", "yes"):
            qs = qs.filter(is_candidate=True)
        elif candidate in ("0", "false", "no"):
            qs = qs.filter(is_candidate=False)

        # ranking-v2 value gate (D-230): 1 = deliverable candidates; 0 = ranked but not deliverable. A build never
        # ranked with ranking-v2 has is_deliverable NULL: ?deliverable=1 returns nothing (meta.ranking says why).
        deliverable = (params.get("deliverable") or "").strip().lower()
        if deliverable in ("1", "true", "yes"):
            qs = qs.filter(is_deliverable=True)
        elif deliverable in ("0", "false", "no"):
            qs = qs.filter(is_deliverable=False)
        elif deliverable:
            errors["deliverable"] = "Use 1 o 0."

        ordering = (params.get("ordering") or "score").strip()
        key = ordering.lstrip("-")
        if key not in ORDERINGS:
            errors["ordering"] = f"Valor inválido '{ordering}'; use {sorted(ORDERINGS)} (prefijo '-' invierte)."
        if errors:
            return Response(errors, status=400)
        order = ORDERINGS[key]
        if ordering.startswith("-"):
            order = (_flip(order[0]), *order[1:])
        qs = qs.order_by(*order, "id")

        ranking = (WinnerV2.objects.filter(build_version=build, ranking_version__isnull=False)
                   .values_list("ranking_version", flat=True).first() if build else None)
        paginator = V2Pagination(meta={"build_version": build, "ordering": ordering, "ranking_version": ranking})
        page = paginator.paginate_queryset(qs, request, view=self)
        data = WinnerCardSerializer(winner_cards(page, ot), many=True).data
        return paginator.get_paginated_response(data)
