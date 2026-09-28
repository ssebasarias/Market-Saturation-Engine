"""Grupos de tipo (D-473): partición de los clústeres PRODUCT de un build en tipos por **sustantivo principal +
enlace promedio (UPGMA) de los centroides bge dentro del sustantivo**, y estadísticas por grupo para distinguir tipos
«de catálogo» (muchos modelos intercambiables) de tipos «héroe». Exploración de solo lectura (agente-competencia-tipo).

    py scripts/analysis/type_groups_explore.py --build cv2.7 --cuts 0.55,0.60,0.65 --nouns reloj,peluche,camiseta \
        --out <dir>
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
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
    ap.add_argument("--cuts", default="0.55,0.60,0.65")
    ap.add_argument("--nouns", default="reloj,peluche,camiseta,bolso,consola,dispensador,camilla,sabana,shilajit")
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-group", type=int, default=6)
    ap.add_argument("--max-groups", type=int, default=12)
    ap.add_argument("--group-cut", type=float, default=0.60)
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    cfg = tc.get_config()
    ver = tc.default_identity_version(a.build)
    uni = tc.load_universe(a.build, ver)
    vocab = tc.build_vocabulary(uni.titles, uni.identities, min_identities=int(cfg["vocab_min_identities"]))
    b_noun = [tc.head_noun(t, vocab, max_scan=int(cfg["max_scan"])) for t in uni.titles]
    cids, row = np.unique(uni.clusters, return_inverse=True)
    n = len(cids)
    votes: dict[int, list] = {}
    for r, nn in zip(row.tolist(), b_noun):
        votes.setdefault(r, []).append(nn)
    c_noun = [tc.majority(votes.get(i, [])) for i in range(n)]
    idents: dict[int, set] = {}
    for r, i in zip(row.tolist(), uni.identities.tolist()):
        idents.setdefault(r, set()).add(int(i))
    n_list = np.bincount(row, minlength=n)
    # centroids (float16), 16,384 clusters at a time
    order = np.argsort(uni.pids)
    pids_sorted = uni.pids[order]
    row_sorted = row[order]
    cent = np.zeros((n, 1024), dtype=np.float16)
    for s in range(0, n, 16384):
        sel = (row_sorted >= s) & (row_sorted < s + 16384)
        sums = np.zeros((min(16384, n - s), 1024), dtype=np.float32)
        for ids, rr, vecs in tc.iter_bge(pids_sorted[sel], [row_sorted[sel]], 8192):
            np.add.at(sums, rr - s, vecs)
        cent[s:s + len(sums)] = tc.l2_normalize(sums).astype(np.float16)
    print(f"{n:,} clústeres, centroides en {time.monotonic() - t0:.0f} s", flush=True)
    titles = dict(tc._rows("SELECT cluster_id, canonical_title FROM clusters_v2 WHERE cluster_id = ANY(%s)",
                           [[int(c) for c in cids.tolist()]]))
    by_noun: dict[str, list[int]] = {}
    for i, nn in enumerate(c_noun):
        if nn:
            by_noun.setdefault(nn, []).append(i)
    sizes = sorted(((k, len(v)) for k, v in by_noun.items()), key=lambda kv: -kv[1])
    cuts = [float(x) for x in a.cuts.split(",")]
    from scipy.cluster.hierarchy import fcluster, linkage

    lines = [f"# Grupos de tipo por sustantivo + UPGMA bge — `{a.build}`", "",
             f"{n:,} clústeres PRODUCT con listados vendibles; {sum(1 for x in c_noun if x):,} con sustantivo; "
             f"{len(by_noun):,} sustantivos. Sustantivos con más clústeres: "
             + ", ".join(f"{k} {v}" for k, v in sizes[:25]), ""]
    stats_all = {}
    for noun in [x for x in a.nouns.split(",") if x]:
        rows_n = by_noun.get(noun, [])
        if len(rows_n) < 2:
            continue
        X = cent[rows_n].astype(np.float32)
        Z = linkage(X, method="average", metric="cosine")
        lines.append(f"## «{noun}»: {len(rows_n):,} clústeres, {len(set().union(*(idents[i] for i in rows_n))):,} identidades")
        for cut in cuts:
            lab = fcluster(Z, t=1.0 - cut, criterion="distance")
            cnt = Counter(lab.tolist())
            big = cnt.most_common(a.max_groups)
            lines.append(f"### corte {cut:.2f}: {len(cnt):,} grupos; los mayores (clústeres / identidades):")
            for g, sz in big:
                members = [rows_n[k] for k in np.flatnonzero(lab == g).tolist()]
                ids_g = set().union(*(idents[i] for i in members))
                sample = [titles.get(int(cids[i])) or "" for i in members[: a.per_group]]
                lines.append(f"- {sz} clústeres / {len(ids_g)} identidades: " + "; ".join(f"«{t[:40]}»" for t in sample))
        lines.append("")
    (out / "grupos-sustantivos.md").write_text("\n".join(lines), encoding="utf-8")
    json.dump({"n_clusters": n, "top_nouns": sizes[:60]}, open(out / "grupos-resumen.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    # all nouns at --group-cut: group stats and a stratified sample for the manual review
    group_of, label_of = tc.group_by_noun(c_noun, cent, a.group_cut)
    gid = int(group_of.max()) + 1
    stats = tc.group_stats(group_of, [idents[i] for i in range(n)])
    deliv = {int(c) for (c,) in tc._rows(
        "SELECT w.cluster_id FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id WHERE "
        "c.build_version = %s AND w.sat_view_m <= 2 AND w.gate_passed AND w.value_margin_abs >= 20000", [a.build])}
    row_of = {int(c): i for i, c in enumerate(cids.tolist())}
    d_groups = Counter(int(group_of[row_of[c]]) for c in deliv if c in row_of)
    rows_st = []
    for g in range(gid):
        st = dict(stats[g])
        st.update({"g": g, "noun": label_of[g], "deliverables": d_groups.get(g, 0)})
        rows_st.append(st)
    json.dump({"cut": a.group_cut, "groups": rows_st},
              open(out / f"grupos-stats-{a.group_cut:.2f}.json", "w", encoding="utf-8"), ensure_ascii=False)
    np.save(out / f"group_of-{a.group_cut:.2f}.npy", np.vstack([cids, group_of]))
    import random
    rnd = random.Random(20260928)
    strata = [(1, 1), (2, 4), (5, 14), (15, 49), (50, 10**9)]
    pick = []
    for lo, hi in strata:
        pool = [st for st in rows_st if lo <= st["models"] <= hi and st["noun"] and st["deliverables"] > 0]
        pick += rnd.sample(pool, min(6, len(pool)))
    members_of: dict[int, list[int]] = {}
    for i in range(n):
        members_of.setdefault(int(group_of[i]), []).append(i)
    rl = [f"# Muestra de 30 grupos de tipo (corte {a.group_cut:.2f}) para revisión a mano", "",
          "Estratos por modelos (clústeres) del grupo: 1, 2–4, 5–14, 15–49, ≥ 50; solo grupos con algún entregable "
          "«hasta 2» con ganancia ≥ 20,000. mpi = modelos por identidad; share3 = identidades con ≥ 3 modelos.", ""]
    for k, st in enumerate(pick, 1):
        mem = members_of[st["g"]]
        sample = rnd.sample(mem, min(8, len(mem)))
        rl.append(f"## {k}. «{st['noun']}» grupo {st['g']}: {st['models']} modelos, {st['identities']} identidades, "
                  f"mpi {st['mpi']}, share2 {st['share2']}, share3 {st['share3']}, entregables {st['deliverables']}")
        rl.append("; ".join(f"«{(titles.get(int(cids[i])) or '')[:45]}»" for i in sample))
        rl.append("")
    (out / f"grupos-muestra-{a.group_cut:.2f}.md").write_text("\n".join(rl), encoding="utf-8")
    print(f"listo en {time.monotonic() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
