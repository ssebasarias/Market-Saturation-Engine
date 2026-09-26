"""Recalibración de ``p_same`` de ``ps2`` para la ``q`` de ganadores (E1 → D-190 (3), D-303; agente-experimentos).

Ajusta ``p' = σ(a + b·logit(p))`` (Platt) y, como alternativa de un parámetro, ``p' = σ(a + logit(p))`` (cambio de
prior) sobre las etiquetas CLAUDE de las colas que son **muestras de probabilidad** (``candidate_pairs:gray`` =
visual [0.80, 0.95) en orden md5; ``candidate_pairs:random``), ponderadas por el tamaño de su estrato en los pares
candidatos entre proveedores de hoy (``label_calibration.stratified_weights``): la curva queda anclada en la
población, no en la mezcla de las etiquetas. ``p`` = ``p_same`` de ``ps2`` fuera de fold (OOF de la calibración para
b01/b02, guardado para b03, de ``e1-pares-oof.csv``). Validación: 5 folds agrupados; ECE y log-loss ponderados.

Salida: coeficientes, tabla p → p', y Σ p frente a Σ p' sobre los pares GRAY de ``pair_decisions`` del build (los que
alimentan la ``q``). Solo lectura.

    py scripts/exp/q_recalibration.py --build cv2.5 --pairs-csv docs/evidencia/exp-fusion-psf2/e1-pares-oof.csv \
        --out docs/evidencia/exp-fusion-psf2/e1-recalibracion-q.md --json-out docs/evidencia/exp-fusion-psf2/e1-recalibracion-q.json
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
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
from django.db import connection  # noqa: E402

from saturation_engine.services import evidence_fusion as ef  # noqa: E402
from saturation_engine.services import label_calibration as lcal  # noqa: E402
from saturation_engine.services.pair_scorer.train import assign_folds  # noqa: E402

PROB = ("candidate_pairs:gray", "candidate_pairs:random")


def _git(*args) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()
    except OSError:
        return "?"


def fit(x, y, w, slope: bool):
    """Weighted logistic fit of y on logit(p) (slope) or with the slope fixed at 1 (prior shift): (a, b)."""
    from scipy.optimize import minimize

    def nll(theta):
        a = theta[0]
        b = theta[1] if slope else 1.0
        z = a + b * x
        return float(np.sum(w * (np.logaddexp(0, z) - y * z)))

    res = minimize(nll, x0=np.array([0.0, 1.0]) if slope else np.array([0.0]), method="Nelder-Mead",
                   options={"xatol": 1e-6, "fatol": 1e-9, "maxiter": 5000})
    a = float(res.x[0])
    b = float(res.x[1]) if slope else 1.0
    return a, b


def apply(p, a, b):
    return ef.sigmoid(a + b * ef.logit(np.asarray(p, dtype=np.float64), eps=1e-6))


def wece(y, p, w, n_bins=10):
    b = np.minimum((p * n_bins).astype(int), n_bins - 1)
    tot = 0.0
    for k in range(n_bins):
        m = b == k
        if m.any():
            tot += w[m].sum() / w.sum() * abs(np.average(y[m], weights=w[m]) - np.average(p[m], weights=w[m]))
    return float(tot)


def wlogloss(y, p, w):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return float(-np.average(y * np.log(p) + (1 - y) * np.log(1 - p), weights=w))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", default="cv2.5")
    ap.add_argument("--pairs-csv", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json-out", default=None)
    args = ap.parse_args()
    d = pd.read_csv(args.pairs_csv)
    d = d[d["origin"].isin(PROB) & (d["y"] >= 0) & d["p_src"].notna()].reset_index(drop=True)
    d = lcal.attach_signals(d[["pid_a", "pid_b", "label", "y", "origin", "batch", "p_src"]])
    with connection.cursor() as cur:
        cur.execute("""SELECT count(*) FILTER (WHERE visual_cos >= 0.80 AND visual_cos < 0.95), count(*)
                       FROM candidate_pairs WHERE NOT same_supplier""")
        n_g, n_all = cur.fetchone()
    n_rest = int(n_all) - int(n_g)
    w = lcal.stratified_weights(d, int(n_g), n_rest)
    keep = w > 0
    d, w = d[keep].reset_index(drop=True), w[keep]
    y = d["y"].to_numpy().astype(float)
    x = ef.logit(d["p_src"].to_numpy(dtype=np.float64), eps=1e-6)
    wn = w / w.mean()
    folds = assign_folds(d["pid_a"], d["pid_b"], 5)
    oof = {"ps2 (sin recalibrar)": d["p_src"].to_numpy(dtype=np.float64)}
    for name, slope in (("Platt (a + b·logit p)", True), ("cambio de prior (a + logit p)", False)):
        o = np.full(len(d), np.nan)
        for k in range(5):
            tr, te = folds != k, folds == k
            a, b = fit(x[tr], y[tr], wn[tr], slope)
            o[te] = apply(d["p_src"].to_numpy()[te], a, b)
        oof[name] = o
    fits = {name: fit(x, y, wn, slope) for name, slope in (("Platt (a + b·logit p)", True),
                                                         ("cambio de prior (a + logit p)", False))}
    # population of GRAY pairs of the build (the q of pending pairs)
    with connection.cursor() as cur:
        cur.execute("""SELECT p_same FROM pair_decisions
                       WHERE build_version = %s AND band = 'GRAY' AND p_same IS NOT NULL""", [args.build])
        pg = np.array([r[0] for r in cur.fetchall()], dtype=np.float64)
    L = [f"# Recalibración de `p_same` de `ps2` para la `q` de ganadores (`{args.build}`)", "",
         f"- Generado: {datetime.now():%Y-%m-%d %H:%M} · rama `{_git('rev-parse', '--abbrev-ref', 'HEAD')}` · commit "
         f"`{_git('rev-parse', '--short', 'HEAD')}` · solo lectura",
         f"- Comando: `py scripts/exp/q_recalibration.py --build {args.build} --pairs-csv {args.pairs_csv} --out {args.out}"
         + (f" --json-out {args.json_out}`" if args.json_out else "`"),
         f"- Muestra: {len(d)} pares etiquetados de las colas `gray` + `random` con `p_same` fuera de fold "
         f"({int(y.sum())} positivos); pesos por estrato: visual [0.80, 0.95) = {int(n_g):,} pares candidatos entre "
         f"proveedores, resto = {n_rest:,}. Tasa ponderada de positivos: {np.average(y, weights=w):.4f}.",
         "", "## 1. Calibración fuera de fold (5 folds agrupados; métricas ponderadas por estrato)", "",
         "| probabilidad | ECE ponderado | log-loss ponderada | p media ponderada | tasa ponderada |",
         "|---|---:|---:|---:|---:|"]
    for name, o in oof.items():
        L.append(f"| {name} | {wece(y, o, w):.4f} | {wlogloss(y, o, w):.4f} | {np.average(o, weights=w):.4f} | "
                 f"{np.average(y, weights=w):.4f} |")
    L += ["", "## 2. Curvas ajustadas con toda la muestra", "", "| curva | a | b |", "|---|---:|---:|"]
    for name, (a, b) in fits.items():
        L.append(f"| {name} | {a:.4f} | {b:.4f} |")
    L += ["", "| p de ps2 | " + " | ".join(fits) + " |", "|---:|" + "---:|" * len(fits)]
    for p in (0.0005, 0.001, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 0.9):
        L.append(f"| {p:g} | " + " | ".join(f"{float(apply([p], a, b)[0]):.4f}" for a, b in fits.values()) + " |")
    L += ["", f"## 3. Efecto sobre los {len(pg):,} pares GRAY de `{args.build}` (`pair_decisions.p_same`)", "",
          "| probabilidad | Σ p (duplicados esperados) | p media | p ≥ 0.5 |", "|---|---:|---:|---:|",
          f"| ps2 (guardado) | {pg.sum():,.0f} | {pg.mean():.4f} | {int((pg >= 0.5).sum()):,} |"]
    for name, (a, b) in fits.items():
        q = apply(pg, a, b)
        L.append(f"| {name} | {q.sum():,.0f} | {q.mean():.4f} | {int((q >= 0.5).sum()):,} |")
    Path(args.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    if args.json_out:
        Path(args.json_out).write_text(json.dumps({"fits": {k: {"a": a, "b": b} for k, (a, b) in fits.items()},
                                                   "n": len(d), "n_gray_frame": int(n_g), "n_rest": n_rest},
                                                  indent=1), encoding="utf-8")
    print("\n".join(L))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
