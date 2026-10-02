"""Qué consulta de Google Trends representa a un ganador, y la selección de candidatos desde la API v2.

La consulta es la **búsqueda de concepto** de ``concepto-v1`` (``concept_queries[0]``: «cartuchera universitaria»,
«pasta dental hidroxiapatita»), que ya es lo que un dropshipper escribiría. Sin concepto, una versión limpia del
título en español (:func:`clean_title_query`: el producto principal del título sin combos, códigos, colores ni
palabras de marketing, 3 palabras como máximo). El sustantivo suelto no se usa por defecto (H-642: es ambiguo en
Google); :func:`fetch_order` lo deja como opción explícita.

La misma función (:func:`query_key`) normaliza la consulta al guardarla en ``concept_trends`` y al buscarla desde la
tarjeta del ganador, así la tendencia se encuentra en cualquier build que tenga el mismo concepto.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence

import requests

from saturation_engine.services.winners_v2.concept_search import content_words, main_segment

_WS_RE = re.compile(r"\s+")


def query_key(q: str | None) -> str:
    """Minúsculas y espacios simples (las tildes se conservan: Trends las recibe tal cual)."""
    return _WS_RE.sub(" ", (q or "").strip().lower())


def clean_title_query(title: str | None, max_words: int = 3) -> str | None:
    words = content_words(main_segment(title))[:max_words]
    q = " ".join(words)
    return q if len(q) >= 3 else None


def query_options(concept_queries: Sequence[str] | None, noun: str | None, title: str | None) -> list[str]:
    """Consultas en orden de preferencia, sin repetidas: las del concepto, el sustantivo y el título limpio."""
    out: list[str] = []
    for q in list(concept_queries or []) + [noun, clean_title_query(title)]:
        k = query_key(q)
        if k and len(k) >= 3 and k not in out:
            out.append(k)
    return out


def card_queries(card: Mapping) -> list[str]:
    """:func:`query_options` de una tarjeta de ``/api/v2/winners/`` (JSON)."""
    cc = card.get("concept_competition") or {}
    return query_options(cc.get("queries"), cc.get("noun"), card.get("canonical_title"))


def fetch_candidates(api: str, *, n: int = 60, categories: Sequence[str] | None = None, per_page: int = 48,
                     params: Mapping[str, str] | None = None, timeout: float = 120) -> list[dict]:
    """Los ``n`` primeros candidatos de la vista por defecto de la API (``scope=todos&exclude_catalog=1&
    deliverable=1``), repartidos entre ``categories`` por turnos (1.º de cada categoría, 2.º de cada una, …) y sin
    repetir consulta. Sin ``categories``: la lista global, en su orden."""
    base = {"scope": "todos", "exclude_catalog": "1", "deliverable": "1", "page_size": str(per_page)}
    base.update(params or {})
    url = api.rstrip("/") + "/api/v2/winners/"

    def page(cat: str | None) -> list[dict]:
        p = dict(base)
        if cat:
            p["categoria"] = cat
        r = requests.get(url, params=p, timeout=timeout)
        r.raise_for_status()
        return r.json().get("results") or []

    lists = [page(c) for c in categories] if categories else [page(None)]
    out: list[dict] = []
    seen: set[str] = set()
    depth = max((len(x) for x in lists), default=0)
    for i in range(depth):
        for cat_i, lst in enumerate(lists):
            if i >= len(lst) or len(out) >= n:
                continue
            card = lst[i]
            qs = card_queries(card)
            if not qs or qs[0] in seen:
                continue
            seen.add(qs[0])
            cc = card.get("concept_competition") or {}
            out.append({
                "winner_id": card.get("winner_id"),
                "cluster_id": card.get("cluster_id"),
                "build_version": card.get("build_version"),
                "category": card.get("category_primary"),
                "category_asked": categories[cat_i] if categories else None,
                "position": i + 1,
                "title": card.get("canonical_title"),
                "nivel": card.get("nivel"),
                "n_suppliers": card.get("n_suppliers"),
                "concept_suppliers": cc.get("suppliers"),
                "concept_level": cc.get("level"),
                "concept_kind": cc.get("kind"),
                "noun": query_key(cc.get("noun")) or None,
                "queries": qs,
                "tries": fetch_order(qs, cc.get("noun")),
            })
        if len(out) >= n:
            break
    return out


def fetch_order(options: Sequence[str], noun: str | None, min_noun_len: int = 4, *,
                include_noun: bool = False) -> list[str]:
    """Qué pedir a Trends y en qué orden: la consulta principal (la del concepto o el título limpio).

    ``include_noun`` añade el sustantivo del concepto solo como segundo intento cuando la principal no tiene datos.
    Desactivado por defecto desde la corrida del 2026-09-30 16:31 (H-642): un sustantivo suelto es ambiguo en Google
    («king» → Burger King y Stephen King; «alpha» → Wolfram Alpha; «sostén» → «sinónimo de sostén»), así que su
    tendencia no es la del tipo de producto."""
    out = list(options[:1])
    n = query_key(noun)
    if include_noun and n and len(n) >= min_noun_len and n not in out:
        out.append(n)
    return out


def trend_queries(concept_queries: Sequence[str] | None, title: str | None) -> list[str]:
    """Consultas que la tarjeta de un ganador busca en ``concept_trends``, en orden: la principal del concepto y el
    título limpio. Nunca el sustantivo suelto ni las demás consultas del concepto (a veces son el sustantivo solo)."""
    out: list[str] = []
    for q in list(concept_queries or [])[:1] + [clean_title_query(title)]:
        k = query_key(q)
        if k and len(k) >= 3 and k not in out:
            out.append(k)
    return out


def dedupe(queries: Iterable[str]) -> list[str]:
    out: list[str] = []
    for q in queries:
        k = query_key(q)
        if k and k not in out:
            out.append(k)
    return out
