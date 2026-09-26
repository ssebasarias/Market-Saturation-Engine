"""E1 (agente-experimentos, D-250): fusión de evidencia calibrada por par sobre las etiquetas CLAUDE. Solo lectura.

    py scripts/exp/fusion_evidence.py --build cv2.5 --sample 20000 \
        --out docs/evidencia/exp-fusion-psf2/e1-fusion.md --pairs-csv docs/evidencia/exp-fusion-psf2/e1-pares-oof.csv \
        --curves-csv docs/evidencia/exp-fusion-psf2/e1-curvas-pr.csv [--extra-scorer psx1=ruta/oof.csv:columna]

Fuentes por par (``services/evidence_fusion.py``): la **regla** de ``bands-v2vt`` recalculada sobre las señales de
``candidate_pairs`` con el contexto de catálogo del corte de ``cv2.5`` (motivo como categoría), el **scorer** ``ps2``
(``p_same`` **fuera de fold** para los pares de b01/b02 — ``scorer-cv-oof.csv`` de la calibración, entrenado sin ellos
— y el guardado para b03, que ``ps2`` no vio), la **identidad** ``sg-v1`` de los dos proveedores y el **juez** (sin
veredictos sobre ningún par etiquetado: se informa y no entra). La etiqueta CLAUDE es el objetivo, nunca una variable.

Protocolo: 5 folds agrupados por componentes conexas de los pares etiquetados (``pair_scorer.train.assign_folds``);
en cada fold se ajusta el combinador con los otros 4 y se puntúa el fold (OOF). Umbral **único** de ACCEPT elegido de
forma anidada: dentro de los 4 folds de entrenamiento, el menor umbral con precisión ≥ 95 % en su OOF interno; REJECT
con FNR ≤ 2 % igual. Muestra estratificada de pares sin etiqueta de ``pair_decisions`` del build (``--sample``) para
el EM de Dawid–Skene y para estimar el efecto en volumen (pesos = tamaño del estrato / muestra).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from collections import Counter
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
import pandas as pd  # noqa: E402

from saturation_engine.services import evidence_fusion as ef  # noqa: E402
from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services import supplier_identity as si  # noqa: E402
from saturation_engine.services.clustering_v2 import bands as bd  # noqa: E402
from saturation_engine.services.clustering_v2 import data as cdata  # noqa: E402
from saturation_engine.services.clustering_v2.config import BANDS_V2, BANDS_V2VT, SCORER_V2  # noqa: E402
from saturation_engine.services.pair_scorer.train import assign_folds, fold_integrity  # noqa: E402

CUT = "2026-09-25T15:00:00-05:00"  # --created-before of cv2.5 (refresco §2)
WIN_INTRA = ("pair_decisions:winner_neighbor", "clusters_v2:intra")
PROB = ("candidate_pairs:gray", "candidate_pairs:random")
PS2_BINS = [-6.0, -5.0, -4.0, -3.0, -2.0, -1.0, 0.0, 1.0, 2.0]  # logit edges for Dawid–Skene
OUT: list[str] = []


def w(line: str = "") -> None:
    OUT.append(line)


def table(header, rows) -> None:
    OUT.append("| " + " | ".join(header) + " |")
    OUT.append("|" + "|".join(["---"] + ["---:"] * (len(header) - 1)) + "|")
    for r in rows:
        OUT.append("| " + " | ".join(cell(x) for x in r) + " |")
    OUT.append("")


def cell(x) -> str:
    if x is None:
        return "—"
    if isinstance(x, float):
        if math.isnan(x):
            return "—"
        if math.isinf(x):
            return "∞" if x > 0 else "−∞"
        return f"{x:.3f}"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    return str(x).replace("|", "/")


def prop(k: int, n: int) -> str:
    if not n:
        return "—"
    lo, hi = ef.wilson(k, n)
    return f"{k}/{n} = {100 * k / n:.1f} % [{100 * lo:.0f}–{100 * hi:.0f}]"


def _git(*args) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()
    except OSError:
        return "?"


def _q(sql, params=None):
    from django.db import connection

    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


# ── data ─────────────────────────────────────────────────────────────────────
def add_sources(df: pd.DataFrame, group_map: dict) -> pd.DataFrame:
    """Rule band / reason (bands-v2vt and bands-v2), reason group and same identity."""
    df = df.copy()
    inc = df["in_candidates"].fillna(False).to_numpy(dtype=bool)
    for name, cfg in (("v2vt", BANDS_V2VT), ("v2", BANDS_V2)):
        b, r = lcal.rule_bands(df, cfg) if len(df) else (np.array([]), np.array([]))
        b = np.where(inc, b, None).astype(object)
        r = np.where(inc, r, None).astype(object)
        df[f"band_{name}"] = b
        df[f"reason_{name}"] = r
    df["rgroup"] = [ef.reason_group(None if pd.isna(b) else b, None if pd.isna(r) else r)
                    for b, r in zip(df["band_v2vt"], df["reason_v2vt"])]
    sa = pd.to_numeric(df["supplier_id_a"], errors="coerce")
    sb = pd.to_numeric(df["supplier_id_b"], errors="coerce")
    ia = [None if pd.isna(x) else group_map.get(int(x), int(x)) for x in sa]
    ib = [None if pd.isna(x) else group_map.get(int(x), int(x)) for x in sb]
    df["same_identity"] = [int(a is not None and a == b and x != y) for a, b, x, y in zip(ia, ib, sa, sb)]
    return df


def load_labels(build: str, cat, oof_csv: Path, batches_dir: Path, group_map: dict) -> pd.DataFrame:
    df = lcal.load_full_frame(build, ["ps2"], batches_dir=batches_dir, catalog=cat)
    df = lcal.attach_decisions(df, "cv2.3", prefix="d3_")
    oof = pd.read_csv(oof_csv)[["pid_a", "pid_b", "p_ps2-w1"]]
    df = df.merge(oof, on=["pid_a", "pid_b"], how="left")
    has_oof = df["p_ps2-w1"].notna().to_numpy()
    df["p_src"] = np.where(has_oof, df["p_ps2-w1"], df["p_ps2"])
    df["p_src_kind"] = np.where(has_oof, "oof-600", np.where(df["p_ps2"].notna(), "guardado", "sin"))
    return add_sources(df, group_map)


def sample_unlabeled(build: str, n_total: int, cat, group_map: dict, exclude: set, seed: str = "e1") -> pd.DataFrame:
    strata = _q("""SELECT band_initial, reason, count(*) FROM pair_decisions
                   WHERE build_version = %s AND band_initial <> 'SAME_SUPPLIER'
                     AND COALESCE(band_source, '') NOT IN ('CLAUDE', 'HUMAN')
                   GROUP BY 1, 2 ORDER BY 1, 2""", [build])
    sq = {(b, r): math.sqrt(n) for b, r, n in strata}
    tot = sum(sq.values())
    recs = []
    for b, r, n in strata:
        k = int(min(n, max(200, round(n_total * sq[(b, r)] / tot))))
        rows = _q("""SELECT pid_a, pid_b FROM pair_decisions
                     WHERE build_version = %s AND band_initial = %s AND reason = %s
                     ORDER BY md5(pid_a::text || '-' || pid_b::text || %s) LIMIT %s""", [build, b, r, seed, k])
        for a, bb in rows:
            if (int(a), int(bb)) in exclude:
                continue
            recs.append({"pid_a": int(a), "pid_b": int(bb), "stratum": f"{b}/{r}", "N_h": int(n)})
    df = pd.DataFrame(recs)
    df["n_h"] = df.groupby("stratum")["pid_a"].transform("size")
    df["weight"] = df["N_h"] / df["n_h"]
    df["label"] = None
    df["y"] = -1
    df = lcal.attach_signals(df)
    df = lcal.attach_decisions(df, build)
    df = lcal.attach_scores(df, "ps2")
    df = lcal.attach_products(df)
    df = lcal.attach_context(df, cat)
    df["p_src"] = df["p_ps2"]
    df["p_src_kind"] = np.where(df["p_ps2"].notna(), "guardado", "sin")
    jud = _q("""SELECT count(*) FROM unnest(%s::bigint[], %s::bigint[]) AS s(a, b)
                JOIN pair_judgments j ON LEAST(j.pid_a, j.pid_b) = s.a AND GREATEST(j.pid_a, j.pid_b) = s.b""",
             [df["pid_a"].tolist(), df["pid_b"].tolist()])
    df.attrs["n_judged"] = int(jud[0][0])
    return add_sources(df, group_map)


# ── combiners ────────────────────────────────────────────────────────────────
def ds_sources(df: pd.DataFrame) -> list[list]:
    """Votes of the latent-class model: rule reason and ps2 bin (identity left out: its weight is not stable
    across folds, see the ablation)."""
    z = ef.logit(df["p_src"].to_numpy(dtype=np.float64))
    z = np.where(np.isfinite(df["p_src"].to_numpy(dtype=np.float64)), z, np.nan)
    return [df["rgroup"].tolist(), ef.discretize(z, PS2_BINS)]


#: rule reasons kept as ACCEPT by the hybrid decisions (measured ≥ 90 % or unmeasured high-signal rules of bands-v2):
#: everything bands-v2vt accepts except VISUAL_TITLE (72 % measured)
PRECISE_RULES = ("TITLE_EXACT", "PHASH", "VISUAL_HIGH", "VISUAL_JACCARD", "TEXT_ONLY")


def forced_accept(df: pd.DataFrame) -> np.ndarray:
    return (df["band_v2vt"].to_numpy(dtype=object) == bd.ACCEPT) & df["reason_v2vt"].isin(PRECISE_RULES).to_numpy()


def make_models(unl: pd.DataFrame):
    """name -> (fit(train_df) -> predictor(test_df) -> scores). ``híbrido`` = the precise rules of bands-v2 stay
    ACCEPT (score +inf) and the rest (VISUAL_TITLE and GRAY) is decided by the score."""
    su = ds_sources(unl)
    wu = unl["weight"].to_numpy(dtype=np.float64)

    def lr(C=1.0, interactions=False, identity=True):
        def fit(tr):
            m = ef.StackedFusion(C=C, interactions=interactions, use_identity=identity).fit(
                tr["rgroup"].tolist(), tr["p_src"].to_numpy(dtype=np.float64), tr["y"].to_numpy(),
                tr["same_identity"].to_numpy(), tr["band_v2vt"].to_numpy(dtype=object))
            return lambda te: m.predict(te["rgroup"].tolist(), te["p_src"].to_numpy(dtype=np.float64),
                                        te["same_identity"].to_numpy(), te["band_v2vt"].to_numpy(dtype=object))
        return fit

    def ds(unl_weight_ratio=1.0):
        def fit(tr):
            m = ef.dawid_skene(ds_sources(tr), tr["y"].to_numpy(), su, wu,
                               unl_total_weight=unl_weight_ratio * float((tr["y"] >= 0).sum()))
            return lambda te: m.predict(ds_sources(te))
        return fit

    def scorer_only(tr):
        return lambda te: te["p_src"].to_numpy(dtype=np.float64)

    def hybrid(fit):
        def fit_h(tr):
            pred = fit(tr)
            return lambda te: np.where(forced_accept(te), np.inf, pred(te))
        return fit_h

    return {
        "ps2 solo (p_same)": scorer_only,
        "LR: regla + ps2": lr(identity=False),
        "LR + interacción ps2 × banda": lr(interactions=True, identity=False),
        "LR + identidad (ablación)": lr(identity=True),
        "Dawid–Skene (1× sin etiqueta)": ds(1.0),
        "híbrido: reglas precisas + ps2 (umbral anidado)": hybrid(scorer_only),
        "híbrido: reglas precisas + LR": hybrid(lr(identity=False)),
        "híbrido: reglas precisas + LR interacción": hybrid(lr(interactions=True, identity=False)),
        "híbrido: reglas precisas + Dawid–Skene": hybrid(ds(1.0)),
    }


def cross_val(df: pd.DataFrame, folds: np.ndarray, fit, target=0.95, max_fnr=0.02):
    """OOF scores + nested thresholds (accept at precision target, reject at FNR) per outer fold."""
    n = len(df)
    oof = np.full(n, np.nan)
    t_acc = np.full(n, np.nan)
    t_rej = np.full(n, np.nan)
    per_fold = []
    ks = sorted(set(folds.tolist()))
    for k in ks:
        tr = folds != k
        te = folds == k
        pred = fit(df[tr])
        oof[te] = pred(df[te])
        inner = np.full(int(tr.sum()), np.nan)
        ftr = folds[tr]
        dtr = df[tr]
        for j in ks:
            if j == k:
                continue
            itr, ite = ftr != j, ftr == j
            inner[ite] = fit(dtr[itr])(dtr[ite])
        ytr = dtr["y"].to_numpy()
        ta = ef.threshold_at_precision(ytr, inner, target)
        trj = ef.reject_threshold_at_fnr(ytr, inner, max_fnr)
        t_acc[te], t_rej[te] = ta, trj
        per_fold.append({"fold": int(k), "accept_t": ta, "reject_t": trj,
                         "inner_op": ef.operating_point(ytr, inner, ta)})
    return oof, t_acc, t_rej, per_fold


def decide(score, t_acc, t_rej, same_supplier) -> np.ndarray:
    s = np.nan_to_num(np.asarray(score, dtype=np.float64), nan=-np.inf, posinf=np.inf, neginf=-np.inf)
    band = np.where(s >= t_acc, bd.ACCEPT, np.where(s < t_rej, bd.REJECT, bd.GRAY)).astype(object)
    band[np.asarray(same_supplier, dtype=bool)] = bd.SAME_SUPPLIER
    return band


def baseline_bands(df: pd.DataFrame, which: str) -> np.ndarray:
    band = df[f"band_{which}"].to_numpy(dtype=object).copy()
    band = np.where(pd.isna(band), bd.GRAY, band).astype(object)
    rr = df[f"reason_{which}"].to_numpy(dtype=object)
    reason = np.where(pd.isna(rr), ef.REASON_NO_CANDIDATE, rr).astype(object)
    same = df["same_supplier"].fillna(False).to_numpy(dtype=bool)
    p = df["p_src"].to_numpy(dtype=np.float64)
    fb, _, _ = lcal.final_bands(band, reason, same, p, SCORER_V2["accept"], SCORER_V2["reject"])
    return fb  # a pair without score (NaN) stays as the rules left it


def outcome(y, band) -> dict:
    y = np.asarray(y)
    band = np.asarray(band, dtype=object)
    acc, rej = band == bd.ACCEPT, band == bd.REJECT
    tp, fp = int((acc & (y == 1)).sum()), int((acc & (y == 0)).sum())
    pos = int((y == 1).sum())
    return {"accept": int(acc.sum()), "tp": tp, "fp": fp, "pos": pos, "prec": prop(tp, tp + fp),
            "recall": tp / pos if pos else float("nan"), "pos_rej": int((rej & (y == 1)).sum()),
            "gray": int((band == bd.GRAY).sum()), "prec_ok": (tp / (tp + fp) if tp + fp else float("nan"))}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default="cv2.5")
    ap.add_argument("--sample", type=int, default=20000)
    ap.add_argument("--oof-csv", default=str(ROOT / "docs/evidencia/calibracion/scorer-cv-oof.csv"))
    ap.add_argument("--batches-dir", default=str(ROOT / "docs/evidencia/etiquetas-claude/batches"))
    ap.add_argument("--extra-scorer", action="append", default=[],
                    help="name=path.csv:column — OOF p_same of another scorer (pid_a, pid_b) to fuse instead of ps2")
    ap.add_argument("--out", required=True)
    ap.add_argument("--pairs-csv", default=None)
    ap.add_argument("--curves-csv", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--train-batches", default="b01,b02,b03",
                    help="label batches of the cross-validation (the 900 of the brief); '' = every batch")
    ap.add_argument("--holdout-batches", default="b04",
                    help="label batches kept out of everything and scored at the end with the final models")
    args = ap.parse_args()
    t0 = time.monotonic()

    def say(m):
        print(f"[{time.monotonic() - t0:6.1f}s] {m}", flush=True)

    cat = cdata.load_catalog(created_before=datetime.fromisoformat(CUT))
    say(f"catálogo al corte: {len(cat.pids):,} listados")
    group_map = si.load_group_map("sg-v1")
    df_all = load_labels(args.build, cat, Path(args.oof_csv), Path(args.batches_dir), group_map)
    exclude = set(zip(df_all["pid_a"].astype(int), df_all["pid_b"].astype(int)))
    tb = [b for b in args.train_batches.split(",") if b.strip()]
    hb = [b for b in args.holdout_batches.split(",") if b.strip()]
    df = (df_all[df_all["batch"].isin(tb)] if tb else df_all).reset_index(drop=True)
    hold = df_all[df_all["batch"].isin(hb)].reset_index(drop=True) if hb else df_all.iloc[:0]
    say(f"etiquetas: {len(df_all)} en la BD; CV sobre {len(df)} ({','.join(tb) or 'todas'}); prueba externa {len(hold)}")
    unl = sample_unlabeled(args.build, args.sample, cat, group_map, exclude)
    say(f"muestra sin etiqueta: {len(unl):,} pares en {unl['stratum'].nunique()} estratos; juzgados {unl.attrs['n_judged']}")
    del cat

    y = df["y"].to_numpy()
    folds = assign_folds(df["pid_a"], df["pid_b"], 5)
    integ = fold_integrity(df["pid_a"], df["pid_b"], folds)
    df["fold"] = folds
    same_sup = df["same_supplier"].fillna(False).to_numpy(dtype=bool)
    origin = df["origin"].to_numpy(dtype=object)
    batch = df["batch"].to_numpy(dtype=object)
    subsets = {
        "winners + intra": np.isin(origin, WIN_INTRA),
        "todas (900)": np.ones(len(df), dtype=bool),
        "gray + random": np.isin(origin, PROB),
        "b01 + b02": np.isin(batch, ["b01", "b02"]),
        "b03": batch == "b03",
    }

    # judge coverage on the labelled pairs
    jl = _q("""SELECT count(*) FROM unnest(%s::bigint[], %s::bigint[]) AS s(a, b)
               JOIN pair_judgments j ON LEAST(j.pid_a, j.pid_b) = s.a AND GREATEST(j.pid_a, j.pid_b) = s.b""",
            [df["pid_a"].tolist(), df["pid_b"].tolist()])[0][0]

    # recomputed rules vs the build's band_initial
    has_d = df["d_band_initial"].notna().to_numpy() & df["in_candidates"].fillna(False).to_numpy(dtype=bool)
    rule_like = has_d & ~df["d_reason"].isin(["HUMAN_SAME", "HUMAN_DIFFERENT", "SCORER_ACCEPT", "SCORER_REJECT",
                                              "JUDGE_SAME", "JUDGE_DIFFERENT"]).to_numpy()
    agree_band = int((df.loc[has_d, "band_v2vt"].to_numpy(dtype=object) == df.loc[has_d, "d_band_initial"].to_numpy(dtype=object)).sum())
    agree_reason = int((df.loc[rule_like, "reason_v2vt"].to_numpy(dtype=object) == df.loc[rule_like, "d_reason"].to_numpy(dtype=object)).sum())

    # ── models ──
    models = make_models(unl)
    extra = {}
    for spec in args.extra_scorer:
        name, rest = spec.split("=", 1)
        path, col = rest.rsplit(":", 1)
        e = pd.read_csv(path)[["pid_a", "pid_b", col]].rename(columns={col: "p_extra"})
        d2 = df.merge(e, on=["pid_a", "pid_b"], how="left")
        extra[name] = d2["p_extra"].to_numpy(dtype=np.float64)
    results = {}
    for name, fit in models.items():
        oof, ta, trj, pf = cross_val(df, folds, fit)
        results[name] = {"oof": oof, "t_acc": ta, "t_rej": trj, "per_fold": pf}
        say(f"{name}: AUC {ef.auc(y, oof):.4f}")
    for name, p in extra.items():
        d2 = df.copy()
        d2["p_src"] = p
        for mname, fit in (("solo", lambda tr: (lambda te: te["p_src"].to_numpy(dtype=np.float64))),
                           ("LR: regla + scorer", make_models(unl)["LR: regla + ps2"]),
                           ("híbrido: reglas precisas + LR", make_models(unl)["híbrido: reglas precisas + LR"])):
            oof, ta, trj, pf = cross_val(d2, folds, fit)
            key = f"{name} · {mname}"
            results[key] = {"oof": oof, "t_acc": ta, "t_rej": trj, "per_fold": pf}
            say(f"{key}: AUC {ef.auc(y, oof):.4f}")

    # final LR model on every label (deployment proposal) + population sample
    main_name = "LR: regla + ps2"
    fin = models[main_name](df)
    oof_main = results[main_name]["oof"]
    t_star = ef.threshold_at_precision(y, oof_main, 0.95)
    t_rej_star = ef.reject_threshold_at_fnr(y, oof_main, 0.02)
    final_lr = ef.StackedFusion(use_identity=False).fit(df["rgroup"].tolist(), df["p_src"].to_numpy(dtype=np.float64),
                                                        y, df["same_identity"].to_numpy(),
                                                        df["band_v2vt"].to_numpy(dtype=object))
    def final_lr_pred(d):
        return final_lr.predict(d["rgroup"].tolist(), d["p_src"].to_numpy(dtype=np.float64),
                                d["same_identity"].to_numpy(), d["band_v2vt"].to_numpy(dtype=object))

    hyb_name = "híbrido: reglas precisas + LR"
    t_hyb = ef.threshold_at_precision(y, results[hyb_name]["oof"], 0.95) if hyb_name in results else float("nan")
    ds_final = ef.dawid_skene(ds_sources(df), y, ds_sources(unl), unl["weight"].to_numpy(dtype=np.float64),
                              unl_total_weight=float((y >= 0).sum()))
    pu = fin(unl)
    unl["p_fused"] = pu
    unl["p_ds"] = ds_final.predict(ds_sources(unl))

    # ── report ──
    w(f"# E1 · Fusión de evidencia calibrada (`{args.build}`, 900 etiquetas CLAUDE)")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · rama `{_git('rev-parse', '--abbrev-ref', 'HEAD')}` · commit "
      f"`{_git('rev-parse', '--short', 'HEAD')}` · {time.monotonic() - t0:.0f} s · solo lectura")
    w("- Comando: `py scripts/exp/fusion_evidence.py --build " + args.build + f" --sample {args.sample} --out {args.out}"
      + (f" --pairs-csv {args.pairs_csv}" if args.pairs_csv else "")
      + (f" --curves-csv {args.curves_csv}" if args.curves_csv else "")
      + (f" --json-out {args.json_out}" if args.json_out else "")
      + f" --train-batches {args.train_batches} --holdout-batches {args.holdout_batches}"
      + "".join(f" --extra-scorer {s}" for s in args.extra_scorer) + "`")
    w(f"- Etiquetas CLAUDE en la BD: {len(df_all)}; validación cruzada sobre los lotes {', '.join(tb) or 'todos'} "
      f"(las 900 del encargo) y prueba externa con {', '.join(hb) or '—'} ({len(hold)} pares).")
    w(f"- Etiquetas de la CV: {len(df)} pares ({int((y == 1).sum())} positivos SAME/VARIANT, {int((y == 0).sum())} DIFFERENT, "
      f"{int((y < 0).sum())} UNSURE). Por cola: " + ", ".join(f"`{k}` {v}" for k, v in Counter(origin).most_common())
      + ". Por lote: " + ", ".join(f"{k} {v}" for k, v in sorted(Counter(batch).items())) + ".")
    w(f"- `ps2` usado: " + ", ".join(f"{k} {v}" for k, v in Counter(df['p_src_kind']).items())
      + " (oof-600 = `p_ps2-w1` de `scorer-cv-oof.csv`, entrenado sin el par; guardado = `pair_scores` `ps2`, que no "
        "vio b03; sin = el par no está en `candidate_pairs`).")
    w(f"- Reglas `bands-v2vt` recalculadas con el catálogo al corte {CUT}: la banda coincide con `band_initial` de "
      f"`{args.build}` en {agree_band}/{int(has_d.sum())} pares con decisión y señales (los etiquetados que la recuperación "
      f"no produjo entran en el build con señales nulas y no tienen banda de reglas); el motivo, en {agree_reason}/{int(rule_like.sum())} "
      "de los que conservan motivo de regla.")
    w(f"- Juez: {jl} veredictos de `pair_judgments` sobre los 900 pares etiquetados → la fuente «juez» **no puede "
      f"medirse** y no entra en los combinadores; en la muestra sin etiqueta hay {unl.attrs['n_judged']} pares juzgados.")
    w(f"- Folds: {integ}.")
    w(f"- Muestra sin etiqueta: {len(unl):,} pares de `pair_decisions` de `{args.build}` entre proveedores (sin los "
      f"decididos por etiqueta), {unl['stratum'].nunique()} estratos (banda inicial / motivo final), n_h ∝ √N_h con "
      "mínimo 200; peso = N_h / n_h.")
    w()

    w("## 1. Precisión medida por regla (`bands-v2vt`, sobre las 900)")
    w()
    w("Es el parámetro que la fusión convierte en log-odds de la fuente «regla» (dentro de cada fold se re-estima con "
      "los otros cuatro). UNSURE fuera.")
    w()
    rows = []
    for g, sub in df.groupby("rgroup"):
        yy = sub["y"].to_numpy()
        k1, k0 = int((yy == 1).sum()), int((yy == 0).sum())
        n_pop = int((unl["rgroup"] == g).mul(unl["weight"]).sum())
        rows.append([f"`{g}`", len(sub), k1, k0, prop(k1, k1 + k0), n_pop])
    table(["motivo (regla)", "pares", "positivos", "DIFFERENT", "positivos / decisivos [Wilson 95 %]",
           "pares en la población (muestra ponderada)"], rows)

    w("### 1.1 ¿Separa el scorer dentro de cada regla? (AUC del `p_same` fuera de fold dentro del motivo)")
    w()
    w("Si el scorer no ordena bien dentro de una regla, ninguna combinación con él puede corregir esa regla (H-242).")
    w()
    rows = []
    src_cols = {"ps2": df["p_src"].to_numpy(dtype=np.float64), **extra}
    for g in sorted(set(df["rgroup"])):
        mg = (df["rgroup"] == g).to_numpy()
        yy = y[mg]
        rows.append([f"`{g}`", int((yy >= 0).sum()), int((yy == 1).sum())]
                    + [ef.auc(yy, v[mg]) for v in src_cols.values()])
    table(["motivo", "decisivos", "positivos"] + [f"AUC {k}" for k in src_cols], rows)

    w("## 2. Líneas base: bandas + `ps2` (`psb-v2`: ACCEPT p ≥ 0.50, REJECT p < 0.005) con el mismo `ps2` fuera de fold")
    w()
    base = {"bands-v2vt + ps2 (vigente)": baseline_bands(df, "v2vt"), "bands-v2 + ps2 (propuesta D-210)":
            baseline_bands(df, "v2"), "solo reglas bands-v2vt": np.where(pd.isna(df["band_v2vt"]), bd.GRAY,
                                                                          df["band_v2vt"]).astype(object)}
    rows = []
    for bname, band in base.items():
        for sname, m in subsets.items():
            o = outcome(y[m], band[m])
            rows.append([bname, sname, o["accept"], o["tp"], o["fp"], o["prec"], o["recall"], o["pos_rej"], o["gray"]])
    table(["combinación", "subconjunto", "ACCEPT", "correctos", "falsos", "precisión [Wilson]", "recobrado",
           "positivos en REJECT", "GRAY"], rows)

    w("## 3. Combinadores fuera de fold: AUC y punto de operación con precisión ≥ 95 % (curva OOF)")
    w()
    w("«Oráculo» = el mejor umbral leído sobre la propia curva OOF del subconjunto (optimista: el umbral se elige con los "
      "mismos datos). La sección 4 da el resultado honesto con un umbral único elegido de forma anidada.")
    w()
    rows = []
    for name, r in results.items():
        for sname in ("winners + intra", "todas (900)", "gray + random"):
            m = subsets[sname]
            t = ef.threshold_at_precision(y[m], r["oof"][m], 0.95)
            op = ef.operating_point(y[m], r["oof"][m], t)
            rows.append([name, sname, ef.auc(y[m], r["oof"][m]), t, f"{op['tp']}/{op['tp'] + op['fp']}",
                         op["recall"]])
    table(["combinador", "subconjunto", "AUC", "umbral (oráculo)", "TP / ACCEPT", "recobrado"], rows)
    base_wi = outcome(y[subsets["winners + intra"]], base["bands-v2vt + ps2 (vigente)"][subsets["winners + intra"]])
    target_b = base_wi["prec_ok"]
    w(f"Con la **precisión de la base** en `winners + intra` ({target_b:.3f}), recobrado del oráculo de cada combinador "
      f"(base: {base_wi['recall']:.3f}):")
    w()
    rows = []
    for name, r in results.items():
        m = subsets["winners + intra"]
        t = ef.threshold_at_precision(y[m], r["oof"][m], target_b - 1e-9)
        op = ef.operating_point(y[m], r["oof"][m], t)
        rows.append([name, t, f"{op['tp']}/{op['tp'] + op['fp']}", op["recall"]])
    table(["combinador", "umbral", "TP / ACCEPT", "recobrado"], rows)

    w("## 4. Umbral único elegido de forma anidada (criterio de éxito)")
    w()
    w("En cada fold, el umbral de ACCEPT es el menor con precisión ≥ 95 % en el OOF interno de los otros cuatro folds "
      "(todas las colas) y el de REJECT el mayor con FNR ≤ 2 %; se aplican al fold de prueba. Los pares del mismo "
      "proveedor nunca se aceptan. Éxito (D-250): en `winners + intra`, recobrado ≥ 35 % con precisión ≥ 95 %, mejor "
      "que `bands-v2vt + ps2`.")
    w()
    rows = []
    decisions = {}
    for name, r in results.items():
        band = decide(r["oof"], r["t_acc"], r["t_rej"], same_sup)
        decisions[name] = band
        for sname in ("winners + intra", "todas (900)", "gray + random", "b03"):
            m = subsets[sname]
            o = outcome(y[m], band[m])
            rows.append([name, sname, o["accept"], o["tp"], o["fp"], o["prec"], o["recall"], o["pos_rej"], o["gray"]])
    table(["combinador", "subconjunto", "ACCEPT", "correctos", "falsos", "precisión [Wilson]", "recobrado",
           "positivos en REJECT", "GRAY"], rows)
    rows = []
    for name, r in results.items():
        rows.append([name] + [f"{f['accept_t']:.3f} / {f['reject_t']:.4f}" for f in r["per_fold"]])
    table(["combinador"] + [f"fold {f['fold']} (ACCEPT / REJECT)" for f in results[main_name]["per_fold"]], rows)

    # cv2.3 false accepts and gray positives
    fa = ((df["d3_band"] == bd.ACCEPT) & (df["label"] == "DIFFERENT")).to_numpy()
    gp = ((df["d3_band"] == bd.GRAY) & (y == 1)).to_numpy()
    w(f"### 4.1 Los {int(fa.sum())} falsos ACCEPT y los {int(gp.sum())} positivos GRAY de `cv2.3`")
    w()
    rows = []
    for name, band in {**{f"[base] {k}": v for k, v in base.items()}, **decisions}.items():
        rows.append([name, f"{int((band[fa] != bd.ACCEPT).sum())}/{int(fa.sum())}",
                     f"{int((band[gp] == bd.ACCEPT).sum())}/{int(gp.sum())}"])
    table(["decisión", "falsos ACCEPT de cv2.3 que ya no se aceptan", "positivos GRAY de cv2.3 aceptados"], rows)

    if len(hold):
        yh = hold["y"].to_numpy()
        w(f"### 4.2 Prueba externa: lote(s) {', '.join(hb)} ({len(hold)} pares, {int((yh == 1).sum())} positivos, "
          f"{int((yh == 0).sum())} DIFFERENT; colas " + ", ".join(f"`{k}` {v}" for k, v in Counter(hold['origin']).most_common())
          + ")")
        w()
        w("Nada de estos pares entró en la CV ni en los umbrales: modelos y umbrales finales ajustados con las etiquetas "
          "de la CV (umbral de la fusión = el de §6); `ps2` guardado (no vio este lote).")
        w()
        ph = final_lr_pred(hold)
        hb_rows = []
        for bname in ("bands-v2vt + ps2 (vigente)", "bands-v2 + ps2 (propuesta D-210)"):
            o = outcome(yh, baseline_bands(hold, "v2vt" if "v2vt" in bname else "v2"))
            hb_rows.append([bname, o["accept"], o["tp"], o["fp"], o["prec"], o["recall"], o["pos_rej"]])
        sh = hold["same_supplier"].fillna(False).to_numpy(dtype=bool)
        for name, sc in (("LR: regla + ps2 (P ≥ t*)", ph),
                         ("híbrido: reglas precisas + LR", np.where(forced_accept(hold), np.inf, ph))):
            t_use = t_star if name.startswith("LR") else t_hyb
            o = outcome(yh, decide(sc, t_use, t_rej_star, sh))
            hb_rows.append([name, o["accept"], o["tp"], o["fp"], o["prec"], o["recall"], o["pos_rej"]])
        table(["decisión", "ACCEPT", "correctos", "falsos", "precisión [Wilson]", "recobrado", "positivos en REJECT"],
              hb_rows)
        w(f"AUC en la prueba externa: `ps2` {ef.auc(yh, hold['p_src'].to_numpy(dtype=np.float64)):.3f}; "
          f"LR {ef.auc(yh, ph):.3f}.")
        w()

    w("## 5. Calibración en la muestra probabilística (`gray` + `random`)")
    w()
    m = subsets["gray + random"]
    rows = [["ps2 (p_same, escala de la población)", ef.ece(y[m], df["p_src"].to_numpy(dtype=np.float64)[m]),
             float(np.nanmean(df["p_src"].to_numpy(dtype=np.float64)[m & (y >= 0)])), float((y[m & (y >= 0)] == 1).mean())]]
    for name, r in results.items():
        if name.startswith("ps2 solo"):
            continue
        rows.append([name, ef.ece(y[m], r["oof"][m]), float(np.nanmean(r["oof"][m & (y >= 0)])),
                     float((y[m & (y >= 0)] == 1).mean())])
    table(["probabilidad", "ECE (10 tramos)", "p media", "tasa de positivos observada"], rows)

    w("## 6. Modelo final (todas las etiquetas) y umbrales propuestos")
    w()
    co = final_lr.coefficients()
    table(["variable", "coeficiente (log-odds)"], [[k, v] for k, v in co.items()])
    op = ef.operating_point(y, oof_main, t_star)
    w(f"- Umbral de ACCEPT con precisión ≥ 95 % sobre el OOF de las 900: **P ≥ {t_star:.3f}** "
      f"({op['tp']}/{op['tp'] + op['fp']}, recobrado {op['recall']:.3f}); REJECT (FNR ≤ 2 %): **P < {t_rej_star:.4f}**.")
    w(f"- Híbrido (reglas precisas de bands-v2 + LR): umbral con precisión ≥ 95 % sobre su OOF: **P ≥ {t_hyb:.3f}**.")
    w(f"- Dawid–Skene final: prior poblacional P(mismo) = {ds_final.prior:.4f} ({ds_final.iterations} iteraciones).")
    w()

    w("## 7. Efecto en volumen (muestra ponderada de pares sin etiqueta)")
    w()
    same_u = unl["same_supplier"].fillna(False).to_numpy(dtype=bool)
    wu = unl["weight"].to_numpy(dtype=np.float64)
    cur = unl["d_band"].to_numpy(dtype=object)
    fused = decide(pu, t_star, t_rej_star, same_u)
    fused_h = decide(np.where(forced_accept(unl), np.inf, pu), t_hyb, t_rej_star, same_u)
    rows = []
    for b_cur in (bd.ACCEPT, bd.GRAY, bd.REJECT):
        mc = cur == b_cur
        ps2u = np.nan_to_num(unl["p_src"].to_numpy(dtype=np.float64), nan=0.0)
        rows.append([b_cur, int(wu[mc].sum())] + [int(wu[mc & (fused == b)].sum()) for b in (bd.ACCEPT, bd.GRAY, bd.REJECT)]
                    + [float((wu[mc] * pu[mc]).sum()), float((wu[mc] * ps2u[mc]).sum()),
                       float((wu[mc] * unl["p_ds"].to_numpy(dtype=np.float64)[mc]).sum())])
    table(["banda final en el build", "pares (estimados)", "→ ACCEPT fusión", "→ GRAY fusión", "→ REJECT fusión",
           "Σ P LR (duplicados esperados)", "Σ p_same ps2", "Σ P Dawid–Skene"], rows)
    rows = []
    for b_cur in (bd.ACCEPT, bd.GRAY, bd.REJECT):
        mc = cur == b_cur
        rows.append([b_cur, int(wu[mc].sum())] + [int(wu[mc & (fused_h == b)].sum()) for b in (bd.ACCEPT, bd.GRAY, bd.REJECT)])
    w(f"Híbrido (reglas precisas + LR ≥ {t_hyb:.3f}):")
    w()
    table(["banda final en el build", "pares (estimados)", "→ ACCEPT híbrido", "→ GRAY híbrido", "→ REJECT híbrido"], rows)
    rows = []
    for g, sub in unl.groupby("rgroup"):
        ww = sub["weight"].to_numpy(dtype=np.float64)
        pp = sub["p_fused"].to_numpy(dtype=np.float64)
        fb = decide(pp, t_star, t_rej_star, sub["same_supplier"].fillna(False).to_numpy(dtype=bool))
        rows.append([f"`{g}`", len(sub), int(ww.sum()), float(np.average(pp, weights=ww)),
                     float(np.average(sub["p_ds"].to_numpy(dtype=np.float64), weights=ww)),
                     int(ww[fb == bd.ACCEPT].sum()), int(ww[fb == bd.REJECT].sum())])
    table(["motivo (regla)", "muestra", "pares (estimados)", "P media (LR)", "P media (Dawid–Skene)",
           "ACCEPT fusión (estimado)", "REJECT fusión (estimado)"], rows)
    w("La LR se aplica a la población tal cual: las colas eligen los pares por sus señales, no por su etiqueta "
      "(desplazamiento de covariables), así que P(mismo | fuentes) se transporta si las señales de selección están en "
      "las fuentes; donde no hay etiquetas (p. ej. `VISUAL_HIGH`, `VISUAL_JACCARD`), extrapola: ver §1.")
    w()

    Path(args.out).write_text("\n".join(OUT).rstrip() + "\n", encoding="utf-8")
    say(f"informe -> {args.out}")
    if args.pairs_csv:
        cols = ["pid_a", "pid_b", "label", "y", "origin", "batch", "fold", "band_v2vt", "reason_v2vt", "rgroup",
                "p_src", "p_src_kind", "same_identity"]
        out = df[cols].copy()
        for name, r in results.items():
            out[f"oof:{name}"] = np.round(r["oof"], 6)
        out.to_csv(args.pairs_csv, index=False)
    if args.curves_csv:
        recs = []
        for name, r in results.items():
            for sname in ("winners + intra", "todas (900)"):
                mm = subsets[sname]
                for c in ef.pr_curve(y[mm], r["oof"][mm]):
                    recs.append({"combinador": name, "subconjunto": sname, **c})
        pd.DataFrame(recs).to_csv(args.curves_csv, index=False)
    if args.json_out:
        Path(args.json_out).write_text(json.dumps({
            "t_star": t_star, "t_rej_star": t_rej_star, "t_hybrid": t_hyb, "coefficients": co,
            "ds_prior": ds_final.prior,
            "auc": {k: ef.auc(y, r["oof"]) for k, r in results.items()},
            "nested": {k: {s: outcome(y[m_], decisions[k][m_]) for s, m_ in subsets.items()} for k in decisions},
            "baselines": {k: {s: outcome(y[m_], b_[m_]) for s, m_ in subsets.items()} for k, b_ in base.items()},
        }, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
