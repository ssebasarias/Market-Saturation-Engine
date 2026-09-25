"""
URL routing for the market-saturation-engine API.

The endpoints the review UIs depend on:
  - Gold Mine (ranked opportunities)
  - Cluster Audit  (Tinder-style same/different review → trains the model)
  - Eval Annotation (builds the honest evaluation set)
  - Winner Pipeline (status / control)
  - API v2 (`/api/v2/`): winners v2, families, cluster detail, pair review
    (see `saturation_engine/views/v2/urls.py` and `docs/ui-v2.md`)
"""

from django.contrib import admin
from django.urls import include, path

from saturation_engine.views import (
    ClusterAuditDecideView,
    ClusterAuditNextView,
    EvalAnnotationDecideView,
    EvalAnnotationNextView,
    GoldMineClientStatsView,
    GoldMineClientView,
    WinnerPipelineKPIsView,
    WinnerPipelinePauseView,
    WinnerPipelineStartView,
    WinnerPipelineSummaryView,
)
from saturation_engine.views.overview import OverviewStatsView

urlpatterns = [
    path("admin/", admin.site.urls),

    # Dashboard headline KPIs
    path("api/overview/", OverviewStatsView.as_view()),

    # Gold Mine — ranked product opportunities
    path("api/gold-mine/", GoldMineClientView.as_view()),
    path("api/gold-mine/stats/", GoldMineClientStatsView.as_view()),

    # Cluster Audit — the Tinder match-review that rewards/penalizes the model
    path("api/admin/cluster-audit/next/", ClusterAuditNextView.as_view()),
    path("api/admin/cluster-audit/decide/", ClusterAuditDecideView.as_view()),

    # Eval Annotation — build the ground-truth evaluation set
    path("api/admin/eval-annotation/next/", EvalAnnotationNextView.as_view()),
    path("api/admin/eval-annotation/decide/", EvalAnnotationDecideView.as_view()),

    # Winner pipeline status / control
    path("api/winner-pipeline/kpis/", WinnerPipelineKPIsView.as_view()),
    path("api/winner-pipeline/summary/", WinnerPipelineSummaryView.as_view()),
    path("api/winner-pipeline/start/", WinnerPipelineStartView.as_view()),
    path("api/winner-pipeline/pause/", WinnerPipelinePauseView.as_view()),

    # API v2 — two-level clusters, distinct-supplier saturation, pair review
    path("api/v2/", include("saturation_engine.views.v2.urls")),
]
