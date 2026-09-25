"""Evidence tables for the pairwise scorer (reads the manifest + mse_dev; writes Markdown + JSON).

    py scripts/pair_scorer_report.py --version ps1 --build cv2.1 \
        --out docs/evidencia/pair-scorer/tablas-ps1.md

Every number of docs/evidencia/2026-09-25-pair-scorer-v2.md comes from this script: the
training manifest (``docs/evidencia/pair-scorer/manifest-<version>.json``, written by
``train_pair_scorer``) and SQL over ``pair_scores`` / ``pair_decisions`` / ``candidate_pairs`` /
``clusters_v2`` / ``cluster_membership_v2`` / ``products`` (read-only).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.services.pair_scorer.calibrate import shift_prior  # noqa: E402

OUT: list[str] = []
DATA: dict = {}


def w(line: str = "") -> None:
    OUT.append(line)


def q(sql: str, params=None) -> list[tuple]:
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def fmt(x, nd: int = 3) -> str:
    if x is None:
        return "—"
    if isinstance(x, (bool, np.bool_)):
        return "sí" if x else "no"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    if isinstance(x, (float, np.floating)):
        if np.isnan(x):
            return "—"
        return f"{float(x):,.{nd}f}"
    return str(x)


def table(headers: list[str], rows: list[list], nd: int = 3) -> None:
    w("| " + " | ".join(headers) + " |")
    w("|" + "|".join("---" for _ in headers) + "|")
    for r in rows:
        w("| " + " | ".join(fmt(c, nd) for c in r) + " |")
    w()


def pm(block: dict, key: str, nd: int = 4) -> str:
    b = block.get(key) or {}
    m, s = b.get("mean"), b.get("sd")
    if m is None:
        return "—"
    return f"{m:.{nd}f} ± {s:.{nd}f}" if s is not None else f"{m:.{nd}f}"


# =============================================================================
def section_training(man: dict) -> None:
    lab = man["labels"]
    w("## 1. Etiquetas por procedencia")
    w()
    w(f"Pares candidatos: {fmt(lab['candidate_pairs'])} ({fmt(lab['cross_supplier_pairs'])} entre proveedores). "
      f"Etiquetas usadas: **{fmt(lab['n_labels'])}** = {fmt(lab['n_pos'])} positivas + {fmt(lab['n_neg'])} negativas.")
    w()
    rows = []
    desc = {
        "pos_phash": "(a) pHash ≤ 2 entre proveedores, sin fotos genéricas ni de fondo plano",
        "pos_title": "(b) `title_core` idéntico entre proveedores y visual ≥ 0.70",
        "pos_judge": "(c) juez qwen3:8b SAME/VARIANT, confianza ≥ 0.7 (pj-v1/pjl-v1/pj-v2)",
        "pos_human": "(d) humano SAME/VARIANT",
        "neg_same_cat": "(a) mismo proveedor, `title_core` distinto, categorías Dropi disjuntas",
        "neg_clear": "(b) entre proveedores, visual < 0.60 y MiniLM < 0.50 (tope = nº de positivas)",
        "neg_judge": "(c) juez pj-v2 DIFFERENT_MODEL, confianza ≥ 0.8, conflicto concreto",
        "neg_human": "(d) humano DIFFERENT",
    }
    prim = lab.get("by_primary_source", {})
    for s in ("pos_phash", "pos_title", "pos_judge", "pos_human", "neg_same_cat", "neg_clear", "neg_judge", "neg_human"):
        rows.append([s, desc[s], lab["by_source_any"].get(s, 0), prim.get(s, 0)])
    table(["fuente", "definición", "filas con esta fuente", "filas con fuente principal"], rows)
    w("Combinaciones de fuentes (una fila puede tener varias):")
    w()
    table(["combinación", "filas"], sorted(([k, v] for k, v in lab["by_sources_combo"].items()), key=lambda r: -r[1]))
    w("Embudo de cada fuente:")
    w()
    rows = [
        ["pHash ≤ 2 (free_positive_pairs)", lab.get("phash_pairs_total"), "no están en candidate_pairs", lab.get("phash_pairs_not_in_candidates")],
        ["`title_core` igual entre proveedores", lab.get("title_core_cross_pairs"), "sin visual (no etiquetables)", lab.get("title_core_cross_without_visual")],
        ["pares del mismo proveedor", lab.get("same_supplier_pairs"), "con `title_core` distinto", lab.get("same_supplier_diff_title_core")],
        ["… y categorías disjuntas", lab.get("same_cat_disjoint"), "excluidos por misma foto (pHash ≤ 4 o visual ≥ 0.97)", lab.get("same_cat_excluded_same_photo")],
        ["… tras excluir misma foto", lab.get("same_cat_pool"), f"usados con tope {man['labels']['config']['same_cat_cap_per_supplier']}/proveedor", lab.get("same_cat_used")],
        ["negativos claros disponibles", lab.get("clear_negative_pool"), "usados (tope)", lab.get("clear_negative_used")],
        ["pares con veredicto del juez de confianza", lab.get("judge_pairs_with_verdict"), "conflictos positivo/negativo descartados", lab.get("conflicts_dropped")],
    ]
    table(["paso", "pares", "paso", "pares"], rows)
    w(f"Veredictos del juez por destino: `{json.dumps(lab.get('judge_label_counts', {}), ensure_ascii=False)}`. "
      f"Proveedores más representados en los negativos (a) antes del tope: "
      f"`{json.dumps(lab.get('same_cat_top_suppliers_before_cap', {}))}`; proveedores tras el tope: {fmt(lab.get('same_cat_suppliers'))}. "
      f"Conflictos: `{json.dumps(lab.get('conflict_combos', {}))}`.")
    w()

    dg = man.get("diagnostics")
    if dg:
        w("Sesgos de cada fuente (proporción de filas):")
        w()
        rows = [[s_name, v["n"], v["has_visual"], v["same_dominio_known"], v["volume_ratio_known"], v["volume_ratio_eq1"],
                 v["weight_ratio_eq1"], v["price_ratio_eq1"]] for s_name, v in dg["by_source"].items()]
        cp = dg["cross_supplier_pairs"]
        rows.append(["(todos los pares entre proveedores)", lab["cross_supplier_pairs"], cp["has_visual"],
                     cp["same_dominio_known"], cp["volume_ratio_known"], None, None, None])
        table(["fuente", "n", "con foto", "concepto en ambos", "volumen conocido", "volumen igual", "peso igual",
               "precio igual"], rows)
        r = dg["same_supplier_rank_visual"]
        w(f"Rango visual de los {r['n']:,} pares del mismo proveedor: guardado en `candidate_pairs` (lista propia del "
          f"proveedor, k = 10) presente en {r['stored_present']:.3f}, media {r['stored_mean']:.2f}, máximo "
          f"{r['stored_max']:.0f}; recalculado entre otros proveedores (k = 50) presente en {r['recomputed_present']:.3f}, "
          f"media {r['recomputed_mean']:.2f}, máximo {r['recomputed_max']:.0f}; media de los pares entre proveedores "
          f"{r['cross_supplier_mean']:.2f}.")
        w()
    w("## 2. Folds (GroupKFold por componente conexa del grafo de pares etiquetados)")
    w()
    f = man["folds"]
    w(f"Productos en las etiquetas: {fmt(f['products'])}; **productos que aparecen en más de un fold: "
      f"{fmt(f['products_in_several_folds'])}**.")
    w()
    comp = man["fold_composition"]
    srcs = sorted({k for r in comp for k in r if k.startswith("src_")})
    table(["fold", "filas", "positivas", "negativas"] + [s[4:] for s in srcs],
          [[r["fold"], r["n"], r["pos"], r["neg"]] + [r.get(s, 0) for s in srcs] for r in comp])

    w("## 3. Validación cruzada (media ± sd sobre 5 folds; solo filas reales, nunca las copias aumentadas)")
    w()
    names = {
        "main": "**ps1** (enmascarado balanceado + copias sin foto + monotonía)",
        "no_mask": "sin enmascarar",
        "naive_mask": "enmascarado ingenuo (solo positivas)",
        "no_visual_dropout": "sin copias sin foto",
        "with_same_dominio": "con `same_dominio`",
        "raw_same_supplier_ranks": "rangos crudos del mismo proveedor",
        "no_monotone": "sin restricciones de monotonía",
        "no_judge_labels": "sin etiquetas del juez",
    }
    rows = []
    for name, b in man["cv"].items():
        s = b["summary"]
        rows.append([names.get(name, name), b["n_rows"], b["n_augmented"], pm(s, "roc_auc"), pm(s, "roc_auc_hard"),
                     pm(s, "pr_auc"), pm(s, "pr_auc_hard"), pm(s, "roc_auc_visual"), pm(s, "roc_auc_no_visual"),
                     pm(s, "brier"), pm(s, "ece"), b.get("judge_labels_oof_auc")])
    table(["variante", "filas", "copias", "ROC-AUC", "ROC-AUC duros", "PR-AUC", "PR-AUC duros", "AUC con foto",
           "AUC sin foto", "Brier", "ECE", "AUC OOF etiquetas del juez"], rows)
    w("«Duros» = sin los negativos claros (b), que son separables por construcción. Brier y ECE sobre "
      "probabilidades calibradas por validación cruzada (isotónica ajustada en los otros 4 folds), con la "
      "mezcla de clases de las etiquetas (π_L).")
    w()
    s = man["cv"]["main"]["summary"]
    table(["métrica (ps1)", "media ± sd"], [
        ["precisión @ recall 0.90", pm(s, "precision_at_recall_90")],
        ["FPR @ recall 0.90", pm(s, "fpr_at_recall_90")],
        ["precisión @ recall 0.95", pm(s, "precision_at_recall_95")],
        ["FPR @ recall 0.95", pm(s, "fpr_at_recall_95")],
        ["precisión @ recall 0.90 (duros)", pm(s, "precision_at_recall_90_hard")],
        ["FPR @ recall 0.90 (duros)", pm(s, "fpr_at_recall_90_hard")],
        ["precisión @ recall 0.95 (duros)", pm(s, "precision_at_recall_95_hard")],
        ["FPR @ recall 0.95 (duros)", pm(s, "fpr_at_recall_95_hard")],
    ])
    w("La precisión depende de la mezcla de clases de las etiquetas (30 % positivas); el FPR no.")
    w()
    mi = man["cv"]["main"]["mask_info"]
    w(f"Enmascarado de ps1: patrón (ninguno / título / pHash / ambos) en positivas "
      f"`{json.dumps({k: round(v, 3) for k, v in mi.get('pattern_share_pos', {}).items()})}` y en negativas "
      f"`{json.dumps({k: round(v, 3) for k, v in mi.get('pattern_share_neg', {}).items()})}` (se igualan dentro de cada "
      f"estrato con/sin foto); filas con título enmascarado {fmt(mi.get('title_rows_masked'))}, con pHash "
      f"enmascarado {fmt(mi.get('phash_rows_masked'))}.")
    w()

    c = man["calibration"]
    w("## 4. Calibración")
    w()
    w(f"π_L (positivas en las etiquetas) = {c['pi_labelled']:.4f}. Brier OOF {c['brier_oof']:.4f}, ECE OOF {c['ece_oof']:.4f} "
      f"(isotónica con validación cruzada). Nudos de la isotónica final: {c['isotonic_knots']}.")
    w()
    w("### 4.1 Tabla de fiabilidad (OOF, escala π_L)")
    w()
    for title, rel in (("todas", c["reliability_oof"]), ("con foto", c["reliability_oof_by_visual"]["visual"]),
                       ("sin foto", c["reliability_oof_by_visual"]["no_visual"])):
        w(f"**{title}**")
        w()
        table(["tramo de p", "n", "p media", "tasa de positivas", "|dif.|"],
              [[r["bin"], r["n"], r["p_mean"], r["pos_rate"], r["gap"]] for r in rel])
    rs = c.get("reliability_oof_stratum_prior") or {}
    for key, title in (("visual", "con foto"), ("no_visual", "sin foto")):
        blk = rs.get(key)
        if not blk:
            continue
        w(f"**{title}, llevado al prior de las etiquetas de su estrato (π = {blk['pi_stratum']:.4f}; ECE {blk['ece']:.4f})**")
        w()
        table(["tramo de p", "n", "p media", "tasa de positivas", "|dif.|"],
              [[r["bin"], r["n"], r["p_mean"], r["pos_rate"], r["gap"]] for r in blk["table"]])
    w("### 4.2 Prior de la población puntuada (pares candidatos entre proveedores)")
    w()
    rows = []
    for k, v in c["pi_target"].items():
        rows.append([k, v["n_pairs"], v.get("em"), v.get("mpe"), v.get("rules_anchor"), v.get("rules_accept_pairs"),
                     v.get("pi"), v.get("method")])
    table(["estrato", "pares", "EM (Saerens)", "MPE (cola alta)", "ancla de reglas", "pares ACCEPT por reglas",
           "π_T usado", "método"], rows, nd=5)

    b = man["bands"]
    w("## 5. Bandas (escala π_T) evaluadas fuera de fold")
    w()
    w(f"ACCEPT si p ≥ **{b['accept_at']:.4f}** (arranca en 0.90 y sube hasta FPR ≤ {b['max_fpr']} en negativos duros: "
      f"FPR duros {b['accept_eval']['fpr_hard']:.4f}, FPR todos {b['accept_eval']['fpr_all']:.4f}, recall "
      f"{b['accept_eval']['recall']:.4f}). REJECT nominal si p < **{b['reject_below']}**; REJECT por FNR si p < "
      f"**{b['reject_below_fnr']:.5f}** (el mayor umbral que deja ≤ {b['max_fnr']:.0%} de las positivas debajo).")
    w()
    for key, title in (("eval", f"rechazo nominal p < {b['reject_below']}"),
                       ("eval_reject_fnr", f"rechazo por FNR p < {b['reject_below_fnr']:.5f}")):
        e = b[key]
        w(f"**{title}** — recall en ACCEPT {e['recall_accept']:.4f}; FNR (positivas en REJECT) {e['fnr_reject']:.4f}; "
          f"FPR en ACCEPT {e['fpr_accept']:.4f} (duros {e['fpr_accept_hard']:.4f}); negativas en REJECT {e['tnr_reject']:.4f}.")
        w()
        table(["fuente", "n", "ACCEPT", "GRAY", "REJECT"],
              [[s, v["n"], v["ACCEPT"], v["GRAY"], v["REJECT"]] for s, v in e["by_source"].items()])
    w("Cuantiles de p (π_T, fuera de fold) por fuente principal:")
    w()
    table(["fuente", "n", "q05", "q10", "q25", "q50", "q75", "q90"],
          [[s, v["n"], v["q05"], v["q10"], v["q25"], v["q50"], v["q75"], v["q90"]]
           for s, v in b["p_target_quantiles_by_source"].items()], nd=4)

    w("## 6. Importancia de las features (ganancia normalizada)")
    w()
    fi, cvi = man["importance_final_gain"], man["importance_cv_gain"]
    table(["feature", "modelo final", "media de los 5 folds"], [[k, v, cvi.get(k)] for k, v in fi.items()], nd=4)

    jc = man.get("judge_check") or {}
    w("## 7. Control semi-independiente con el juez (pj-v2, qwen3:8b, pares entre proveedores)")
    w()
    w(f"Pares con veredicto pj-v2: {fmt(jc.get('n_pj_v2_cross_pairs'))}.")
    w()
    for key, title in (("no_judge_labels_model", "modelo sin etiquetas del juez (independiente del juez)"),
                       ("final_model_in_sample", "modelo ps1 (vio 123 de estas etiquetas)")):
        blk = jc.get(key)
        if not blk:
            continue
        sv = blk.get("same_vs_different_model", {})
        w(f"**{title}** — SAME/VARIANT frente a DIFFERENT_MODEL: n = {fmt(sv.get('n'))} ({fmt(sv.get('n_same'))} mismos), "
          f"ROC-AUC {fmt(sv.get('roc_auc'))} (con foto {fmt(sv.get('roc_auc_visual'))}, sin foto "
          f"{fmt(sv.get('roc_auc_no_visual'))}), acuerdo con p ≥ 0.5: {fmt(sv.get('agreement_at_0_5'))}.")
        w()
        table(["relación del juez", "n", "p media", "p mediana", "p ≥ 0.5"],
              [[r, v["n"], v["mean_p"], v["median_p"], v["p_ge_0_5"]] for r, v in blk["by_relation"].items()], nd=4)
    oj = jc.get("main_oof_on_judge_labels")
    if oj:
        w(f"ps1 fuera de fold sobre las {oj['n']} filas con etiqueta del juez ({oj['n_pos']} positivas): ROC-AUC "
          f"{fmt(oj['roc_auc'])}; p media {fmt(oj['mean_p_pos'], 4)} en positivas y {fmt(oj['mean_p_neg'], 4)} en negativas.")
        w()


# =============================================================================
def load_scores(version: str, build: str) -> pd.DataFrame:
    rows = q(
        """
        SELECT ps.pid_a, ps.pid_b, ps.p_same, (cp.visual_cos IS NOT NULL), pd.band, pd.band_initial, pd.reason,
               pd.fused, pd.judge_relation, pd.judge_confidence
        FROM pair_scores ps
        JOIN candidate_pairs cp ON cp.pid_a = ps.pid_a AND cp.pid_b = ps.pid_b
        LEFT JOIN pair_decisions pd ON pd.pid_a = ps.pid_a AND pd.pid_b = ps.pid_b AND pd.build_version = %s
        WHERE ps.model_version = %s
        """, [build, version])
    return pd.DataFrame(rows, columns=["pid_a", "pid_b", "p", "has_visual", "band", "band_initial", "reason", "fused",
                                       "judge_relation", "judge_confidence"])


def band_of(p, acc, rej):
    return np.where(p >= acc, "ACCEPT", np.where(p < rej, "REJECT", "GRAY"))


def section_target(man: dict, version: str, build: str) -> None:
    b = man["bands"]
    acc, rej, rej_f = b["accept_at"], b["reject_below"], b["reject_below_fnr"]
    df = load_scores(version, build)
    df["s_nom"] = band_of(df["p"].to_numpy(), acc, rej)
    df["s_fnr"] = band_of(df["p"].to_numpy(), acc, rej_f)
    DATA["n_scored"] = int(len(df))
    w(f"## 8. Pares candidatos entre proveedores: `pair_scores` ({version}) frente a las bandas `BANDS_V1` ({build})")
    w()
    w(f"Pares puntuados: {fmt(len(df))}; con decisión en `{build}`: {fmt(int(df['band'].notna().sum()))}. "
      f"Suma de p = {df['p'].sum():,.1f} (con foto {df.loc[df.has_visual, 'p'].sum():,.1f}, sin foto "
      f"{df.loc[~df.has_visual, 'p'].sum():,.1f}).")
    w()
    for col, title in (("s_nom", f"bandas nominales (ACCEPT ≥ {acc:.2f}, REJECT < {rej})"),
                       ("s_fnr", f"bandas con rechazo por FNR (ACCEPT ≥ {acc:.2f}, REJECT < {rej_f:.5f})")):
        w(f"**{title}** — filas: banda inicial de `{build}` (reglas, antes del juez); columnas: banda del scorer.")
        w()
        ct = pd.crosstab(df["band_initial"], df[col])
        cols = [c for c in ("ACCEPT", "GRAY", "REJECT") if c in ct.columns]
        rows = [[i] + [int(ct.loc[i, c]) for c in cols] + [int(ct.loc[i].sum())] for i in ct.index]
        rows.append(["total"] + [int(ct[c].sum()) for c in cols] + [int(ct.values.sum())])
        table(["BANDS_V1 \\ ps1"] + cols + ["total"], rows)
        DATA[f"crosstab_initial_{col}"] = {i: {c: int(ct.loc[i, c]) for c in cols} for i in ct.index}

    acc_rules = df[df["band_initial"] == "ACCEPT"]
    w("ACCEPT por reglas (banda inicial) según el motivo y la banda de ps1:")
    w()
    table(["motivo", "pares", "ps1 ACCEPT", "ps1 GRAY (nominal)", "ps1 REJECT (p<0.05)", f"ps1 REJECT (p<{rej_f:.4f})",
           "p mediana"],
          [[r, len(g), int((g.s_nom == "ACCEPT").sum()), int((g.s_nom == "GRAY").sum()), int((g.s_nom == "REJECT").sum()),
            int((g.s_fnr == "REJECT").sum()), float(g.p.median())] for r, g in acc_rules.groupby("reason")], nd=4)
    gray = df[df["band"] == "GRAY"].copy()
    w(f"## 9. La zona gris de `{build}` ({fmt(len(gray))} pares GRAY tras el juez) bajo las bandas calibradas")
    w()
    rows = []
    for reason, g in [("todas", gray)] + list(gray.groupby("reason")):
        rows.append([reason, len(g), int((g.s_nom == "ACCEPT").sum()), int((g.s_nom == "REJECT").sum()),
                     int((g.s_nom == "GRAY").sum()), int((g.s_fnr == "REJECT").sum()), int((g.s_fnr == "GRAY").sum()),
                     float(g.p.sum()), float(g.p.median())])
    table(["motivo", "pares GRAY", "→ ACCEPT", "→ REJECT (p<0.05)", "siguen GRAY (nominal)",
           f"→ REJECT (p<{rej_f:.4f})", "siguen GRAY (FNR)", "Σ p (duplicados esperados)", "p mediana"], rows, nd=4)
    DATA["gray"] = {"n": int(len(gray)), "to_accept": int((gray.s_nom == "ACCEPT").sum()),
                    "to_reject_nominal": int((gray.s_nom == "REJECT").sum()),
                    "still_gray_nominal": int((gray.s_nom == "GRAY").sum()),
                    "to_reject_fnr": int((gray.s_fnr == "REJECT").sum()),
                    "still_gray_fnr": int((gray.s_fnr == "GRAY").sum()), "sum_p": float(gray.p.sum()),
                    "sum_p_rejected_nominal": float(gray.loc[gray.s_nom == "REJECT", "p"].sum()),
                    "sum_p_rejected_fnr": float(gray.loc[gray.s_fnr == "REJECT", "p"].sum())}
    w(f"Duplicados esperados que se perderían al rechazar: nominal Σ p = "
      f"{DATA['gray']['sum_p_rejected_nominal']:,.1f}; con el umbral por FNR Σ p = {DATA['gray']['sum_p_rejected_fnr']:,.1f}.")
    w()
    # tamaño de la zona gris antes/después (todos los pares entre proveedores)
    before = int((df["band"] == "GRAY").sum())
    before_init = int((df["band_initial"] == "GRAY").sum())
    after_nom = int((df.s_nom == "GRAY").sum())
    after_fnr = int((df.s_fnr == "GRAY").sum())
    # consumo propuesto: reglas ACCEPT/REJECT se mantienen; el scorer decide solo los GRAY
    comb_nom = int(((df["band"] == "GRAY") & (df.s_nom == "GRAY")).sum())
    comb_fnr = int(((df["band"] == "GRAY") & (df.s_fnr == "GRAY")).sum())
    table(["zona gris", "pares"], [
        [f"BANDS_V1 inicial (sin juez, `{build}` band_initial)", before_init],
        [f"`{build}` tras el juez", before],
        ["ps1 solo, bandas nominales (todos los pares)", after_nom],
        ["ps1 solo, rechazo por FNR (todos los pares)", after_fnr],
        ["propuesta: reglas + ps1 solo sobre los GRAY, nominal", comb_nom],
        ["propuesta: reglas + ps1 solo sobre los GRAY, rechazo por FNR", comb_fnr],
    ])
    DATA["gray_zone_size"] = {"bands_v1_initial": before_init, "after_judge": before, "ps1_nominal": after_nom,
                              "ps1_fnr": after_fnr, "rules_plus_ps1_nominal": comb_nom, "rules_plus_ps1_fnr": comb_fnr}

    # sensibilidad al prior
    pi_t = man["calibration"]["pi_target"]
    pi_l = man["calibration"]["pi_labelled"]
    hv = gray.has_visual.to_numpy()
    pi_row = np.where(hv, pi_t["visual"]["pi"], pi_t["no_visual"]["pi"])
    p_l = shift_prior(gray.p.to_numpy(), pi_row, pi_l)
    rows = []
    sens = {}
    for scale in (0.5, 1.0, 2.0):
        pn = shift_prior(p_l, pi_l, np.clip(pi_row * scale, 1e-6, 1 - 1e-6))
        rows.append([f"π_T × {scale}", int((pn >= acc).sum()), int((pn < rej).sum()), int((pn < rej_f).sum()),
                     float(pn.sum())])
        sens[str(scale)] = rows[-1][1:]
    for name in ("em", "mpe"):
        alt = np.where(hv, pi_t["visual"].get(name) or 1e-6, pi_t["no_visual"].get(name) or 1e-6)
        pn = shift_prior(p_l, pi_l, np.clip(alt, 1e-6, 1 - 1e-6))
        rows.append([f"π_T = {name}", int((pn >= acc).sum()), int((pn < rej).sum()), int((pn < rej_f).sum()),
                     float(pn.sum())])
        sens[name] = rows[-1][1:]
    DATA["prior_sensitivity_gray"] = sens
    w("Sensibilidad al prior (mismos umbrales, pares GRAY de la tabla anterior):")
    w()
    table(["prior", "→ ACCEPT", "→ REJECT (p<0.05)", f"→ REJECT (p<{rej_f:.4f})", "Σ p"], rows, nd=1)

    # juez en cv2.1
    jd = df[df.judge_relation.notna()]
    if len(jd):
        w(f"Pares con veredicto del juez en `{build}` ({len(jd)}): p de ps1 por relación.")
        w()
        table(["relación", "n", "p media", "p mediana", "ps1 ACCEPT", "ps1 REJECT (p<0.05)", f"ps1 REJECT (p<{rej_f:.4f})"],
              [[r, len(g), g.p.mean(), g.p.median(), int((g.s_nom == "ACCEPT").sum()), int((g.s_nom == "REJECT").sum()),
                int((g.s_fnr == "REJECT").sum())] for r, g in jd.groupby("judge_relation")], nd=4)
    section_examples(df, gray, acc, rej_f, build)
    section_clusters(df, gray, acc, rej, rej_f, build)


def _titles(pids) -> dict:
    rows = q("SELECT product_id, supplier_id, COALESCE(title_clean, title), sale_price FROM products "
             "WHERE product_id = ANY(%s)", [[int(x) for x in pids]])
    return {r[0]: (r[1], r[2], r[3]) for r in rows}


def section_examples(df, gray, acc, rej_f, build) -> None:
    w("## 10. Ejemplos (muestra reproducible: orden por md5 del par)")
    w()
    import hashlib

    def pick(sub, n=10):
        if not len(sub):
            return sub
        key = sub.apply(lambda r: hashlib.md5(f"{r.pid_a}-{r.pid_b}-ps".encode()).hexdigest(), axis=1)
        return sub.assign(_k=key).sort_values("_k").head(n)

    groups = [
        (f"GRAY de `{build}` → ACCEPT (p ≥ {acc:.2f})", pick(gray[gray.s_nom == "ACCEPT"])),
        (f"GRAY de `{build}` → REJECT también con el umbral estricto (p < {rej_f:.4f}), los de mayor `fused`",
         gray[gray.s_fnr == "REJECT"].sort_values("fused", ascending=False).head(10)),
        ("ACCEPT por reglas (banda inicial) que ps1 deja en REJECT nominal (p < 0.05)",
         pick(df[(df.band_initial == "ACCEPT") & (df.s_nom == "REJECT")])),
    ]
    for title, sub in groups:
        w(f"**{title}**")
        w()
        if not len(sub):
            w("(ninguno)")
            w()
            continue
        pids = set(sub.pid_a) | set(sub.pid_b)
        t = _titles(pids)
        keys = [(int(a), int(b)) for a, b in zip(sub.pid_a, sub.pid_b)]
        sg = {}
        for a, b in keys:
            r = q("SELECT visual_cos, title_cos_minilm, title_cos_bge, phash_min_hamming, price_ratio FROM candidate_pairs "
                  "WHERE pid_a = %s AND pid_b = %s", [a, b])
            sg[(a, b)] = r[0] if r else (None,) * 5
        rows = []
        for (a, b), (_, r) in zip(keys, sub.iterrows()):
            ta, tb = t.get(a, (None, "", None)), t.get(b, (None, "", None))
            v, tm, tbg, ph, pr = sg[(a, b)]
            rows.append([f"{a} ({ta[0]})", str(ta[1])[:42], f"{b} ({tb[0]})", str(tb[1])[:42], v, tm, tbg,
                         None if ph is None else int(ph), pr, r.reason, float(r.p)])
        table(["pid A (prov.)", "título A", "pid B (prov.)", "título B", "visual", "MiniLM", "bge", "pHash", "precio",
               f"motivo {build}", "p ps1"], rows, nd=3)


def section_clusters(df, gray, acc, rej, rej_f, build) -> None:
    w(f"## 11. Clústeres candidatos a ganador (PRODUCT de `{build}` con ≤ 2 proveedores)")
    w()
    mem = pd.DataFrame(q(
        """
        SELECT m.product_id, m.cluster_id, c.n_suppliers, p.supplier_id
        FROM cluster_membership_v2 m
        JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
        JOIN products p ON p.product_id = m.product_id
        WHERE m.build_version = %s AND m.level = 'PRODUCT' AND c.level = 'PRODUCT'
        """, [build]), columns=["pid", "cluster", "n_suppliers", "supplier"])
    cl_of = dict(zip(mem.pid, mem.cluster))
    nsup = mem.groupby("cluster")["n_suppliers"].first()
    sups = mem.groupby("cluster")["supplier"].apply(lambda s: frozenset(int(x) for x in s if x is not None))
    cand = set(nsup.index[nsup <= 2])
    sup_of = dict(zip(mem.pid, mem.supplier))
    # pending = GRAY cross-supplier pairs with one end in the candidate cluster and a new supplier at the other end
    recs = []
    for a, b, p, sn, sf in zip(gray.pid_a, gray.pid_b, gray.p, gray.s_nom, gray.s_fnr):
        for x, y in ((a, b), (b, a)):
            c = cl_of.get(int(x))
            if c is None or c not in cand:
                continue
            sy = sup_of.get(int(y))
            if sy is None or int(sy) in sups[c] or cl_of.get(int(y)) == c:
                continue
            recs.append((c, int(sy), float(p), sn, sf))
    pend = pd.DataFrame(recs, columns=["cluster", "new_supplier", "p", "s_nom", "s_fnr"])
    n_cand = len(cand)
    with_pending = pend.cluster.nunique() if len(pend) else 0
    g = pend.groupby("cluster")
    e_naive = g.p.sum()
    e_dedup = pend.groupby(["cluster", "new_supplier"]).p.apply(lambda s: 1.0 - np.prod(1.0 - s.to_numpy())).groupby(level=0).sum()
    p_none = g.p.apply(lambda s: float(np.prod(1.0 - s.to_numpy())))
    touched_acc = set(pend.loc[pend.s_nom == "ACCEPT", "cluster"])
    all_rej_nom = set(g.s_nom.apply(lambda s: bool((s == "REJECT").all())).pipe(lambda x: x[x].index))
    all_rej_fnr = set(g.s_fnr.apply(lambda s: bool((s == "REJECT").all())).pipe(lambda x: x[x].index))
    ns = nsup.reindex(list(e_dedup.index))
    exp_total = ns.to_numpy() + e_dedup.to_numpy()
    rows = [
        ["clústeres PRODUCT con ≤ 2 proveedores", n_cand],
        ["… con pares GRAY pendientes que añadirían un proveedor", with_pending],
        ["pares pendientes (clúster, par)", len(pend)],
        [f"clústeres con ≥ 1 par pendiente que ps1 acepta (p ≥ {acc:.2f})", len(touched_acc)],
        ["clústeres con TODOS sus pendientes en REJECT nominal (p < 0.05)", len(all_rej_nom)],
        [f"clústeres con TODOS sus pendientes en REJECT por FNR (p < {rej_f:.4f})", len(all_rej_fnr)],
        ["Σ p sobre pendientes (proveedores extra esperados, ingenuo)", float(e_naive.sum())],
        ["Σ por proveedor nuevo de 1 − Π(1 − p) (sin contar dos veces un proveedor)", float(e_dedup.sum())],
        ["clústeres con E[extra] ≥ 0.5 (dedup)", int((e_dedup >= 0.5).sum())],
        ["clústeres con E[extra] ≥ 1 (dedup)", int((e_dedup >= 1.0).sum())],
        ["clústeres con n_proveedores + E[extra] ≥ 3", int((exp_total >= 3).sum())],
        ["clústeres con P(ningún proveedor extra) ≥ 0.9 (independencia)", int((p_none >= 0.9).sum())],
        ["clústeres con P(ningún proveedor extra) < 0.5", int((p_none < 0.5).sum())],
    ]
    table(["concepto", "valor"], rows, nd=1)
    DATA["clusters"] = {r[0]: r[1] for r in rows}
    if len(e_dedup):
        qs = np.quantile(e_dedup.to_numpy(), [0.5, 0.75, 0.9, 0.99])
        w(f"E[proveedores extra] (dedup) en los {with_pending:,} clústeres con pendientes: mediana {qs[0]:.3f}, "
          f"p75 {qs[1]:.3f}, p90 {qs[2]:.3f}, p99 {qs[3]:.3f}, máximo {e_dedup.max():.2f}. Los "
          f"{n_cand - with_pending:,} clústeres sin pendientes tienen E = 0.")
        w()
        hist = pd.cut(e_dedup, [-0.001, 0.01, 0.05, 0.1, 0.25, 0.5, 1, 2, 1e9],
                      labels=["[0, 0.01]", "(0.01, 0.05]", "(0.05, 0.1]", "(0.1, 0.25]", "(0.25, 0.5]", "(0.5, 1]",
                              "(1, 2]", "> 2"]).value_counts().sort_index()
        table(["E[extra] (dedup)", "clústeres"], [[k, int(v)] for k, v in hist.items()])
        DATA["clusters_e_hist"] = {str(k): int(v) for k, v in hist.items()}
        by_n = pd.DataFrame({"n": ns.to_numpy(), "e": e_dedup.to_numpy(), "pn": p_none.reindex(e_dedup.index).to_numpy()})
        table(["proveedores del clúster", "clústeres con pendientes", "Σ E[extra]", "E media", "P(ninguno) media"],
              [[int(k), len(v), v.e.sum(), v.e.mean(), v.pn.mean()] for k, v in by_n.groupby("n")], nd=3)
    out = pd.DataFrame({"cluster_id": e_dedup.index, "n_suppliers": ns.to_numpy(), "e_extra_naive": e_naive.reindex(e_dedup.index).to_numpy(),
                        "e_extra_dedup": e_dedup.to_numpy(), "p_no_extra": p_none.reindex(e_dedup.index).to_numpy(),
                        "n_pending_pairs": g.size().reindex(e_dedup.index).to_numpy()})
    DATA["_cluster_frame"] = out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--version", default="ps1")
    ap.add_argument("--build", default="cv2.1")
    ap.add_argument("--manifest", default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    man_path = Path(args.manifest or ROOT / "docs" / "evidencia" / "pair-scorer" / f"manifest-{args.version}.json")
    man = json.loads(man_path.read_text(encoding="utf-8"))
    w(f"# Tablas — scorer por pares `{args.version}` (features `{man['features_version']}`)")
    w()
    w(f"Generado por `py scripts/pair_scorer_report.py --version {args.version} --build {args.build}` a partir de "
      f"`{man_path.relative_to(ROOT).as_posix()}` (entrenado {man['created_at']}) y de SQL sobre `pair_scores`, "
      f"`pair_decisions`, `candidate_pairs`, `clusters_v2`, `cluster_membership_v2` y `products`. Nada escrito a mano.")
    w()
    section_training(man)
    section_target(man, args.version, args.build)
    out = Path(args.out or ROOT / "docs" / "evidencia" / "pair-scorer" / f"tablas-{args.version}.md")
    out.write_text("\n".join(OUT) + "\n", encoding="utf-8")
    frame = DATA.pop("_cluster_frame", None)
    if frame is not None:  # per-cluster expected extra suppliers (gitignored artefact folder)
        cdir = ROOT / "models" / "pair_scorer" / args.version
        cdir.mkdir(parents=True, exist_ok=True)
        frame.to_csv(cdir / f"clusters-e-extra-{args.build}.csv", index=False)
    out.with_name(f"analisis-{args.version}.json").write_text(json.dumps(DATA, indent=1, ensure_ascii=False, default=float),
                                                              encoding="utf-8")
    print(f"escrito {out}")


if __name__ == "__main__":
    main()
