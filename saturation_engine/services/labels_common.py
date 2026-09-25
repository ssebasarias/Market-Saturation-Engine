"""Fuentes de etiquetas de pares de confianza y su precedencia (D-190, D-191).

``pair_labels.source`` dice quién etiquetó un par:

* ``HUMAN``  — el dueño o un tester en la UI de revisión (``POST /api/v2/review/pairs/``);
* ``CLAUDE`` — Claude actuando como anotador con criterio de dropshipper, cargado con
  ``scripts/import_claude_labels.py`` (``docs/etiquetas-claude.md``);
* ``LLM``    — reservado (``PairLabel.SOURCE_LLM``); **no** es de confianza: los veredictos del
  juez local viven en ``pair_judgments`` y entran por su propio camino.

Las dos fuentes de confianza cuentan como verdad-terreno para el clustering (``clustering_v2.data``),
los ganadores (``winners_v2.scoring``) y el reentrenamiento del scorer (``pair_scorer.labels``).
Cuando un par tiene etiqueta de las dos, **gana HUMAN** (no «la más reciente»). ``UNSURE`` se ignora
como hoy: no decide nada y no tapa una etiqueta decisiva de la fuente siguiente (un humano que dice
«no sé» no contradice a Claude).

La cola de revisión humana sigue excluyendo solo los pares con etiqueta HUMAN (D-192): el dueño y el
tester re-etiquetan una muestra de los pares de Claude para medir el acuerdo.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping
from typing import TypeVar

from django.db import connection

SOURCE_HUMAN = "HUMAN"
SOURCE_CLAUDE = "CLAUDE"
SOURCE_LLM = "LLM"

#: Fuentes que cuentan como verdad-terreno, **en orden de precedencia** (la primera gana).
TRUSTED_LABEL_SOURCES: tuple[str, ...] = (SOURCE_HUMAN, SOURCE_CLAUDE)

LABEL_SAME, LABEL_VARIANT, LABEL_DIFFERENT, LABEL_UNSURE = "SAME", "VARIANT", "DIFFERENT", "UNSURE"
#: Etiquetas que deciden un par (UNSURE no decide).
DECISIVE_LABELS = frozenset({LABEL_SAME, LABEL_VARIANT, LABEL_DIFFERENT})
POSITIVE_LABELS = frozenset({LABEL_SAME, LABEL_VARIANT})
NEGATIVE_LABELS = frozenset({LABEL_DIFFERENT})

#: ``labeled_by`` de las etiquetas que carga ``scripts/import_claude_labels.py``.
CLAUDE_LABELER = "claude-fable-5.1"

#: Un código de fuente que se interpola en SQL (lista blanca: mayúsculas y guion bajo).
_SOURCE_RE = re.compile(r"^[A-Z_]{1,16}$")

V = TypeVar("V")


def check_sources(sources: Iterable[str]) -> tuple[str, ...]:
    """Las fuentes, validadas para interpolarse en SQL (``ValueError`` si alguna no es un código)."""
    out = tuple(sources)
    bad = [s for s in out if not isinstance(s, str) or not _SOURCE_RE.match(s)]
    if bad:
        raise ValueError(f"fuente de etiqueta inválida: {bad}")
    return out


def sql_source_list(sources: Iterable[str]) -> str:
    """``'HUMAN', 'CLAUDE'`` para un ``IN (...)`` (solo códigos de la lista blanca)."""
    return ", ".join(f"'{s}'" for s in check_sources(sources))


def pick_by_precedence(
    by_source: Mapping[str, V | None],
    *,
    sources: Iterable[str] = TRUSTED_LABEL_SOURCES,
    decisive: Callable[[V], bool] = lambda v: str(v).upper() in DECISIVE_LABELS,
) -> tuple[V, str] | None:
    """``(valor, fuente)`` de la fuente más confiable con un valor decisivo. Pura.

    Sin ningún valor decisivo, devuelve el primer valor no nulo en orden de precedencia (p. ej. un
    ``UNSURE``, que los consumidores ya ignoran) para no perder la cuenta; sin ninguno, ``None``.
    """
    order = tuple(sources)
    for src in order:
        v = by_source.get(src)
        if v is not None and decisive(v):
            return v, src
    for src in order:
        v = by_source.get(src)
        if v is not None:
            return v, src
    return None


def resolve_trusted(rows: Iterable[tuple[int, int, str, str]],
                    sources: Iterable[str] = TRUSTED_LABEL_SOURCES) -> dict[tuple[int, int], tuple[str, str]]:
    """``{(a, b): (etiqueta, fuente)}`` a partir de filas ``(a, b, fuente, etiqueta)``. Pura.

    Las filas ya traen **una** etiqueta por par y fuente (la más reciente de esa fuente); aquí se
    aplica la precedencia entre fuentes (:func:`pick_by_precedence`). La clave es canónica
    (``a < b``); los pares con ``a == b`` se descartan.
    """
    order = tuple(sources)
    per: dict[tuple[int, int], dict[str, str]] = {}
    for a, b, src, lab in rows:
        a, b = int(a), int(b)
        if a == b or src not in order:
            continue
        key = (a, b) if a < b else (b, a)
        per.setdefault(key, {})[src] = str(lab).upper()
    out: dict[tuple[int, int], tuple[str, str]] = {}
    for key, by_src in per.items():
        picked = pick_by_precedence(by_src, sources=order)
        if picked is not None:
            out[key] = picked
    return out


def _table_exists(name: str) -> bool:
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", [name])
        return bool(cur.fetchone()[0])


def load_trusted_labels(sources: Iterable[str] = TRUSTED_LABEL_SOURCES) -> dict[tuple[int, int], tuple[str, str]]:
    """Etiqueta de confianza por par: ``{(a, b): (etiqueta, fuente)}`` con precedencia HUMAN > CLAUDE.

    Dentro de cada fuente manda la etiqueta más reciente del par (``updated_at``, como hacía
    ``load_human_labels`` con HUMAN). UNSURE se conserva solo si ninguna fuente decide.
    """
    order = check_sources(sources)
    if not order or not _table_exists("pair_labels"):
        return {}
    with connection.cursor() as cur:
        cur.execute(
            """
            SELECT DISTINCT ON (LEAST(pid_a, pid_b), GREATEST(pid_a, pid_b), source)
                   LEAST(pid_a, pid_b), GREATEST(pid_a, pid_b), source, upper(label)
            FROM pair_labels
            WHERE source = ANY(%s) AND pid_a <> pid_b
            ORDER BY LEAST(pid_a, pid_b), GREATEST(pid_a, pid_b), source,
                     COALESCE(updated_at, created_at) DESC, id DESC
            """,
            [list(order)],
        )
        rows = cur.fetchall()
    return resolve_trusted(rows, order)


def count_by_source(labels: Mapping[tuple[int, int], tuple[str, str]]) -> dict[str, int]:
    """``{fuente: pares}`` de un resultado de :func:`load_trusted_labels` (para resúmenes)."""
    out: dict[str, int] = {}
    for _lab, src in labels.values():
        out[src] = out.get(src, 0) + 1
    return dict(sorted(out.items()))
