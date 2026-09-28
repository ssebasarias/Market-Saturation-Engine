"""GET /api/v2/winners/ — paginated winner cards of the selected build."""

from __future__ import annotations

from django.db.models import Case, Count, F, FloatField, IntegerField, Q, Value, When, Window
from django.db.models.expressions import OrderBy
from django.db.models.fields.json import KeyTextTransform, KeyTransform
from django.db.models.functions import Cast, Coalesce, RowNumber
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine.models import WinnerV2

from .builders import (
    EXPLORER_LFDR_EDGES,
    EXPLORER_M,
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

def _gate_value(key: str):
    """``explorer_breakdown.gate.values.<key>`` as a float (ranking-v4 price position, D-472 (a); NULL if absent)."""
    return Cast(KeyTextTransform(key, KeyTransform("values", KeyTransform("gate", "explorer_breakdown"))),
                FloatField())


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
    # saturation explorer (D-420): value columns; score_m / p_m need ?max_suppliers= (built per request)
    "margin_abs": (F("value_margin_abs").desc(nulls_last=True), F("value_score").desc(nulls_last=True)),
    "margin_pct": (F("value_margin_rel").desc(nulls_last=True), F("value_score").desc(nulls_last=True)),
    "demand": (F("demand_users").desc(nulls_last=True), F("demand_units").desc(nulls_last=True),
               F("value_score").desc(nulls_last=True)),
    # D-472 (a): the cost is the only trusted price; position = share of same-type products from other suppliers
    # that are cheaper (explorer gate ranking-v4; clusters without enough peers go last)
    "cost": (F("value_sale_price").asc(nulls_last=True), F("value_score").desc(nulls_last=True)),
    "position": (_gate_value("price_position").asc(nulls_last=True), F("value_score").desc(nulls_last=True)),
    # competencia del tipo tipo-v1 (D-505): fewer suppliers of the product type first; unmeasured rows last
    "type": (F("type_suppliers").asc(nulls_last=True), F("value_score").desc(nulls_last=True)),
}
#: Orderings that read P(S ≤ m) of the chosen view.
M_ORDERINGS = ("score_m", "p_m", "score_type")
#: ``?type_level=`` values (tipo-v1) and their order in ``score_type``.
TYPE_LEVELS = ("low", "mid", "high")
#: ``?type_kind=`` values (D-473): type group «de catálogo» or «héroe».
TYPE_KINDS = ("catalog", "hero")


def _band_expr(field: str):
    """``ranking.lfdr_band`` in SQL: 5 … 1 for lfdr = 1 − p ≤ 0.01 … 0.20, else 0."""
    n = len(EXPLORER_LFDR_EDGES)
    whens = [When(**{f"{field}__gte": 1.0 - e - 1e-12}, then=Value(n - i)) for i, e in enumerate(EXPLORER_LFDR_EDGES)]
    return Case(*whens, default=Value(0), output_field=IntegerField())


def _m_ordering(key: str, m: int):
    field = f"p_le{m}"
    if key == "p_m":
        return (F(field).desc(nulls_last=True), F("value_score").desc(nulls_last=True))
    if key == "score_type":
        # D-506: inside the same safety band, less type competition first, then the value order of score_m
        return (F("x_band").desc(), F("x_type").asc(), F("value_score").desc(nulls_last=True),
                F(field).desc(nulls_last=True))
    return (F("x_band").desc(), F("value_score").desc(nulls_last=True), F(field).desc(nulls_last=True))


def _type_rank_expr():
    """0 / 1 / 2 for low / mid / high type competition; 1 (as mid) when the type was not determined or measured, so
    ``score_type`` neither promotes nor buries an unknown type (D-506)."""
    return Case(*(When(type_level=lv, then=Value(i)) for i, lv in enumerate(TYPE_LEVELS)), default=Value(1),
                output_field=IntegerField())


def type_counts(qs) -> dict:
    """Rows of ``qs`` per type-competition level (``none`` = type not determined or not measured) and per type-group
    kind (``kind_none`` = not measured), plus the distinct catalogue groups: the counts of the type selectors."""
    agg = qs.aggregate(**{lv: Count("id", filter=Q(type_level=lv)) for lv in TYPE_LEVELS},
                       none=Count("id", filter=Q(type_level__isnull=True)),
                       **{f"kind_{k}": Count("id", filter=Q(type_kind=k)) for k in TYPE_KINDS},
                       kind_none=Count("id", filter=Q(type_kind__isnull=True)),
                       catalog_groups=Count("type_group", filter=Q(type_kind="catalog"), distinct=True))
    return {k: agg[k] for k in (*TYPE_LEVELS, "none", *(f"kind_{k}" for k in TYPE_KINDS), "kind_none",
                                "catalog_groups")}


def _float_param(params, name: str, errors: dict, *, lo: float = 0.0, hi: float | None = None) -> float | None:
    raw = params.get(name)
    if raw in (None, ""):
        return None
    try:
        v = float(raw)
        if v < lo or (hi is not None and v > hi):
            raise ValueError
        return v
    except ValueError:
        errors[name] = f"Debe ser un número ≥ {lo:g}" + (f" y ≤ {hi:g}." if hi is not None else ".")
        return None


def explorer_counts(build: str | None, value_q: Q | None = None) -> dict | None:
    """``{m: {"view", "deliverable"}}`` of the build's explorer views (None when it has no explorer data).

    ``value_q``: the value filters of the request (margin, price, demand, category), so the chips count what the list
    would show with them (only the view and the gate change between chips)."""
    if not build or not WinnerV2.objects.filter(build_version=build, explorer_version__isnull=False).exists():
        return None
    base = WinnerV2.objects.filter(cluster__build_version=build, sat_view_m__isnull=False)
    if value_q is not None:
        base = base.filter(value_q)
    agg = base.aggregate(**{f"v{m}": Count("id", filter=Q(sat_view_m__lte=m)) for m in EXPLORER_M},
                         **{f"d{m}": Count("id", filter=Q(sat_view_m__lte=m, gate_passed=True)) for m in EXPLORER_M})
    return {str(m): {"view": agg[f"v{m}"], "deliverable": agg[f"d{m}"]} for m in EXPLORER_M}


def _flip(expr):
    return OrderBy(expr.expression, descending=not expr.descending, nulls_last=True)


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

        value_q = Q()  # filters the explorer chips count too (explorer_counts)
        dominios = split_param(params.get("dominio"))
        if dominios:
            qs = qs.filter(cluster__dominio_uso__in=dominios)
            value_q &= Q(cluster__dominio_uso__in=dominios)

        # D-472 (b): categoría de Dropi limpia del clúster (cluster.category_primary), no la
        # taxonomía LLM de concept-v2 (dominio_uso, arriba). Varios valores separados por coma
        # («Salud y Bienestar,Belleza»): el listado sale con cualquiera de ellas.
        categorias = split_param(params.get("categoria"))
        if categorias:
            qs = qs.filter(cluster__category_primary__in=categorias)
            value_q &= Q(cluster__category_primary__in=categorias)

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

        # saturation explorer (D-420): ?max_suppliers=m switches to the view "≤ m suppliers" of sat-v1
        m = None
        raw_m = (params.get("max_suppliers") or "").strip()
        if raw_m:
            if raw_m not in {str(x) for x in EXPLORER_M}:
                errors["max_suppliers"] = f"Use uno de {list(EXPLORER_M)}."
            else:
                m = int(raw_m)
        scope = (params.get("scope") or "view").strip().lower()
        if scope not in ("view", "all"):
            errors["scope"] = "Use view o all."
        if m is not None:
            if scope == "view":
                qs = qs.filter(sat_view_m__isnull=False, sat_view_m__lte=m)
            else:  # every cluster with k ≤ m scored by the explorer, selected or not
                qs = qs.filter(explorer_version__isnull=False, n_suppliers__lte=m)

        raw_min_p = params.get("min_p")
        if raw_min_p not in (None, ""):
            try:
                min_p = float(raw_min_p)
                if not 0.0 <= min_p <= 1.0:
                    raise ValueError
                # with ?max_suppliers=m the probability is P(S ≤ m) of that view, else P(S ≤ 2)
                qs = qs.filter(**{("p_low_saturation" if m is None else f"p_le{m}") + "__gte": min_p})
            except ValueError:
                errors["min_p"] = "Debe ser un número entre 0 y 1."

        suppliers = split_param(params.get("suppliers"))
        if suppliers:
            try:
                ks = sorted({int(x) for x in suppliers})
                if any(k < 0 for k in ks):
                    raise ValueError
                qs = qs.filter(n_suppliers__in=ks)
            except ValueError:
                errors["suppliers"] = "Lista de enteros ≥ 0 separada por comas (proveedores observados)."
        for name, field, hi in (("min_margin", "value_margin_abs__gte", None),
                                ("min_margin_pct", "value_margin_rel__gte", 1.0),
                                ("min_price", "value_sale_price__gte", None),
                                ("max_price", "value_sale_price__lte", None),
                                ("min_demand", "demand_users__gte", None),
                                # D-472 (a): at most this price position among same-type products (0 = cheapest)
                                ("max_position", "explorer_breakdown__gate__values__price_position__lte", 1.0)):
            v = _float_param(params, name, errors, hi=hi)
            if v is not None:
                qs = qs.filter(**{field: v})
                value_q &= Q(**{field: v})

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
        # With ?max_suppliers=m, "deliverable" is the value gate of the explorer (evaluated on every cluster with
        # k ≤ 4, candidate or not); without it, the ranking-v2 is_deliverable of the candidates (unchanged).
        gate_field = "is_deliverable" if m is None else "gate_passed"
        deliverable = (params.get("deliverable") or "").strip().lower()
        if deliverable in ("1", "true", "yes"):
            qs = qs.filter(**{gate_field: True})
        elif deliverable in ("0", "false", "no"):
            qs = qs.filter(**{gate_field: False})
        elif deliverable:
            errors["deliverable"] = "Use 1 o 0."

        # competencia del tipo tipo-v1 (D-505): ?type_level=low,mid (baja / media / alta) and ?max_type_suppliers=N;
        # the explorer chips count with them too. type_counts (meta) is taken before the level filter.
        qs_before_type = qs
        levels = [x.lower() for x in split_param(params.get("type_level"))]
        bad = [x for x in levels if x not in TYPE_LEVELS]
        if bad:
            errors["type_level"] = f"Valores inválidos {bad}; use {list(TYPE_LEVELS)}."
        elif levels:
            qs = qs.filter(type_level__in=levels)
            value_q &= Q(type_level__in=levels)
        v = _float_param(params, "max_type_suppliers", errors, lo=1.0)
        if v is not None:
            qs = qs.filter(type_suppliers__lte=v)
            value_q &= Q(type_suppliers__lte=v)
            qs_before_type = qs_before_type.filter(type_suppliers__lte=v)
        # D-473: ?type_kind=hero|catalog, ?type_group=<id> (the models of one type group) and ?group_catalog=1 (one card
        # per catalogue group: its best row in the list order, with how many of the group's rows the list has)
        kinds = [x.lower() for x in split_param(params.get("type_kind"))]
        bad = [x for x in kinds if x not in TYPE_KINDS]
        if bad:
            errors["type_kind"] = f"Valores inválidos {bad}; use {list(TYPE_KINDS)}."
        elif kinds:
            qs = qs.filter(type_kind__in=kinds)
            value_q &= Q(type_kind__in=kinds)
        raw_group = (params.get("type_group") or "").strip()
        type_group = None
        if raw_group:
            try:
                type_group = int(raw_group)
                qs = qs.filter(type_group=type_group)
                qs_before_type = qs_before_type.filter(type_group=type_group)
            except ValueError:
                errors["type_group"] = "Debe ser un entero (id del grupo de tipo)."
        group_catalog = (params.get("group_catalog") or "").strip().lower() in ("1", "true", "yes")
        # D-515: the winners page shows «héroe» products; ?exclude_catalog=1 drops the catalogue types (they have their
        # own page, /api/v2/catalog/). Rows without a type group (not measured, no title vector) stay.
        exclude_catalog = (params.get("exclude_catalog") or "").strip().lower() in ("1", "true", "yes")
        if exclude_catalog and type_group is None:
            qs = qs.filter(Q(type_kind__isnull=True) | ~Q(type_kind="catalog"))
            value_q &= Q(type_kind__isnull=True) | ~Q(type_kind="catalog")

        ordering = (params.get("ordering") or ("score" if m is None else "score_m")).strip()
        key = ordering.lstrip("-")
        if key not in ORDERINGS and key not in M_ORDERINGS:
            errors["ordering"] = (f"Valor inválido '{ordering}'; use {sorted([*ORDERINGS, *M_ORDERINGS])} "
                                  "(prefijo '-' invierte).")
        elif key in M_ORDERINGS and m is None:
            errors["ordering"] = f"'{key}' ordena por P(S ≤ m): requiere max_suppliers."
        if errors:
            return Response(errors, status=400)
        if key in M_ORDERINGS:
            if key in ("score_m", "score_type"):
                qs = qs.annotate(x_band=_band_expr(f"p_le{m}"))
            if key == "score_type":
                qs = qs.annotate(x_type=_type_rank_expr())
            order = _m_ordering(key, m)
        else:
            order = ORDERINGS[key]
        if ordering.startswith("-"):
            order = (_flip(order[0]), *order[1:])
        if group_catalog and type_group is None:
            # one row per catalogue group: the group's first row in the list order; x_grp_n = its rows in the list
            qs = qs.annotate(
                x_grp_rn=Window(RowNumber(), partition_by=[F("type_group")], order_by=[*order, F("id").asc()]),
                x_grp_n=Window(Count("id"), partition_by=[F("type_group")]),
            ).filter(Q(type_kind__isnull=True) | ~Q(type_kind="catalog") | Q(x_grp_rn=1))
        qs = qs.order_by(*order, "id")

        ranking = (WinnerV2.objects.filter(build_version=build, ranking_version__isnull=False)
                   .values_list("ranking_version", flat=True).first() if build else None)
        explorer = (WinnerV2.objects.filter(build_version=build, explorer_version__isnull=False)
                    .values_list("explorer_version", flat=True).first() if build else None)
        meta = {"build_version": build, "ordering": ordering, "ranking_version": ranking,
                "explorer_version": explorer, "max_suppliers": m}
        if m is not None or (params.get("explorer_counts") or "").strip() in ("1", "true"):
            meta["explorer_counts"] = explorer_counts(build, value_q) if explorer else None
        # competencia del tipo (D-505): version of the build and rows per level of this list (without ?type_level)
        type_version = (WinnerV2.objects.filter(build_version=build, type_version__isnull=False)
                        .values_list("type_version", flat=True).first() if build else None)
        meta["type_version"] = type_version
        if type_version and (m is not None or (params.get("type_counts") or "").strip() in ("1", "true")):
            meta["type_counts"] = type_counts(qs_before_type)
        meta["group_catalog"] = bool(group_catalog and type_group is None)
        meta["exclude_catalog"] = bool(exclude_catalog and type_group is None)
        meta["type_group"] = type_group
        paginator = V2Pagination(meta=meta)
        page = paginator.paginate_queryset(qs, request, view=self)
        data = WinnerCardSerializer(winner_cards(page, ot, m=m), many=True).data
        return paginator.get_paginated_response(data)
