"""GET /api/v2/winners/ — paginated winner cards of the selected build."""

from __future__ import annotations

from django.db.models import Case, Count, F, FloatField, IntegerField, Q, Value, When, Window
from django.db.models.expressions import OrderBy
from django.db.models.fields.json import KeyTextTransform, KeyTransform
from django.db.models.functions import Cast, Coalesce, Greatest, Power, RowNumber
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine.models import WinnerV2
from saturation_engine.services.winners_v2 import exito as ex
from saturation_engine.services.winners_v2 import vigencia as vg

from .builders import (
    BRAND_FLOOR_ALTA,
    BRAND_FLOOR_MEDIA,
    EXPLORER_LFDR_EDGES,
    EXPLORER_M,
    BASIS_CLAUDE,
    BASIS_JUDGE,
    BASIS_MIXED,
    BASIS_NONE,
    BASIS_SCORER,
    LEVEL_LABEL,
    LEVEL_ORDER,
    LEVEL_RANK,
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


#: ``?orden=`` values: only the orden «éxito» exito-v0 (agente-exito, D-646 propuesta); it never changes the default.
EXITO_ORDENES = ("exito", "exito_puro")
#: Hard filter of ``?orden=exito``: it reorders only clusters with 1…this many suppliers seen and the value gate passed.
EXITO_MAX_SUPPLIERS = 4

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
    # competencia por concepto concepto-v1 (D-535): fewer suppliers selling the concept first; undetermined last
    "concept": (F("x_conc_n").asc(nulls_last=True), F("value_score").desc(nulls_last=True)),
}
#: Orderings that read P(S ≤ m) of the chosen view.
M_ORDERINGS = ("score_m", "p_m", "score_type", "score_concept")
#: ``?type_level=`` values (tipo-v1) and their order in ``score_type``.
TYPE_LEVELS = ("low", "mid", "high")
#: ``?type_kind=`` values (D-473): type group «de catálogo» or «héroe»; ``insumo`` (tipo-v2, agente-catalogo-2): spare
#: parts and B2B supplies, out of the default list like the catalogue types.
TYPE_KINDS = ("catalog", "hero", "insumo")
#: Kinds that ``?exclude_catalog=1`` takes out of the list (``?include_insumo=1`` keeps the insumos).
EXCLUDED_KINDS = ("catalog", "insumo")
#: ``?concept_level=`` values (concepto-v1, D-535) in ``score_concept`` order; ``unknown`` = measured, undetermined.
CONCEPT_LEVELS = ("low", "mid", "high", "saturated")


def _band_expr(field: str):
    """``ranking.lfdr_band`` in SQL: 5 … 1 for lfdr = 1 − p ≤ 0.01 … 0.20, else 0."""
    n = len(EXPLORER_LFDR_EDGES)
    whens = [When(**{f"{field}__gte": 1.0 - e - 1e-12}, then=Value(n - i)) for i, e in enumerate(EXPLORER_LFDR_EDGES)]
    return Case(*whens, default=Value(0), output_field=IntegerField())


def _m_ordering(key: str, m: int):
    field = f"p_le{m}"
    # H-544 (agente-vigencia, propuesta): x_vig first inside the safety band — the sin_ver_censo rows of a band go
    # after the vista rows of the same band, without changing the order among the vista rows (they tie at x_vig and
    # the rest of the criteria decides exactly as before).
    if key == "p_m":
        return (F("x_vig").asc(), F(field).desc(nulls_last=True), F("value_score").desc(nulls_last=True))
    if key == "score_type":
        # D-506: inside the same safety band, less type competition first, then the value order of score_m
        return (F("x_band").desc(), F("x_vig").asc(), F("x_type").asc(), F("value_score").desc(nulls_last=True),
                F(field).desc(nulls_last=True))
    if key == "score_concept":
        # D-541 (propuesta): inside the same safety band, fewer suppliers of the concept first (≤ 3, 4–6, 7–12, > 12;
        # undetermined as 4–6), then the value order of score_m
        return (F("x_band").desc(), F("x_vig").asc(), F("x_conc").asc(), F("value_score").desc(nulls_last=True),
                F(field).desc(nulls_last=True))
    return (F("x_band").desc(), F("x_vig").asc(), F("value_score").desc(nulls_last=True), F(field).desc(nulls_last=True))


def _type_rank_expr():
    """0 / 1 / 2 for low / mid / high type competition; 1 (as mid) when the type was not determined or measured, so
    ``score_type`` neither promotes nor buries an unknown type (D-506)."""
    return Case(*(When(type_level=lv, then=Value(i)) for i, lv in enumerate(TYPE_LEVELS)), default=Value(1),
                output_field=IntegerField())


def _concept_rank_expr():
    """0 / 1 / 2 / 3 for concept competition ≤ 3 / 4–6 / 7–12 / > 12 (concepto-v1); 1 (as 4–6) when the concept was
    not determined or not measured: an undetermined concept (a name, a brand) neither leads the list nor is buried
    (D-541). D-562 (agente-marca): the same neutral 1 when the concept is crowded but the listings counted do not carry
    the product's use («concepto concurrido, uso distinto»: a colic heat pack against toy plushies)."""
    return Case(When(concept_breakdown__use_mismatch=True, then=Value(1)),
                *(When(concept_level=lv, then=Value(i)) for i, lv in enumerate(CONCEPT_LEVELS)), default=Value(1),
                output_field=IntegerField())


def _concept_n_expr():
    """``concept_suppliers`` when the concept was determined, else NULL (sorted last by ``ordering=concept``); with a
    «uso distinto» concept (D-562), the identities that sell it for the product's use."""
    use_n = Cast(KeyTextTransform("use_suppliers", "concept_breakdown"), IntegerField())
    return Case(When(concept_breakdown__use_mismatch=True, then=use_n),
                When(concept_level__isnull=False, then=F("concept_suppliers")), default=Value(None),
                output_field=IntegerField())


def _vigencia_rank_expr():
    """0 ``vista`` o sin medir, 1 ``sin_ver_censo`` (H-544, agente-vigencia): puesto como el primer criterio de
    desempate dentro de cada nivel/banda, así los ``sin_ver_censo`` van después de los vistos sin cambiar el orden
    entre los vistos (dos filas ``vista`` empatan en ``x_vig`` y el resto de los criterios decide igual que antes).
    Un clúster sin ``vigencia`` medida (build sin ``mark_vigencia``) cuenta como ``vista``: nunca se degrada algo
    que no se ha medido."""
    return Case(When(vigencia=WinnerV2.VIGENCIA_SIN_VER, then=Value(1)), default=Value(0),
                output_field=IntegerField())


def concept_counts(qs) -> dict:
    """Rows of ``qs`` per concept level (``unknown`` = measured but undetermined, ``none`` = not measured)."""
    agg = qs.aggregate(**{lv: Count("id", filter=Q(concept_level=lv)) for lv in CONCEPT_LEVELS},
                       unknown=Count("id", filter=Q(concept_level__isnull=True, concept_version__isnull=False)),
                       none=Count("id", filter=Q(concept_version__isnull=True)))
    return {k: agg[k] for k in (*CONCEPT_LEVELS, "unknown", "none")}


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


# ── D-530…D-534 (propuesta): vista «todos, de menos a más saturados» (scope=todos) ─────────────────────────
def _sat_level_expr():
    """``builders.saturation_level_sat`` en SQL: el nivel del explorador ``sat-v1`` (D-530)."""
    return Case(
        When(gate_passed=True, sat_view_m=1, then=Value(LEVEL_RANK["muy_baja"])),
        When(gate_passed=True, sat_view_m=2, then=Value(LEVEL_RANK["baja"])),
        When(gate_passed=True, sat_view_m__in=[3, 4], then=Value(LEVEL_RANK["media"])),
        When(gate_passed=True, then=Value(LEVEL_RANK["alta"])),
        default=Value(LEVEL_RANK["descartable"]),
        output_field=IntegerField(),
    )


def _brand_floor_expr():
    """``builders.brand_floor`` en SQL (D-561): rango de «alta» / «media» con ≥ 5 / ≥ 3 identidades con el mismo
    nombre propio y la compuerta de valor aprobada; 0 = sin piso."""
    return Case(
        When(gate_passed=True, brand_suppliers__gte=BRAND_FLOOR_ALTA, then=Value(LEVEL_RANK["alta"])),
        When(gate_passed=True, brand_suppliers__gte=BRAND_FLOOR_MEDIA, then=Value(LEVEL_RANK["media"])),
        default=Value(0),
        output_field=IntegerField(),
    )


def _level_expr():
    """La regla de ``builders.saturation_level`` en SQL: el máximo del nivel de ``sat-v1`` y el piso de la marca
    (``GREATEST``). Ordena y cuenta sin traer filas a Python; ``test_saturation_level_python_matches_sql…`` compara
    las dos por fila."""
    return Greatest(_sat_level_expr(), _brand_floor_expr(), output_field=IntegerField())


def _effective_p_expr():
    """P(S ≤ sat_view_m); para «alta» (``sat_view_m`` nulo) usa P(S ≤ 4), la vista más permisiva — la misma
    referencia que ``effective_m`` de ``winner_cards`` usa para el bloque ``explorer`` de la tarjeta."""
    return Case(
        When(sat_view_m=1, then=F("p_le1")), When(sat_view_m=2, then=F("p_le2")),
        When(sat_view_m=3, then=F("p_le3")), When(sat_view_m=4, then=F("p_le4")),
        default=F("p_le4"), output_field=FloatField(),
    )


def _nivel_resumen(level_counts: dict[int, int], page_size: int) -> list[dict]:
    """``[{"nivel", "etiqueta", "n", "pagina_inicio"}, …]`` en ``LEVEL_ORDER`` (de menos a más saturado), con la
    página donde empieza cada nivel al ``page_size`` de la página pedida — el «salto por nivel» de la UI.
    ``pagina_inicio`` es ``None`` cuando el nivel no tiene filas (nada que saltar)."""
    out = []
    offset = 0
    for key in LEVEL_ORDER:
        n = int(level_counts.get(LEVEL_RANK[key], 0))
        out.append({"nivel": key, "etiqueta": LEVEL_LABEL[key], "n": n,
                    "pagina_inicio": (offset // page_size + 1) if n else None})
        offset += n
    return out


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
    base = WinnerV2.objects.filter(build_version=build, sat_view_m__isnull=False)  # D-531: columna propia, indexada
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
        # Orden «éxito» exito-v0 (agente-exito, propuesta D-646): ?orden=exito (o ?ordering=exito) ordena por
        # exito_score SOLO dentro de lo que ya pasa los filtros — siempre 1–4 proveedores vistos y compuerta de valor
        # aprobada, y sin catálogo ni insumos salvo que se pidan (exclude_catalog=0, group_catalog, include_insumo,
        # type_kind, type_group). Sin ?orden el orden por defecto no cambia.
        orden = (params.get("orden") or "").strip().lower()
        if orden and orden not in EXITO_ORDENES:
            errors["orden"] = f"Valor inválido '{orden}'; use {list(EXITO_ORDENES)}."
        exito = orden in EXITO_ORDENES or (params.get("ordering") or "").strip().lstrip("-") == "exito"
        # D-647 (propuesta): ?orden=exito mezcla las categorías (puntaje / √puesto dentro de su categoría);
        # ?orden=exito_puro (o ?ordering=exito) ordena solo por la probabilidad.
        exito_mix = orden == "exito"

        qs = WinnerV2.objects.select_related("cluster", "cluster__parent")
        # D-531 (H-551, agente-lista): el build se filtra por la columna propia de winners_v2 (indexada,
        # NOT NULL, escrita por score_build junto con cada fila — nunca difiere de cluster.build_version,
        # comprobado en cv2.7: 116,310 = 116,310, 0 discrepancias) en vez de cluster__build_version. El JOIN
        # con clusters_v2 se resolvía sin usar el índice de build_version de ninguna de las dos tablas: recorría
        # winners_v2 entero (todos los builds) antes de filtrar — 13.5 s solo en el JOIN de una página de
        # "todos" en cv2.7 (116,310 filas de 116,310+ de otros builds), 2 ms filtrando por esta columna.
        qs = qs.filter(build_version=build) if build else qs.none()

        ranking = (WinnerV2.objects.filter(build_version=build, ranking_version__isnull=False)
                   .values_list("ranking_version", flat=True).first() if build else None)
        explorer = (WinnerV2.objects.filter(build_version=build, explorer_version__isnull=False)
                    .values_list("explorer_version", flat=True).first() if build else None)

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
        if scope not in ("view", "all", "todos"):
            errors["scope"] = "Use view, all o todos."
        # D-530 (propuesta): scope=todos ignora max_suppliers — la vista "todos, de menos a más saturados"
        # (agente-lista) no tiene un solo m: cada clúster PRODUCT del build lleva su propio nivel (ver abajo).
        # Sin explorador en el build, no hay nivel que calcular: qs vacío, igual que max_suppliers=m lo dejaría.
        todos = scope == "todos"
        if todos:
            m = None
            # anota "level" siempre (incluso sin explorador, con qs.none()): el bloque de orden de más abajo
            # lo usa por nombre y qs.none() debe seguir siendo una consulta válida, no solo vacía en Python.
            qs = qs.annotate(level=_level_expr())
            if not explorer:
                qs = qs.none()
        elif m is not None:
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

        # H-544 (agente-vigencia, propuesta): ?vigentes=1 oculta los sin_ver_censo (never hides what was not
        # measured — vg.keep_q keeps vigencia NULL too, same as the ordering degrade).
        vigentes = (params.get("vigentes") or "").strip().lower()
        if vigentes in ("1", "true", "yes"):
            qs = qs.filter(vg.keep_q())
            value_q &= vg.keep_q()
        elif vigentes not in ("", "0", "false", "no"):
            errors["vigentes"] = "Use 1 o 0."

        # ranking-v2 value gate (D-230): 1 = deliverable candidates; 0 = ranked but not deliverable. A build never
        # ranked with ranking-v2 has is_deliverable NULL: ?deliverable=1 returns nothing (meta.ranking says why).
        # With ?max_suppliers=m, "deliverable" is the value gate of the explorer (evaluated on every cluster with
        # k ≤ 4, candidate or not); without it, the ranking-v2 is_deliverable of the candidates (unchanged).
        gate_field = "gate_passed" if (m is not None or todos) else "is_deliverable"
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
        # own page, /api/v2/catalog/). Rows without a type group (not measured, no title vector) stay. The vista
        # "todos" (D-530) uses the same param — the frontend sends it by default there too, not a second flag.
        raw_exclude = params.get("exclude_catalog")
        exclude_catalog = (raw_exclude or "").strip().lower() in ("1", "true", "yes")
        if exito and raw_exclude is None and not group_catalog and not kinds:
            exclude_catalog = True  # orden «éxito»: sin catálogo ni insumos por defecto (D-646)
        # tipo-v2 (agente-catalogo-2): exclude_catalog also takes out the insumos (spare parts, agrochemicals, bulk
        # materials) unless ?include_insumo=1; ?exclude_insumo=1 takes them out alone (with the catalogue shown).
        include_insumo = (params.get("include_insumo") or "").strip().lower() in ("1", "true", "yes")
        exclude_insumo = (params.get("exclude_insumo") or "").strip().lower() in ("1", "true", "yes")
        dropped = set()
        if exclude_catalog and type_group is None:
            dropped |= {"catalog"} if include_insumo else set(EXCLUDED_KINDS)
        if exclude_insumo and type_group is None and not include_insumo:
            dropped.add("insumo")
        if dropped:
            keep_q = Q(type_kind__isnull=True) | ~Q(type_kind__in=sorted(dropped))
            qs = qs.filter(keep_q)
            value_q &= keep_q
        # competencia por concepto concepto-v1 (D-535, D-541): ?concept_level=low,mid (unknown = undetermined) and
        # ?max_concept_suppliers=N (only determined concepts); the explorer chips count with them too.
        qs_before_concept = qs
        clevels = [x.lower() for x in split_param(params.get("concept_level"))]
        bad = [x for x in clevels if x not in (*CONCEPT_LEVELS, "unknown")]
        if bad:
            errors["concept_level"] = f"Valores inválidos {bad}; use {[*CONCEPT_LEVELS, 'unknown']}."
        elif clevels:
            cq = Q(concept_level__in=[x for x in clevels if x != "unknown"])
            if "unknown" in clevels:
                cq |= Q(concept_level__isnull=True, concept_version__isnull=False)
            qs = qs.filter(cq)
            value_q &= cq
        v = _float_param(params, "max_concept_suppliers", errors, lo=1.0)
        if v is not None:
            cq = Q(concept_level__isnull=False, concept_suppliers__lte=v)
            qs = qs.filter(cq)
            value_q &= cq
            qs_before_concept = qs_before_concept.filter(cq)

        ordering = ("exito" if orden in EXITO_ORDENES else (params.get("ordering")
                   or ("nivel" if todos else ("score" if m is None else "score_m")))).strip()
        key = ordering.lstrip("-")
        if key not in ORDERINGS and key not in M_ORDERINGS and key not in ("nivel", "exito"):
            errors["ordering"] = (f"Valor inválido '{ordering}'; use "
                                  f"{sorted([*ORDERINGS, *M_ORDERINGS, 'nivel', 'exito'])} "
                                  "(prefijo '-' invierte; 'nivel' y 'exito' no admiten '-').")
        elif key == "exito" and ordering.startswith("-"):
            errors["ordering"] = "'exito' no admite orden invertido."
        elif key == "nivel":
            if not todos:
                errors["ordering"] = "'nivel' ordena la vista «todos»: requiere scope=todos."
            elif ordering.startswith("-"):
                errors["ordering"] = "'nivel' no admite orden invertido: ya va de menos a más saturado."
        elif key in M_ORDERINGS and m is None:
            errors["ordering"] = f"'{key}' ordena por P(S ≤ m): requiere max_suppliers."
        if errors:
            return Response(errors, status=400)
        if key == "exito":
            # D-646 (propuesta): reordena solo lo que ya pasa los filtros; aquí se añade la restricción dura (1–4
            # proveedores vistos, compuerta de valor aprobada). Desempates: visto en el censo, menos saturado (nivel de
            # la vista «todos»), menos proveedores del concepto, más vendibilidad vend-v1, más valor.
            qs = qs.filter(gate_passed=True, n_suppliers__gte=1, n_suppliers__lte=EXITO_MAX_SUPPLIERS)
            qs = qs.annotate(x_vig=_vigencia_rank_expr(), x_lvl=_level_expr(), x_conc=_concept_rank_expr())
            order = (F("exito_score").desc(nulls_last=True), F("x_vig").asc(), F("x_lvl").asc(), F("x_conc").asc(),
                     F("sellability_score").desc(nulls_last=True), F("value_score").desc(nulls_last=True),
                     F("n_suppliers").asc(nulls_last=True))
            if exito_mix:
                # D-647: puesto k dentro del grupo de categoría (exito_breakdown.cat) en el orden puro; la lista va por
                # exito_score / k^MIX_EXP — dentro de una categoría el orden no cambia.
                qs = qs.annotate(x_crank=Window(RowNumber(), partition_by=[KeyTextTransform("cat", "exito_breakdown")],
                                                order_by=[*order, F("id").asc()]))
                qs = qs.annotate(x_mix=Coalesce(F("exito_score"), Value(-1.0)) / Power(
                    Cast(F("x_crank"), FloatField()), Value(ex.MIX_EXP)))
                order = (F("x_mix").desc(), *order)
        elif key == "nivel":
            # banda de riesgo de la vista propia de cada fila (o P(S≤4) en «alta») + value_score: la misma forma
            # de score_m/winner_score_v2 (§12.3), pero leída en el nivel de cada clúster, no en un m fijo.
            # x_type (competencia del tipo, D-505): dentro del mismo nivel, menos competencia de tipo primero —
            # el mismo criterio de score_type, pero como segundo desempate: el nivel de saturación manda primero.
            qs = qs.annotate(eff_p=_effective_p_expr(), x_type=_type_rank_expr(), x_conc=_concept_rank_expr(),
                             x_vig=_vigencia_rank_expr())
            qs = qs.annotate(eff_band=_band_expr("eff_p"))
            qs = qs.annotate(score_vigente=Case(
                When(gate_passed=True, then=F("eff_band") + Coalesce(F("value_score"), Value(0.0))),
                default=Coalesce(F("value_score"), Value(-1_000_000.0)),
                output_field=FloatField(),
            ))
            # x_vig (vigencia del censo, H-544): dentro del mismo nivel, primero los sin_ver_censo van después de
            # los vistos (x_vig es el primer criterio: no cambia el orden entre los vistos, que empatan en 0).
            # x_conc (competencia por concepto, D-541): dentro del mismo nivel y vigencia, primero los conceptos que
            # venden menos proveedores; luego la competencia del tipo.
            order = (F("level").asc(), F("x_vig").asc(), F("x_conc").asc(), F("x_type").asc(),
                     F("score_vigente").desc(nulls_last=True), F("n_suppliers").asc(nulls_last=True),
                     F("winner_score").desc(nulls_last=True))
        elif key in M_ORDERINGS:
            qs = qs.annotate(x_vig=_vigencia_rank_expr())
            if key in ("score_m", "score_type", "score_concept"):
                qs = qs.annotate(x_band=_band_expr(f"p_le{m}"))
            if key == "score_type":
                qs = qs.annotate(x_type=_type_rank_expr())
            if key == "score_concept":
                qs = qs.annotate(x_conc=_concept_rank_expr())
            order = _m_ordering(key, m)
        else:
            if key == "concept":
                qs = qs.annotate(x_conc_n=_concept_n_expr())
            order = ORDERINGS[key]
        if ordering.startswith("-"):
            order = (_flip(order[0]), *order[1:])
        # D-530 (propuesta): conteo por nivel con TODOS los filtros de arriba ya aplicados (incluida la
        # competencia del tipo), antes del agrupado por catálogo (una función de ventana no admite un GROUP BY
        # en la misma consulta) y antes de ordenar (el orden no cambia el conteo). qs.order_by() limpia
        # cualquier orden por defecto antes del GROUP BY; una consulta extra por respuesta, no por página.
        level_counts = dict(qs.order_by().values_list("level").annotate(n=Count("id"))) \
            if todos and explorer else None
        if group_catalog and type_group is None:
            # one row per catalogue group: the group's first row in the list order; x_grp_n = its rows in the list
            qs = qs.annotate(
                x_grp_rn=Window(RowNumber(), partition_by=[F("type_group")], order_by=[*order, F("id").asc()]),
                x_grp_n=Window(Count("id"), partition_by=[F("type_group")]),
            ).filter(Q(type_kind__isnull=True) | ~Q(type_kind="catalog") | Q(x_grp_rn=1))
        qs = qs.order_by(*order, "id")

        meta = {"build_version": build, "ordering": ordering, "ranking_version": ranking,
                "explorer_version": explorer, "max_suppliers": m}
        # orden «éxito» exito-v0 (D-646, propuesta): versión del build (None = score_exito nunca corrió en él)
        meta["exito_version"] = (WinnerV2.objects.filter(build_version=build, exito_version__isnull=False)
                                 .values_list("exito_version", flat=True).first() if build else None)
        if key == "exito":
            meta["orden"] = "exito" if exito_mix else "exito_puro"
            meta["exito_mezcla"] = {"exp": ex.MIX_EXP, "por": "exito_breakdown.cat"} if exito_mix else None
            meta["exito_filtros"] = {"gate_passed": True, "min_suppliers": 1, "max_suppliers": EXITO_MAX_SUPPLIERS}
        if todos:
            meta["scope"] = "todos"
        if m is not None or (params.get("explorer_counts") or "").strip() in ("1", "true"):
            meta["explorer_counts"] = explorer_counts(build, value_q) if explorer else None
        # competencia del tipo (D-505): version of the build and rows per level of this list (without ?type_level)
        type_version = (WinnerV2.objects.filter(build_version=build, type_version__isnull=False)
                        .values_list("type_version", flat=True).first() if build else None)
        meta["type_version"] = type_version
        if type_version and (m is not None or todos or (params.get("type_counts") or "").strip() in ("1", "true")):
            meta["type_counts"] = type_counts(qs_before_type)
        # competencia por concepto (D-535): version of the build and rows per level of this list (without ?concept_level)
        concept_version = (WinnerV2.objects.filter(build_version=build, concept_version__isnull=False)
                           .values_list("concept_version", flat=True).first() if build else None)
        meta["concept_version"] = concept_version
        # competencia por marca marca-v1 (D-560): version of the build (the level of scope=todos uses it)
        meta["brand_version"] = (WinnerV2.objects.filter(build_version=build, brand_version__isnull=False)
                                 .values_list("brand_version", flat=True).first() if build else None)
        if concept_version and (m is not None or todos
                                or (params.get("concept_counts") or "").strip() in ("1", "true")):
            meta["concept_counts"] = concept_counts(qs_before_concept)
        meta["group_catalog"] = bool(group_catalog and type_group is None)
        meta["exclude_catalog"] = bool(exclude_catalog and type_group is None)
        meta["excluded_kinds"] = sorted(dropped)
        meta["type_group"] = type_group
        # vigencia del censo vig-v1 (H-544): version of the build (None = mark_vigencia never ran on it)
        meta["vigencia_version"] = (WinnerV2.objects.filter(build_version=build, vigencia_version__isnull=False)
                                    .values_list("vigencia_version", flat=True).first() if build else None)
        meta["vigentes"] = vigentes in ("1", "true", "yes")
        paginator = V2Pagination(meta=meta)
        if todos and explorer:
            meta["nivel_resumen"] = _nivel_resumen(level_counts or {}, paginator.get_page_size(request))
        page = paginator.paginate_queryset(qs, request, view=self)
        data = WinnerCardSerializer(winner_cards(page, ot, m=m, effective_m=todos), many=True).data
        return paginator.get_paginated_response(data)
