"""
Market Scorer (Winner-v2 Bloque B / Producto Fase 2).

Combina el `winner_score` de Fase 1 con las senales de demanda externa
(Google Trends, ads, saturacion Shopify) recolectadas por los workers de
Fase 2, usando la API PURA de `services/market_opportunity.py`:

    signals = gather_external_signals(cluster)
    result  = compute_market_opportunity(float(cluster.winner_score), signals)

y persiste en el cluster:
    market_opportunity_score, market_opportunity_breakdown,
    is_market_validated, market_opportunity_updated_at.

Ademas, en cada ciclo toma un snapshot de saturacion interna (marketplace) y
calcula la alerta de saturacion creciente:
    MarketIntelligenceLog(source='marketplace', data_point='competitor_count',
                         value_numeric=total_competitors, cluster=...)
Si el conteo actual supera al mas antiguo de la ventana (SAT_GROWTH_WINDOW_DAYS)
por mas de SAT_GROWTH_THRESHOLD (fraccion), marca en el breakdown
`saturation_growing=True` (senal "se esta pegando, deja de ser oportunidad").

Diseno: NO toca la deteccion de Fase 1. El score es aditivo en un campo nuevo.
Sin N+1: lee clusters, computa, hace bulk_update por batch.

Ejecucion:
    python manage.py unified_product_winner --stage market_scorer
    python manage.py unified_product_winner --stage market_scorer --one-cycle
    python manage.py unified_product_winner --stage market_scorer --one-cycle --limit 50

Env vars:
    MARKET_SCORER_BATCH         (default 200) -- clusters por ciclo (bulk_update).
    MARKET_SCORER_STALE_HOURS   (default 6)   -- recomputa si updated_at NULL o
                                                 mas viejo que esto.
    MARKET_SCORER_IDLE_SLEEP    (default 90)  -- espera cuando no hay trabajo.
    SAT_GROWTH_WINDOW_DAYS      (default 21)  -- ventana de la alerta de saturacion.
    SAT_GROWTH_THRESHOLD        (default 0.5) -- crecimiento relativo (0.5 = +50%)
                                                 para marcar saturation_growing.
    MARKET_OPP_THRESHOLD        (default 0.55)-- (lo lee market_opportunity.py).
"""

from __future__ import annotations

import logging
import os
import pathlib
import sys
import time
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.db import close_old_connections
from django.db.models import Q
from django.utils import timezone

from saturation_engine.services.market_opportunity import (
    compute_market_opportunity,
    gather_external_signals,
)


# --------- Config por ENV ---------
def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except (TypeError, ValueError):
        return default


def _batch_size() -> int:
    return max(1, _int_env("MARKET_SCORER_BATCH", 200))


def _stale_hours() -> float:
    return _float_env("MARKET_SCORER_STALE_HOURS", 6.0)


def _idle_sleep() -> float:
    return _float_env("MARKET_SCORER_IDLE_SLEEP", 90.0)


def _sat_growth_window_days() -> float:
    return _float_env("SAT_GROWTH_WINDOW_DAYS", 21.0)


def _sat_growth_threshold() -> float:
    return _float_env("SAT_GROWTH_THRESHOLD", 0.5)


# --------- Logging (mismo patron que winner_scorer) ---------
LOG_DIR = pathlib.Path(os.getenv("LOG_DIR", "/app/logs"))
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    LOG_DIR = pathlib.Path(".")

logger = logging.getLogger("market_scorer")
logger.setLevel(logging.INFO)

if not logger.handlers:
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    try:
        fh = logging.FileHandler(LOG_DIR / "market_scorer.log", encoding="utf-8")
        fh.setFormatter(formatter)
        logger.addHandler(fh)
    except OSError:
        pass
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(formatter)
    logger.addHandler(ch)


# ===========================================================================
# ALERTA DE SATURACION CRECIENTE -- funcion pura sobre snapshots.
# ===========================================================================
def evaluate_saturation_growth(current_count, oldest_count, threshold: float) -> dict:
    """
    Compara el conteo actual de competidores con el mas antiguo de la ventana.

    Funcion PURA (testeable sin BD). Devuelve un dict con:
        {growing: bool, growth_ratio: float|None, oldest: int|None, current: int}

    Reglas de robustez:
      - Sin historico (oldest_count None) -> growing=False, ratio=None.
      - oldest_count <= 0 pero current > 0 -> growing=True (aparecio competencia
        donde no habia).
      - growth_ratio = (current - oldest) / oldest cuando oldest > 0.
      - growing = growth_ratio > threshold.
    """
    try:
        current = int(current_count) if current_count is not None else 0
    except (TypeError, ValueError):
        current = 0
    if current < 0:
        current = 0

    if oldest_count is None:
        return {"growing": False, "growth_ratio": None, "oldest": None, "current": current}

    try:
        oldest = int(oldest_count)
    except (TypeError, ValueError):
        oldest = 0

    if oldest <= 0:
        # De 0 (o desconocido como 0) a algo positivo => empezo a saturarse.
        growing = current > 0
        return {"growing": growing, "growth_ratio": None, "oldest": oldest, "current": current}

    growth_ratio = (current - oldest) / oldest
    return {
        "growing": growth_ratio > threshold,
        "growth_ratio": round(growth_ratio, 4),
        "oldest": oldest,
        "current": current,
    }


def _oldest_competitor_count_in_window(cluster, window_days: float):
    """
    Devuelve el value_numeric del MarketIntelligenceLog(marketplace/competitor_count)
    MAS ANTIGUO dentro de la ventana [now-window_days, now]. None si no hay
    historico en la ventana. Robusto a errores (None).
    """
    from saturation_engine.models.market_intelligence import MarketIntelligenceLog

    try:
        cutoff = timezone.now() - timedelta(days=window_days)
        log = (
            MarketIntelligenceLog.objects
            .filter(
                cluster=cluster,
                source="marketplace",
                data_point="competitor_count",
                snapshot_at__gte=cutoff,
            )
            .order_by("snapshot_at")
            .first()
        )
        if log is None or log.value_numeric is None:
            return None
        return int(float(log.value_numeric))
    except Exception:
        return None


def _snapshot_competitor_count(cluster):
    """
    Persiste el snapshot actual de total_competitors como evidencia de saturacion.
    Se hace ANTES de leer el historico para no contaminar el oldest del mismo
    ciclo (el snapshot nuevo tiene snapshot_at=now, no es el mas antiguo).
    Robusto: error -> no rompe el ciclo.
    """
    from saturation_engine.models.market_intelligence import MarketIntelligenceLog

    try:
        count = cluster.total_competitors if cluster.total_competitors is not None else 0
        MarketIntelligenceLog.objects.create(
            cluster=cluster,
            source="marketplace",
            data_point="competitor_count",
            value_numeric=count,
        )
    except Exception as e:  # noqa: BLE001
        logger.warning("  No se pudo snapshotear competitor_count de cluster %s: %s",
                       getattr(cluster, "cluster_id", "?"), e)


# ===========================================================================
# LOOP DEL WORKER
# ===========================================================================
def _fetch_stale_clusters(limit: int):
    """
    Clusters con winner_score poblado (>0) cuyo market_opportunity esta stale:
    market_opportunity_updated_at NULL o mas viejo que (now - stale_hours).
    Ordena NULLs primero.
    """
    from saturation_engine.models.clustering import UniqueProductCluster

    cutoff = timezone.now() - timedelta(hours=_stale_hours())
    qs = (
        UniqueProductCluster.objects
        .filter(is_discarded=False)
        .filter(winner_score__gt=0)
        .filter(
            Q(market_opportunity_updated_at__isnull=True)
            | Q(market_opportunity_updated_at__lt=cutoff)
        )
        .order_by("market_opportunity_updated_at", "cluster_id")[:limit]
    )
    return list(qs)


def run_cycle(batch_size=None) -> int:
    """
    Un ciclo: trae clusters stale, computa market_opportunity_score combinando
    winner_score + senales externas, evalua saturacion creciente, bulk_update.
    Devuelve cuantos clusters se actualizaron.
    """
    from saturation_engine.models.clustering import UniqueProductCluster

    batch_size = batch_size or _batch_size()
    clusters = _fetch_stale_clusters(batch_size)
    if not clusters:
        return 0

    window_days = _sat_growth_window_days()
    sat_threshold = _sat_growth_threshold()
    now = timezone.now()
    validated = 0
    growing_count = 0

    for cluster in clusters:
        # 1) Snapshot de saturacion interna ANTES de leer el historico.
        _snapshot_competitor_count(cluster)

        # 2) Alerta de saturacion creciente (oldest sigue siendo el viejo de la
        #    ventana; el snapshot recien creado es el mas reciente, no el oldest).
        oldest = _oldest_competitor_count_in_window(cluster, window_days)
        sat = evaluate_saturation_growth(
            cluster.total_competitors, oldest, sat_threshold,
        )

        # 3) Senales externas + score combinado (API pura).
        signals = gather_external_signals(cluster)
        result = compute_market_opportunity(float(cluster.winner_score or 0), signals)

        breakdown = dict(result["breakdown"])
        breakdown["saturation_growing"] = sat["growing"]
        breakdown["saturation_growth"] = {
            "growth_ratio": sat["growth_ratio"],
            "oldest_competitors": sat["oldest"],
            "current_competitors": sat["current"],
            "window_days": window_days,
            "threshold": sat_threshold,
        }

        cluster.market_opportunity_score = result["market_opportunity_score"]
        cluster.market_opportunity_breakdown = breakdown
        cluster.is_market_validated = result["is_market_validated"]
        cluster.market_opportunity_updated_at = now

        if result["is_market_validated"]:
            validated += 1
        if sat["growing"]:
            growing_count += 1

    UniqueProductCluster.objects.bulk_update(
        clusters,
        [
            "market_opportunity_score",
            "market_opportunity_breakdown",
            "is_market_validated",
            "market_opportunity_updated_at",
        ],
        batch_size=batch_size,
    )

    logger.info(
        "Scoreados %d clusters (%d validados, %d con saturacion creciente).",
        len(clusters), validated, growing_count,
    )
    return len(clusters)


# --------- COMMAND ---------
class Command(BaseCommand):
    help = "Market Scorer (Fase 2): combina winner_score + demanda externa + alerta de saturacion."

    def add_arguments(self, parser):
        parser.add_argument(
            "--one-cycle", action="store_true",
            help="Procesa un solo ciclo y sale (testing/smoke).",
        )
        parser.add_argument(
            "--limit", type=int, default=None,
            help="Override del batch (clusters por ciclo).",
        )

    def handle(self, *args, **options):
        one_cycle = options.get("one_cycle", False)
        limit = options.get("limit")
        batch = limit if limit is not None else _batch_size()

        logger.info(
            "MARKET SCORER iniciando (batch=%d, stale_hours=%.0f, "
            "sat_window=%.0fd, sat_threshold=%.2f, one_cycle=%s)",
            batch, _stale_hours(), _sat_growth_window_days(),
            _sat_growth_threshold(), one_cycle,
        )

        idle_sleep = _idle_sleep()
        try:
            while True:
                close_old_connections()
                try:
                    updated = run_cycle(batch)
                except Exception as e:  # noqa: BLE001
                    logger.error("Error en ciclo de market_scorer: %s", e)
                    import traceback
                    traceback.print_exc()
                    updated = 0

                if one_cycle:
                    logger.info("Saliendo (--one-cycle). Clusters actualizados: %d.", updated)
                    break

                if updated == 0:
                    logger.info("No hay clusters pendientes de market score. Sleep %ss...",
                                idle_sleep)
                    time.sleep(idle_sleep)
        except KeyboardInterrupt:
            logger.info("Detenido por usuario.")
