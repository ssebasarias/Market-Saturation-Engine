"""Scheduler for automatic operation of the saturation pipeline.

The pipeline is compute-heavy, so it runs inside a strict nightly window
(18:00–05:59 local). Outside the window the heavy lock is released so the
daytime workload owns the shared resources.
- 18:00: start ingestion, loader, vectorizer, classifier(s), clusterizer.
- 05:59: stop all of them and hand the lock back to the daytime workload.

The `_sync` functions are invoked from ARQ jobs.
"""

import logging

logger = logging.getLogger(__name__)

from saturation_engine._compat.docker_utils import control_container
from saturation_engine._compat.pipeline_lock import (
    OWNER_DAYTIME,
    OWNER_WINNERS,
    acquire_or_refresh_heavy_lock,
    is_winners_window,
    release_heavy_lock,
)

# Containers started/paused on the nightly window (18:00–05:59).
WINNER_CORE_CONTAINERS = [
    "mse_ingestion",
    "mse_loader",
    "mse_vectorizer",
    "mse_classifier",
    "mse_classifier_2",
    "mse_clusterizer",
]


def run_scheduled_start_winner_pipeline_sync():
    """Inicio del pipeline Winner (sync). Invocable desde ARQ o Celery."""
    if not is_winners_window():
        release_heavy_lock(OWNER_WINNERS)
        return {"status": "skipped", "reason": "outside_winners_window"}
    release_heavy_lock(OWNER_DAYTIME)
    if not acquire_or_refresh_heavy_lock(OWNER_WINNERS, ttl_seconds=43200):
        return {"status": "skipped", "reason": "heavy_lock_busy"}
    try:
        results = {}
        for container_name in WINNER_CORE_CONTAINERS:
            ok, msg = control_container(container_name, "start")
            results[container_name] = {"success": ok, "message": msg}
        return {"status": "started", "results": results}
    except Exception as e:
        logger.exception("scheduled_start_winner_pipeline error: %s", e)
        return {"status": "error", "error": str(e)}


def run_scheduled_pause_winner_pipeline_sync():
    """Pausa del pipeline Winner (sync). Invocable desde ARQ o Celery."""
    try:
        results = {}
        for container_name in WINNER_CORE_CONTAINERS:
            ok, msg = control_container(container_name, "stop")
            results[container_name] = {"success": ok, "message": msg}
        release_heavy_lock(owner=OWNER_WINNERS)
        return {"status": "paused", "results": results}
    except Exception as e:
        logger.exception("scheduled_pause_winner_pipeline error: %s", e)
        release_heavy_lock(owner=OWNER_WINNERS)
        return {"status": "error", "error": str(e)}

