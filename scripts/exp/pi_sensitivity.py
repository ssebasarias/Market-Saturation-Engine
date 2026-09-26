"""E5 (agente-experimentos, D-254 / H-280): sensibilidad de los ganadores a la cobertura π del catálogo de Dropi.

Equivale a ``score_winners_v2 --build <b> --pair-scores-version ps2 --pi <π> --dry-run`` para cada π, pero carga el
build **una sola vez** (la carga es ≈ 6 min y ≈ 5.7 GB en ``cv2.5``) y puntúa en memoria con las mismas funciones
(``load_build`` → ``attach_pair_scores`` → ``score_build`` → ``ranking.rank_build``). Solo lectura: no escribe
``winners_v2`` ni ``build_registry``.

Compara cada π con lo **persistido** del build (``winners_v2``: π = 1, ``rank_v2``) y además con una repuntuación con
π = 1 hecha en la misma corrida (lo persistido lee los listados de las 21:16; entre medias el loader cambió
``products``). Dos variantes de π < 1:

* ``refit`` (lo que hace el comando): el prior de S se re-ajusta por máxima verosimilitud con π en la verosimilitud
  (R04 §2.3; H-078 «prior re-ajustado»).
* ``fixed`` (sensibilidad): se reutiliza el prior ajustado con π = 1 y solo cambia la verosimilitud (H-078 «prior fijo»).

    py scripts/exp/pi_sensitivity.py --build cv2.5 --pairs-version ps2 --pis 1.0,0.86,0.75,0.60,0.44 \
        --fixed-prior-pis 0.44,0.60 --top 50 --out docs/evidencia/exp-fusion-psf2/e5-pi-cv2.5.md \
        --json-out docs/evidencia/exp-fusion-psf2/e5-pi-cv2.5.json
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from saturation_engine.models import WinnerV2  # noqa: E402
from saturation_engine.services.winners_v2 import config as wconfig  # noqa: E402
from saturation_engine.services.winners_v2 import ranking as rk  # noqa: E402
from saturation_engine.services.winners_v2 import stats as st  # noqa: E402
from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores  # noqa: E402
from saturation_engine.services.winners_v2.scoring import load_build, score_build  # noqa: E402


def _git(*args) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()
    except OSError:
        return "?"


def _rss_mb() -> float | None:
    try:
        import psutil  # type: ignore

        return psutil.Process().memory_info().rss / 2**20
    except Exception:  # noqa: BLE001
        return None


def run_one(data, cfg, prior=None):
    """Score ``data`` with ``cfg`` and keep only the per-cluster fields the report needs (memory)."""
    res = score_build(data, cfg, prior=prior)
    out = {
        "summary": {k: v for k, v in res.summary().items()
                    if k in ("clusters", "naive_winners", "eligible", "candidates", "fdr", "p_cutoff", "status",
                             "prior")},
        "prior": res.prior,
        "rows": {r.cluster_id: (r.is_candidate, r.p_low, r.k, r.status, r.rank, r.canonical_title,
                                r.n_listings_eligible, r.s_upper90)
                 for r in res.rows},
    }
    del res
    gc.collect()
    return out


def rank_with(rows: dict, feats, rcfg):
    inputs = [rk.RankInput(cid, bool(v[0]), v[1]) for cid, v in rows.items()]
    ranked = rk.rank_build(inputs, feats, rcfg)
    return {r.cluster_id: (r.is_deliverable, r.rank_v2) for r in ranked}


def p_low_k1_isolated(prior, pi, rho=0.88):
    """P(S ≤ 2) of a k = 1 cluster with photo and no pending unit (the head of the list); λ = the build's."""
    lam = float((prior.fit_params or {}).get("lam") or 0.0)
    post = st.posterior_s(1, prior, rho, lam, pi)
    return st.p_low_saturation(post, 2)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", required=True)
    ap.add_argument("--pairs-version", default="ps2", help="pair_scores.model_version for q (as --pair-scores-version)")
    ap.add_argument("--pis", default="1.0,0.60,0.44", help="π values (prior re-fitted, as the command does)")
    ap.add_argument("--fixed-prior-pis", default="", help="π values scored with the π = 1 prior kept fixed")
    ap.add_argument("--top", type=int, default=50)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()

    t0 = time.monotonic()
    started = datetime.now().strftime("%Y-%m-%d %H:%M")
    pis = [float(x) for x in args.pis.split(",") if x.strip()]
    fixed_pis = [float(x) for x in args.fixed_prior_pis.split(",") if x.strip()]
    if 1.0 not in pis:
        pis = [1.0] + pis

    base_cfg = wconfig.merged(pair_scores_version=args.pairs_version)
    print(f"[{time.monotonic() - t0:6.0f}s] load_build {args.build} …", flush=True)
    data = load_build(args.build, cfg=base_cfg, progress=lambda m: print(f"  {m}", flush=True))
    ps_info = attach_pair_scores(data, base_cfg)
    print(f"[{time.monotonic() - t0:6.0f}s] loaded; pair_scores {ps_info.get('n_with_score')} "
          f"rss={_rss_mb()}", flush=True)

    runs: dict[str, dict] = {}
    for pi in pis:
        cfg = wconfig.merged(pair_scores_version=args.pairs_version, pi=pi)
        runs[f"refit:{pi}"] = run_one(data, cfg)
        print(f"[{time.monotonic() - t0:6.0f}s] π={pi} refit: {runs[f'refit:{pi}']['summary']['candidates']} "
              f"candidates rss={_rss_mb()}", flush=True)
    prior1 = runs["refit:1.0"]["prior"]
    for pi in fixed_pis:
        cfg = wconfig.merged(pair_scores_version=args.pairs_version, pi=pi)
        runs[f"fixed:{pi}"] = run_one(data, cfg, prior=prior1)
        print(f"[{time.monotonic() - t0:6.0f}s] π={pi} fixed prior: {runs[f'fixed:{pi}']['summary']['candidates']} "
              f"candidates", flush=True)
    del data
    gc.collect()

    # persisted (π = 1, written at 21:16 with ranking-v2)
    persisted = {cid: (bool(ic), p, rk2, bool(dl), k, title)
                 for cid, ic, p, rk2, dl, k, title in WinnerV2.objects.filter(
                     build_version=args.build).values_list("cluster_id", "is_candidate", "p_low_saturation",
                                                           "rank_v2", "is_deliverable", "n_suppliers",
                                                           "cluster__canonical_title")}
    rcfg = rk.get_ranking(rk.RANKING_V2)
    cand_union = sorted({cid for r in runs.values() for cid, v in r["rows"].items() if v[0]}
                        | {cid for cid, v in persisted.items() if v[0]})
    print(f"[{time.monotonic() - t0:6.0f}s] value features for {len(cand_union):,} clusters …", flush=True)
    feats = rk.load_value_features(args.build, cand_union, rcfg)
    for key, r in runs.items():
        r["rank"] = rank_with(r["rows"], feats, rcfg)
        print(f"[{time.monotonic() - t0:6.0f}s] {key}: {sum(1 for v in r['rank'].values() if v[0])} deliverable",
              flush=True)

    pers_cand = {cid for cid, v in persisted.items() if v[0]}
    pers_deliv = {cid for cid, v in persisted.items() if v[3]}
    pers_top = {k: {cid for cid, v in persisted.items() if v[3] and v[2] is not None and v[2] <= k} for k in (50, 100, 500)}

    table = []
    for key, r in runs.items():
        cand = {cid for cid, v in r["rows"].items() if v[0]}
        deliv = {cid for cid, v in r["rank"].items() if v[0]}
        topk = {k: {cid for cid, v in r["rank"].items() if v[0] and v[1] is not None and v[1] <= k} for k in (50, 100, 500)}
        s = r["summary"]
        pr = s["prior"]
        table.append({
            "run": key, "pi": float(key.split(":")[1]), "prior_mode": key.split(":")[0],
            "prior_r": pr.get("r"), "prior_mu": pr.get("mu"), "prior_mean_S": pr.get("mean_S"),
            "p_low_k1_isolated": round(p_low_k1_isolated(r["prior"], float(key.split(":")[1])), 4),
            "naive_winners": s["naive_winners"], "eligible": s["eligible"], "candidates": s["candidates"],
            "set_fdr": s["fdr"], "p_cutoff": s["p_cutoff"],
            "deliverable": len(deliv),
            "cand_kept_vs_persisted": len(cand & pers_cand), "cand_lost_vs_persisted": len(pers_cand - cand),
            "cand_new_vs_persisted": len(cand - pers_cand),
            "deliv_kept_vs_persisted": len(deliv & pers_deliv), "deliv_lost_vs_persisted": len(pers_deliv - deliv),
            "deliv_new_vs_persisted": len(deliv - pers_deliv),
            "top50_overlap_persisted": len(topk[50] & pers_top[50]),
            "top100_overlap_persisted": len(topk[100] & pers_top[100]),
            "top500_overlap_persisted": len(topk[500] & pers_top[500]),
            "persisted_top100_still_deliverable": len(pers_top[100] & deliv),
            "cand_k1": sum(1 for cid in cand if r["rows"][cid][2] == 1),
            "cand_k2": sum(1 for cid in cand if r["rows"][cid][2] == 2),
            "cand_by_status": {st_: sum(1 for cid in cand if r["rows"][cid][3] == st_)
                               for st_ in ("VERIFIED", "PENDING", "UNVERIFIED")},
            "p_low_candidates_median": (round(statistics.median([r["rows"][c][1] for c in cand]), 4) if cand else None),
        })

    # top-N deliverables per π (refit) with their persisted rank_v2
    tops = {}
    for key, r in runs.items():
        order = sorted((v[1], cid) for cid, v in r["rank"].items() if v[0] and v[1] is not None)[: args.top]
        tops[key] = [{
            "rank_v2": rk2, "cluster_id": cid, "title": r["rows"][cid][5], "k": r["rows"][cid][2],
            "listings": r["rows"][cid][6], "status": r["rows"][cid][3], "p_low": round(r["rows"][cid][1], 4),
            "s_upper90": r["rows"][cid][7],
            "persisted_rank_v2": persisted.get(cid, (None, None, None))[2],
            "persisted_p_low": (round(persisted[cid][1], 4) if cid in persisted and persisted[cid][1] is not None
                                else None),
        } for rk2, cid in order]

    # what happens to the persisted top-50 deliverables under each π
    fate = []
    pers_top50 = sorted((v[2], cid) for cid, v in persisted.items() if v[3] and v[2] is not None)[: args.top]
    for rk2, cid in pers_top50:
        row = {"persisted_rank_v2": rk2, "cluster_id": cid, "title": persisted[cid][5], "k": persisted[cid][4],
               "persisted_p_low": round(persisted[cid][1], 4)}
        for key, r in runs.items():
            v = r["rows"].get(cid)
            rr = r["rank"].get(cid)
            row[key] = {"p_low": None if v is None or v[1] is None else round(v[1], 4),
                        "candidate": None if v is None else bool(v[0]),
                        "rank_v2": None if rr is None else rr[1]}
        fate.append(row)

    elapsed = round(time.monotonic() - t0, 1)
    out = {"build": args.build, "started": started, "elapsed_s": elapsed, "pairs_version": args.pairs_version,
           "commit": _git("rev-parse", "--short", "HEAD"), "branch": _git("rev-parse", "--abbrev-ref", "HEAD"),
           "pair_scores": {k: ps_info.get(k) for k in ("model_version", "n_rows", "n_with_score",
                                                       "n_gray_pending", "n_gray_pending_with_score")},
           "persisted": {"candidates": len(pers_cand), "deliverable": len(pers_deliv)},
           "table": table, "tops": tops, "persisted_top_fate": fate}
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf-8")

    # ── markdown ──
    L = [f"# E5 · Sensibilidad de los ganadores de `{args.build}` a π (cobertura del catálogo)", "",
         f"- Generado: {started} · rama `{out['branch']}` · commit `{out['commit']}` · {elapsed:.0f} s · solo lectura",
         f"- Comando: `py scripts/exp/pi_sensitivity.py --build {args.build} --pairs-version {args.pairs_version} "
         f"--pis {args.pis} --fixed-prior-pis {args.fixed_prior_pis} --top {args.top} --out {args.out}"
         + (f" --json-out {args.json_out}`" if args.json_out else "`"),
         f"- Equivale a `score_winners_v2 --build {args.build} --pair-scores-version {args.pairs_version} --pi <π> "
         f"--ranking ranking-v2 --dry-run` por π (mismas funciones; el build se carga una vez).",
         f"- Persistido (`winners_v2`, π = 1, 21:16): {len(pers_cand):,} candidatos, {len(pers_deliv):,} entregables.",
         f"- `pair_scores` {args.pairs_version}: {ps_info.get('n_with_score') or 0:,} pares de evidencia con p; "
         f"{ps_info.get('n_gray_pending_with_score') or 0:,} de {ps_info.get('n_gray_pending') or 0:,} grises pendientes.",
         "", "## 1. Candidatos y entregables por π", "",
         "`refit` = prior de S re-ajustado con π (lo que hace el comando); `fixed` = prior de π = 1 fijo. "
         "`P(S≤2 | k=1)` = cabeza de la lista: k = 1, con foto (ρ = 0.88), sin unidades pendientes, λ del build.", "",
         "| corrida | prior r / μ / E[S] | P(S≤2 \\| k=1) | candidatos | FDR conj. | corte P | entregables | "
         "cand. que siguen / salen / entran (vs persistido) | entreg. que siguen / salen / entran | top-50 / 100 / 500 comunes | "
         "top-100 persistido aún entregable | k=1 / k=2 | VERIFIED / PENDING / UNVERIFIED |",
         "|---|---|---:|---:|---:|---:|---:|---|---|---|---:|---|---|"]
    for t in table:
        cs = t["cand_by_status"]
        L.append(f"| {t['run']} | {t['prior_r']:.4f} / {t['prior_mu']:.4f} / {t['prior_mean_S']:.3f} | "
                 f"{t['p_low_k1_isolated']:.4f} | {t['candidates']:,} | {t['set_fdr']} | "
                 f"{'—' if t['p_cutoff'] is None else round(t['p_cutoff'], 4)} | {t['deliverable']:,} | "
                 f"{t['cand_kept_vs_persisted']:,} / {t['cand_lost_vs_persisted']:,} / {t['cand_new_vs_persisted']:,} | "
                 f"{t['deliv_kept_vs_persisted']:,} / {t['deliv_lost_vs_persisted']:,} / {t['deliv_new_vs_persisted']:,} | "
                 f"{t['top50_overlap_persisted']} / {t['top100_overlap_persisted']} / {t['top500_overlap_persisted']} | "
                 f"{t['persisted_top100_still_deliverable']} | {t['cand_k1']:,} / {t['cand_k2']:,} | "
                 f"{cs['VERIFIED']:,} / {cs['PENDING']:,} / {cs['UNVERIFIED']:,} |")
    L += ["", f"## 2. Qué pasa con el top-{args.top} entregable persistido (π = 1)", "",
          "Cada celda: P(S ≤ 2) · `rank_v2` (— = deja de ser entregable o candidato).", "",
          "| # | título | k | P persistida | " + " | ".join(runs) + " |",
          "|---:|---|---:|---:|" + "---|" * len(runs)]
    for f in fate:
        cells = []
        for key in runs:
            c = f[key]
            cells.append(f"{c['p_low']} · {c['rank_v2'] if c['rank_v2'] is not None else '—'}")
        L.append(f"| {f['persisted_rank_v2']} | {str(f['title'])[:48].replace('|', '/')} | {f['k']} | "
                 f"{f['persisted_p_low']} | " + " | ".join(cells) + " |")
    for key in runs:
        if key == "refit:1.0":
            continue
        L += ["", f"## 3. Top-{args.top} entregable con `{key}`", "",
              "| rank_v2 | título | k | listados | estado | P(S≤2) | s_upper90 | rank_v2 persistido | P persistida |",
              "|---:|---|---:|---:|---|---:|---:|---:|---:|"]
        for x in tops[key]:
            L.append(f"| {x['rank_v2']} | {str(x['title'])[:48].replace('|', '/')} | {x['k']} | {x['listings']} | "
                     f"{x['status']} | {x['p_low']} | {x['s_upper90']} | {x['persisted_rank_v2'] or '—'} | "
                     f"{x['persisted_p_low']} |")
    Path(args.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"[{time.monotonic() - t0:6.0f}s] wrote {args.out}", flush=True)


if __name__ == "__main__":
    main()
