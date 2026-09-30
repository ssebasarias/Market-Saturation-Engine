"""Métricas de ``tr-v1`` sobre las series de Google Trends (funciones puras, sin red ni BD).

Trends devuelve, por semana, un entero 0–100 **relativo al máximo de la propia petición** (la semana más alta de la
palabra más buscada de la comparación vale 100). De ahí las reglas:

- **Nivel propio** (``level_12m``): media de las semanas completas de la serie de la consulta sola, en su propia
  escala. Mide qué tan pareja es la serie (100 = siempre en su máximo), **no** cuánto se busca: dos consultas pedidas
  por separado no se comparan.
- **Índice frente al ancla** (``anchor_index``): la consulta y el término ancla fijo en la **misma** petición;
  ``100 × Σ consulta / Σ ancla`` sobre las semanas completas. 100 = se busca tanto como el ancla. Es el nivel
  comparable entre conceptos. Con una consulta muy chica frente al ancla la serie redondea a 0 (``anchor_resolution``
  = su máximo en esa petición; < 5 = índice grueso).
- **Pendiente** (``slope_3m``): media de las últimas 13 semanas completas / media de las 52 − 1 (``+0.35`` =
  «↑ 35 % en 3 meses»). Escala-invariante.
- **Crecimiento anual** (``yoy``): media de las últimas 52 semanas / media de las 52 anteriores − 1, de la serie de
  5 años. **Trimestre contra el del año anterior** (``recent_yoy``): últimas 13 semanas / las mismas 13 semanas un
  año antes − 1: la pendiente sin la temporada.
- **Estacionalidad** (serie de 5 años): índice de cada mes del año = media, sobre los años naturales completos, de
  (media del mes / media del año). Meses pico: índice ≥ ``season_peak_index``; estacional si el pico llega a
  ``season_strong_index`` y el mes más alto de cada año cae a ±1 mes del pico en la mitad de los años o más.
- **Sin datos**: la serie no existe o todas sus semanas son 0 (Trends no tiene volumen suficiente: «demasiado
  nicho»). **Escasa**: menos de ``sparse_nonzero_share`` de semanas con dato.

La semana parcial (``isPartial``, la de hoy) se descarta siempre.
"""

from __future__ import annotations

import datetime as dt
from collections import defaultdict
from collections.abc import Mapping, Sequence

from .config import TRENDS_V1

MONTHS_ES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
             "noviembre", "diciembre")


def parse_timeline(timeline: Sequence[Mapping], index: int = 0, *, keep_partial: bool = False) -> list[tuple[str, int]]:
    """``[(fecha ISO del inicio de la semana, valor)]`` de la palabra ``index`` (semana parcial fuera)."""
    out = []
    for p in timeline or ():
        if p.get("isPartial") and not keep_partial:
            continue
        try:
            ts = int(p["time"])
            vals = p.get("value") or []
            v = int(vals[index]) if index < len(vals) else 0
        except (KeyError, TypeError, ValueError):
            continue
        day = dt.datetime.fromtimestamp(ts, dt.timezone.utc).date().isoformat()
        out.append((day, v))
    return out


def _mean(xs: Sequence[float]) -> float | None:
    return sum(xs) / len(xs) if xs else None


def nonzero_share(series: Sequence[tuple[str, int]]) -> float:
    return sum(1 for _, v in series if v > 0) / len(series) if series else 0.0


def has_data(series: Sequence[tuple[str, int]]) -> bool:
    return any(v > 0 for _, v in series)


def slope(series: Sequence[tuple[str, int]], recent: int = 13, window: int = 52) -> float | None:
    """Media de las ``recent`` últimas semanas / media de las ``window`` últimas − 1; None sin datos."""
    vals = [v for _, v in series][-window:]
    if len(vals) < recent * 2:
        return None
    base = _mean(vals)
    if not base:
        return None
    return round(_mean(vals[-recent:]) / base - 1.0, 4)


def yoy(series: Sequence[tuple[str, int]], window: int = 52) -> float | None:
    vals = [v for _, v in series]
    if len(vals) < 2 * window:
        return None
    prev, last = _mean(vals[-2 * window:-window]), _mean(vals[-window:])
    if not prev:
        return None
    return round(last / prev - 1.0, 4)


def recent_yoy(series: Sequence[tuple[str, int]], recent: int = 13, window: int = 52) -> float | None:
    """Últimas ``recent`` semanas frente a las mismas semanas un año antes (serie de 5 años) − 1: la pendiente sin la
    temporada (un producto de diciembre baja cada septiembre; esto dice si baja más o menos que el año pasado)."""
    vals = [v for _, v in series]
    if len(vals) < window + recent:
        return None
    prev = _mean(vals[-window - recent:-window])
    if not prev:
        return None
    return round(_mean(vals[-recent:]) / prev - 1.0, 4)


def monthly_means(series: Sequence[tuple[str, int]]) -> dict[tuple[int, int], float]:
    """Media por (año, mes) según la fecha de inicio de la semana."""
    acc: dict[tuple[int, int], list[int]] = defaultdict(list)
    for day, v in series:
        d = dt.date.fromisoformat(day)
        acc[(d.year, d.month)].append(v)
    return {k: sum(v) / len(v) for k, v in acc.items()}


def peak_months_12m(series: Sequence[tuple[str, int]], window: int = 52) -> list[int]:
    """Mes (1–12) con la media más alta en las últimas ``window`` semanas; empates incluidos. [] sin datos."""
    mm = monthly_means(list(series)[-window:])
    if not mm or max(mm.values()) <= 0:
        return []
    top = max(mm.values())
    return sorted({m for (_, m), v in mm.items() if v >= top - 1e-9})


def seasonality(series: Sequence[tuple[str, int]], cfg: Mapping = TRENDS_V1) -> dict | None:
    """Perfil mensual de la serie de 5 años (ver el docstring del módulo). None si no hay ni un año natural completo
    con datos."""
    mm = monthly_means(series)
    years = sorted({y for y, _ in mm})
    full = [y for y in years if all((y, m) in mm for m in range(1, 13))]
    ratios: dict[int, list[float]] = defaultdict(list)
    year_peaks = []
    used = []
    for y in full:
        vals = [mm[(y, m)] for m in range(1, 13)]
        avg = sum(vals) / 12
        if avg <= 0:
            continue
        used.append(y)
        for m, v in zip(range(1, 13), vals):
            ratios[m].append(v / avg)
        year_peaks.append(1 + max(range(12), key=lambda i: vals[i]))
    if not used:
        return None
    profile = [round(sum(ratios[m]) / len(ratios[m]), 3) for m in range(1, 13)]
    peak = 1 + max(range(12), key=lambda i: profile[i])
    strength = max(profile)
    near = sum(1 for p in year_peaks if min((p - peak) % 12, (peak - p) % 12) <= 1)
    consistency = round(near / len(year_peaks), 3)
    peaks = [m for m in range(1, 13) if profile[m - 1] >= cfg["season_peak_index"]]
    return {
        "profile": profile,
        "peak_month": peak,
        "peak_months": peaks or [peak],
        "strength": round(strength, 3),
        "consistency": consistency,
        "years": used,
        "seasonal": bool(strength >= cfg["season_strong_index"] and consistency >= 0.5),
    }


def anchor_index(pair: Sequence[Mapping], q_index: int = 0, a_index: int = 1) -> tuple[float | None, int | None]:
    """(``100 × Σ consulta / Σ ancla``, máximo de la consulta en esa petición) sobre las semanas completas."""
    q = parse_timeline(pair, q_index)
    a = parse_timeline(pair, a_index)
    if not q or not a:
        return None, None
    sa = sum(v for _, v in a)
    sq = sum(v for _, v in q)
    res = max(v for _, v in q)
    if sa <= 0:
        return None, res
    return round(100.0 * sq / sa, 2), res


def summarize_series(s12: Sequence[tuple[str, int]], s5: Sequence[tuple[str, int]] | None,
                     cfg: Mapping = TRENDS_V1) -> dict:
    """Métricas de una consulta a partir de su serie de 12 meses (sola) y la de 5 años (sola)."""
    rec, win = cfg["recent_weeks"], cfg["year_weeks"]
    out: dict = {
        "has_data": has_data(s12),
        "weeks": len(s12),
        "nonzero_share": round(nonzero_share(s12), 3),
        "level_12m": round(_mean([v for _, v in s12][-win:]) or 0.0, 2) if s12 else None,
        "slope_3m": slope(s12, rec, win),
        "peak_months_12m": peak_months_12m(s12, win),
        "yoy": None,
        "recent_yoy": None,
        "season": None,
    }
    out["sparse"] = out["has_data"] and out["nonzero_share"] < cfg["sparse_nonzero_share"]
    if s5:
        out["yoy"] = yoy(s5, win)
        out["recent_yoy"] = recent_yoy(s5, rec, win)
        if has_data(s5):
            out["season"] = seasonality(s5, cfg)
    return out


def trend_line(level: float | None, slope_3m: float | None, peak_months: Sequence[int] | None) -> str:
    """Texto corto para la tarjeta: «interés 42 · ↑ 35 % en 3 meses · pico en diciembre» (hecho a mano en la UI
    también; aquí para los informes)."""
    parts = []
    if level is not None:
        parts.append(f"interés {level:.0f}" if level >= 1 else "interés < 1")
    if slope_3m is not None:
        pct = round(slope_3m * 100)
        arrow = "↑" if pct > 0 else "↓" if pct < 0 else "="
        parts.append(f"{arrow} {abs(pct)} % en 3 meses")
    if peak_months:
        parts.append("pico en " + " y ".join(MONTHS_ES[m - 1] for m in peak_months[:2]))
    return " · ".join(parts)
