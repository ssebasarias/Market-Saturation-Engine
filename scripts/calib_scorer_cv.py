"""Validación cruzada del scorer sobre las etiquetas CLAUDE: ``ps1`` frente a ``ps2`` (agente-calibracion, D-211).

    py scripts/calib_scorer_cv.py --out docs/evidencia/calibracion/scorer-cv.md \
        --oof-csv docs/evidencia/calibracion/scorer-cv-oof.csv --weights 1,5,20

Solo lee ``mse_dev`` (no escribe ``pair_scores`` ni modelos del repo: los modelos de cada fold van a
``--work-dir``, fuera de git). Protocolo:

* los 600 pares CLAUDE se reparten en 5 folds con ``GroupKFold`` sobre las componentes conexas del grafo de
  pares etiquetados (ningún producto en dos folds; ``train.assign_folds``);
* para cada fold k y cada configuración se entrena el scorer completo como ``train_pair_scorer`` (etiquetas
  libres ``psl-v1`` + etiquetas CLAUDE de los otros 4 folds como ``pos_human`` / ``neg_human``, CV interna,
  isotónica, prior anclado en las reglas, variante ``main``) **quitando del entrenamiento todas las filas de los
  pares del fold k** (también sus etiquetas libres), y se puntúan esos pares con ``Scorer.p_same``;
* configuraciones: ``libre`` (solo etiquetas libres: el protocolo de ps1 sin los pares de prueba) y
  ``ps2-wN`` (con CLAUDE, peso N de las filas CLAUDE sobre el balance por estrato);
* ``ps1`` = el ``p_same`` guardado en ``pair_scores`` (entrenado sin CLAUDE, pero con las etiquetas libres de
  esos mismos pares: puede ser optimista donde una regla libre coincide con el par).

Métricas sobre las etiquetas decisivas (UNSURE fuera): AUC, ACCEPT a p ≥ 0.90 (precisión, recobrado), REJECT
a p < 0.00378 (FNR), fracción GRAY (sobre los 600), fiabilidad por tramo de p, umbrales propuestos ``psb-v2``.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from django.conf import settings  # noqa: E402

from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services import labels_common as lc  # noqa: E402
from saturation_engine.services.pair_scorer import features as F  # noqa: E402
from saturation_engine.services.pair_scorer import labels as L  # noqa: E402
from saturation_engine.services.pair_scorer import predict as P  # noqa: E402
from saturation_engine.services.pair_scorer import train as T  # noqa: E402
from saturation_engine.services.pair_scorer.config import LABELS_V1, MODEL_V1, merged  # noqa: E402

ACCEPT_AT = 0.90
REJECT_PSB1 = 0.00378
BINS = [0.0, REJECT_PSB1, 0.05, 0.2, 0.5, 0.9, 1.0000001]
OUT: list[str] = []


def w(line: str = "") -> None:
    OUT.append(line)


def lines(ls: list[str]) -> None:
    OUT.extend(ls)
    OUT.append("")


def metrics(y: np.ndarray, p: np.ndarray, accept: float = ACCEPT_AT, reject: float = REJECT_PSB1) -> dict:
    """y: 1/0/-1 (UNSURE); p: population-scale p_same."""
    y = np.asarray(y)
    p = np.asarray(p, dtype=np.float64)
    dec = y >= 0
    acc, rej = p >= accept, p < reject
    tp, fp = int((acc & (y == 1)).sum()), int((acc & (y == 0)).sum())
    npos = int((y == 1).sum())
    fn_rej = int((rej & (y == 1)).sum())
    return {
        "auc": lcal.auc(y[dec], p[dec]), "n": int(len(y)), "pos": npos, "neg": int((y == 0).sum()),
        "accept": int(acc.sum()), "tp": tp, "fp": fp,
        "precision": tp / (tp + fp) if (tp + fp) else float("nan"), "recall": tp / npos if npos else float("nan"),
        "reject": int(rej.sum()), "fn_reject": fn_rej, "fnr": fn_rej / npos if npos else float("nan"),
        "tn_reject": int((rej & (y == 0)).sum()),
        "gray": int((~acc & ~rej).sum()), "gray_share": float((~acc & ~rej).mean()) if len(p) else float("nan"),
        "mean_p_pos": float(np.mean(p[y == 1])) if npos else float("nan"),
        "mean_p_neg": float(np.mean(p[y == 0])) if (y == 0).any() else float("nan"),
    }


def reject_threshold_fnr(y, p, max_fnr: float) -> float:
    """Largest t such that the share of positives with p < t is <= max_fnr (t = the k-th smallest positive p)."""
    pos = np.sort(np.asarray(p, dtype=np.float64)[np.asarray(y) == 1])
    k = int(np.floor(max_fnr * len(pos)))  # positives allowed below
    return float(pos[k]) if len(pos) > k else float("nan")


def accept_threshold_precision(y, p, min_precision: float, grid=None) -> tuple[float, dict]:
    """Smallest threshold of the grid whose ACCEPT precision (decisive labels) is >= min_precision."""
    grid = grid if grid is not None else [0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95]
    y = np.asarray(y)
    p = np.asarray(p, dtype=np.float64)
    for t in grid:
        acc = (p >= t) & (y >= 0)
        tp, fp = int((acc & (y == 1)).sum()), int((acc & (y == 0)).sum())
        if tp + fp and tp / (tp + fp) >= min_precision:
            return t, {"tp": tp, "fp": fp}
    return float("nan"), {}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pairs-build", default="rv2.1")
    ap.add_argument("--weights", default="1,5,20", help="human_weight values for ps2 (comma-separated)")
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--work-dir", default=str(ROOT / "raw_data" / "calib_cv"))
    ap.add_argument("--batches-dir", default=str(ROOT / "docs" / "evidencia" / "etiquetas-claude" / "batches"))
    ap.add_argument("--out", default=None)
    ap.add_argument("--oof-csv", default=None)
    args = ap.parse_args()
    t0 = time.perf_counter()

    def say(msg):
        print(f"[{time.perf_counter() - t0:7.1f}s] {msg}", flush=True)

    weights = [float(x) for x in args.weights.split(",") if x.strip()]
    pairs = F.load_pair_frame(args.pairs_build)
    products = F.load_product_table()
    X = F.build_features(pairs, products)
    say(f"pares {len(pairs):,}; features {X.shape}")
    phash = L.load_phash_pairs(LABELS_V1["phash_max_hamming"])
    judgments = L.load_judgments()
    trusted = L.load_trusted_labels()
    claude_all = {k: lab for k, (lab, src) in trusted.items() if src == lc.SOURCE_CLAUDE}
    human_other = {k: (lab, src) for k, (lab, src) in trusted.items() if src != lc.SOURCE_CLAUDE}
    lab_df = lcal.load_label_frame(lc.SOURCE_CLAUDE, Path(args.batches_dir))
    lab_df = lcal.attach_scores(lab_df, "ps1")
    keys = pairs["pid_a"].to_numpy(dtype=np.int64) * (1 << 32) + pairs["pid_b"].to_numpy(dtype=np.int64)
    kl = lab_df["pid_a"].to_numpy(dtype=np.int64) * (1 << 32) + lab_df["pid_b"].to_numpy(dtype=np.int64)
    order = np.argsort(keys)
    pos = np.clip(np.searchsorted(keys[order], kl), 0, len(keys) - 1)
    found = keys[order][pos] == kl
    lab_df["row"] = np.where(found, order[pos], -1)
    lab_df = lab_df[lab_df["row"] >= 0].reset_index(drop=True)
    lab_df["fold"] = T.assign_folds(lab_df["pid_a"], lab_df["pid_b"], args.folds)
    integ = T.fold_integrity(lab_df["pid_a"], lab_df["pid_b"], lab_df["fold"])
    say(f"etiquetas CLAUDE en candidate_pairs: {len(lab_df)} (no encontradas {int((~found).sum())}); folds {integ}")
    if human_other:
        say(f"AVISO: {len(human_other)} etiquetas HUMAN también entran en el entrenamiento (todas las folds)")

    configs = [("libre", None)] + [(f"ps2-w{int(x) if x.is_integer() else x}", x) for x in weights]
    oof = {name: np.full(len(lab_df), np.nan) for name, _ in configs}
    fold_info = []
    work = Path(args.work_dir)
    for name, hw in configs:
        for k in range(args.folds):
            test = lab_df["fold"].to_numpy() == k
            test_keys = set(zip(lab_df.loc[test, "pid_a"].astype(int), lab_df.loc[test, "pid_b"].astype(int)))
            human = {} if hw is None else {kk: lab for kk, lab in claude_all.items() if kk not in test_keys}
            human.update({kk: lab for kk, (lab, _s) in human_other.items() if kk not in test_keys})
            src = {kk: (human_other[kk][1] if kk in human_other else lc.SOURCE_CLAUDE) for kk in human}
            ls = L.build_labels(pairs, products, phash, judgments, human, human_sources=src)
            fr, n_drop = L.drop_pairs(ls.frame, test_keys)
            cfg = merged(MODEL_V1, human_weight=hw if hw is not None else 1.0)
            out_dir = work / f"{name}-f{k}"
            man = T.train_scorer(f"cv-{name}-f{k}", pairs, X, fr, ls.stats, judgments=None, cfg=cfg,
                                 variants=["main"], out_dir=out_dir, products=products)
            sc = P.Scorer.load(out_dir)
            rows = lab_df.loc[test, "row"].to_numpy()
            oof[name][test] = sc.p_same(X.iloc[rows])
            fold_info.append({"config": name, "fold": k, "n_train_labels": len(fr), "dropped_test_rows": n_drop,
                              "n_test": int(test.sum()), "human_pos": ls.stats["human_label_counts"]["pos"],
                              "human_neg": ls.stats["human_label_counts"]["neg"],
                              "cv_auc_all_labels": man["cv"]["main"]["summary"]["roc_auc"]["mean"],
                              "reject_below_fnr": man["bands"]["reject_below_fnr"],
                              "pi_T": {kk: v["pi"] for kk, v in man["calibration"]["pi_target"].items()}})
            say(f"{name} fold {k}: {int(test.sum())} pares de prueba, {len(fr):,} filas de entrenamiento "
                f"({n_drop} de los pares de prueba quitadas); CV interna AUC "
                f"{man['cv']['main']['summary']['roc_auc']['mean']:.4f}")

    y = lab_df["y"].to_numpy()
    cols = {"ps1": lab_df["p_ps1"].to_numpy(dtype=np.float64), **oof}
    # ------------------------------------------------------------------ report
    db = settings.DATABASES["default"]["NAME"]
    w("# Scorer: `ps1` frente a `ps2` con validación cruzada sobre las etiquetas CLAUDE")
    w()
    w(f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · BD `{db}` · pares `{args.pairs_build}` · "
      f"{len(lab_df)} pares CLAUDE ({int((y == 1).sum())} positivos, {int((y == 0).sum())} DIFFERENT, "
      f"{int((y < 0).sum())} UNSURE) · {time.perf_counter() - t0:.0f} s")
    w(f"- Comando: `py scripts/calib_scorer_cv.py --weights {args.weights}"
      + (f" --out {Path(args.out).as_posix()}" if args.out else "")
      + (f" --oof-csv {Path(args.oof_csv).as_posix()}" if args.oof_csv else "") + "`")
    w(f"- Folds: GroupKFold ({args.folds}) sobre componentes conexas de los pares etiquetados; productos en dos folds: "
      f"{integ['products_in_several_folds']}; tamaños {integ['fold_sizes']}.")
    w("- En cada fold se entrena el scorer completo (etiquetas libres + CLAUDE de los otros folds, CV interna, "
      "isotónica, prior anclado en las reglas) sin ninguna fila de los pares de prueba, y se puntúan esos pares "
      "(`Scorer.p_same`, escala de la población). `libre` = sin etiquetas CLAUDE; `ps2-wN` = con CLAUDE, peso N. "
      "`ps1` = `pair_scores` guardado (sin CLAUDE; con las etiquetas libres de esos pares).")
    w("- UNSURE: fuera de AUC, precisión y FNR; dentro de la fracción GRAY.")
    w()
    w("## 1. Métricas (bandas `psb-v1`: ACCEPT p ≥ 0.90, REJECT p < 0.00378)")
    w()
    rows = []
    for name, p in cols.items():
        m = metrics(y, p)
        rows.append([f"`{name}`", m["auc"], m["accept"], lcal.fmt_prop(m["tp"], m["tp"] + m["fp"]),
                     lcal.fmt_prop(m["tp"], m["pos"], ci=False), m["reject"],
                     lcal.fmt_prop(m["fn_reject"], m["pos"], ci=False), lcal.fmt_prop(m["gray"], m["n"], ci=False),
                     m["mean_p_pos"], m["mean_p_neg"]])
    lines(lcal.md_table(["modelo", "AUC", "ACCEPT", "precisión ACCEPT", "recobrado ACCEPT", "REJECT",
                         "FNR REJECT", "GRAY", "p medio positivos", "p medio DIFFERENT"], rows))
    w("### 1.1 Por cola de origen (AUC · recobrado ACCEPT · FNR REJECT · GRAY)")
    w()
    rows = []
    for origin, g in lab_df.groupby("origin"):
        idx = g.index.to_numpy()
        r = [f"`{origin}` ({len(g)}, {int((g['y'] == 1).sum())} pos)"]
        for name, p in cols.items():
            m = metrics(y[idx], p[idx])
            r.append(f"{m['auc']:.3f} · {m['tp']}/{m['pos']} · {m['fn_reject']} · {m['gray']}")
        rows.append(r)
    lines(lcal.md_table(["cola", *[f"`{n}`" for n in cols]], rows))

    w("## 2. Fiabilidad por tramo de `p_same` (positivos / decisivos en el tramo)")
    w()
    w("Las colas seleccionan pares por sus señales, no por su etiqueta: dentro de un tramo de p la fracción de "
      "positivos observada estima P(mismo | p) si el scorer está calibrado.")
    w()
    rows = []
    for lo_, hi_ in zip(BINS[:-1], BINS[1:]):
        r = [f"[{lo_:g}, {min(hi_, 1):g}{']' if hi_ > 1 else ')'}"]
        for name, p in cols.items():
            m = (p >= lo_) & (p < hi_) & (y >= 0)
            k, n = int((y[m] == 1).sum()), int(m.sum())
            r.append(f"{k}/{n}" + (f" ({100 * k / n:.0f} %)" if n else ""))
        rows.append(r)
    lines(lcal.md_table(["tramo de p", *[f"`{n}`" for n in cols]], rows))

    w("### 2.1 Solo la muestra probabilística (colas `gray` + `random`)")
    w()
    w("Las colas `winner_neighbor` e `intra` eligen pares por la estructura de los clústeres; `gray` (orden md5 dentro de "
      "visual [0.80, 0.95)) y `random` solo por las señales del par.")
    w()
    prob = lab_df["origin"].isin(["candidate_pairs:gray", "candidate_pairs:random"]).to_numpy()
    rows = []
    for lo_, hi_ in zip(BINS[:-1], BINS[1:]):
        r = [f"[{lo_:g}, {min(hi_, 1):g}{']' if hi_ > 1 else ')'}"]
        for name, p in cols.items():
            m = prob & (p >= lo_) & (p < hi_) & (y >= 0)
            k, n = int((y[m] == 1).sum()), int(m.sum())
            r.append(f"{k}/{n}" + (f" ({100 * k / n:.0f} %)" if n else ""))
        rows.append(r)
    lines(lcal.md_table(["tramo de p", *[f"`{n}`" for n in cols]], rows))

    w("## 3. Umbrales propuestos (`psb-v2`)")
    w()
    rows = []
    for name, p in cols.items():
        t_rej = reject_threshold_fnr(y, p, 0.02)
        t_acc95, c95 = accept_threshold_precision(y, p, 0.95)
        t_acc90, c90 = accept_threshold_precision(y, p, 0.90)
        rows.append([f"`{name}`", t_rej, metrics(y, p, reject=t_rej)["fn_reject"] if np.isfinite(t_rej) else None,
                     metrics(y, p, reject=t_rej)["reject"] if np.isfinite(t_rej) else None,
                     t_acc95, f"{c95.get('tp', 0)}/{c95.get('tp', 0) + c95.get('fp', 0)}" if c95 else "—",
                     t_acc90, f"{c90.get('tp', 0)}/{c90.get('tp', 0) + c90.get('fp', 0)}" if c90 else "—"])
    lines(lcal.md_table(["modelo", "REJECT: mayor t con FNR ≤ 2 % (CLAUDE)", "positivos bajo t", "pares bajo t",
                         "ACCEPT: menor t (rejilla) con precisión ≥ 95 %", "TP/ACCEPT", "… con precisión ≥ 90 %",
                         "TP/ACCEPT "], rows))
    w("Rejilla de ACCEPT: 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95. El umbral de REJECT por FNR se lee sobre "
      f"{int((y == 1).sum())} positivos: con FNR ≤ 2 % se permite como mucho {int(np.floor(0.02 * (y == 1).sum()))} "
      "positivo(s) por debajo, así que es ruidoso; `train_pair_scorer` calcula además `reject_below_fnr` sobre todas "
      "las positivas fuera de fold (libres + CLAUDE), el criterio de D-144 (tabla 4).")
    w()
    w("## 4. Entrenamientos por fold")
    w()
    lines(lcal.md_table(["config", "fold", "filas de entrenamiento", "filas quitadas (pares de prueba)", "prueba",
                         "pos_human", "neg_human", "AUC CV interna", "reject_below_fnr (D-144)", "π_T"],
                        [[f["config"], f["fold"], f["n_train_labels"], f["dropped_test_rows"], f["n_test"],
                          f["human_pos"], f["human_neg"], f["cv_auc_all_labels"], f["reject_below_fnr"],
                          ", ".join(f"{k} {v:.4f}" for k, v in f["pi_T"].items())] for f in fold_info]))

    text = "\n".join(OUT).rstrip() + "\n"
    if args.out:
        out = Path(args.out)
        out = out if out.is_absolute() else ROOT / out
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
        say(f"informe -> {out}")
    else:
        print(text)
    if args.oof_csv:
        oc = Path(args.oof_csv)
        oc = oc if oc.is_absolute() else ROOT / oc
        oc.parent.mkdir(parents=True, exist_ok=True)
        df = lab_df[["pid_a", "pid_b", "label", "y", "origin", "batch", "fold"]].copy()
        for name, p in cols.items():
            df[f"p_{name}"] = np.round(p, 6)
        df.to_csv(oc, index=False)
        say(f"OOF -> {oc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
