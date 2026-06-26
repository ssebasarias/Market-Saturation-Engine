import os
from datetime import datetime, time as dt_time, timedelta

from django.utils import timezone
from django.db.models import Q
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from saturation_engine._compat.docker_utils import control_container, get_docker_logs, get_container_stats
from saturation_engine._compat.permissions import IsAdminRole
from saturation_engine._compat.pipeline_lock import (
    OWNER_WINNERS,
    acquire_or_refresh_heavy_lock,
    get_heavy_lock_owner,
    is_winners_window,
    release_heavy_lock,
)

# Ventana winners: opens 18:00, closes 05:59 (local; the daytime workload takes over at 06:00)
WINDOW_OPEN_TIME = dt_time(18, 0)
WINDOW_CLOSE_TIME = dt_time(5, 59)


def _winner_window_times():
    """
    Calcula current_local_time, window_open_until y next_window_opens_at
    en la zona horaria del servidor.
    """
    now = timezone.localtime(timezone.now(), timezone.get_current_timezone())
    today = now.date()
    current_local_time = now.strftime("%H:%M")
    current_local_iso = now.isoformat()

    if is_winners_window():
        if now.hour >= 18:
            window_open_until_dt = datetime.combine(
                today + timedelta(days=1), WINDOW_CLOSE_TIME, tzinfo=now.tzinfo
            )
        else:
            window_open_until_dt = datetime.combine(today, WINDOW_CLOSE_TIME, tzinfo=now.tzinfo)
        window_open_until = window_open_until_dt.strftime("%H:%M")
        window_open_until_iso = window_open_until_dt.isoformat()
        next_window_opens_at = None
        next_window_opens_at_iso = None
    else:
        window_open_until = None
        window_open_until_iso = None
        next_window_opens_at_dt = datetime.combine(today, WINDOW_OPEN_TIME, tzinfo=now.tzinfo)
        next_window_opens_at = next_window_opens_at_dt.strftime("%H:%M")
        next_window_opens_at_iso = next_window_opens_at_dt.isoformat()

    return {
        "current_local_time": current_local_time,
        "current_local_iso": current_local_iso,
        "window_open_until": window_open_until,
        "window_open_until_iso": window_open_until_iso,
        "next_window_opens_at": next_window_opens_at,
        "next_window_opens_at_iso": next_window_opens_at_iso,
    }


WINNER_CONTAINERS = {
    "scraper": "mse_scraper",
    "loader": "mse_loader",
    "vectorizer": "mse_vectorizer",
    "classifier": "mse_classifier",
    "classifier_2": "mse_classifier_2",
    "clusterizer": "mse_clusterizer",
    "market_trender": "mse_market_trender",
    "meta_scholar": "mse_meta_scholar",
    "shopify_auditor": "mse_shopify_auditor",
}

# Contenedores que se inician/pausan por ventana horaria 18:00–05:59
WINNER_CORE_IDS = ("scraper", "loader", "vectorizer", "classifier", "classifier_2", "clusterizer")


def _inspect_queue_lengths():
    """Longitudes de la cola ARQ (Redis). Reporta la cola por defecto.

    ARQ no expone counts de "active/reserved/scheduled" como Celery; usamos
    el LLEN de la lista de la cola como proxy del backlog (jobs encolados
    pendientes de ser tomados por un worker).
    """
    try:
        from redis import Redis
        from django.conf import settings as dj_settings
        from arq.constants import default_queue_name

        redis_url = getattr(dj_settings, "REDIS_URL", None) or os.environ.get(
            "REDIS_URL", "redis://redis:6379/0"
        )
        client = Redis.from_url(redis_url)
        backlog = int(client.llen(default_queue_name) or 0)
        return {"active": 0, "reserved": backlog, "scheduled": 0}
    except Exception:
        return {"active": 0, "reserved": 0, "scheduled": 0}




def _recent_errors(max_lines=20):
    """Últimas líneas de log del worker ARQ que contienen error/exception/traceback/fail."""
    raw = get_docker_logs("mse_arq_worker", tail=200)
    keywords = ("error", "exception", "traceback", "fail")
    out = []
    for line in (raw or []):
        low = (line if isinstance(line, str) else str(line)).lower()
        if any(k in low for k in keywords):
            out.append(line if isinstance(line, str) else str(line))
    return out[-max_lines:] if len(out) > max_lines else out


def _winner_kpis():
    """KPIs desde BD: totales y últimas 24 h (opción B)."""
    from saturation_engine.models.product import Product, ProductEmbedding
    from saturation_engine.models.clustering import ProductClusterMembership

    tz_now = timezone.localtime(timezone.now(), timezone.get_current_timezone())
    since_24h = tz_now - timedelta(hours=24)

    products_total = Product.objects.count()
    products_vectorized = ProductEmbedding.objects.exclude(embedding_visual__isnull=True).count()
    products_clusterized = ProductClusterMembership.objects.count()
    products_classified = Product.objects.exclude(
        Q(taxonomy_concept__isnull=True) | Q(taxonomy_concept="")
    ).count()

    products_loaded_last_24h = Product.objects.filter(created_at__gte=since_24h).count()
    products_vectorized_last_24h = ProductEmbedding.objects.filter(
        processed_at__gte=since_24h
    ).count()
    products_clusterized_last_24h = ProductClusterMembership.objects.filter(
        cluster__updated_at__gte=since_24h
    ).count()
    products_classified_last_24h = Product.objects.filter(
        updated_at__gte=since_24h
    ).exclude(
        Q(taxonomy_concept__isnull=True) | Q(taxonomy_concept="")
    ).count()

    return {
        "products_total": products_total,
        "products_vectorized": products_vectorized,
        "products_clusterized": products_clusterized,
        "products_classified": products_classified,
        "products_loaded_last_24h": products_loaded_last_24h,
        "products_vectorized_last_24h": products_vectorized_last_24h,
        "products_clusterized_last_24h": products_clusterized_last_24h,
        "products_classified_last_24h": products_classified_last_24h,
    }


class WinnerPipelineKPIsView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        return Response(_winner_kpis())


class WinnerPipelineSummaryView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        queue = _inspect_queue_lengths()
        lock_owner = get_heavy_lock_owner()
        window_times = _winner_window_times()
        recent_errors = _recent_errors(max_lines=20)
        # Estado de los 3 contenedores (scraper, loader, vectorizer) desde Docker
        scraper_stats = get_container_stats(WINNER_CONTAINERS["scraper"])
        loader_stats = get_container_stats(WINNER_CONTAINERS["loader"])
        vectorizer_stats = get_container_stats(WINNER_CONTAINERS["vectorizer"])
        scraper_active = (scraper_stats or {}).get("status") == "running"
        loader_active = (loader_stats or {}).get("status") == "running"
        vectorizer_active = (vectorizer_stats or {}).get("status") == "running"
        return Response({
            "running": lock_owner == OWNER_WINNERS,
            "lock_owner": lock_owner,
            "window_open": is_winners_window(),
            "queue": queue,
            "queue_lag": queue["reserved"] + queue["scheduled"],
            "schedule": {"start_at": "18:00", "pause_at": "05:59"},
            "scraper_active": scraper_active,
            "loader_active": loader_active,
            "vectorizer_active": vectorizer_active,
            "active_task_count": sum([scraper_active, loader_active, vectorizer_active]),
            "current_local_time": window_times["current_local_time"],
            "current_local_iso": window_times["current_local_iso"],
            "window_open_until": window_times["window_open_until"],
            "window_open_until_iso": window_times["window_open_until_iso"],
            "next_window_opens_at": window_times["next_window_opens_at"],
            "next_window_opens_at_iso": window_times["next_window_opens_at_iso"],
            "recent_errors": recent_errors,
        })


class WinnerPipelineStartView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request):
        if not is_winners_window():
            return Response(
                {"error": "Fuera de ventana winners (18:00-06:00)."},
                status=status.HTTP_409_CONFLICT,
            )
        if not acquire_or_refresh_heavy_lock(OWNER_WINNERS, ttl_seconds=43200):
            return Response(
                {"error": "heavy_pipeline_lock ocupado por otro flujo."},
                status=status.HTTP_409_CONFLICT,
            )
        results = {}
        for key in WINNER_CORE_IDS:
            container_name = WINNER_CONTAINERS[key]
            ok, msg = control_container(container_name, "start")
            results[key] = {"success": ok, "message": msg}
        return Response({"status": "started", "results": results})


class WinnerPipelinePauseView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request):
        results = {}
        for key in WINNER_CORE_IDS:
            container_name = WINNER_CONTAINERS[key]
            ok, msg = control_container(container_name, "stop")
            results[key] = {"success": ok, "message": msg}
        release_heavy_lock(owner=OWNER_WINNERS)
        return Response({"status": "paused", "results": results})

