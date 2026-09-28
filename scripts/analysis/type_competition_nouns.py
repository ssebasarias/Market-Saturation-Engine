"""Tipo por **sustantivo principal** del título (agente-competencia-tipo, D-472 (c)): prototipo y revisión.

Lee el universo del build (listados vendibles de sus clústeres PRODUCT), saca el sustantivo principal de cada
``title_core`` (``type_competition.head_noun``) y cuenta identidades por sustantivo; cruza con los vecinos guardados por
``type_competition_hits.py`` (coseno bge ≥ 0.62) para las variantes «sustantivo + coseno ≥ τ». Escribe la tabla de
distribución por regla y, para los clústeres pedidos y una muestra estratificada, los vecinos de otros proveedores
para revisarlos a mano. Solo lectura.

    py scripts/analysis/type_competition_nouns.py --build cv2.7 --hits <scratch>/hits-cv2.7.npz --clusters 473323 \
        --sample 30 --out revision.md --json-out nouns.json
"""

from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from saturation_engine.services.winners_v2 import type_competition as tc  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--hits", required=True)
    ap.add_argument("--clusters", default="")
    ap.add_argument("--sample", type=int, default=0)
    ap.add_argument("--seed", type=int, default=20260928)
    ap.add_argument("--per-cluster", type=int, default=12)
    ap.add_argument("--taus", default="0.62,0.66,0.70,0.75")
    ap.add_argument("--out", required=True)
    ap.add_argument("--json-out", default="")
    ap.add_argument("--vocab-out", default="")
    a = ap.parse_args()
    z = np.load(a.hits)
    cids = z["cids"]
    n = len(cids)
    ver = str(z["identity_version"]) or None
    uni = tc.load_universe(a.build, ver)
    cores = dict(tc._rows("SELECT product_id, title_core FROM products WHERE product_id = ANY(%s)",
                          [[int(x) for x in uni.pids.tolist()]]))
    titles_u = [cores.get(int(p)) or "" for p in uni.pids.tolist()]
    vocab = tc.build_vocabulary(titles_u, uni.identities)
    nouns_u = np.array([tc.head_noun(t, vocab) or "" for t in titles_u], dtype=object)
    by_noun: dict[str, list[int]] = {}
    for u, nn in enumerate(nouns_u.tolist()):
        if nn:
            by_noun.setdefault(nn, []).append(u)
    # identities per noun over the universe
    per_noun: dict[str, set] = {}
    for nn, i in zip(nouns_u.tolist(), uni.identities.tolist()):
        if nn:
            per_noun.setdefault(nn, set()).add(int(i))
    ctitle = dict(tc._rows("SELECT cluster_id, canonical_title FROM clusters_v2 WHERE cluster_id = ANY(%s)",
                           [[int(c) for c in cids.tolist()]]))
    # the cluster's noun: majority over its members, else its canonical title
    row_of = {int(c): i for i, c in enumerate(cids.tolist())}
    mem_q, mem_pid, mem_ident = z["mem_q"].astype(np.int64), z["mem_pid"].astype(np.int64), z["mem_ident"].astype(np.int64)
    pos_u = np.searchsorted(uni.pids, mem_pid)
    votes: dict[int, Counter] = {}
    for qq, pu in zip(mem_q.tolist(), pos_u.tolist()):
        nn = nouns_u[pu]
        if nn:
            votes.setdefault(qq, Counter())[nn] += 1
    qnoun = []
    for i, c in enumerate(cids.tolist()):
        if i in votes:
            qnoun.append(sorted(votes[i].items(), key=lambda kv: (-kv[1], kv[0]))[0][0])
        else:
            qnoun.append(tc.head_noun(ctitle.get(int(c)) or "", vocab) or "")
    qnoun = np.array(qnoun, dtype=object)
    own: dict[int, set] = {}
    for qq, ii in zip(mem_q.tolist(), mem_ident.tolist()):
        own.setdefault(qq, set()).add(int(ii))
    noun_count = np.array([len(per_noun.get(qnoun[i], set()) | own.get(i, set())) if qnoun[i] else len(own.get(i, set()))
                           for i in range(n)], dtype=np.int64)
    # noun + cosine: hits with the same noun
    q, pid, ident, st = z["q"].astype(np.int64), z["pid"].astype(np.int64), z["ident"].astype(np.int64), z["st"]
    hit_noun = nouns_u[np.searchsorted(uni.pids, pid)]
    same = hit_noun == qnoun[q]
    taus = [float(t) for t in a.taus.split(",")]
    base = int(max(ident.max(), mem_ident.max())) + 1
    own_keys = np.unique(mem_q * base + mem_ident)
    nc = {}
    for t in taus:
        m = same & (st >= t)
        keys = np.union1d(q[m] * base + ident[m], own_keys)
        nc[t] = np.bincount(keys // base, minlength=n)[:n]
    # title-only at 0.80 for reference, and noun-less fallback
    m = st >= 0.80
    t80 = np.bincount(np.union1d(q[m] * base + ident[m], own_keys) // base, minlength=n)[:n]
    has = z["has_t"]
    rules = {"sust": noun_count, **{f"sust+t{t:.2f}": nc[t] for t in taus}, "t0.80": t80}

    def dist(x):
        return {f"p{p}": int(np.percentile(x, p, method="lower")) for p in (10, 25, 50, 75, 90, 95, 99)} | {
            "mean": round(float(x.mean()), 1), "max": int(x.max()),
            "share_le": {str(c): round(float((x <= c).mean()), 3) for c in (3, 5, 10, 20, 40, 80, 150, 300)}}

    summ = {"build": a.build, "identity_version": ver, "universe_listings": int(len(uni.pids)),
            "vocab_size": len(vocab.nouns), "universe_with_noun": int((nouns_u != "").sum()),
            "queries": n, "queries_with_noun": int((qnoun != "").sum()),
            "rules": {r: dist(x[has]) for r, x in rules.items()},
            "top_nouns": sorted(((k, len(v)) for k, v in per_noun.items()), key=lambda kv: -kv[1])[:40]}
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(summ, indent=1, ensure_ascii=False), encoding="utf-8")
    if a.vocab_out:
        Path(a.vocab_out).write_text(json.dumps(sorted(vocab.identities.items(), key=lambda kv: -kv[1]), ensure_ascii=False), encoding="utf-8")
    chosen = [row_of[int(c)] for c in a.clusters.split(",") if c and int(c) in row_of]
    if a.sample:
        rnd = random.Random(a.seed)
        ref = nc[taus[0]]
        strata = [(1, 2), (3, 5), (6, 15), (16, 50), (51, 10**9)]
        per = max(1, a.sample // len(strata))
        for lo, hi in strata:
            pool = [i for i in range(n) if has[i] and lo <= ref[i] <= hi and i not in chosen]
            chosen += rnd.sample(pool, min(per, len(pool)))
    order = np.argsort(q, kind="stable")
    starts = np.searchsorted(q[order], np.arange(n + 1))
    is_own = np.isin(q * base + ident, own_keys)
    want: set[int] = set()
    blocks = []
    for i in chosen:
        idx = order[starts[i]:starts[i + 1]]
        idx = idx[~is_own[idx] & same[idx]]
        best: dict[int, int] = {}
        for j in idx.tolist():
            k = int(ident[j])
            if k not in best or st[j] > st[best[k]]:
                best[k] = j
        rows = sorted(best.values(), key=lambda j: -st[j])
        if len(rows) > a.per_cluster:
            p = np.linspace(0, len(rows) - 1, a.per_cluster).round().astype(int)
            rows = [rows[x] for x in sorted(set(p.tolist()))]
        want.update(int(pid[j]) for j in rows)
        # a few listings of the noun below 0.62 (not in the hits): the far end of the noun
        # a random sample of the whole noun (other identities, any cosine): how broad the noun is
        pool = [u for u in by_noun.get(qnoun[i], []) if int(uni.identities[u]) not in own.get(i, set())]
        rnd_noun = random.Random(a.seed + i).sample(pool, min(6, len(pool)))
        blocks.append((i, rows, [titles_u[u] for u in rnd_noun]))
    titles = tc.example_titles(sorted(want))
    lines = [f"# Tipo por sustantivo — {a.build} (identidades `{ver}`)", "",
             f"Vocabulario de sustantivos: {len(vocab.nouns):,}; listados del universo con sustantivo: "
             f"{summ['universe_with_noun']:,}/{len(uni.pids):,}; entregables con sustantivo: "
             f"{summ['queries_with_noun']:,}/{n:,}.", "",
             "| regla | p10 | p25 | p50 | p75 | p90 | p95 | p99 | media | ≤ 10 | ≤ 40 |",
             "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for r, s in summ["rules"].items():
        lines.append(f"| {r} | {s['p10']} | {s['p25']} | {s['p50']} | {s['p75']} | {s['p90']} | {s['p95']} | {s['p99']} "
                     f"| {s['mean']} | {s['share_le']['10']:.1%} | {s['share_le']['40']:.1%} |")
    lines.append("")
    for k, (i, rows, noun_sample) in enumerate(blocks, 1):
        c = int(cids[i])
        lines.append(f"## {k}. #{c} «{ctitle.get(c)}» — sustantivo «{qnoun[i]}»")
        lines.append("identidades: " + ", ".join(f"{r} {int(x[i])}" for r, x in rules.items()))
        for j in rows:
            lines.append(f"- t {st[j]:.3f} · «{(titles.get(int(pid[j])) or '')[:70]}» (#{int(pid[j])})")
        if noun_sample:
            lines.append("- al azar del sustantivo: " + "; ".join(f"«{t[:50]}»" for t in noun_sample))
        lines.append("")
    Path(a.out).write_text("\n".join(lines), encoding="utf-8")
    print(json.dumps({r: {k: v for k, v in s.items() if k != "share_le"} for r, s in summ["rules"].items()}))


if __name__ == "__main__":
    main()
