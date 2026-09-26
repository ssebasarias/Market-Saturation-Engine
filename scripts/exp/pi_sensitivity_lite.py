"""E5 en versión ligera (agente-experimentos): sensibilidad a π **desde lo persistido** de un build, sin cargarlo.

La versión completa (``pi_sensitivity.py``) repite ``load_build`` (≈ 6 min y ≈ 5.7 GB en ``cv2.5``); con la máquina sin
memoria esta noche, esta versión reconstruye cada posterior desde ``winners_v2.breakdown`` (k, ρ, λ, foto, unidades
pendientes con su ``q`` y proveedores nuevos, elegibilidad) y reordena con ``ranking_breakdown`` (compuerta, cubeta de
margen, señales; solo cambia la banda de lfdr). Solo lectura; < 1 GB.

Aproximación: ``breakdown.pending.units`` guarda solo las 10 primeras unidades (orden por tipo y clave, no por ``q``).
Para un clúster con más, las que faltan se imputan con **una ``q`` común calibrada** para que el P(S ≤ 2) recalculado
con π = 1 coincida con el persistido (bisección; la ``q`` es monótona) y con tamaños que suman
``pending_new_suppliers``. Con π = 1 el script comprueba que reproduce candidatos, entregables y ``rank_v2``.

    py scripts/exp/pi_sensitivity_lite.py --build cv2.5 --pis 1.0,0.86,0.75,0.60,0.44 --top 50 \
        --out docs/evidencia/exp-fusion-psf2/e5-pi-cv2.5.md --json-out docs/evidencia/exp-fusion-psf2/e5-pi-cv2.5.json
"""

from __future__ import annotations

import argparse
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

import numpy as np  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services.winners_v2 import ranking as rk  # noqa: E402
from saturation_engine.services.winners_v2 import stats as st  # noqa: E402

SQL = """
SELECT w.cluster_id, w.n_suppliers, w.is_candidate, w.p_low_saturation, w.rank_v2, w.is_deliverable,
       c.canonical_title, w.verification_status, (w.breakdown->>'has_visual')::boolean,
       (w.breakdown->>'rho')::float8, (w.breakdown->>'lam')::float8, (w.breakdown->>'eligible')::boolean,
       jsonb_path_query_array(w.breakdown->'pending'->'units', '$[*].q'),
       jsonb_path_query_array(w.breakdown->'pending'->'units', '$[*].new_suppliers'),
       jsonb_path_query_array(w.breakdown->'pending'->'units', '$[*].kind'),
       COALESCE((w.breakdown->'pending'->>'pending_units')::int, 0),
       COALESCE((w.breakdown->'pending'->>'pending_new_suppliers')::int, 0),
       (w.breakdown->>'n_listings_eligible')::int, (w.breakdown->>'s_upper90')::float8,
       w.ranking_breakdown->'gate'->'failed', (w.ranking_breakdown->'order'->>'margin_bucket')::int,
       (w.ranking_breakdown->'order'->>'established')::int, (w.ranking_breakdown->'order'->>'margin_fraction')::float8,
       (SELECT min(m.product_id) FROM cluster_membership_v2 m WHERE m.cluster_id = w.cluster_id AND m.level = 'PRODUCT')
FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE w.build_version = %s AND c.level = 'PRODUCT'
"""


def _git(*args) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()
    except OSError:
        return "?"


def _arr(x):
    if x is None:
        return []
    if isinstance(x, str):
        x = json.loads(x)
    return [float(v) for v in x]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", required=True)
    ap.add_argument("--pis", default="1.0,0.60,0.44")
    ap.add_argument("--fixed-prior-pis", default="")
    ap.add_argument("--top", type=int, default=50)
    ap.add_argument("--q-recal", default=None,
                    help="a,b: q' = sigmoid(a + b*logit(q)) for the gray pending units (and the imputed ones) — the "
                         "recalibration of scripts/exp/q_recalibration.py; applied after the π = 1 imputation")
    ap.add_argument("--out", required=True)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    t0 = time.monotonic()
    started = datetime.now().strftime("%Y-%m-%d %H:%M")
    with connection.cursor() as cur:
        cur.execute(SQL, [args.build])
        raw = cur.fetchall()
        cur.execute("""SELECT breakdown->'params' FROM winners_v2 WHERE build_version = %s AND breakdown ? 'params'
                       LIMIT 1""", [args.build])
        params = cur.fetchone()[0]
    params = json.loads(params) if isinstance(params, str) else params
    rcfg = rk.get_ranking(rk.RANKING_V2)
    edges = rcfg["order"]["lfdr_edges"]
    alpha, lfdr_max = float(params["alpha"]), float(params["lfdr_max"])
    lam_base = float(params["lam"])
    pp = params["prior"]
    print(f"[{time.monotonic() - t0:5.0f}s] {len(raw):,} clusters; persisted prior r={pp['r']} mu={pp['mu']} "
          f"pi={pp['fit_params'].get('pi')}", flush=True)

    C = []
    for (cid, k, cand, p_low, rank_v2, deliv, title, status, has_vis, rho, lam, elig, qs, sizes, kinds, n_units, n_new,
         n_list, s_up, failed, bucket, est, frac, min_pid) in raw:
        kinds = json.loads(kinds) if isinstance(kinds, str) else (kinds or [])
        C.append(dict(cid=int(cid), k=int(k or 0), cand=bool(cand), p_low=None if p_low is None else float(p_low),
                      rank_v2=rank_v2, deliv=bool(deliv), title=title, status=status, has_vis=bool(has_vis),
                      rho=float(rho) if rho is not None else 0.88, lam=float(lam) if lam is not None else lam_base,
                      elig=bool(elig), qs=_arr(qs), sizes=[int(s) for s in _arr(sizes)], kinds=list(kinds),
                      n_units=int(n_units),
                      n_new=int(n_new), n_list=n_list, failed=failed if not isinstance(failed, str) else json.loads(failed),
                      bucket=bucket, est=est, frac=frac, min_pid=min_pid or 0))
    counts = [c["k"] for c in C if c["k"] >= 1 and c["has_vis"]]
    rho_fit = float(statistics.fmean([c["rho"] for c in C if c["k"] >= 1 and c["has_vis"]]))

    def prior_for(pi):
        return st.fit_prior(counts, rho=rho_fit, lam=lam_base, pi=pi)

    prior1 = prior_for(1.0)
    print(f"[{time.monotonic() - t0:5.0f}s] refit π=1: r={prior1.r:.5f} mu={prior1.mu:.5f} (persisted {pp['r']}, {pp['mu']})",
          flush=True)

    # impute the units that breakdown truncated (> 10): common q calibrated on the persisted p_low at π = 1
    smax1 = st.support_size(max(c["k"] + max(c["n_new"], sum(c["sizes"])) for c in C) + 3, prior1, 1.0)
    n_trunc = n_cal = 0
    for c in C:
        miss = c["n_units"] - len(c["qs"])
        if c["k"] < 1 or miss <= 0:
            continue
        n_trunc += 1
        rest = max(c["n_new"] - sum(c["sizes"]), miss)
        msz = [1] * miss
        msz[0] += rest - miss
        target = c["p_low"]

        def plow(qm):
            post = st.posterior_s(c["k"], prior1, c["rho"], c["lam"], 1.0, pending_q=c["qs"] + [qm] * miss,
                                  pending_size=c["sizes"] + msz, smax=smax1)
            return st.p_low_saturation(post, 2)

        lo, hi = 0.0, 1.0
        # only eligible clusters (1-2 suppliers, sellable, not REJECTED) can be candidates: those are calibrated;
        # the rest get the mean q of their listed units (their P(S <= 2) never enters the FDR selection)
        relevant = c["elig"] and target is not None
        if relevant and plow(hi) <= target <= plow(lo):
            for _ in range(22):
                mid = (lo + hi) / 2
                if plow(mid) > target:
                    lo = mid
                else:
                    hi = mid
            qm = (lo + hi) / 2
            n_cal += 1
        else:
            qm = float(np.mean(c["qs"])) if c["qs"] else 0.1
        c["qs"] = c["qs"] + [qm] * miss
        c["sizes"] = c["sizes"] + msz
        c["kinds"] = c["kinds"] + ["imputed"] * miss
    print(f"[{time.monotonic() - t0:5.0f}s] truncated clusters {n_trunc:,}; calibrated {n_cal:,}", flush=True)
    n_trunc_rel = sum(1 for c in C if c["elig"] and c["p_low"] is not None and c["n_units"] > 10)

    if args.q_recal:
        qa, qb = (float(v) for v in args.q_recal.split(","))
        n_rq = 0
        for c in C:
            new = []
            for q, kd in zip(c["qs"], c["kinds"]):
                if kd in ("gray_pending", "imputed"):
                    qq = min(max(q, 1e-6), 1 - 1e-6)
                    q = float(1.0 / (1.0 + np.exp(-(qa + qb * np.log(qq / (1 - qq))))))
                    n_rq += 1
                new.append(q)
            c["qs"] = new
        print(f"[{time.monotonic() - t0:5.0f}s] q recalibrated (a={qa}, b={qb}) on {n_rq:,} units", flush=True)

    def score(pi, prior):
        kmax = max(c["k"] + sum(c["sizes"]) for c in C) + 3
        smax = st.support_size(kmax, prior, pi)
        out = {}
        for c in C:
            if c["k"] < 1:
                out[c["cid"]] = None
                continue
            post = st.posterior_s(c["k"], prior, c["rho"], c["lam"], pi, pending_q=c["qs"], pending_size=c["sizes"],
                                  smax=smax)
            out[c["cid"]] = st.p_low_saturation(post, 2)
        elig = [c for c in C if c["elig"]]
        fdr = st.bayes_fdr_select([out[c["cid"]] for c in elig], alpha=alpha, lfdr_max=lfdr_max)
        cand = {c["cid"] for c, s in zip(elig, fdr.selected) if s}
        # ranking-v2: persisted gate / bucket / signals, new lfdr band
        ranked = []
        missing = 0
        for c in C:
            if c["cid"] not in cand:
                continue
            if c["bucket"] is None:
                missing += 1
                continue
            if c["failed"]:
                continue
            band = rk.lfdr_band(out[c["cid"]], edges)
            s = round(band + c["bucket"] / 10.0 + c["est"] / 100.0 + (c["frac"] or 0.0) / 10 ** 4, 9)
            ranked.append((-s, -out[c["cid"]], c["min_pid"], c["cid"]))
        ranked.sort()
        rank = {t[3]: i for i, t in enumerate(ranked, 1)}
        return out, cand, rank, fdr, missing

    runs = {}
    for key, pi, prior in ([(f"refit:{float(x)}", float(x), None) for x in args.pis.split(",") if x.strip()]
                           + [(f"fixed:{float(x)}", float(x), prior1) for x in args.fixed_prior_pis.split(",") if x.strip()]):
        pr = prior if prior is not None else prior_for(pi)
        out, cand, rank, fdr, missing = score(pi, pr)
        runs[key] = dict(pi=pi, prior=pr, p=out, cand=cand, rank=rank, fdr=fdr, missing=missing)
        print(f"[{time.monotonic() - t0:5.0f}s] {key}: {len(cand):,} candidates, {len(rank):,} deliverable "
              f"(sin ranking persistido: {missing})", flush=True)

    by = {c["cid"]: c for c in C}
    pers_cand = {c["cid"] for c in C if c["cand"]}
    pers_deliv = {c["cid"] for c in C if c["deliv"]}
    pers_top = {n: {c["cid"] for c in C if c["deliv"] and c["rank_v2"] is not None and c["rank_v2"] <= n}
                for n in (50, 100, 500)}
    table = []
    for key, r in runs.items():
        cand, rank = r["cand"], r["rank"]
        deliv = set(rank)
        topn = {n: {cid for cid, v in rank.items() if v <= n} for n in (50, 100, 500)}
        pr = r["prior"]
        post1 = st.posterior_s(1, pr, 0.88, lam_base, r["pi"])
        table.append({
            "run": key, "pi": r["pi"], "prior_r": pr.r, "prior_mu": pr.mu, "prior_mean_S": pr.mean(),
            "p_low_k1_isolated": st.p_low_saturation(post1, 2), "candidates": len(cand),
            "set_fdr": r["fdr"].fdr, "p_cutoff": r["fdr"].p_cutoff, "deliverable": len(deliv),
            "cand_kept": len(cand & pers_cand), "cand_lost": len(pers_cand - cand), "cand_new": len(cand - pers_cand),
            "deliv_kept": len(deliv & pers_deliv), "deliv_lost": len(pers_deliv - deliv), "deliv_new": len(deliv - pers_deliv),
            "top50": len(topn[50] & pers_top[50]), "top100": len(topn[100] & pers_top[100]),
            "top500": len(topn[500] & pers_top[500]), "pers_top100_still_deliv": len(pers_top[100] & deliv),
            "cand_k1": sum(1 for x in cand if by[x]["k"] == 1), "cand_k2": sum(1 for x in cand if by[x]["k"] == 2),
            "cand_status": {s: sum(1 for x in cand if by[x]["status"] == s) for s in ("VERIFIED", "PENDING", "UNVERIFIED")},
        })
    # reproduction at π = 1
    r1 = runs.get("refit:1.0")
    repro = None
    if r1:
        d = [abs(r1["p"][c["cid"]] - c["p_low"]) for c in C
             if c["elig"] and c["p_low"] is not None and r1["p"][c["cid"]] is not None]
        same_rank = sum(1 for cid, v in r1["rank"].items() if by[cid]["rank_v2"] == v)
        drank = [abs(v - by[cid]["rank_v2"]) for cid, v in r1["rank"].items() if by[cid]["rank_v2"] is not None]
        repro = {"max_abs_dp": max(d), "p99_abs_dp": float(np.percentile(d, 99)), "cand_equal": r1["cand"] == pers_cand,
                 "cand_sym_diff": len(r1["cand"] ^ pers_cand), "deliv_sym_diff": len(set(r1["rank"]) ^ pers_deliv),
                 "rank_v2_equal": same_rank, "n_deliv": len(pers_deliv),
                 "rank_v2_abs_diff_median": float(np.median(drank)) if drank else None,
                 "rank_v2_abs_diff_p90": float(np.percentile(drank, 90)) if drank else None}

    L = [f"# E5 · Sensibilidad de los ganadores de `{args.build}` a π (cobertura del catálogo) — versión ligera", "",
         f"- Generado: {started} · rama `{_git('rev-parse', '--abbrev-ref', 'HEAD')}` · commit `{_git('rev-parse', '--short', 'HEAD')}` · "
         f"{time.monotonic() - t0:.0f} s · solo lectura",
         f"- Comando: `py scripts/exp/pi_sensitivity_lite.py --build {args.build} --pis {args.pis}"
         + (f" --fixed-prior-pis {args.fixed_prior_pis}" if args.fixed_prior_pis else "") + f" --top {args.top} --out {args.out}"
         + (f" --q-recal {args.q_recal}" if args.q_recal else "")
         + (f" --json-out {args.json_out}`" if args.json_out else "`"),
         (f"- **`q` recalibrada**: q' = σ({args.q_recal.split(',')[0]} + {args.q_recal.split(',')[1]}·logit q) en las "
          "unidades grises pendientes (y las imputadas), tras calibrar la imputación con la `q` original; la `q` de una "
          "unidad con varios pares es 1 − Π(1 − p), así que aplicar la curva a la unidad es una aproximación. Las filas "
          "«siguen / salen / entran» comparan con lo persistido (π = 1, `q` sin recalibrar).\n" if args.q_recal else "")
         + "- Reconstruye el posterior de cada clúster desde `winners_v2.breakdown` y el orden desde `ranking_breakdown` "
         "(solo cambia la banda de lfdr). Mismas funciones que `score_winners_v2` (`stats.fit_prior`, `posterior_s`, "
         "`bayes_fdr_select`, `ranking.lfdr_band`). `refit` = prior de S re-ajustado con π (lo que hace el comando con "
         "`--pi`); `fixed` = prior de π = 1 fijo.",
         f"- Unidades pendientes truncadas a 10 en `breakdown`: {n_trunc:,} clústeres; de ellos {n_trunc_rel:,} son "
         f"elegibles (pueden ser candidatos) y en {n_cal:,} se calibró una `q` común para las unidades "
         "que faltan (P(S ≤ 2) con π = 1 = el persistido); el resto usa la `q` media de sus unidades listadas.",
         f"- Prior re-ajustado con π = 1: r = {prior1.r:.5f}, μ = {prior1.mu:.5f} (persistido r = {pp['r']}, μ = {pp['mu']}).",
         f"- Reproducción con π = 1 (clústeres elegibles; `q` guardadas con 4 decimales): |ΔP| máx {repro['max_abs_dp']:.2e} (p99 {repro['p99_abs_dp']:.2e}); candidatos "
         f"distintos {repro['cand_sym_diff']}; entregables distintos {repro['deliv_sym_diff']}; `rank_v2` igual en "
         f"{repro['rank_v2_equal']:,} de {repro['n_deliv']:,} (|Δ rank_v2| mediana {repro['rank_v2_abs_diff_median']:.0f}, "
         f"p90 {repro['rank_v2_abs_diff_p90']:.0f}: los empates exactos de puntuación se desempatan por P(S ≤ 2) y el "
         "`product_id` más antiguo, y aquí P lleva el redondeo de las `q` guardadas)." if repro and not args.q_recal
         else "- Reproducción con π = 1: en la corrida sin `--q-recal` (misma imputación); aquí la `q` cambia a propósito.",
         "", "## 1. Candidatos y entregables por π", "",
         "`P(S≤2 | k=1)` = cabeza de la lista: k = 1 con foto (ρ = 0.88), sin unidades pendientes, λ del build.", "",
         "| corrida | prior r / μ / E[S] | P(S≤2 \\| k=1) | candidatos | FDR conj. | corte P | entregables | "
         "cand. siguen / salen / entran | entreg. siguen / salen / entran | top-50 / 100 / 500 comunes | "
         "top-100 persistido aún entregable | k=1 / k=2 | VERIFIED / PENDING / UNVERIFIED |",
         "|---|---|---:|---:|---:|---:|---:|---|---|---|---:|---|---|"]
    for t in table:
        cs = t["cand_status"]
        L.append(f"| {t['run']} | {t['prior_r']:.4f} / {t['prior_mu']:.4f} / {t['prior_mean_S']:.3f} | "
                 f"{t['p_low_k1_isolated']:.4f} | {t['candidates']:,} | {t['set_fdr']:.4f} | "
                 f"{'—' if t['p_cutoff'] is None else round(t['p_cutoff'], 4)} | {t['deliverable']:,} | "
                 f"{t['cand_kept']:,} / {t['cand_lost']:,} / {t['cand_new']:,} | "
                 f"{t['deliv_kept']:,} / {t['deliv_lost']:,} / {t['deliv_new']:,} | {t['top50']} / {t['top100']} / {t['top500']} | "
                 f"{t['pers_top100_still_deliv']} | {t['cand_k1']:,} / {t['cand_k2']:,} | "
                 f"{cs['VERIFIED']:,} / {cs['PENDING']:,} / {cs['UNVERIFIED']:,} |")
    keys = list(runs)
    pers50 = sorted((c["rank_v2"], c["cid"]) for c in C if c["deliv"] and c["rank_v2"] is not None)[: args.top]
    L += ["", f"## 2. El top-{args.top} entregable persistido (π = 1) con cada π", "",
          "Cada celda: P(S ≤ 2) · `rank_v2` (— = deja de ser entregable).", "",
          "| # | título | k | P persistida | " + " | ".join(keys) + " |", "|---:|---|---:|---:|" + "---|" * len(keys)]
    for rk2, cid in pers50:
        c = by[cid]
        L.append(f"| {rk2} | {str(c['title'])[:46].replace('|', '/')} | {c['k']} | {c['p_low']:.4f} | "
                 + " | ".join(f"{runs[k]['p'][cid]:.4f} · {runs[k]['rank'].get(cid, '—')}" for k in keys) + " |")
    tops = {}
    for key in keys:
        if key == "refit:1.0":
            continue
        r = runs[key]
        order = sorted((v, cid) for cid, v in r["rank"].items())[: args.top]
        tops[key] = [{"rank_v2": v, "cluster_id": cid, "title": by[cid]["title"], "k": by[cid]["k"],
                      "status": by[cid]["status"], "p_low": r["p"][cid], "persisted_rank_v2": by[cid]["rank_v2"],
                      "persisted_p_low": by[cid]["p_low"]} for v, cid in order]
        L += ["", f"## 3. Top-{args.top} entregable con `{key}`", "",
              "| rank_v2 | título | k | estado | P(S≤2) | rank_v2 persistido | P persistida |", "|---:|---|---:|---|---:|---:|---:|"]
        for x in tops[key]:
            L.append(f"| {x['rank_v2']} | {str(x['title'])[:46].replace('|', '/')} | {x['k']} | {x['status']} | "
                     f"{x['p_low']:.4f} | {x['persisted_rank_v2'] or '—'} | {x['persisted_p_low']:.4f} |")
    Path(args.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps({"build": args.build, "started": started, "table": table,
                                                   "reproduction": repro, "tops": tops, "n_truncated": n_trunc,
                                                   "n_calibrated": n_cal}, ensure_ascii=False, indent=1, default=str),
                                       encoding="utf-8")
    print(f"[{time.monotonic() - t0:5.0f}s] -> {args.out}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
