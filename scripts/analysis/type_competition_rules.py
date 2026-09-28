"""Reglas de vecindario de tipo sobre los vecinos guardados por ``type_competition_hits.py`` (agente-competencia-tipo).

Para cada regla (título solo a τ, título + foto, fusionado) calcula las identidades del tipo por entregable y, para una
lista de clústeres (``--clusters``) o una muestra estratificada (``--sample``), escribe los vecinos de otros
proveedores con sus cosenos de título y foto para revisarlos a mano. Solo lectura.

    py scripts/analysis/type_competition_rules.py --hits <scratch>/hits-cv2.7.npz --clusters 473323,476360 --out r.md
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from saturation_engine.services.winners_v2 import type_competition as tc  # noqa: E402


def rule_mask(st: np.ndarray, sv: np.ndarray, rule: str) -> np.ndarray:
    """``t0.80`` = título ≥ 0.80; ``tv0.70-0.75`` = título ≥ 0.70 y foto ≥ 0.75 (sin foto: título ≥ 0.80);
    ``f0.75`` = (título + foto)/2 ≥ 0.75 (sin foto: título ≥ 0.80)."""
    if rule.startswith("tv"):
        a, b = (float(x) for x in rule[2:].split("-"))
        nov = np.isnan(sv)
        return np.where(nov, st >= 0.80, (st >= a) & (np.nan_to_num(sv) >= b))
    if rule.startswith("f"):
        t = float(rule[1:])
        nov = np.isnan(sv)
        return np.where(nov, st >= 0.80, (st + np.nan_to_num(sv)) / 2 >= t)
    return st >= float(rule[1:])


def identities_per_query(n: int, q: np.ndarray, ident: np.ndarray, mask: np.ndarray, own_keys: np.ndarray,
                         base: int) -> np.ndarray:
    keys = np.union1d(q[mask].astype(np.int64) * base + ident[mask], own_keys)
    return np.bincount(keys // base, minlength=n)[:n]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hits", required=True)
    ap.add_argument("--rules", default="t0.70,t0.75,t0.80,t0.85,tv0.65-0.80,tv0.70-0.75,tv0.70-0.80,f0.72,f0.75,f0.78")
    ap.add_argument("--clusters", default="")
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--seed", type=int, default=20260928)
    ap.add_argument("--per-cluster", type=int, default=14)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json-out", default="")
    a = ap.parse_args()
    z = np.load(a.hits)
    cids = z["cids"]
    n = len(cids)
    q, pid, ident, st, sv = z["q"], z["pid"], z["ident"].astype(np.int64), z["st"], z["sv"]
    base = int(max(ident.max(), z["mem_ident"].max())) + 1
    own_keys = np.unique(z["mem_q"].astype(np.int64) * base + z["mem_ident"])
    is_own = np.isin(q.astype(np.int64) * base + ident, own_keys)
    rules = a.rules.split(",")
    counts = {r: identities_per_query(n, q, ident, rule_mask(st, sv, r), own_keys, base) for r in rules}
    has = z["has_t"]
    summ = {}
    for r in rules:
        x = counts[r][has]
        summ[r] = {f"p{p}": int(np.percentile(x, p, method="lower")) for p in (25, 50, 75, 90, 95, 99)} | {
            "mean": round(float(x.mean()), 1), "le10": round(float((x <= 10).mean()), 3),
            "le40": round(float((x <= 40).mean()), 3)}
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(summ, indent=1), encoding="utf-8")
    row_of = {int(c): i for i, c in enumerate(cids.tolist())}
    chosen: list[int] = []
    if a.clusters:
        chosen += [row_of[int(c)] for c in a.clusters.split(",") if int(c) in row_of]
    if a.sample:
        rnd = random.Random(a.seed)
        ref = counts["t0.75"]
        strata = [(1, 2), (3, 5), (6, 15), (16, 50), (51, 10**9)]
        per = max(1, a.sample // len(strata))
        for lo, hi in strata:
            pool = [i for i in range(n) if has[i] and lo <= ref[i] <= hi and i not in chosen]
            chosen += rnd.sample(pool, min(per, len(pool)))
    order = np.argsort(q, kind="stable")
    qs = q[order]
    starts = np.searchsorted(qs, np.arange(n + 1))
    blocks = []
    want = set()
    rnd = random.Random(a.seed + 1)
    for i in chosen:
        idx = order[starts[i]:starts[i + 1]]
        idx = idx[~is_own[idx]]
        # best listing per other identity
        best: dict[int, int] = {}
        for j in idx.tolist():
            k = int(ident[j])
            if k not in best or st[j] > st[best[k]]:
                best[k] = j
        rows = list(best.values())
        # spread over the title range: sort by title cos and take evenly spaced rows
        rows.sort(key=lambda j: -st[j])
        if len(rows) > a.per_cluster:
            pos = np.linspace(0, len(rows) - 1, a.per_cluster).round().astype(int)
            rows = [rows[p] for p in sorted(set(pos.tolist()))]
        want.update(int(pid[j]) for j in rows)
        blocks.append((i, rows, len(best)))
    titles = tc.example_titles(sorted(want))
    ctitles = dict(tc._rows("SELECT cluster_id, canonical_title FROM clusters_v2 WHERE cluster_id = ANY(%s)",
                            [[int(cids[i]) for i in chosen]]))
    lines = ["# Vecinos de tipo por regla", "", "Distribución de identidades del tipo (entregables):", "",
             "| regla | p25 | p50 | p75 | p90 | p95 | p99 | media | ≤ 10 | ≤ 40 |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r in rules:
        s = summ[r]
        lines.append(f"| {r} | {s['p25']} | {s['p50']} | {s['p75']} | {s['p90']} | {s['p95']} | {s['p99']} | {s['mean']} | "
                     f"{s['le10']:.1%} | {s['le40']:.1%} |")
    lines.append("")
    for k, (i, rows, n_other) in enumerate(blocks, 1):
        c = int(cids[i])
        lines.append(f"## {k}. #{c} «{ctitles.get(c)}» — {n_other} otros proveedores con título ≥ 0.62")
        lines.append("identidades por regla: " + ", ".join(f"{r} {int(counts[r][i])}" for r in rules))
        for j in rows:
            v = "—" if np.isnan(sv[j]) else f"{sv[j]:.2f}"
            lines.append(f"- t {st[j]:.3f} · f {v} · «{(titles.get(int(pid[j])) or '')[:70]}» (#{int(pid[j])})")
        lines.append("")
    Path(a.out).write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps(summ, indent=0))


if __name__ == "__main__":
    main()
