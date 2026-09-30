"""GET /api/v2/catalog/ — «Catálogo por tipo» (D-515, D-473): the type groups «de catálogo» of a build with their unique
models in the explorer views.

The winners page shows «héroe» products; the products of catalogue types (watches, t-shirts, perfumes, bags… many
interchangeable models) go to this separate page, a tool for variety stores: one row per catalogue type group with how
many unique models (explorer rows of the group) and suppliers it has and the cost range; the models of a group are
``/api/v2/winners/?max_suppliers=m&type_group=<id>``. Needs ``score_type_competition`` on the build (else empty, with
``type_version`` null in the meta).
"""

from __future__ import annotations

from django.db.models import Count, F, IntegerField, Max, Min, Q
from django.db.models.fields.json import KeyTextTransform, KeyTransform
from django.db.models.functions import Cast
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine.models import WinnerV2

from .builders import EXPLORER_M, V2Pagination, winner_cards
from .common import OptionalTables, resolve_build, search_words

#: ``?ordering=`` of the catalogue types.
CATALOG_ORDERINGS = {
    "models": (F("n_models").desc(), F("type_group").asc()),
    "suppliers": (F("identities").desc(nulls_last=True), F("type_group").asc()),
    "price": (F("price_min").asc(nulls_last=True), F("type_group").asc()),
}


class CatalogTypesV2View(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        params = request.query_params
        build = resolve_build(request)
        errors: dict[str, str] = {}
        # ?kind=insumo (tipo-v2, agente-catalogo-2): the insumo groups (spare parts, agrochemicals…) instead
        kind = (params.get("kind") or "catalog").strip().lower()
        if kind not in ("catalog", "insumo"):
            errors["kind"] = "Use catalog o insumo."
        qs = WinnerV2.objects.filter(cluster__build_version=build, type_kind=kind, sat_view_m__isnull=False) \
            if build and not errors else WinnerV2.objects.none()
        raw_m = (params.get("max_suppliers") or "").strip()
        m = None
        if raw_m:
            if raw_m not in {str(x) for x in EXPLORER_M}:
                errors["max_suppliers"] = f"Use uno de {list(EXPLORER_M)}."
            else:
                m = int(raw_m)
                qs = qs.filter(sat_view_m__lte=m)
        if (params.get("deliverable") or "").strip().lower() in ("1", "true", "yes"):
            qs = qs.filter(gate_passed=True)
        raw_margin = (params.get("min_margin") or "").strip()
        if raw_margin:
            try:
                qs = qs.filter(value_margin_abs__gte=float(raw_margin))
            except ValueError:
                errors["min_margin"] = "Debe ser un número."
        q = (params.get("q") or "").strip()
        if q:
            text_q = Q()
            for word in search_words(q):
                text_q &= (Q(type_breakdown__group__noun__icontains=word)
                           | Q(type_breakdown__group__label__icontains=word)
                           | Q(cluster__canonical_title__icontains=word))
            qs = qs.filter(text_q)
        ordering = (params.get("ordering") or "models").strip()
        if ordering not in CATALOG_ORDERINGS:
            errors["ordering"] = f"Valor inválido '{ordering}'; use {sorted(CATALOG_ORDERINGS)}."
        if errors:
            return Response(errors, status=400)
        groups = (qs.values("type_group")
                  .annotate(n_models=Count("id"), n_deliverable=Count("id", filter=Q(gate_passed=True)),
                            price_min=Min("value_sale_price"), price_max=Max("value_sale_price"),
                            identities=Max(Cast(KeyTextTransform("identities", KeyTransform("group", "type_breakdown")),
                                                IntegerField())))
                  .order_by(*CATALOG_ORDERINGS[ordering]))
        type_version = (WinnerV2.objects.filter(build_version=build, type_version__isnull=False)
                        .values_list("type_version", flat=True).first() if build else None)
        paginator = V2Pagination(meta={"build_version": build, "type_version": type_version, "max_suppliers": m,
                                       "ordering": ordering, "kind": kind})
        page = paginator.paginate_queryset(groups, request, view=self)
        ids = [g["type_group"] for g in page]
        # representative of each group: its best model by value (the card image and title)
        reps = list(qs.filter(type_group__in=ids).select_related("cluster", "cluster__parent")
                    .order_by("type_group", F("value_score").desc(nulls_last=True), "id").distinct("type_group"))
        cards = {c["cluster_id"]: c for c in winner_cards(reps, OptionalTables())}
        rep_of = {w.type_group: w for w in reps}
        data = []
        for g in page:
            w = rep_of.get(g["type_group"])
            grp = ((w.type_breakdown or {}).get("group") or {}) if w else {}
            card = cards.get(w.cluster_id) if w else None
            data.append({
                "type_group": g["type_group"], "noun": grp.get("noun"), "label": grp.get("label"),
                "models_in_list": g["n_models"], "deliverable": g["n_deliverable"],
                "models_in_build": grp.get("models"), "identities": grp.get("identities"), "mpi": grp.get("mpi"),
                "price_min": g["price_min"], "price_max": g["price_max"],
                "image": card.get("image") if card else None,
                "example_title": card.get("canonical_title") if card else None,
                "example_cluster_id": w.cluster_id if w else None,
            })
        return paginator.get_paginated_response(data)
