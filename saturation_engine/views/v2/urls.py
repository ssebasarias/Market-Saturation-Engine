"""Routes of the v2 API, mounted under ``/api/v2/`` by ``config/urls.py``."""

from django.urls import path

from .catalog import CatalogTypesV2View
from .clusters import ClusterV2DetailView, FamiliesV2View
from .meta import AdProbeQueueView, AdProbesView
from .overview import BuildsV2View, OverviewV2View
from .review import ReviewPairsView, ReviewStatsView
from .winners import WinnersV2View

urlpatterns = [
    path("overview/", OverviewV2View.as_view(), name="v2-overview"),
    path("builds/", BuildsV2View.as_view(), name="v2-builds"),
    path("winners/", WinnersV2View.as_view(), name="v2-winners"),
    path("clusters/<int:cluster_id>/", ClusterV2DetailView.as_view(), name="v2-cluster-detail"),
    path("families/", FamiliesV2View.as_view(), name="v2-families"),
    path("catalog/", CatalogTypesV2View.as_view(), name="v2-catalog"),
    path("review/pairs/", ReviewPairsView.as_view(), name="v2-review-pairs"),
    path("meta/probes/", AdProbesView.as_view(), name="v2-meta-probes"),
    path("meta/queue/", AdProbeQueueView.as_view(), name="v2-meta-queue"),
    path("review/stats/", ReviewStatsView.as_view(), name="v2-review-stats"),
]
