"""
market_opportunity.py — Combinador market_opportunity_score (Bloque B, winner-v2)

Fórmula V1 (de docs/winner-v2/01-decisiones.md, NO modificar pesos sin aprobar):

    market_opportunity_score = 0.60 * winner_score
                             + 0.40 * external_demand_score

    external_demand_score = clamp01(
          0.55 * trend_norm           # Google Trends [0,1]
        + 0.30 * ads_validation       # competidores con ads [0,1]
        - 0.25 * external_saturation  # saturación Shopify [0,1]
    )

    # Sin datos externos → external_demand_score = 0
    # → market_opportunity = 0.60 * winner_score  (graceful degradation)

    is_market_validated = market_opportunity_score >= MARKET_OPP_THRESHOLD (default 0.55)

Filosofía de diseño (espejo de feature_builder.py):
  - compute_market_opportunity: función PURA, determinista, testeable sin BD.
  - gather_external_signals: thin IO layer, robusta a ausencia total de datos.

Normalización de señales desde modelos (gather_external_signals):
  - trend_norm: MarketIntelligenceLog(source='google_trends', data_point='trend_score')
      .value_numeric (0-100 marketplace/Google) → dividido por 100 para [0,1].
  - ads_validation: MarketAnalysisReport.competitors_with_ads / max(direct+indirect, 1)
      clampado a [0,1].
  - external_saturation: MarketAnalysisReport.market_saturation_score (ya en [0,1] según
      el model — field es FloatField default 0.0).
"""
from __future__ import annotations

import os
from typing import Optional

# ---------------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------------

_W_WINNER: float = 0.60   # peso Fase 1 (winner_score)
_W_EXTERNAL: float = 0.40  # peso demanda externa

_W_TREND: float = 0.55     # sub-peso Google Trends dentro del external_demand_score
_W_ADS: float = 0.30       # sub-peso ads_validation
_W_SAT: float = 0.25       # sub-peso de penalización por saturación externa

# Umbral de validación (configurable vía env sin reiniciar)
def _get_threshold() -> float:
    return float(os.environ.get("MARKET_OPP_THRESHOLD", "0.55"))


# ---------------------------------------------------------------------------
# Utilidades
# ---------------------------------------------------------------------------

def _clamp01(v: float) -> float:
    """Recorta v al rango [0, 1]."""
    return max(0.0, min(1.0, v))


def _safe_float(value, default: float = 0.0) -> float:
    """Convierte value a float. None, NaN, excepciones → default."""
    if value is None:
        return default
    try:
        f = float(value)
        # rechaza inf y nan
        if f != f or f == float("inf") or f == float("-inf"):
            return default
        return f
    except (TypeError, ValueError):
        return default


# ---------------------------------------------------------------------------
# Función PURA — testeable sin BD
# ---------------------------------------------------------------------------

def compute_market_opportunity(
    winner_score: float,
    signals: dict,
) -> dict:
    """
    Calcula el market_opportunity_score para un cluster.

    Parámetros
    ----------
    winner_score : float
        Score de Fase 1 (UniqueProductCluster.winner_score o equivalente).
        Se clampea a [0, 1] internamente.
    signals : dict
        Señales externas normalizadas a [0, 1].  Keys opcionales:
          - 'trend_norm'          : interés Google Trends (0=nada, 1=máximo)
          - 'ads_validation'      : fracción de competidores con ads activos
          - 'external_saturation' : saturación Shopify (0=sin competencia, 1=saturado)
        Valores None o ausentes → 0 (graceful degradation).

    Retorna
    -------
    dict con:
        'market_opportunity_score' : float en [0, 1], redondeado a 3 decimales
        'is_market_validated'      : bool (score >= MARKET_OPP_THRESHOLD)
        'breakdown'                : dict con sub-componentes para auditoría
    """
    # --- sanitizar entradas ---
    ws = _clamp01(_safe_float(winner_score))

    trend_norm          = _clamp01(_safe_float(signals.get("trend_norm"), default=0.0))
    ads_validation      = _clamp01(_safe_float(signals.get("ads_validation"), default=0.0))
    external_saturation = _clamp01(_safe_float(signals.get("external_saturation"), default=0.0))

    # --- external_demand_score ---
    raw_external = (
        _W_TREND * trend_norm
        + _W_ADS  * ads_validation
        - _W_SAT  * external_saturation
    )
    external_demand_score = _clamp01(raw_external)

    # --- score final ---
    winner_component = _W_WINNER * ws
    raw_score = winner_component + _W_EXTERNAL * external_demand_score
    # El score combinado puede superar 1.0 en principio solo si winner_score=1 y
    # external=1 → 0.60+0.40=1.0 (exactamente 1). Pero clampamos por robustez.
    score = round(_clamp01(raw_score), 3)

    threshold = _get_threshold()
    is_validated = score >= threshold

    breakdown = {
        "winner_component":     round(winner_component, 5),
        "external_demand_score": round(external_demand_score, 5),
        "trend_norm":            round(trend_norm, 5),
        "ads_validation":        round(ads_validation, 5),
        "external_saturation":   round(external_saturation, 5),
        "weights": {
            "w_winner":   _W_WINNER,
            "w_external": _W_EXTERNAL,
            "w_trend":    _W_TREND,
            "w_ads":      _W_ADS,
            "w_sat":      _W_SAT,
        },
    }

    return {
        "market_opportunity_score": score,
        "is_market_validated":      is_validated,
        "breakdown":                breakdown,
    }


# ---------------------------------------------------------------------------
# Función IO — thin wrapper sobre los modelos de BD
# ---------------------------------------------------------------------------

def gather_external_signals(cluster) -> dict:
    """
    Lee los últimos registros de mercado para *cluster* y normaliza a [0, 1].

    Señales que recoge:
    - trend_norm: último MarketIntelligenceLog(source='google_trends',
          data_point='trend_score').value_numeric → / 100.
    - ads_validation: último MarketAnalysisReport.competitors_with_ads
          / max(direct + indirect, 1) → clamped [0, 1].
    - external_saturation: último MarketAnalysisReport.market_saturation_score
          (campo ya en [0, 1]).

    Robusta a ausencia total de datos: retorna {'trend_norm': 0, ...} → 0.

    Parámetro
    ---------
    cluster : UniqueProductCluster
        Instancia Django ORM (puede ser None o sin reports → retorna todo 0).
    """
    defaults: dict = {
        "trend_norm": 0.0,
        "ads_validation": 0.0,
        "external_saturation": 0.0,
    }

    if cluster is None:
        return defaults

    try:
        _gather_trend(cluster, defaults)
    except Exception:
        pass  # fallo silencioso → señal = 0

    try:
        _gather_report_signals(cluster, defaults)
    except Exception:
        pass

    return defaults


def _gather_trend(cluster, out: dict) -> None:
    """Extrae trend_norm desde MarketIntelligenceLog."""
    from saturation_engine.models.market_intelligence import MarketIntelligenceLog

    log = (
        MarketIntelligenceLog.objects
        .filter(
            cluster=cluster,
            source="google_trends",
            data_point="trend_score",
        )
        .order_by("-snapshot_at")
        .first()
    )
    if log is None or log.value_numeric is None:
        return

    raw = float(log.value_numeric)
    # Google Trends devuelve 0-100 → normalizar a [0,1]
    out["trend_norm"] = _clamp01(raw / 100.0)


def _gather_report_signals(cluster, out: dict) -> None:
    """Extrae ads_validation y external_saturation desde MarketAnalysisReport."""
    from saturation_engine.models.market_intelligence import MarketAnalysisReport

    report: Optional[MarketAnalysisReport] = (
        MarketAnalysisReport.objects
        .filter(cluster=cluster)
        .order_by("-created_at")
        .first()
    )
    if report is None:
        return

    # ads_validation: fracción de competidores que tienen anuncios activos
    total_competitors = (
        (report.direct_competitors_count or 0)
        + (report.indirect_competitors_count or 0)
    )
    denominator = max(total_competitors, 1)
    ads_raw = (report.competitors_with_ads or 0) / denominator
    out["ads_validation"] = _clamp01(ads_raw)

    # external_saturation: campo directo, ya en [0,1]
    sat_raw = _safe_float(report.market_saturation_score, default=0.0)
    out["external_saturation"] = _clamp01(sat_raw)
