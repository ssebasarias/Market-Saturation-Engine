"""URL de la Biblioteca de anuncios, consulta del ganador y bloque ``meta`` (``meta-v0``). Sin red."""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable, Mapping, Sequence
from urllib.parse import urlencode

from saturation_engine.services.trends.queries import query_key, trend_queries

META_VERSION = "meta-v0"
COUNTRY = "CO"
LIBRARY_BASE = "https://www.facebook.com/ads/library/"
#: Parámetros de la web pública de la Biblioteca (research 08 §2.2 y §1.3): anuncios activos, todos los tipos, país,
#: frase exacta. ``keyword_exact_phrase`` evita que «cojín coxis» traiga cualquier cojín.
MAX_QUERY_CHARS = 100  # límite de ``search_terms`` en la API; la web recorta igual
#: Etiqueta de cada nivel de pauta (research 08 §2.3, a calibrar): páginas anunciantes distintas.
LEVELS = ((6, "alta"), (3, "media"), (1, "baja"))
FIELDS = ("active_ads", "advertisers", "oldest_ad_date", "uses_video", "notes", "probed_by", "probed_at")


def library_url(query: str, country: str = COUNTRY) -> str | None:
    """URL de la búsqueda en la Biblioteca (frase exacta, anuncios activos, ``country``) o None sin consulta."""
    q = query_key(query)[:MAX_QUERY_CHARS].strip()
    if not q:
        return None
    params = {"active_status": "active", "ad_type": "all", "country": country, "q": q,
              "search_type": "keyword_exact_phrase", "media_type": "all"}
    return LIBRARY_BASE + "?" + urlencode(params)  # urlencode: espacios → +, tildes → %C3…


def winner_query(concept_queries: Sequence[str] | None, title: str | None) -> tuple[str | None, str | None]:
    """(consulta, papel) de un ganador: la principal del concepto, o el título limpio (como Google Trends, D-620)."""
    opts = trend_queries(concept_queries, title)
    if not opts:
        return None, None
    has_concept = bool(concept_queries) and query_key(list(concept_queries)[0]) == opts[0]
    return opts[0], ("concepto" if has_concept else "titulo")


def pauta_level(advertisers: int | None) -> str | None:
    """Nivel de pauta por anunciantes distintos: 0 → «ninguna», 1–2 baja, 3–5 media, ≥ 6 alta (a calibrar, D-627)."""
    if advertisers is None:
        return None
    for floor, label in LEVELS:
        if advertisers >= floor:
            return label
    return "ninguna"


def probe_dict(p) -> dict:
    return {
        "id": p.pk, "active_ads": p.active_ads, "advertisers": p.advertisers,
        "oldest_ad_date": p.oldest_ad_date.isoformat() if p.oldest_ad_date else None,
        "age_days": (dt.date.today() - p.oldest_ad_date).days if p.oldest_ad_date else None,
        "uses_video": p.uses_video, "notes": p.notes or "", "probed_by": p.probed_by or "",
        "probed_at": p.probed_at, "pauta": pauta_level(p.advertisers), "cluster_id": p.cluster_id,
        "build_version": p.build_version,
    }


def meta_block(query: str | None, role: str | None, rows: Sequence | None) -> dict | None:
    """Bloque ``meta`` de la tarjeta: la consulta, la URL de la Biblioteca y la sonda más reciente (``rows`` = las
    filas de esa consulta, de la más nueva a la más vieja). None si el ganador no tiene consulta."""
    if not query:
        return None
    rows = list(rows or [])
    return {"version": META_VERSION, "query": query, "query_role": role, "country": COUNTRY,
            "url": library_url(query), "consulted": bool(rows), "n_probes": len(rows),
            "probe": probe_dict(rows[0]) if rows else None}


def probes_by_query(queries: Iterable[str], limit_per_query: int = 5) -> dict[str, list]:
    """Filas de ``ad_probes`` por consulta, de la más nueva a la más vieja (una sola consulta SQL)."""
    from saturation_engine.models import AdProbe

    keys = sorted({query_key(q) for q in queries if query_key(q)})
    out: dict[str, list] = {}
    if not keys:
        return out
    for p in AdProbe.objects.filter(query__in=keys).order_by("query", "-probed_at", "-pk"):
        lst = out.setdefault(p.query, [])
        if len(lst) < limit_per_query:
            lst.append(p)
    return out


def clean_probe(data: Mapping, *, today: dt.date | None = None) -> tuple[dict, dict]:
    """(campos limpios, errores) de lo que anota la persona. Todo es opcional salvo ``query``; un mismo envío sin
    ningún dato de pauta (solo la consulta) se rechaza: no hay nada que guardar."""
    today = today or dt.date.today()
    errors: dict[str, str] = {}
    out: dict = {}
    q = query_key(data.get("query"))
    if len(q) < 3 or len(q) > 200:
        errors["query"] = "La consulta es obligatoria (3–200 caracteres)."
    out["query"] = q

    def count(key: str):
        v = data.get(key)
        if v in (None, ""):
            return None
        try:
            n = int(str(v).replace(".", "").replace(",", "").strip().lstrip("~+"))
        except ValueError:
            errors[key] = "Debe ser un entero."
            return None
        if n < 0 or n > 10_000_000:
            errors[key] = "Fuera de rango."
            return None
        return n

    out["active_ads"] = count("active_ads")
    out["advertisers"] = count("advertisers")
    oldest = data.get("oldest_ad_date")
    if oldest in (None, ""):
        out["oldest_ad_date"] = None
    else:
        try:
            d = dt.date.fromisoformat(str(oldest)[:10])
        except ValueError:
            d = None
            errors["oldest_ad_date"] = "Fecha inválida (AAAA-MM-DD)."
        if d is not None and d > today:
            errors["oldest_ad_date"] = "La fecha no puede ser futura."
        out["oldest_ad_date"] = d
    uv = data.get("uses_video")
    if uv in (None, ""):
        out["uses_video"] = None
    elif isinstance(uv, bool):
        out["uses_video"] = uv
    elif str(uv).strip().lower() in ("1", "true", "si", "sí", "yes"):
        out["uses_video"] = True
    elif str(uv).strip().lower() in ("0", "false", "no"):
        out["uses_video"] = False
    else:
        errors["uses_video"] = "Debe ser sí, no o vacío."
    out["notes"] = str(data.get("notes") or "").strip()[:2000]
    out["probed_by"] = str(data.get("probed_by") or "").strip()[:80]
    cid = data.get("cluster_id")
    try:
        out["cluster_id"] = int(cid) if cid not in (None, "") else None
    except (TypeError, ValueError):
        errors["cluster_id"] = "Debe ser un entero."
        out["cluster_id"] = None
    out["build_version"] = (str(data.get("build_version") or "").strip()[:32]) or None
    if not errors and all(out[k] in (None, "") for k in ("active_ads", "advertisers", "oldest_ad_date", "uses_video",
                                                          "notes")):
        errors["detail"] = "No hay nada que guardar: anota al menos un dato o una nota (0 anuncios también cuenta)."
    return out, errors
