"""
Market Trender (Winner-v2 Bloque B / Producto Fase 2) — Google Trends real.

Recorre los clusters CANDIDATOS (`is_candidate=True`) y, por cada uno, arma un
keyword del concepto/producto y consulta **Google Trends vía `pytrends`** el
interés de búsqueda en Colombia (geo=CO) en los últimos 12 meses. El interés
medio (0-100) se persiste como evidencia:

    MarketIntelligenceLog(source='google_trends', data_point='trend_score',
                          value_numeric=<0-100>, value_text=<keyword>, cluster=...)

Ese log es exactamente lo que `gather_external_signals()` lee para alimentar el
`market_scorer`. Este worker SOLO recolecta demanda externa; el cálculo del
`market_opportunity_score` vive en `market_scorer`.

Robustez (crítica — Google Trends rate-limitea agresivamente):
  - pytrends NO instalado -> ImportError capturado: WARNING + se reporta la dep
    faltante y el worker termina/duerme limpio (NO crashea).
  - HTTP 429 / errores de red -> backoff exponencial + skip graceful del cluster.
  - Cache: NO re-consultar un keyword con un log reciente (< CACHE_DAYS).

Ejecución:
    python manage.py unified_product_winner --stage market_trender
    python manage.py unified_product_winner --stage market_trender --one-cycle
    python manage.py unified_product_winner --stage market_trender --one-cycle --limit 5

Env vars:
    MARKET_TRENDER_BATCH        (default 20)  -- clusters candidatos por ciclo.
    MARKET_TRENDER_GEO          (default CO)  -- geografía de Google Trends.
    MARKET_TRENDER_TIMEFRAME    (default 'today 12-m') -- ventana temporal.
    MARKET_TRENDER_CACHE_DAYS   (default 7)   -- no re-consultar keyword si hay
                                                 log mas nuevo que esto.
    MARKET_TRENDER_REQUEST_SLEEP(default 8)   -- segundos entre queries (anti-429).
    MARKET_TRENDER_BACKOFF_BASE (default 30)  -- segundos base del backoff en 429.
    MARKET_TRENDER_MAX_RETRIES  (default 3)   -- reintentos ante 429/red por keyword.
    MARKET_TRENDER_HL           (default 'es-CO') -- idioma de pytrends.
    MARKET_TRENDER_IDLE_SLEEP   (default 120) -- espera cuando no hay candidatos.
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


# ─────── Config por ENV ───────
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
    return max(1, _int_env("MARKET_TRENDER_BATCH", 20))


def _geo() -> str:
    return os.getenv("MARKET_TRENDER_GEO", "CO").strip() or "CO"


def _timeframe() -> str:
    return os.getenv("MARKET_TRENDER_TIMEFRAME", "today 12-m").strip() or "today 12-m"


def _cache_days() -> float:
    return _float_env("MARKET_TRENDER_CACHE_DAYS", 7.0)


def _request_sleep() -> float:
    return _float_env("MARKET_TRENDER_REQUEST_SLEEP", 8.0)


def _backoff_base() -> float:
    return _float_env("MARKET_TRENDER_BACKOFF_BASE", 30.0)


def _max_retries() -> int:
    return max(0, _int_env("MARKET_TRENDER_MAX_RETRIES", 3))


def _hl() -> str:
    return os.getenv("MARKET_TRENDER_HL", "es-CO").strip() or "es-CO"


def _idle_sleep() -> float:
    return _float_env("MARKET_TRENDER_IDLE_SLEEP", 120.0)


# ─────── Logging (mismo patrón que winner_scorer) ───────
LOG_DIR = pathlib.Path(os.getenv("LOG_DIR", "/app/logs"))
try:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
except OSError:
    LOG_DIR = pathlib.Path(".")

logger = logging.getLogger("market_trender")
logger.setLevel(logging.INFO)

if not logger.handlers:
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(message)s")
    try:
        fh = logging.FileHandler(LOG_DIR / "market_trender.log", encoding="utf-8")
        fh.setFormatter(formatter)
        logger.addHandler(fh)
    except OSError:
        pass
    ch = logging.StreamHandler(sys.stdout)
    ch.setFormatter(formatter)
    logger.addHandler(ch)


# ═══════════════════════════════════════════════════════════════════════════
# KEYWORD — función pura, testeable sin BD.
# ═══════════════════════════════════════════════════════════════════════════
# Tokens de basura logística/marketing que NO son del concepto del producto.
_KEYWORD_NOISE = (
    "envio prioritario", "envio gratis", "envío prioritario", "envío gratis",
    "oferta", "promocion", "promoción", "descuento", "nuevo", "importado",
    "importacion", "importación", "original", "garantizado", "x unidad",
    "unidad", "combo", "kit", "pack", "(", ")", "[", "]",
)


def build_keyword(cluster) -> str:
    """
    Deriva el keyword de Google Trends para un cluster.

    Prioridad (lo más "humano-buscable" primero):
      1. cluster.concept_name            ("Cobija Termica")
      2. representative_product.taxonomy_concept  ("Cobija")
      3. representative_product.title    (título crudo, truncado)

    Limpia ruido logístico/marketing y trunca a algo que Trends acepte sin
    devolver 0 por sobre-especificidad. Devuelve "" si no hay nada usable.
    """
    candidates = []
    concept = getattr(cluster, "concept_name", None)
    if concept and str(concept).strip():
        candidates.append(str(concept))

    product = getattr(cluster, "representative_product", None)
    if product is not None:
        tax = getattr(product, "taxonomy_concept", None)
        if tax and str(tax).strip():
            candidates.append(str(tax))
        title = getattr(product, "title", None)
        if title and str(title).strip():
            candidates.append(str(title))

    for raw in candidates:
        kw = _clean_keyword(raw)
        if kw:
            return kw
    return ""


def _clean_keyword(raw: str) -> str:
    """Normaliza: minúsculas, quita ruido, colapsa espacios, trunca a 5 palabras."""
    text = (raw or "").lower().strip()
    if not text:
        return ""
    for noise in _KEYWORD_NOISE:
        text = text.replace(noise, " ")
    # colapsar espacios
    words = [w for w in text.split() if w]
    if not words:
        return ""
    # Google Trends rinde mejor con frases cortas; máximo 5 palabras.
    cleaned = " ".join(words[:5]).strip()
    return cleaned


# ═══════════════════════════════════════════════════════════════════════════
# CACHE — ¿ya consultamos este keyword recientemente?
# ═══════════════════════════════════════════════════════════════════════════
def has_recent_trend_log(cluster, keyword: str, cache_days: float) -> bool:
    """
    True si existe un MarketIntelligenceLog google_trends/trend_score para este
    cluster, con el mismo keyword (value_text), más nuevo que (now - cache_days).
    Robusto: cualquier error → False (mejor re-consultar que asumir cache).
    """
    from saturation_engine.models.market_intelligence import MarketIntelligenceLog

    try:
        cutoff = timezone.now() - timedelta(days=cache_days)
        return (
            MarketIntelligenceLog.objects
            .filter(
                cluster=cluster,
                source="google_trends",
                data_point="trend_score",
                value_text=keyword,
                snapshot_at__gte=cutoff,
            )
            .exists()
        )
    except Exception:
        return False


# ═══════════════════════════════════════════════════════════════════════════
# pytrends — cliente lazy. Import diferido para que el worker no crashee si la
# dependencia falta; se reporta como WARNING.
# ═══════════════════════════════════════════════════════════════════════════
class TrendsUnavailable(Exception):
    """pytrends no instalado / no importable."""


class TrendsRateLimited(Exception):
    """Google Trends devolvió 429 (o equivalente)."""


def _load_pytrends():
    """Importa pytrends de forma lazy. Lanza TrendsUnavailable si no está."""
    try:
        from pytrends.request import TrendReq  # noqa: WPS433
    except ImportError as e:
        raise TrendsUnavailable(str(e)) from e
    return TrendReq


def _is_rate_limit_error(exc: Exception) -> bool:
    """Detecta 429 / TooManyRequests de pytrends o de la capa HTTP subyacente."""
    name = exc.__class__.__name__.lower()
    msg = str(exc).lower()
    if "toomanyrequests" in name or "ratelimit" in name:
        return True
    if "429" in msg or "too many requests" in msg or "rate limit" in msg:
        return True
    # pytrends a veces envuelve el status en response
    resp = getattr(exc, "response", None)
    if resp is not None and getattr(resp, "status_code", None) == 429:
        return True
    return False


def fetch_trend_score(keyword: str, *, geo: str, timeframe: str, hl: str,
                      trend_req_cls=None) -> float:
    """
    Consulta Google Trends para *keyword* y devuelve el interés MEDIO (0-100).

    - trend_req_cls: inyectable para tests (default = pytrends.request.TrendReq).
    - Lanza TrendsUnavailable si pytrends no está, TrendsRateLimited en 429.
    - Devuelve None si Trends no tiene datos para el keyword (interés 0/vacío).
    """
    if not keyword:
        return None

    if trend_req_cls is None:
        trend_req_cls = _load_pytrends()

    try:
        pytrends = trend_req_cls(hl=hl, tz=300, timeout=(10, 25))
        pytrends.build_payload([keyword], cat=0, timeframe=timeframe, geo=geo)
        df = pytrends.interest_over_time()
    except TrendsUnavailable:
        raise
    except Exception as e:  # noqa: BLE001
        if _is_rate_limit_error(e):
            raise TrendsRateLimited(str(e)) from e
        raise

    if df is None or df.empty or keyword not in df.columns:
        return None

    series = df[keyword]
    # pytrends agrega columna 'isPartial'; la serie del keyword es numérica.
    try:
        mean_interest = float(series.mean())
    except (TypeError, ValueError):
        return None

    # Clamp a [0, 100] por seguridad.
    if mean_interest < 0:
        mean_interest = 0.0
    if mean_interest > 100:
        mean_interest = 100.0
    return round(mean_interest, 2)


def persist_trend_log(cluster, keyword: str, trend_score: float):
    """Guarda la evidencia de demanda en MarketIntelligenceLog."""
    from saturation_engine.models.market_intelligence import MarketIntelligenceLog

    MarketIntelligenceLog.objects.create(
        cluster=cluster,
        source="google_trends",
        data_point="trend_score",
        value_text=keyword,
        value_numeric=trend_score,
    )


# ═══════════════════════════════════════════════════════════════════════════
# LOOP DEL WORKER
# ═══════════════════════════════════════════════════════════════════════════
def _fetch_candidate_clusters(limit: int):
    """
    Clusters candidatos pendientes de análisis de trends.
    Prioriza los que NUNCA fueron analizados (analysis_level=0) y los más
    recientes. select_related del representative_product para evitar N+1 al
    construir el keyword.
    """
    from saturation_engine.models.clustering import UniqueProductCluster

    qs = (
        UniqueProductCluster.objects
        .filter(is_candidate=True, is_discarded=False)
        .select_related("representative_product")
        .order_by("analysis_level", "-updated_at", "cluster_id")[:limit]
    )
    return list(qs)


def run_cycle(batch_size=None, *, trend_req_cls=None) -> dict:
    """
    Un ciclo del market_trender. Devuelve un dict con métricas del ciclo:
        {processed, persisted, cached, skipped_no_keyword, rate_limited,
         unavailable}.

    Si pytrends no está disponible, sale temprano marcando unavailable=True
    (NO crashea, NO recorre clusters consultando nada).
    """
    batch_size = batch_size or _batch_size()
    stats = {
        "processed": 0, "persisted": 0, "cached": 0,
        "skipped_no_keyword": 0, "rate_limited": 0, "unavailable": False,
    }

    # Carga lazy una vez por ciclo: si falta, reporta y aborta el ciclo limpio.
    if trend_req_cls is None:
        try:
            trend_req_cls = _load_pytrends()
        except TrendsUnavailable as e:
            logger.warning(
                "⚠️  pytrends no disponible (%s). Instala 'pytrends>=4.9.0'. "
                "El market_trender no recolectará demanda externa este ciclo.", e,
            )
            stats["unavailable"] = True
            return stats

    clusters = _fetch_candidate_clusters(batch_size)
    if not clusters:
        return stats

    geo, timeframe, hl = _geo(), _timeframe(), _hl()
    cache_days = _cache_days()
    request_sleep = _request_sleep()
    backoff_base = _backoff_base()
    max_retries = _max_retries()

    for cluster in clusters:
        stats["processed"] += 1
        keyword = build_keyword(cluster)
        if not keyword:
            stats["skipped_no_keyword"] += 1
            logger.info("  ⏭️  Cluster %s sin keyword usable; skip.", cluster.cluster_id)
            continue

        if has_recent_trend_log(cluster, keyword, cache_days):
            stats["cached"] += 1
            logger.info("  💾 Cluster %s '%s' cacheado (<%.0fd); skip.",
                        cluster.cluster_id, keyword, cache_days)
            continue

        score = _query_with_backoff(
            keyword, geo=geo, timeframe=timeframe, hl=hl,
            trend_req_cls=trend_req_cls, max_retries=max_retries,
            backoff_base=backoff_base, stats=stats,
        )
        if score is None:
            # Puede ser: sin datos en Trends, o rate-limit agotado. Ya logueado.
            continue

        try:
            persist_trend_log(cluster, keyword, score)
            stats["persisted"] += 1
            logger.info("  📈 Cluster %s '%s' -> trend_score=%.1f (geo=%s)",
                        cluster.cluster_id, keyword, score, geo)
        except Exception as e:  # noqa: BLE001
            logger.error("  ❌ Error persistiendo trend de cluster %s: %s",
                         cluster.cluster_id, e)

        # Throttle entre queries para no gatillar 429.
        time.sleep(request_sleep)

    return stats


def _query_with_backoff(keyword, *, geo, timeframe, hl, trend_req_cls,
                        max_retries, backoff_base, stats):
    """
    Consulta fetch_trend_score con reintentos + backoff exponencial en 429.
    Devuelve el score (float) o None (sin datos / rate-limit agotado / error).
    """
    attempt = 0
    while True:
        try:
            return fetch_trend_score(
                keyword, geo=geo, timeframe=timeframe, hl=hl,
                trend_req_cls=trend_req_cls,
            )
        except TrendsUnavailable as e:
            # No debería pasar aquí (ya validamos), pero por robustez:
            logger.warning("  ⚠️  pytrends desapareció a mitad de ciclo: %s", e)
            stats["unavailable"] = True
            return None
        except TrendsRateLimited as e:
            stats["rate_limited"] += 1
            attempt += 1
            if attempt > max_retries:
                logger.warning(
                    "  🚦 429 persistente en '%s' tras %d intentos; skip graceful.",
                    keyword, max_retries,
                )
                return None
            wait = backoff_base * (2 ** (attempt - 1))
            logger.warning(
                "  🚦 429 en '%s' (intento %d/%d). Backoff %.0fs. Detalle: %s",
                keyword, attempt, max_retries, wait, e,
            )
            time.sleep(wait)
        except Exception as e:  # noqa: BLE001
            logger.error("  ❌ Error consultando Trends '%s': %s", keyword, e)
            return None


# ─────── COMMAND ───────
class Command(BaseCommand):
    help = "Market Trender (Fase 2): demanda externa vía Google Trends (pytrends)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--one-cycle", action="store_true",
            help="Procesa un solo ciclo y sale (testing/smoke).",
        )
        parser.add_argument(
            "--limit", type=int, default=None,
            help="Override del batch (clusters candidatos por ciclo).",
        )

    def handle(self, *args, **options):
        one_cycle = options.get("one_cycle", False)
        limit = options.get("limit")
        batch = limit if limit is not None else _batch_size()

        logger.info(
            "🚀 MARKET TRENDER iniciando (geo=%s, timeframe=%s, batch=%d, "
            "cache_days=%.0f, one_cycle=%s)",
            _geo(), _timeframe(), batch, _cache_days(), one_cycle,
        )

        idle_sleep = _idle_sleep()
        try:
            while True:
                close_old_connections()
                try:
                    stats = run_cycle(batch)
                except Exception as e:  # noqa: BLE001
                    logger.error("❌ Error en ciclo de market_trender: %s", e)
                    import traceback
                    traceback.print_exc()
                    stats = {"processed": 0, "persisted": 0, "unavailable": False}

                if stats.get("unavailable"):
                    logger.warning(
                        "⚠️  market_trender sin pytrends. Durmiendo %ss antes de reintentar.",
                        idle_sleep,
                    )
                    if one_cycle:
                        break
                    time.sleep(idle_sleep)
                    continue

                logger.info(
                    "📊 Ciclo: %d procesados, %d persistidos, %d cacheados, "
                    "%d sin keyword, %d rate-limited.",
                    stats.get("processed", 0), stats.get("persisted", 0),
                    stats.get("cached", 0), stats.get("skipped_no_keyword", 0),
                    stats.get("rate_limited", 0),
                )

                if one_cycle:
                    logger.info("Saliendo (--one-cycle).")
                    break

                if stats.get("processed", 0) == 0:
                    logger.info("💤 Sin candidatos pendientes. Sleep %ss...", idle_sleep)
                    time.sleep(idle_sleep)
        except KeyboardInterrupt:
            logger.info("⏹️  Detenido por usuario.")
