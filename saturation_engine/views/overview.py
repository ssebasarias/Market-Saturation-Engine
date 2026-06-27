"""Lightweight overview endpoint: real KPIs for the dashboard landing."""

from django.db.models import Count
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine.models import (
    ClusterDecisionLog,
    DeciderModelVersion,
    Product,
    ProductClusterMembership,
    UniqueProductCluster,
)


class OverviewStatsView(APIView):
    """GET /api/overview/ — headline numbers computed live from the database."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        multi = (
            ProductClusterMembership.objects.values("cluster_id")
            .annotate(n=Count("product_id"))
            .filter(n__gt=1)
            .count()
        )
        decider = DeciderModelVersion.objects.filter(is_active=True).order_by("-version_id").first()
        return Response({
            "products": Product.objects.count(),
            "clusters": UniqueProductCluster.objects.count(),
            "multi_member_clusters": multi,
            "candidates": UniqueProductCluster.objects.filter(is_candidate=True).count(),
            "pairwise_decisions": ClusterDecisionLog.objects.count(),
            "needs_audit": ProductClusterMembership.objects.filter(match_method="NEEDS_AUDIT").count(),
            "decider": {
                "version": getattr(decider, "version_id", None),
                "f1_macro": float(getattr(decider, "f1_macro", 0) or 0) if decider else None,
                "n_train": getattr(decider, "n_train", None) if decider else None,
            },
        })
