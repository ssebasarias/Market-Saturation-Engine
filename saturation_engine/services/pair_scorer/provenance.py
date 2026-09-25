"""Provenance of ``pair_scores`` rows (D-164, D-172; H-190).

``score_candidate_pairs`` stores, with every score, the ``candidate_pairs`` build it read
(``pairs_build_version``), the SHA-1 of the feature vector the model saw (``features_hash``) and
the SHA-1 of the scorer files (``model_sha1``). The readers (clustering scorer band, winners
``q = p_same``) compare ``pairs_build_version`` with the build(s) now in ``candidate_pairs`` and
**warn** (log + summary counters) when a score comes from another build or has no provenance
(written before migration 0022). They do not drop those rows: the policy of the scorer does not
change here; the fix is to re-score (``score_candidate_pairs --version <v>``).

All helpers degrade when the table or the column is missing (D-112).
"""

from __future__ import annotations

from collections import Counter

from django.db import connection

UNKNOWN = "NULL"


def column_exists(table: str, column: str) -> bool:
    with connection.cursor() as cur:
        cur.execute(
            "SELECT EXISTS (SELECT 1 FROM information_schema.columns "
            "WHERE table_schema = current_schema() AND table_name = %s AND column_name = %s)",
            [table, column],
        )
        return bool(cur.fetchone()[0])


def current_pairs_builds(pairs_build: str | None = None) -> list[str]:
    """``build_version`` values now in ``candidate_pairs`` (only ``pairs_build`` if it has rows)."""
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass('candidate_pairs') IS NOT NULL")
        if not cur.fetchone()[0]:
            return []
        if pairs_build:
            cur.execute("SELECT EXISTS (SELECT 1 FROM candidate_pairs WHERE build_version = %s)", [pairs_build])
            return [pairs_build] if cur.fetchone()[0] else []
        cur.execute("SELECT DISTINCT build_version FROM candidate_pairs ORDER BY 1")
        return [r[0] for r in cur.fetchall()]


def available() -> bool:
    return column_exists("pair_scores", "pairs_build_version")


def summarize(builds_of_rows, current: list[str]) -> dict:
    """Counters over the ``pairs_build_version`` of the rows used (``None`` = unknown). Pure."""
    counts = Counter(UNKNOWN if b is None else str(b) for b in builds_of_rows)
    cur = set(current)
    return {
        "pairs_builds_current": list(current),
        "pairs_builds_of_scores": dict(sorted(counts.items())),
        "n_rows_other_pairs_build": int(sum(n for b, n in counts.items() if b != UNKNOWN and b not in cur)),
        "n_rows_unknown_pairs_build": int(counts.get(UNKNOWN, 0)),
    }


def warning_text(info: dict, version: str | None) -> str | None:
    """One line for the logs when some scores are not from the current pairs build, else ``None``."""
    other = int(info.get("n_rows_other_pairs_build") or 0)
    unknown = int(info.get("n_rows_unknown_pairs_build") or 0)
    if not other and not unknown:
        return None
    seen = {b: n for b, n in (info.get("pairs_builds_of_scores") or {}).items()
            if b not in set(info.get("pairs_builds_current") or [])}
    parts = []
    if other:
        parts.append(f"{other:,} filas calculadas sobre otro build de candidate_pairs ({seen})")
    if unknown:
        parts.append(f"{unknown:,} filas sin procedencia (anteriores a la migración 0022)")
    return (f"pair_scores {version}: " + "; ".join(parts) + f"; build actual de candidate_pairs "
            f"{info.get('pairs_builds_current')}. Se usan igual; re-puntúe con "
            f"score_candidate_pairs --version {version} (D-164)")
