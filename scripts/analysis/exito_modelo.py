"""Orden «éxito» ``exito-v0``: ajuste y validación honesta con los votos del dueño (agente-exito, 2026-10-05).

Etiqueta principal: el voto del dueño (rol ``dueno``) en el «Tinder de productos» del 2026-09-30 (sí = 1, no = 0,
duda fuera). El voto del comprador solo se usa como señal secundaria: tasa de sí y AUC de las predicciones fuera de
pliegue del modelo del dueño frente a sus votos (no entra en el ajuste).

Rasgos: solo los que todo el build tiene (``services/winners_v2/exito.features``): categoría del clúster, banda de
costo, ``sellability_*`` (vend-v1), ``type_kind``, ``concept_level``, nivel de saturación, ``brand_suppliers`` y
vigencia, leídos del build ``--build`` (por defecto ``cv2.9``) para el clúster PRODUCT de cada producto de la muestra.
El grupo de la muestra (``dueno_bueno``: 24 productos que el dueño ya había marcado como buenos) **no** es un rasgo:
se usa solo para la prueba de sensibilidad sin ellos.

Validación (D-617): regresión logística L2 (estandarizada, C elegido por validación interna dentro de cada pliegue)
y reglas transparentes (tasa de sí por categoría suavizada × factor de vendibilidad × factor de tipo, ajustadas dentro
de cada pliegue); 5 pliegues estratificados × ``--reps`` repeticiones; AUC por repetición (predicciones fuera de
pliegue juntas) con media, sd, p5 y p95; prueba de permutación con ``--perms`` barajados donde cada barajado cuenta
la AUC media **máxima** de todos los conjuntos (no premia la elección). Umbral para usar un modelo: AUC p5 ≥ 0.65 y
permutación p < 0.05; si ninguno llega, se exportan las reglas.

Uso (desde el worktree o el checkout; solo lee la BD):

    OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 py scripts/analysis/exito_modelo.py \
        --out-dir docs/evidencia/exito --params-out saturation_engine/services/exito_params/exito-v0.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")

import warnings  # noqa: E402

import numpy as np  # noqa: E402

warnings.filterwarnings("ignore", category=FutureWarning)

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "analysis"))
from saturation_engine.console import utf8_stdio  # noqa: E402
from saturation_engine.services.winners_v2 import exito as ex  # noqa: E402
from votos_analisis import _connect, load_id_map, parse_codes, wilson  # noqa: E402

utf8_stdio()

MUESTRA = ROOT / "docs" / "evidencia" / "muestra-votos" / "muestra-200.json"
PAGINA_IDS = ROOT / "docs" / "evidencia" / "muestra-votos" / "pagina-ids.json"
VOTOS = ROOT / "docs" / "evidencia" / "muestra-votos" / "votos-reales" / "codigos-2026-09-30.txt"
CS = (0.01, 0.03, 0.1, 0.3, 1.0)
AUC_P5_MIN, PERM_P_MAX = 0.65, 0.05
SMOOTH_M = 10.0          # fuerza del prior (productos) al suavizar tasas hacia la global

SETS = {
    "categoria": lambda n: n.startswith("cat_"),
    "vendibilidad": lambda n: n.startswith("sell_"),
    "cat+vend+tipo": lambda n: n.startswith(("cat_", "sell_", "kind_")),
    "todo": lambda n: True,
}

SAMPLE_SQL = """
SELECT cm.product_id, w.cluster_id, c.category_primary, COALESCE(w.value_sale_price, c.price_median::float8) AS cost,
       w.sellability_score, w.sellability_stock, w.sellability_private, w.sellability_price, w.sellability_category,
       w.type_kind, w.concept_level, w.gate_passed, w.sat_view_m, w.brand_suppliers, w.vigencia, w.n_suppliers,
       c.canonical_title
FROM cluster_membership_v2 cm
JOIN winners_v2 w ON w.cluster_id = cm.cluster_id
JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
WHERE cm.build_version = %s AND cm.level = 'PRODUCT' AND cm.product_id = ANY(%s)
"""


# ── datos ────────────────────────────────────────────────────────────────────────────────────────────────────────
def load_labels() -> tuple[dict, dict[str, dict[int, int]]]:
    sample = json.loads(MUESTRA.read_text(encoding="utf-8"))
    prods = {p["product_id"]: p for p in sample["productos"]}
    idmap = load_id_map(PAGINA_IDS)
    by_role: dict[str, dict[int, int]] = defaultdict(dict)
    counts = Counter()
    for r in parse_codes(VOTOS.read_text(encoding="utf-8")):
        pid = idmap.get(r["producto_id"])
        if pid is None or pid not in prods:
            counts["fuera"] += 1
            continue
        counts[(r["rol"], r["voto"])] += 1
        if r["voto"] in ("S", "N"):
            by_role[r["rol"]][pid] = 1 if r["voto"] == "S" else 0
    return prods, dict(by_role), counts


def load_rows(build: str, pids: list[int]) -> dict[int, dict]:
    conn = _connect()
    with conn.cursor() as cur:
        cur.execute(SAMPLE_SQL, (build, pids))
        cols = [d.name for d in cur.description]
        rows = {int(r[0]): dict(zip(cols, r)) for r in cur.fetchall()}
    conn.close()
    return rows


# ── modelos ──────────────────────────────────────────────────────────────────────────────────────────────────────
def fit_logit(X, y, seed=0):
    from sklearn.linear_model import LogisticRegression, LogisticRegressionCV
    from sklearn.model_selection import StratifiedKFold
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    inner = StratifiedKFold(n_splits=3, shuffle=True, random_state=seed)
    cv = LogisticRegressionCV(Cs=list(CS), cv=inner, scoring="roc_auc", solver="liblinear", max_iter=500)
    pipe = make_pipeline(StandardScaler(), cv)
    pipe.fit(X, y)
    return pipe


def rules_fit(rows: list[dict], y: np.ndarray) -> dict:
    """Tasa suavizada por categoría, cortes de vendibilidad (terciles) y razón de odds suavizada por banda y tipo."""
    g = float(np.clip(y.mean(), 0.02, 0.98))

    def rate(yes, n):
        return (yes + SMOOTH_M * g) / (n + SMOOTH_M)

    def odds(p):
        return p / (1 - p)

    cat = defaultdict(lambda: [0, 0])
    for r, t in zip(rows, y):
        c = ex.category_group(r.get("category_primary"))
        cat[c][0] += int(t)
        cat[c][1] += 1
    cat_rate = {c: rate(*cat[c]) for c in ex.CATEGORIES}
    s = np.array([(r.get("sellability_score") or 0.0) for r in rows])
    edges = [float(np.quantile(s, 1 / 3)), float(np.quantile(s, 2 / 3))]
    band = defaultdict(lambda: [0, 0])
    kind = defaultdict(lambda: [0, 0])
    for r, t in zip(rows, y):
        b = ex.sell_band(r.get("sellability_score"), edges)
        band[b][0] += int(t)
        band[b][1] += 1
        k = r.get("type_kind") or "none"
        kind[k][0] += int(t)
        kind[k][1] += 1
    sell_factor = [odds(rate(*band[b])) / odds(g) for b in range(len(edges) + 1)]
    kind_factor = {k: odds(rate(*kind[k])) / odds(g) for k in ex.KINDS}
    return {"kind": "rules", "global_rate": g, "cat_rate": cat_rate, "sell_edges": edges, "sell_factor": sell_factor,
            "kind_factor": kind_factor, "smooth_m": SMOOTH_M,
            "counts": {"cat": {c: cat[c] for c in ex.CATEGORIES}, "sell_band": {str(b): band[b] for b in band},
                       "kind": {k: kind[k] for k in kind}}}


def rules_predict(params, rows) -> np.ndarray:
    return np.array([ex.score_rules(r, params)[0] for r in rows])


def oof(name, X, rows, y, rep_seed):
    from sklearn.model_selection import StratifiedKFold

    p = np.zeros(len(y))
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=rep_seed)
    for tr, te in skf.split(np.zeros(len(y)), y):
        if name == "reglas":
            prm = rules_fit([rows[i] for i in tr], y[tr])
            p[te] = rules_predict(prm, [rows[i] for i in te])
        else:
            m = fit_logit(X[name][tr], y[tr], seed=rep_seed)
            p[te] = m.predict_proba(X[name][te])[:, 1]
    return p


def evaluate(X, rows, y, reps, seed0=0):
    from sklearn.metrics import brier_score_loss, roc_auc_score

    out = {}
    oofs = {}
    for name in [*SETS, "reglas"]:
        aucs, briers, preds = [], [], []
        for r in range(reps):
            p = oof(name, X, rows, y, seed0 + r)
            aucs.append(roc_auc_score(y, p))
            briers.append(brier_score_loss(y, p))
            preds.append(p)
        a = np.array(aucs)
        out[name] = {"auc_mean": float(a.mean()), "auc_sd": float(a.std(ddof=1)) if reps > 1 else 0.0,
                     "auc_p5": float(np.quantile(a, 0.05)), "auc_p95": float(np.quantile(a, 0.95)),
                     "brier": float(np.mean(briers)), "brier_base": float(y.mean() * (1 - y.mean())),
                     "dim": int(X[name].shape[1]) if name in X else 3}
        oofs[name] = np.mean(preds, axis=0)
    return out, oofs


def max_mean_auc(X, rows, y, reps, seed0):
    from sklearn.metrics import roc_auc_score

    best = 0.0
    for name in [*SETS, "reglas"]:
        a = [roc_auc_score(y, oof(name, X, rows, y, seed0 + r)) for r in range(reps)]
        best = max(best, float(np.mean(a)))
    return best


def rate_table(rows, y, key) -> list[dict]:
    agg = defaultdict(lambda: [0, 0])
    for r, t in zip(rows, y):
        k = key(r)
        agg[k][0] += int(t)
        agg[k][1] += 1
    out = []
    for k, (s, n) in sorted(agg.items(), key=lambda kv: -kv[1][0] / max(1, kv[1][1])):
        lo, hi = wilson(s, n)
        out.append({"valor": k, "n": n, "si": s, "tasa": s / n if n else None, "ic": [lo, hi]})
    return out


def md_rates(title, tab):
    lines = [f"### {title}", "", "| valor | productos | sí | tasa de sí | IC 95 % (Wilson) |", "|---|---|---|---|---|"]
    for t in tab:
        lines.append(f"| {t['valor']} | {t['n']} | {t['si']} | {t['tasa']:.2f} | [{abs(t['ic'][0]):.2f}, {t['ic'][1]:.2f}] |")
    return "\n".join(lines) + "\n"


def logit_export(X_all, y, names, seed=0) -> dict:
    m = fit_logit(X_all, y, seed=seed)
    sc, lr = m.steps[0][1], m.steps[1][1]
    return {"kind": "logit", "features": list(names), "mean": sc.mean_.tolist(), "scale": sc.scale_.tolist(),
            "coef": lr.coef_[0].tolist(), "intercept": float(lr.intercept_[0]), "C": float(lr.C_[0])}


# ── principal ────────────────────────────────────────────────────────────────────────────────────────────────────
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--build", default="cv2.9")
    ap.add_argument("--reps", type=int, default=20)
    ap.add_argument("--perms", type=int, default=200)
    ap.add_argument("--perm-reps", type=int, default=3)
    ap.add_argument("--out-dir", default=str(ROOT / "docs" / "evidencia" / "exito"))
    ap.add_argument("--params-out", default=None)
    args = ap.parse_args(argv)
    t0 = time.monotonic()
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    prods, by_role, counts = load_labels()
    owner, buyer = by_role.get("dueno", {}), by_role.get("comprador", {})
    rows_by_pid = load_rows(args.build, sorted(prods))
    pids = [p for p in sorted(owner) if p in rows_by_pid]
    rows = [rows_by_pid[p] for p in pids]
    y = np.array([owner[p] for p in pids])
    grupo = [prods[p]["estrato"]["grupo"] for p in pids]
    names = ex.FEATURE_NAMES
    F = np.array([[ex.features(r)[n] for n in names] for r in rows])
    X = {s: F[:, [i for i, n in enumerate(names) if f(n)]] for s, f in SETS.items()}
    print(f"{len(pids)} productos con voto sí/no del dueño ({int(y.sum())} sí); build {args.build}; "
          f"sin fila en el build: {len(owner) - len(pids)}")

    res, oofs = evaluate(X, rows, y, args.reps)
    for k, v in res.items():
        print(f"  {k:14s} AUC {v['auc_mean']:.3f} ± {v['auc_sd']:.3f} (p5 {v['auc_p5']:.3f}) Brier {v['brier']:.4f}")

    # sensibilidad: sin los 24 «buenos del dueño» (no son una muestra al azar)
    keep = [i for i, g in enumerate(grupo) if g != "dueno_bueno"]
    Xk = {s: m[keep] for s, m in X.items()}
    res_k, _ = evaluate(Xk, [rows[i] for i in keep], y[keep], max(5, args.reps // 2), seed0=100)

    # permutación: T = máx. de la AUC media (perm-reps repeticiones) entre todos los conjuntos
    rng = np.random.default_rng(20261005)
    t_obs = max_mean_auc(X, rows, y, args.perm_reps, 500)
    null = []
    for i in range(args.perms):
        yp = rng.permutation(y)
        null.append(max_mean_auc(X, rows, yp, args.perm_reps, 500))
        if (i + 1) % 25 == 0:
            print(f"  permutación {i + 1}/{args.perms} ({time.monotonic() - t0:.0f} s)")
    null = np.array(null)
    p_perm = float((1 + (null >= t_obs).sum()) / (1 + len(null)))
    print(f"  permutación: T_obs {t_obs:.3f}, nula media {null.mean():.3f} p95 {np.quantile(null, 0.95):.3f}, "
          f"p = {p_perm:.4f}")

    # comprador como señal secundaria
    from sklearn.metrics import roc_auc_score

    sec = {}
    bp = [i for i, p in enumerate(pids) if p in buyer]
    yb = np.array([buyer[pids[i]] for i in bp])
    for k in res:
        sec[k] = float(roc_auc_score(yb, oofs[k][bp])) if 0 < yb.sum() < len(yb) else None
    both = [p for p in pids if p in buyer]
    agree = sum(owner[p] == buyer[p] for p in both) / len(both)

    # elección (D-617)
    # Pasan el umbral: p5 ≥ 0.65 y la permutación (que ya cuenta el máximo de todos los conjuntos) p < 0.05. Entre
    # los que pasan gana la mayor AUC media; las reglas también compiten (son el conjunto más simple). Si nada pasa,
    # se exportan las reglas igual, pero el informe lo dice: el orden queda sin respaldo estadístico.
    passing = [k for k, v in res.items() if v["auc_p5"] >= AUC_P5_MIN] if p_perm < PERM_P_MAX else []
    best = max(passing, key=lambda k: (res[k]["auc_mean"], k == "reglas")) if passing else None
    chosen = best if best and best != "reglas" else None
    if chosen:
        params = logit_export(X[chosen], y, [n for n in names if SETS[chosen](n)])
        params["set"] = chosen
    else:
        params = rules_fit(rows, y)
        params["set"] = "reglas"
    params.update({"version": ex.EXITO_VERSION, "build_entrenamiento": args.build, "n": int(len(y)),
                   "positivos": int(y.sum()), "etiqueta": "voto del dueño (sí = 1, no = 0, duda fuera)",
                   "validacion": {k: {kk: round(vv, 4) if isinstance(vv, float) else vv for kk, vv in v.items()}
                                  for k, v in res.items()},
                   "permutacion": {"T_obs": round(t_obs, 4), "p": round(p_perm, 4), "perms": args.perms,
                                   "nula_media": round(float(null.mean()), 4),
                                   "nula_p95": round(float(np.quantile(null, 0.95)), 4)},
                   "umbral": {"auc_p5": AUC_P5_MIN, "perm_p": PERM_P_MAX},
                   "generado": time.strftime("%Y-%m-%d %H:%M")})
    if args.params_out:
        Path(args.params_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.params_out).write_text(json.dumps(params, ensure_ascii=False, indent=2, default=float),
                                         encoding="utf-8")

    # tablas de tasas
    cat_tab = rate_table(rows, y, lambda r: ex.category_group(r.get("category_primary")))
    edges = rules_fit(rows, y)["sell_edges"]
    sell_tab = rate_table(rows, y, lambda r: ["< %.1f" % edges[0], "%.1f–%.1f" % tuple(edges), "≥ %.1f" % edges[1]][
        ex.sell_band(r.get("sellability_score"), edges)])
    kind_tab = rate_table(rows, y, lambda r: r.get("type_kind") or "sin_medir")
    lvl_tab = rate_table(rows, y, lambda r: ex.saturation_level(r.get("gate_passed"), r.get("sat_view_m"),
                                                                 r.get("brand_suppliers")))
    cost_tab = rate_table(rows, y, lambda r: ex.cost_band(r.get("cost")) or "sin_costo")
    conc_tab = rate_table(rows, y, lambda r: r.get("concept_level") or "sin_determinar")
    yk = y[keep]
    cat_tab_k = rate_table([rows[i] for i in keep], yk, lambda r: ex.category_group(r.get("category_primary")))
    yb_rows = [rows_by_pid[p] for p in pids if p in buyer]
    cat_tab_b = rate_table(yb_rows, np.array([buyer[p] for p in pids if p in buyer]),
                           lambda r: ex.category_group(r.get("category_primary")))

    metrics = {"build": args.build, "n": len(pids), "positivos": int(y.sum()), "votos": {str(k): v for k, v in
               counts.items()}, "validacion": res, "sin_dueno_bueno": res_k, "permutacion": params["permutacion"],
               "comprador": {"n": len(both), "acuerdo_con_dueno": agree, "auc_oof_vs_comprador": sec,
                             "tasa_si": float(yb.mean())},
               "pasan": passing, "elegido": params["set"], "timing_s": round(time.monotonic() - t0, 1)}
    (out_dir / "metricas.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2, default=float),
                                           encoding="utf-8")
    with open(out_dir / "oof.csv", "w", encoding="utf-8") as fh:
        fh.write("product_id,cluster_id,grupo,voto_dueno,voto_comprador," + ",".join(res) + "\n")
        for i, p in enumerate(pids):
            fh.write(f"{p},{rows[i]['cluster_id']},{grupo[i]},{y[i]},{buyer.get(p, '')},"
                     + ",".join(f"{oofs[k][i]:.4f}" for k in res) + "\n")

    L = ["# Orden «éxito» `exito-v0`: validación con los votos del dueño", "",
         f"- Generado por `scripts/analysis/exito_modelo.py` el {time.strftime('%Y-%m-%d %H:%M')} (hora local); "
         f"build de rasgos `{args.build}`.",
         f"- Etiqueta: voto del dueño, sí = 1 y no = 0 (duda fuera): **{len(pids)} productos, {int(y.sum())} sí** "
         f"({y.mean():.1%}).",
         f"- Votos leídos: {dict(sorted((str(k), v) for k, v in counts.items()))}.", "",
         "## 1. Validación cruzada (5 pliegues estratificados × %d repeticiones)" % args.reps, "",
         "| conjunto | dim. | AUC media | sd | p5 | p95 | Brier | Brier base | AUC frente al comprador |",
         "|---|---|---|---|---|---|---|---|---|"]
    for k, v in res.items():
        s = sec.get(k)
        L.append(f"| {k} | {v['dim']} | {v['auc_mean']:.3f} | {v['auc_sd']:.3f} | {v['auc_p5']:.3f} | "
                 f"{v['auc_p95']:.3f} | {v['brier']:.4f} | {v['brier_base']:.4f} | "
                 f"{'—' if s is None else f'{s:.3f}'} |")
    L += ["", "Regresión logística L2 estandarizada, C ∈ %s elegido por validación interna (3 pliegues) dentro de "
          "cada pliegue. «reglas» = tasa de sí por categoría suavizada (m = %g) × razón de odds por tercil de "
          "vendibilidad × razón de odds por `type_kind`, ajustadas dentro de cada pliegue. AUC por repetición con "
          "las predicciones fuera de pliegue juntas." % (list(CS), SMOOTH_M), "",
          "### Sensibilidad: sin los 24 «buenos del dueño»", "",
          "| conjunto | AUC media | sd | p5 |", "|---|---|---|---|"]
    for k, v in res_k.items():
        L.append(f"| {k} | {v['auc_mean']:.3f} | {v['auc_sd']:.3f} | {v['auc_p5']:.3f} |")
    L += ["", "## 2. Prueba de permutación", "",
          f"{args.perms} barajados de la etiqueta; en cada uno T = la AUC media ({args.perm_reps} repeticiones) "
          f"**máxima** entre los {len(res)} conjuntos. T observado {t_obs:.3f}; nula media {null.mean():.3f}, "
          f"p95 {np.quantile(null, 0.95):.3f}; **p = {p_perm:.4f}**.", "",
          "## 3. Decisión (umbral D-617: AUC p5 ≥ 0.65 y permutación p < 0.05)", "",
          f"Conjuntos que pasan (p5 ≥ 0.65 y permutación p < 0.05): {passing or 'ninguno'}. "
          f"Elegido: **{params['set']}**"
          + (" (modelo logístico)." if chosen else (" (reglas transparentes: la mayor AUC media entre los que pasan)."
             if best else " (reglas transparentes, **sin** respaldo estadístico: nada pasa el umbral).")), "",
          "## 4. Comprador (señal secundaria, no entra en el ajuste)", "",
          f"{len(both)} productos con voto sí/no de los dos; acuerdo simple {agree:.1%}; tasa de sí del comprador "
          f"{yb.mean():.1%}. La AUC de las predicciones del dueño frente a sus votos está en la tabla §1.", "",
          "## 5. Tasas de sí del dueño", "",
          md_rates("Por categoría (todos)", cat_tab), md_rates("Por categoría, sin los «buenos del dueño»", cat_tab_k),
          md_rates("Por categoría, votos del comprador", cat_tab_b),
          md_rates("Por banda de vendibilidad (terciles de la muestra)", sell_tab),
          md_rates("Por `type_kind`", kind_tab), md_rates("Por nivel de saturación", lvl_tab),
          md_rates("Por banda de costo", cost_tab), md_rates("Por nivel de concepto", conc_tab),
          f"Tiempo: {time.monotonic() - t0:.0f} s."]
    (out_dir / "informe.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"elegido: {params['set']}; informe en {out_dir / 'informe.md'} ({time.monotonic() - t0:.0f} s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
