from django.db.models import Q, Count
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine.models import UniqueProductCluster
from saturation_engine._compat.permissions import MinSubscriptionTier
from saturation_engine.services.image_urls import resolve_image_url

# Umbral mínimo de winner_score para considerar candidato (si is_candidate no está activo)
WINNER_SCORE_MIN = 0.55

# Claves del breakdown externo que se exponen al cliente
_MKT_BREAKDOWN_KEYS = ("external_demand_score", "trend_norm", "saturation_growing", "ads_validation", "external_saturation")


def _extract_market_breakdown(raw: dict) -> dict:
    """
    Filtra el breakdown externo a los campos relevantes para el cliente.
    Devuelve solo las claves presentes en _MKT_BREAKDOWN_KEYS.
    """
    if not raw:
        return {}
    return {k: raw[k] for k in _MKT_BREAKDOWN_KEYS if k in raw}


class GoldMineClientView(APIView):
    """
    Endpoint cliente seguro (solo lectura + filtros limitados).
    No expone controles de infraestructura.

    Fase 7: incluye winner_score, winner_score_breakdown e is_candidate.
    Bloque B (Fase 2): agrega market_opportunity_score, is_market_validated,
    y el breakdown externo filtrado (external_demand_score, trend_norm,
    saturation_growing, ads_validation, external_saturation).

    Orden de resultados:
    - ?order_by=market_opp  → -market_opportunity_score, -winner_score
    - (default)             → -winner_score, -market_opportunity_score

    Filtra is_candidate=True (o winner_score >= WINNER_SCORE_MIN).
    """

    permission_classes = [MinSubscriptionTier("TIER_3")]

    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        category = request.query_params.get("category")
        min_price = request.query_params.get("min_price")
        max_price = request.query_params.get("max_price")
        order_by = (request.query_params.get("order_by") or "").strip().lower()
        # Permitir deshabilitar el filtro de candidatos (para exploración admin/debug)
        show_all = request.query_params.get("show_all") == "1"

        try:
            limit = max(1, min(int(request.query_params.get("limit", 50)), 100))
            offset = max(0, min(int(request.query_params.get("offset", 0)), 1000))
        except ValueError:
            limit, offset = 50, 0

        filters = Q()
        if not show_all:
            # Solo mostrar candidatos: is_candidate=True O winner_score >= umbral
            filters &= Q(is_candidate=True) | Q(winner_score__gte=WINNER_SCORE_MIN)

        if min_price:
            filters &= Q(average_price__gte=min_price)
        if max_price:
            filters &= Q(average_price__lte=max_price)
        if q:
            filters &= Q(representative_product__title__icontains=q)
        if category and category != "all":
            filters &= Q(representative_product__productcategory__category__id=category)

        # Orden: market_opp primero si se solicita explícitamente; por defecto winner_score
        if order_by == "market_opp":
            ordering = ("-market_opportunity_score", "-winner_score", "-average_price")
        else:
            ordering = ("-winner_score", "-market_opportunity_score", "-average_price")

        rows = (
            UniqueProductCluster.objects.filter(filters)
            .select_related("representative_product", "representative_product__supplier")
            .order_by(*ordering)[offset : offset + limit]
        )

        data = []
        for row in rows:
            p = row.representative_product
            if not p:
                continue
            margin_val = 0
            if p.suggested_price and p.sale_price:
                try:
                    margin_val = ((p.suggested_price - p.sale_price) / p.sale_price) * 100
                except Exception:
                    margin_val = 0

            mkt_score = float(row.market_opportunity_score) if row.market_opportunity_score is not None else 0.0
            mkt_breakdown = _extract_market_breakdown(row.market_opportunity_breakdown or {})

            data.append(
                {
                    "id": p.product_id,
                    "cluster_id": row.cluster_id,
                    "title": p.title,
                    "price": p.sale_price,
                    "image": resolve_image_url(p.url_image_s3),
                    "competitors": row.total_competitors,
                    "profit_margin": int(margin_val),
                    "saturation": row.saturation_score,
                    "supplier": p.supplier.store_name if p.supplier else "Desconocido",
                    # Fase 7: campos de scoring
                    "winner_score": float(row.winner_score) if row.winner_score is not None else 0.0,
                    "winner_score_breakdown": row.winner_score_breakdown or {},
                    "is_candidate": row.is_candidate,
                    # Bloque B (Fase 2): validación de mercado externo
                    "market_opportunity_score": mkt_score,
                    "market_opportunity_breakdown": mkt_breakdown,
                    "is_market_validated": row.is_market_validated,
                }
            )
        return Response(data)


class GoldMineClientStatsView(APIView):
    permission_classes = [MinSubscriptionTier("TIER_3")]

    def get(self, request):
        q = (request.query_params.get("q") or "").strip()
        category = request.query_params.get("category")
        min_price = request.query_params.get("min_price")
        max_price = request.query_params.get("max_price")

        filters = Q()
        if min_price:
            filters &= Q(average_price__gte=min_price)
        if max_price:
            filters &= Q(average_price__lte=max_price)
        if q:
            filters &= Q(representative_product__title__icontains=q)
        if category and category != "all":
            filters &= Q(representative_product__productcategory__category__id=category)

        stats = (
            UniqueProductCluster.objects.filter(filters)
            .values("total_competitors")
            .annotate(count=Count("cluster_id"))
            .order_by("total_competitors")
        )
        return Response({s["total_competitors"]: s["count"] for s in stats})

