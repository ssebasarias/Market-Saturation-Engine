"""
Winner Scorer (Winner-v2 Fase 6b) — MVP A1.

Recorre `UniqueProductCluster` y computa un `winner_score` simple y auditable
basado SOLO en dos señales (NO sobreingeniar — decisión del plan):

    winner_score = 0.70 * saturation_score + 0.30 * margin_score

donde:
    saturation_score = 1 - min(total_competitors / SAT_REF, 1)
        -> menos competidores = mejor. Con SAT_REF=5, 0 competidores => 1.0,
           5+ competidores => 0.0.
    margin_score = min(avg_margin / MARGIN_REF, 1)
        -> avg_margin = promedio de (suggested_price - sale_price)/suggested_price
           sobre los members con precios validos. Con MARGIN_REF=0.40, un margen
           promedio del 40% o mas => 1.0.

`is_candidate = winner_score >= THRESHOLD` (THRESHOLD fijo 0.55, V1 NO aprendido).

NO incluye meta_scholar ni shopify_auditor (eso es Fase 2).

Ejecucion:
    python manage.py unified_product_winner --stage winner_scorer
    python manage.py unified_product_winner --stage winner_scorer --one-cycle   # smoke / testing

Env vars:
    WINNER_SAT_REF            (default 5)    -- referencia de saturacion.
    WINNER_SCORE_THRESHOLD    (default 0.55) -- umbral de is_candidate.
    WINNER_SCORER_BATCH       (default 200)  -- clusters por batch (update bulk).
    WINNER_SCORER_STALE_HOURS (default 1)    -- recomputa si updated_at es mas
                                                viejo que esto (o NULL).
    WINNER_SCORER_IDLE_SLEEP  (default 60)   -- espera cuando no hay trabajo.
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

# ─────── Constantes de la formula (MVP A1) ───────
MARGIN_REF = 0.40  # margen promedio que satura margin_score a 1.0


def _sat_ref() -> float:
    """Referencia de saturacion. Clamp a >=1 para no dividir por valores < 1."""
    try:
        v = float(os.getenv("WINNER_SAT_REF", "5"))
    except (TypeError, ValueError):
        v = 5.0
    return v if v >= 1.0 else 1.0


def _threshold() -> float:
    try:
        return float(os.getenv("WINNER_SCORE_THRESHOLD", "0.55"))
    except (TypeError, ValueError):
        return 0.55


def _batch_size() -> int:
    try:
        return max(1, int(os.getenv("WINNER_SCORER_BATCH", "200")))
    except (TypeError, ValueError):
        return 200


def _stale_hours() -> float:
    try:
        return float(os.getenv("WINNER_SCORER_STALE_HOURS", "1"))
    except (TypeError, ValueError):
        return 1.0


def _idle_sleep() -> float:
    try:
        return float(os.getenv("WINNER_SCORER_IDLE_SLEEP", "60"))
    except (TypeError, ValueError):
        return 60.0


# ─────── Logging (mismo patron que los demas workers) ───────
LOG_DIR = pathlib.Path(os.getenv("LOG_DIR", "/app/logs"))
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    LOG_DIR = pathlib.Path(".")

logger = logging.getLogger("winner_scorer")
logger.setLevel(logging.INFO)

if not logger.handlers:
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    try:
        fh = logging.FileHandler(LOG_DIR / "winner_scorer.log", encoding="utf-8")
        fh.setFormatter(formatter)
        logger.addHandler(fh)
    except OSError:
        pass
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(formatter)
    logger.addHandler(ch)


# ═══════════════════════════════════════════════════════════════════════════
# FUNCION PURA — testeable sin DB (recibe un cluster con members prefetcheados).
# ═══════════════════════════════════════════════════════════════════════════
def _clamp01(x: float) -> float:
    if x < 0.0:
        return 0.0
    if x > 1.0:
        return 1.0
    return x


def _members_of(cluster):
    """
    Devuelve los ProductClusterMembership del cluster. Usa el prefetch si
    existe (no dispara query). Robusto si la relacion esta vacia/ausente.
    """
    try:
        return list(cluster.members.all())
    except Exception:
        return []


def compute_avg_margin(members):
    """
    Margen promedio sobre members con precios VALIDOS:
      valido := suggested_price no None y > 0, sale_price no None.
      margin := (suggested - sale) / suggested, clamp a [0, 1].

    Un margen negativo (sale > suggested) se clampa a 0 (no premia perdidas).
    Devuelve (avg_margin, n_valid). Si no hay validos -> (0.0, 0).
    """
    margins = []
    for m in members:
        product = getattr(m, "product", None)
        if product is None:
            continue
        suggested = getattr(product, "suggested_price", None)
        sale = getattr(product, "sale_price", None)
        if suggested is None or sale is None:
            continue
        try:
            suggested_f = float(suggested)
            sale_f = float(sale)
        except (TypeError, ValueError):
            continue
        if suggested_f <= 0.0:
            continue
        margin = (suggested_f - sale_f) / suggested_f
        margins.append(_clamp01(margin))

    if not margins:
        return 0.0, 0
    return sum(margins) / len(margins), len(margins)


def compute_winner_score(cluster) -> dict:
    """
    Funcion pura. Computa el winner_score MVP A1 de un cluster.

    Robustez:
      - total_competitors None/0/negativo -> se trata como 0 competidores
        (saturation_score = 1.0). 0 o None no rompen la division.
      - Sin members con precios validos -> margin_score = 0.0.
      - Todo clampeado a [0, 1].

    Devuelve:
      {
        'winner_score': float (3 decimales),
        'breakdown': {
            'saturation_score', 'saturation_competitors',
            'margin_score', 'avg_margin', 'margin_members',
            'sat_ref', 'margin_ref', 'threshold',
        },
        'is_candidate': bool,
      }
    """
    sat_ref = _sat_ref()
    threshold = _threshold()

    raw_competitors = getattr(cluster, "total_competitors", None)
    try:
        competitors = int(raw_competitors) if raw_competitors is not None else 0
    except (TypeError, ValueError):
        competitors = 0
    if competitors < 0:
        competitors = 0

    sat_norm = _clamp01(competitors / sat_ref)
    saturation_score = _clamp01(1.0 - sat_norm)

    members = _members_of(cluster)
    avg_margin, margin_members = compute_avg_margin(members)
    margin_score = _clamp01(avg_margin / MARGIN_REF) if MARGIN_REF > 0 else 0.0

    winner_score = _clamp01(0.70 * saturation_score + 0.30 * margin_score)
    winner_score = round(winner_score, 3)

    return {
        "winner_score": winner_score,
        "breakdown": {
            "saturation_score": round(saturation_score, 4),
            "saturation_competitors": competitors,
            "margin_score": round(margin_score, 4),
            "avg_margin": round(avg_margin, 4),
            "margin_members": margin_members,
            "sat_ref": sat_ref,
            "margin_ref": MARGIN_REF,
            "threshold": threshold,
        },
        "is_candidate": winner_score >= threshold,
    }


# ═══════════════════════════════════════════════════════════════════════════
# LOOP DEL WORKER
# ═══════════════════════════════════════════════════════════════════════════
def _fetch_stale_clusters(limit: int):
    """
    Clusters que necesitan (re)scoring: winner_score_updated_at NULL o mas
    viejo que (now - stale_hours). prefetch_related de members->product para
    evitar N+1 al leer precios. Ordena por updated_at NULLs primero.
    """
    from saturation_engine.models import UniqueProductCluster

    cutoff = timezone.now() - timedelta(hours=_stale_hours())
    qs = (
        UniqueProductCluster.objects
        .filter(
            Q(winner_score_updated_at__isnull=True)
            | Q(winner_score_updated_at__lt=cutoff)
        )
        .filter(is_discarded=False)
        .prefetch_related("members__product")
        .order_by("winner_score_updated_at", "cluster_id")[:limit]
    )
    return list(qs)


def run_cycle(batch_size=None) -> int:
    """
    Un ciclo: trae clusters stale, computa el score, hace bulk_update.
    Devuelve cuantos clusters se actualizaron.
    """
    from saturation_engine.models import UniqueProductCluster

    batch_size = batch_size or _batch_size()
    clusters = _fetch_stale_clusters(batch_size)
    if not clusters:
        return 0

    now = timezone.now()
    candidates = 0
    for cluster in clusters:
        result = compute_winner_score(cluster)
        cluster.winner_score = result["winner_score"]
        cluster.winner_score_breakdown = result["breakdown"]
        cluster.is_candidate = result["is_candidate"]
        cluster.winner_score_updated_at = now
        if result["is_candidate"]:
            candidates += 1

    UniqueProductCluster.objects.bulk_update(
        clusters,
        ["winner_score", "winner_score_breakdown", "is_candidate", "winner_score_updated_at"],
        batch_size=batch_size,
    )

    logger.info(
        "📊 Scoreados %d clusters (%d candidatos, %d descartados por score).",
        len(clusters), candidates, len(clusters) - candidates,
    )
    return len(clusters)


# ─────── COMMAND ───────
class Command(BaseCommand):
    help = "Winner Scorer (Fase 6b): computa winner_score MVP A1 (saturacion + margen)."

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
            "🏆 WINNER SCORER iniciando (SAT_REF=%s, MARGIN_REF=%s, THRESHOLD=%s, batch=%d, one_cycle=%s)",
            _sat_ref(), MARGIN_REF, _threshold(), batch, one_cycle,
        )

        idle_sleep = _idle_sleep()
        try:
            while True:
                close_old_connections()
                try:
                    updated = run_cycle(batch)
                except Exception as e:  # noqa: BLE001
                    logger.error("❌ Error en ciclo de winner_scorer: %s", e)
                    import traceback
                    traceback.print_exc()
                    updated = 0

                if one_cycle:
                    logger.info("Saliendo (--one-cycle). Clusters actualizados: %d.", updated)
                    break

                if updated == 0:
                    logger.info("💤 No hay clusters pendientes de score. Sleep %ss...", idle_sleep)
                    time.sleep(idle_sleep)
        except KeyboardInterrupt:
            logger.info("⏹️  Detenido por usuario.")
