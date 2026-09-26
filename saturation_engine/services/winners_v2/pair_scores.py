"""Calibrated P(same product) per candidate pair for winners v2 (D-145 (4), D-148).

``attach_pair_scores`` reads ``pair_scores`` (one scorer version; rows of another
``features_version`` are ignored, D-145 (5)) and copies ``p_same`` into the
``PairEvidence`` of every cluster of a loaded ``BuildData``. ``evidence.summarize_cluster``
then uses ``q = p_same`` for each pending gray pair and ``1 − Π(1 − p)`` per pending unit
(``cfg["use_pair_scores"]``); a pair without a row keeps the per-tier ``q_gray``.

It runs between ``scoring.load_build`` and ``scoring.score_build`` (command
``score_winners_v2`` and ``scripts/winners_report.py``), so ``score_build`` stays pure
and ``load_build`` untouched. Read-only; the table is optional (``to_regclass``, D-112).

Provenance (D-164, D-172): rows computed on another ``candidate_pairs`` build than the one now
in the table, or without provenance, are counted (``n_rows_other_pairs_build`` /
``n_rows_unknown_pairs_build``) and logged as a warning; they are still used.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import replace

import numpy as np
from django.db import connection

from .config import WINNERS_V1
from .evidence import GRAY

log = logging.getLogger(__name__)


def _table_exists(name: str) -> bool:
    with connection.cursor() as cur:
        cur.execute("SELECT to_regclass(%s) IS NOT NULL", [name])
        return bool(cur.fetchone()[0])


def load_pair_scores(model_version: str, features_version: str | None = None,
                     pairs: list[tuple[int, int]] | None = None) -> tuple[np.ndarray, dict]:
    """``(array [n, 3] of pid_a, pid_b, p_same, info)`` for one scorer version.

    ``pairs`` (order-free): read only those rows (a report on a sample of clusters, H-373) instead of the whole
    version (11.2 M rows for ``ps2`` on ``rv2.2``)."""
    from saturation_engine.services.pair_scorer import provenance

    info = {"model_version": model_version, "features_version_expected": features_version,
            "available": _table_exists("pair_scores"), "n_rows": 0, "n_rows_other_features": 0}
    if not info["available"]:
        return np.zeros((0, 3)), info
    has_prov = provenance.available()
    prov_col = "pairs_build_version" if has_prov else "NULL::text"
    with connection.cursor() as cur:
        if pairs is None:
            cur.execute(
                f"SELECT pid_a, pid_b, p_same, (%s::text IS NULL OR features_version = %s::text), {prov_col} "
                "FROM pair_scores WHERE model_version = %s",
                [features_version, features_version, model_version],
            )
            rows = cur.fetchall()
        else:
            keys = sorted({(min(int(a), int(b)), max(int(a), int(b))) for a, b in pairs})
            rows = []
            for k in range(0, len(keys), 200_000):
                part = keys[k:k + 200_000]
                cur.execute(
                    f"SELECT s.pid_a, s.pid_b, s.p_same, (%s::text IS NULL OR s.features_version = %s::text), "
                    f"{'s.' + prov_col if has_prov else prov_col} FROM pair_scores s "
                    "JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b) ON s.pid_a = k.a AND s.pid_b = k.b "
                    "WHERE s.model_version = %s",
                    [features_version, features_version, [x[0] for x in part], [x[1] for x in part], model_version],
                )
                rows += cur.fetchall()
            info["restricted_to_pairs"] = len(keys)
    info["n_rows"] = len(rows)
    ok = [(a, b, p) for a, b, p, good, _ in rows if good]
    info["n_rows_other_features"] = len(rows) - len(ok)
    info["provenance_available"] = has_prov
    if has_prov:
        # SELECT DISTINCT over the whole candidate_pairs takes ≈ 20 s at 11 M rows: with ``pairs`` only the builds
        # of those pairs are asked about
        # (with ``pairs``: at most PROVENANCE_PROBE keys, evenly spaced; 219k probes took minutes under I/O pressure)
        current = (provenance.current_pairs_builds() if pairs is None
                   else _pairs_builds_of(keys[::max(1, len(keys) // PROVENANCE_PROBE)]))
        info.update(provenance.summarize([pb for *_, good, pb in rows if good], current))
    arr = np.array(ok, dtype=np.float64).reshape(-1, 3)
    return arr, info


#: keys probed in candidate_pairs to name the current pairs builds of a restricted load (provenance only)
PROVENANCE_PROBE = 2000


def _pairs_builds_of(keys: list[tuple[int, int]]) -> list[str]:
    """``build_version`` values of ``candidate_pairs`` among ``keys`` (sorted (pid_a, pid_b) pairs)."""
    if not keys or not _table_exists("candidate_pairs"):
        return []
    out: set[str] = set()
    with connection.cursor() as cur:
        for k in range(0, len(keys), 200_000):
            part = keys[k:k + 200_000]
            cur.execute("SELECT DISTINCT cp.build_version FROM candidate_pairs cp "
                        "JOIN unnest(%s::bigint[], %s::bigint[]) AS k(a, b) ON cp.pid_a = k.a AND cp.pid_b = k.b",
                        [[x[0] for x in part], [x[1] for x in part]])
            out |= {r[0] for r in cur.fetchall() if r[0] is not None}
    return sorted(out)


def lookup(arr: np.ndarray, pid_a, pid_b) -> np.ndarray:
    """``p_same`` for each (pid_a, pid_b) (order-free: the smaller id goes first); NaN if missing. Pure."""
    a = np.asarray(pid_a, dtype=np.int64)
    b = np.asarray(pid_b, dtype=np.int64)
    lo, hi = np.minimum(a, b), np.maximum(a, b)
    out = np.full(len(lo), np.nan)
    if not len(arr) or not len(lo):
        return out
    sa, sb = arr[:, 0].astype(np.int64), arr[:, 1].astype(np.int64)
    base = np.int64(max(int(sb.max()), int(hi.max()), int(sa.max()), int(lo.max())) + 1)
    ks = sa * base + sb
    order = np.argsort(ks, kind="stable")
    ks, ps = ks[order], arr[order, 2]
    kq = lo * base + hi
    pos = np.clip(np.searchsorted(ks, kq), 0, len(ks) - 1)
    hit = ks[pos] == kq
    out[hit] = ps[pos[hit]]
    return out


def attach_pair_scores(data, cfg: Mapping | None = None, scores: np.ndarray | None = None, *,
                       only_evidence_pairs: bool = False) -> dict:
    """Copy ``p_same`` into the ``PairEvidence`` of every cluster of ``data`` (in place).

    ``scores`` (``[n, 3]``: pid_a, pid_b, p_same) skips the database (tests). ``only_evidence_pairs`` reads only the
    rows of the pairs of ``data`` (a sample of clusters, H-373); the result is the same. Returns counts for the run
    summary; nothing is attached when ``cfg["use_pair_scores"]`` is false.
    """
    c = cfg or WINNERS_V1
    info: dict = {"enabled": bool(c.get("use_pair_scores")), "model_version": c.get("pair_scores_version")}
    if not info["enabled"]:
        return info
    if scores is None:
        wanted = ([(p.member_pid, p.other_pid) for cl in data.clusters for p in cl.pairs]
                  if only_evidence_pairs else None)
        scores, linfo = load_pair_scores(c["pair_scores_version"], c.get("pair_scores_features_version"), wanted)
        info.update(linfo)
        from saturation_engine.services.pair_scorer.provenance import warning_text

        warn = warning_text(linfo, c.get("pair_scores_version"))
        if warn:  # D-164: never silent
            log.warning(warn)
            info["provenance_warning"] = warn
    else:
        info.update({"available": True, "n_rows": int(len(scores)), "n_rows_other_features": 0})
    flat = [(ci, j, p.member_pid, p.other_pid) for ci, cl in enumerate(data.clusters) for j, p in enumerate(cl.pairs)]
    info["n_evidence_pairs"] = len(flat)
    if not flat or not len(scores):
        info["n_with_score"] = info["n_gray_pending"] = info["n_gray_pending_with_score"] = 0
        return info
    ps = lookup(scores, [f[2] for f in flat], [f[3] for f in flat])
    n_with = n_gp = n_gp_s = 0
    for (ci, j, _, _), p in zip(flat, ps.tolist()):
        cl = data.clusters[ci]
        pe = cl.pairs[j]
        pending = pe.band == GRAY and pe.was_gray and pe.verdict is None
        n_gp += int(pending)
        if p != p:  # NaN: no score
            continue
        n_with += 1
        n_gp_s += int(pending)
        cl.pairs[j] = replace(pe, p_same=float(p))
    info["n_with_score"] = n_with
    info["n_gray_pending"] = n_gp
    info["n_gray_pending_with_score"] = n_gp_s
    return info
