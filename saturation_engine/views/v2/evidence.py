"""Evidence read from optional tables (``candidate_pairs``, ``pair_judgments``) and ``pair_labels``.

Every function returns an empty result when its table (or a needed column) is
missing — callers never branch on the environment.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from saturation_engine.models import PairLabel

from .common import (
    OptionalTables,
    clean_signals,
    fetch_dicts,
    pair_key,
    product_briefs,
    product_clusters_for,
    to_float,
)


def _ids(pids: Iterable[int]) -> list[int]:
    return sorted({int(p) for p in pids})


def signals_among(ot: OptionalTables, pids: Iterable[int], limit: int = 300) -> list[dict]:
    """Candidate-pair signals for pairs whose two ends are both in ``pids``."""
    ids = _ids(pids)
    if len(ids) < 2 or not ot.has("candidate_pairs", "pid_a", "pid_b"):
        return []
    rows = fetch_dicts(
        f"""
        SELECT cp.pid_a, cp.pid_b, {ot.signal_select('cp')}, {ot.strength_expr('cp')} AS strength
        FROM candidate_pairs cp
        WHERE cp.pid_a = ANY(%s) AND cp.pid_b = ANY(%s)
        ORDER BY strength DESC, cp.pid_a, cp.pid_b
        LIMIT %s
        """,
        [ids, ids, limit],
    )
    return [{"pid_a": int(r["pid_a"]), "pid_b": int(r["pid_b"]), **clean_signals(r)} for r in rows]


def signals_for_pairs(ot: OptionalTables, pairs: Sequence[tuple[int, int]]) -> dict[tuple[int, int], dict]:
    """``{(min, max): signals}`` for explicit pairs (either orientation stored)."""
    if not pairs or not ot.has("candidate_pairs", "pid_a", "pid_b"):
        return {}
    keys = [pair_key(a, b) for a, b in pairs]
    rows = fetch_dicts(
        f"""
        SELECT cp.pid_a, cp.pid_b, {ot.signal_select('cp')}
        FROM candidate_pairs cp
        JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b)
          ON (cp.pid_a = k.a AND cp.pid_b = k.b) OR (cp.pid_a = k.b AND cp.pid_b = k.a)
        """,
        [[a for a, _ in keys], [b for _, b in keys]],
    )
    return {pair_key(r["pid_a"], r["pid_b"]): clean_signals(r) for r in rows}


def _judgment_rows(ot: OptionalTables, where: str, params: list, limit: int) -> list[dict]:
    if not ot.has("pair_judgments", "pid_a", "pid_b"):
        return []
    order = "j.created_at DESC NULLS LAST" if "created_at" in ot.columns("pair_judgments") else "j.pid_a"
    rows = fetch_dicts(
        f"""
        SELECT j.pid_a, j.pid_b, {ot.judgment_select('j')}
        FROM pair_judgments j
        WHERE {where}
        ORDER BY {order}
        LIMIT %s
        """,
        [*params, limit],
    )
    out = []
    for r in rows:
        out.append(
            {
                "pid_a": int(r["pid_a"]),
                "pid_b": int(r["pid_b"]),
                "mode": r["mode"],
                "model": r["model"],
                "same_product": r["same_product"],
                "confidence": to_float(r["confidence"]),
                "relation": r["relation"],
                "reasoning": r["reasoning"],
                "created_at": r["created_at"],
            }
        )
    return out


def judgments_among(ot: OptionalTables, pids: Iterable[int], limit: int = 200) -> list[dict]:
    ids = _ids(pids)
    if len(ids) < 2:
        return []
    return _judgment_rows(ot, "j.pid_a = ANY(%s) AND j.pid_b = ANY(%s)", [ids, ids], limit)


def judgments_for_pairs(ot: OptionalTables, pairs: Sequence[tuple[int, int]]) -> dict[tuple[int, int], list[dict]]:
    if not pairs:
        return {}
    keys = [pair_key(a, b) for a, b in pairs]
    ids = _ids([p for k in keys for p in k])
    rows = _judgment_rows(ot, "j.pid_a = ANY(%s) AND j.pid_b = ANY(%s)", [ids, ids], 1000)
    wanted = set(keys)
    out: dict[tuple[int, int], list[dict]] = {}
    for r in rows:
        k = pair_key(r["pid_a"], r["pid_b"])
        if k in wanted:
            out.setdefault(k, []).append(r)
    return out


def labels_among(pids: Iterable[int], limit: int = 200) -> list[dict]:
    ids = _ids(pids)
    if len(ids) < 2:
        return []
    qs = PairLabel.objects.filter(pid_a__in=ids, pid_b__in=ids).order_by("-created_at")[:limit]
    return [
        {
            "id": lab.pk,
            "pid_a": lab.pid_a,
            "pid_b": lab.pid_b,
            "label": lab.label,
            "source": lab.source,
            "labeled_by": lab.labeled_by,
            "origin": lab.origin,
            "notes": lab.notes,
            "created_at": lab.created_at,
        }
        for lab in qs
    ]


def outside_candidates(
    ot: OptionalTables, member_ids: Iterable[int], build: str | None, limit: int = 12
) -> list[dict]:
    """Strongest cross-supplier candidate pairs from a member to a product *outside* the set.

    These are the potential missed duplicates — the expensive error for a winner (plan-v2 §Principios 1).
    Only active ``PRODUCT`` listings count as outside competitors (D-013): an inactive
    listing or a shipping fee is not a missed duplicate (review H-127).
    """
    ids = _ids(member_ids)
    if not ids or not ot.has("candidate_pairs", "pid_a", "pid_b"):
        return []
    rows = fetch_dicts(
        f"""
        SELECT cp.pid_a, cp.pid_b, {ot.signal_select('cp')}, {ot.strength_expr('cp')} AS strength
        FROM candidate_pairs cp
        JOIN products pa ON pa.product_id = cp.pid_a
        JOIN products pb ON pb.product_id = cp.pid_b
        WHERE (cp.pid_a = ANY(%s) OR cp.pid_b = ANY(%s))
          AND NOT (cp.pid_a = ANY(%s) AND cp.pid_b = ANY(%s))
          AND pa.supplier_id IS DISTINCT FROM pb.supplier_id
          AND CASE WHEN cp.pid_a = ANY(%s)
                   THEN pb.is_active AND pb.listing_kind = 'PRODUCT'
                   ELSE pa.is_active AND pa.listing_kind = 'PRODUCT' END
        ORDER BY strength DESC, cp.pid_a, cp.pid_b
        LIMIT %s
        """,
        [ids, ids, ids, ids, ids, limit * 4],
    )
    member_set = set(ids)
    # One entry per outside product (its strongest link to any member).
    picked, outside_ids, seen = [], [], set()
    for r in rows:
        other = int(r["pid_b"]) if int(r["pid_a"]) in member_set else int(r["pid_a"])
        if other not in seen:
            seen.add(other)
            picked.append(r)
            outside_ids.append(other)
        if len(picked) >= limit:
            break
    rows = picked
    briefs = product_briefs(outside_ids)
    clusters = product_clusters_for(outside_ids, build)
    decisions = decisions_for_pairs(ot, [(int(r["pid_a"]), int(r["pid_b"])) for r in rows], build)
    out = []
    for r, other in zip(rows, outside_ids):
        if other not in briefs:
            continue
        member = int(r["pid_a"]) if other == int(r["pid_b"]) else int(r["pid_b"])
        cl = clusters.get(other) or {}
        sims = similarity_parts(r)
        out.append(
            {
                "member_id": member,
                "product": briefs[other],
                "other_cluster_id": cl.get("cluster_id"),
                "other_cluster_title": cl.get("canonical_title"),
                # the strongest cosine (photo or title): a resemblance, NOT a probability of being the same
                # product (D-472 (d), D-513); ``strength_kind`` says which one it is
                "strength": float(r["strength"] or 0.0),
                **sims,
                "decision": decisions.get(pair_key(int(r["pid_a"]), int(r["pid_b"]))),
                "signals": clean_signals(r),
            }
        )
    return out


def _max_or_none(*values) -> float | None:
    got = [float(v) for v in values if v is not None]
    return max(got) if got else None


def similarity_parts(row: dict) -> dict:
    """Split the fused ``strength`` into its photo and title parts (cosines in [0, 1]).

    ``visual_sim`` = max(``visual_cos``, ``visual_max_img``), ``title_sim`` = max(MiniLM, bge-m3);
    ``strength_kind`` = the one that gives ``strength`` (``visual`` | ``title`` | None without signals).
    """
    v = _max_or_none(row.get("visual_cos"), row.get("visual_max_img"))
    t = _max_or_none(row.get("title_cos_minilm"), row.get("title_cos_bge"))
    kind = None
    if v is not None or t is not None:
        kind = "visual" if (v if v is not None else -1.0) >= (t if t is not None else -1.0) else "title"
    return {"visual_sim": v, "title_sim": t, "strength_kind": kind}


def decisions_for_pairs(
    ot: OptionalTables, pairs: Sequence[tuple[int, int]], build: str | None
) -> dict[tuple[int, int], dict]:
    """``{(min, max): decision}`` of ``pair_decisions`` for the cluster's build (band, reason, calibrated
    ``p_same`` of the scorer the build used). Empty without the table, the columns or a build."""
    if not pairs or not build or not ot.has("pair_decisions", "pid_a", "pid_b", "band", "reason", "build_version"):
        return {}
    cols = ot.columns("pair_decisions")
    opt = ", ".join(f"d.{c}" if c in cols else f"NULL AS {c}" for c in ("p_same", "scorer_version", "band_source"))
    keys = sorted({pair_key(a, b) for a, b in pairs})
    rows = fetch_dicts(
        f"""
        SELECT d.pid_a, d.pid_b, d.band, d.reason, {opt}
        FROM pair_decisions d
        JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b) ON d.pid_a = k.a AND d.pid_b = k.b
        WHERE d.build_version = %s
        """,
        [[a for a, _ in keys], [b for _, b in keys], build],
    )
    return {
        pair_key(r["pid_a"], r["pid_b"]): {
            "band": r["band"],
            "reason": r["reason"],
            "p_same": to_float(r["p_same"]),
            "scorer_version": r["scorer_version"],
            "band_source": r["band_source"],
        }
        for r in rows
    }
