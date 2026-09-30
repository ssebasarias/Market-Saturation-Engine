"""Pedir, guardar y leer tendencias de Google Trends por consulta de concepto (``tr-v1``).

Por consulta con datos, 7 peticiones (en este orden, para que lo más útil llegue primero si Google corta; 4 si la
serie de 12 meses es escasa: sin relacionadas ni 5 años):

1. 12 meses, la consulta sola: ``explore`` + ``multiline`` (serie) + ``relatedsearches`` (consultas «top» y
   «rising», clasificadas por :mod:`.needs`). Sin datos aquí, la consulta queda ``sin_datos`` y no se pide nada más
   (2 peticiones).
2. 12 meses, consulta + ancla en la misma petición: ``explore`` + ``multiline`` → ``anchor_index``.
3. 5 años, la consulta sola: ``explore`` + ``multiline`` → estacionalidad y crecimiento anual.

Un fallo a mitad (429 tras los reintentos) guarda la fila como ``fallido`` con lo que ya llegó; la siguiente corrida la
vuelve a pedir. Las filas ``ok`` / ``sin_datos`` más recientes que ``max_age_days`` no se vuelven a pedir.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping, Sequence

from django.db import connection
from django.utils import timezone

from . import metrics as tm
from .client import RateLimited, TrendsClient, TrendsError
from .config import TRENDS_V1
from .needs import classify_all, needs_summary
from .queries import query_key


def fetch_query(query: str, client: TrendsClient, cfg: Mapping = TRENDS_V1) -> dict:
    """Campos de ``concept_trends`` de una consulta (sin guardar). Lanza :class:`RateLimited` solo si el corte llega
    antes de tener la serie de 12 meses; después, devuelve lo que haya con ``status='fallido'`` y el error."""
    q = query_key(query)
    n0 = client.n_requests
    row: dict = {"query": q, "geo": cfg["geo"], "version": cfg["version"], "anchor": cfg["anchor"], "error": None}
    widgets = client.explore([q], cfg["timeframe_12m"])
    s12 = tm.parse_timeline(client.timeline(widgets), 0)
    row["series_12m"] = [[d, v] for d, v in s12]
    if not tm.has_data(s12):
        row.update(status="sin_datos", n_requests=client.n_requests - n0, nonzero_share=0.0)
        return row
    s5: list = []
    # Serie escasa (< 50 % de semanas con dato): sin consultas relacionadas (Trends no las da sin volumen) ni serie de
    # 5 años (no hay temporada que medir); solo el índice frente al ancla. 4 peticiones en vez de 7 (H-641).
    sparse = tm.nonzero_share(s12) < cfg["sparse_nonzero_share"]
    try:
        if not sparse:
            rel = client.related_queries(widgets, 0)
            row["related_top"] = classify_all(rel["top"])
            row["related_rising"] = classify_all(rel["rising"])
            row["needs"] = needs_summary(row["related_rising"], row["related_top"])
        if query_key(cfg["anchor"]) != q:
            pair = client.timeline(client.explore([q, cfg["anchor"]], cfg["timeframe_12m"]))
            row["anchor_index"], row["anchor_resolution"] = tm.anchor_index(pair, 0, 1)
            qs, an = tm.parse_timeline(pair, 0), tm.parse_timeline(pair, 1)
            row["series_anchor"] = [[d, v, a] for (d, v), (_, a) in zip(qs, an)]
        else:
            row["anchor_index"], row["anchor_resolution"] = 100.0, max(v for _, v in s12)
        if not sparse:
            s5 = tm.parse_timeline(client.timeline(client.explore([q], cfg["timeframe_5y"])), 0)
            row["series_5y"] = [[d, v] for d, v in s5]
        row["status"] = "ok"
    except TrendsError as e:
        row["status"] = "fallido"
        row["error"] = f"{type(e).__name__}: {e}"[:500]
    m = tm.summarize_series(s12, s5 or None, cfg)
    row.update(level_12m=m["level_12m"], slope_3m=m["slope_3m"], yoy=m["yoy"], recent_yoy=m["recent_yoy"],
               nonzero_share=m["nonzero_share"],
               sparse=m["sparse"], peak_months_12m=m["peak_months_12m"], season=m["season"],
               n_requests=client.n_requests - n0)
    return row


FIELDS = ("status", "error", "anchor", "anchor_index", "anchor_resolution", "level_12m", "slope_3m", "yoy",
          "recent_yoy", "nonzero_share", "sparse", "peak_months_12m", "season", "series_12m", "series_5y",
          "series_anchor", "related_top", "related_rising", "needs", "context", "n_requests")


def persist(row: Mapping) -> None:
    from saturation_engine.models import ConceptTrend

    defaults = {k: row.get(k) for k in FIELDS}
    defaults["fetched_at"] = timezone.now()
    ConceptTrend.objects.update_or_create(query=row["query"], geo=row["geo"], version=row["version"],
                                          defaults=defaults)


def fresh_queries(queries: Iterable[str], cfg: Mapping = TRENDS_V1, max_age_days: float | None = None) -> set[str]:
    """Consultas con fila ``ok`` o ``sin_datos`` más reciente que ``max_age_days`` (no se vuelven a pedir)."""
    from saturation_engine.models import ConceptTrend

    age = cfg["max_age_days"] if max_age_days is None else max_age_days
    since = timezone.now() - dt.timedelta(days=age)
    keys = [query_key(q) for q in queries]
    return set(ConceptTrend.objects.filter(query__in=keys, geo=cfg["geo"], version=cfg["version"],
                                           status__in=("ok", "sin_datos"), fetched_at__gte=since)
               .values_list("query", flat=True))


def fetch_candidate(cand: Mapping, client: TrendsClient, cfg: Mapping = TRENDS_V1, *, max_tries: int = 2,
                    skip: set[str] | None = None, log=lambda msg: None) -> list[dict]:
    """Pide las consultas de un candidato en orden hasta que una tenga datos (``max_tries`` como máximo). Guarda
    cada fila con el contexto del candidato y el papel de la consulta (``concepto`` / ``titulo`` / ``sustantivo`` —
    solo con ``fetch_order(include_noun=True)``— / ``alternativa``). Devuelve las filas pedidas; un 429 tras los reintentos deja la fila ``fallido`` (con el error) y
    corta el candidato, sin excepción: el que llama cuenta los fallidos seguidos."""
    skip = skip or set()
    out = []
    for i, q in enumerate(list(cand.get("tries") or cand.get("queries") or [])[:max_tries]):
        role = query_role(cand, q, i)
        if q in skip:
            log(f"  «{q}» en caché")
            if _cached_status(q, cfg) == "ok":
                return out
            continue
        n0 = client.n_requests
        try:
            row = fetch_query(q, client, cfg)
        except TrendsError as e:  # RateLimited incluido: se guarda como fallido y se sigue con el siguiente
            row = {"query": query_key(q), "geo": cfg["geo"], "version": cfg["version"], "anchor": cfg["anchor"],
                   "status": "fallido", "error": f"{type(e).__name__}: {e}"[:500],
                   "n_requests": client.n_requests - n0}
        row["context"] = {"role": role, "try": i + 1, **{k: cand.get(k) for k in (
            "winner_id", "cluster_id", "build_version", "category", "category_asked", "position", "title", "nivel",
            "n_suppliers", "concept_suppliers", "concept_level", "concept_kind")}}
        persist(row)
        out.append(row)
        log(f"  «{q}» ({role}): {row['status']} · {row.get('n_requests')} pet. · "
            + tm.trend_line(row.get("anchor_index"), row.get("slope_3m"), row.get("peak_months_12m")))
        if row["status"] != "sin_datos":
            break
    return out


def _cached_status(q: str, cfg: Mapping) -> str | None:
    from saturation_engine.models import ConceptTrend

    r = ConceptTrend.objects.filter(query=q, geo=cfg["geo"], version=cfg["version"]).values_list("status", flat=True)
    return r[0] if r else None


def query_role(cand: Mapping, q: str, i: int) -> str:
    if cand.get("role"):  # lista hecha a mano (p. ej. consultas naturales escritas por un anotador: «manual»)
        return str(cand["role"])
    if i == 0:
        return "concepto" if cand.get("concept_kind") and cand.get("concept_kind") != "none" else "titulo"
    noun = query_key((cand.get("noun") or "")) if cand.get("noun") else None
    if noun and q == noun:
        return "sustantivo"
    return "alternativa"


# ── lectura para la API ──────────────────────────────────────────────────────
_READ_COLS = ("query", "status", "anchor", "anchor_index", "anchor_resolution", "level_12m", "slope_3m", "yoy",
              "recent_yoy", "nonzero_share", "sparse", "peak_months_12m", "season", "related_rising", "needs",
              "context", "fetched_at")


def trends_by_query(queries: Iterable[str], cfg: Mapping = TRENDS_V1) -> dict[str, dict]:
    """Filas de ``concept_trends`` (versión y país de ``cfg``) para esas consultas, por consulta normalizada. Una sola
    consulta SQL; {} si la tabla no existe (``mse_dev`` sin la migración) — el que llama lo comprueba antes."""
    keys = sorted({query_key(q) for q in queries if q})
    if not keys:
        return {}
    cols = ", ".join(_READ_COLS)
    with connection.cursor() as cur:
        cur.execute(f"SELECT {cols} FROM concept_trends WHERE geo = %s AND version = %s AND query = ANY(%s)",
                    [cfg["geo"], cfg["version"], keys])
        rows = cur.fetchall()
    import json

    out = {}
    for r in rows:
        d = dict(zip(_READ_COLS, r))
        for k in ("peak_months_12m", "season", "related_rising", "needs", "context"):
            if isinstance(d[k], str):
                d[k] = json.loads(d[k])
        out[d["query"]] = d
    return out


def pick_trend(options: Sequence[str], found: Mapping[str, Mapping]) -> tuple[dict | None, int | None]:
    """La primera opción con datos (``ok``); si ninguna, la primera medida (``sin_datos`` / ``fallido``)."""
    first = None
    for i, q in enumerate(options):
        r = found.get(query_key(q))
        if r is None:
            continue
        if r["status"] == "ok":
            return dict(r), i
        if first is None:
            first = (dict(r), i)
    return first if first else (None, None)


def option_role(option_index: int | None, has_concept: bool = True) -> str | None:
    """Papel de la consulta elegida para la tarjeta (ver ``queries.trend_queries``): ``concepto`` (la búsqueda de
    concepto) o ``titulo`` (el título limpio)."""
    if option_index is None:
        return None
    return "concepto" if option_index == 0 and has_concept else "titulo"


def trend_block(row: Mapping | None, role: str | None, cfg: Mapping = TRENDS_V1) -> dict | None:
    """Bloque ``trends`` del JSON de un ganador (ver ``TrendsSerializer``)."""
    if row is None:
        return None
    season = row.get("season") if isinstance(row.get("season"), dict) else None
    rising = [r for r in (row.get("related_rising") or []) if isinstance(r, dict)]
    return {
        "version": cfg["version"],
        "geo": cfg["geo"],
        "query": row["query"],
        "query_role": role,
        "status": row["status"],
        "anchor": row.get("anchor"),
        "interest": row.get("anchor_index"),
        "interest_resolution": row.get("anchor_resolution"),
        "level_own": row.get("level_12m"),
        "slope_3m": row.get("slope_3m"),
        "yoy": row.get("yoy"),
        "recent_yoy": row.get("recent_yoy"),
        "sparse": row.get("sparse"),
        "peak_months_12m": list(row.get("peak_months_12m") or []),
        "season_peak_months": list(season.get("peak_months") or []) if season else [],
        "seasonal": bool(season.get("seasonal")) if season else False,
        "season_strength": season.get("strength") if season else None,
        "rising": [{"query": r.get("query"), "formatted": r.get("formatted"), "need": r.get("need"),
                    "need_sub": r.get("need_sub")} for r in rising[:8]],
        "needs": row.get("needs") or {},
        "fetched_at": row.get("fetched_at"),
    }


__all__ = ["fetch_query", "fetch_candidate", "persist", "fresh_queries", "trends_by_query", "pick_trend",
           "option_role", "trend_block", "RateLimited"]
