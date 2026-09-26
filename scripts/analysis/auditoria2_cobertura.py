"""Auditoría 2 · sensibilidad de P(S ≤ 2) a la cobertura π del scrape (agente-arquitectura).

    py scripts/analysis/auditoria2_cobertura.py

Solo lectura. Escribe ``docs/evidencia/auditoria-pipeline-2/cobertura-pi.md`` y ``.json``.

``cv2.5`` se puntuó con π = 1 («saturación dentro de la foto»), pero la foto tiene ≈ 107k de ≈ 239k listados
(π ≈ 0.45, H-214) y una pasada `deep` repite ≈ 20 % (H-217). Aquí, con las mismas funciones de
``services/winners_v2/stats.py`` (sin reimplementar el modelo):

1. se reajusta el prior empírico-Bayes (``fit_prior``, MLE con π) sobre los ``k`` observados de los clústeres
   PRODUCT del estrato visual de ``cv2.5``, con ρ y λ del build, para π ∈ {1, 0.8, 0.6, 0.45, 0.3};
2. P(S ≤ 2 | K̃ = 1) y P(S ≤ 2 | K̃ = 2) con cada prior;
3. una aproximación del número de candidatos: para cada clúster con k ≤ 2, K̃ = k con probabilidad 1 − δ y
   K̃ = k + 1 con probabilidad δ, donde δ = min(1, E[S] − k) del ``breakdown`` guardado (resume sus unidades
   pendientes); FDR bayesiana α = 0.10 con tope 2α, como ``score_winners_v2``. Es una aproximación (no reproduce
   exactamente la mezcla por unidades); con π = 1 se compara con los 51,298 candidatos escritos;
4. cobertura por proveedor: listados activos que tenemos / ``suppliers.products_count`` (enriquecimiento de
   DropTools, fecha en ``enriched_at``) y cobertura de muestra de Chao–Jost sobre los ``k``.
"""

from __future__ import annotations

import json
import sys
from collections import Counter

import numpy as np

from auditoria2_common import BUILD, Report, q  # noqa: E402

from saturation_engine.services.winners_v2 import stats  # noqa: E402

RHO, LAM = 0.88, 0.029883  # breakdown.params de cv2.5 (rho_visual, lam)


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--pis", default="1.0,0.8,0.6,0.45,0.3", help="valores de π separados por comas")
    ap.add_argument("--name", default="cobertura-pi", help="nombre de la salida en docs/evidencia/auditoria-pipeline-2/")
    args = ap.parse_args()
    pis = [float(x) for x in args.pis.split(",")]
    rep = Report(args.name, "Auditoría 2 · P(S ≤ 2) frente a la cobertura π del scrape",
                 f"py scripts/analysis/auditoria2_cobertura.py --pis {args.pis} --name {args.name}")
    D = rep.data
    ks = [int(k) for (k,) in q(
        f"""SELECT c.n_suppliers FROM clusters_v2 c
            WHERE c.build_version = '{BUILD}' AND c.level = 'PRODUCT' AND c.n_suppliers >= 1
              AND EXISTS (SELECT 1 FROM cluster_membership_v2 m JOIN product_embeddings e ON e.product_id = m.product_id
                          WHERE m.cluster_id = c.cluster_id AND m.level = 'PRODUCT' AND m.build_version = '{BUILD}')""")]
    D["n_clusters_visual_stratum"] = len(ks)
    D["k_hist"] = dict(sorted(Counter(min(k, 10) for k in ks).items()))
    rows = q(
        f"""SELECT w.cluster_id, c.n_suppliers, w.p_low_saturation, w.is_candidate, w.rank_v2,
                   (w.breakdown->>'rho')::float, (w.breakdown->>'lam')::float,
                   (w.breakdown->'pending'->>'pending_units')::int, w.breakdown->'pending'->'units'
            FROM winners_v2 w JOIN clusters_v2 c USING (cluster_id)
            WHERE w.build_version = '{BUILD}' AND (w.breakdown->>'eligible')::boolean""")
    D["n_eligible"] = int(len(rows))
    D["n_candidates_written"] = int(sum(1 for r in rows if r[3]))
    D["n_eligible_units_truncated"] = int(sum(1 for r in rows if (r[7] or 0) > 10))
    D["n_candidates_units_truncated"] = int(sum(1 for r in rows if r[3] and (r[7] or 0) > 10))

    def recompute(pi: float, prior) -> np.ndarray:
        out = np.empty(len(rows))
        for i, (_cid, k, _pl, _c, _r2, rho, lam, _nu, units) in enumerate(rows):
            if isinstance(units, str):
                units = json.loads(units)
            units = units or []
            pq = [float(u["q"]) for u in units]
            ps = [int(u["new_suppliers"]) for u in units]
            post = stats.posterior_s(int(k), prior, float(rho), float(lam), pi, pending_q=pq, pending_size=ps)
            out[i] = stats.p_low_saturation(post)
        return out

    tab, res = [], {}
    stored = np.array([float(r[2]) for r in rows])
    complete = np.array([(r[7] or 0) <= 10 for r in rows])
    top100 = np.array([r[4] is not None and r[4] <= 100 for r in rows])
    for pi in pis:
        pr = stats.fit_prior(ks, rho=RHO, lam=LAM, pi=pi)
        p1 = stats.p_low_saturation(stats.posterior_s(1, pr, RHO, LAM, pi))
        p2 = stats.p_low_saturation(stats.posterior_s(2, pr, RHO, LAM, pi))
        p_new = recompute(pi, pr)
        sel = stats.bayes_fdr_select(p_new.tolist(), alpha=0.10, lfdr_max=0.20)
        n_sel = int(sel.n_selected)
        row = {"r": pr.r, "mu": pr.mu, "mean_S": pr.mean(), "p_le2_k1": p1, "p_le2_k2": p2,
               "n_candidates": n_sel, "top100_kept": int((sel.selected & top100).sum()),
               "p_cutoff": sel.p_cutoff, "set_fdr": sel.fdr}
        if pi == 1.0 and len(stored):
            diff = np.abs(p_new[complete] - stored[complete])
            row["control_max_abs_diff_complete"] = float(diff.max())
            row["control_mean_abs_diff_complete"] = float(diff.mean())
        res[pi] = row
        tab.append([f"{pi:.2f}", f"{pr.r:.3f}", f"{pr.mu:.3f}", f"{pr.mean():.2f}", f"{p1:.3f}", f"{p2:.3f}",
                    f"{n_sel:,}", f"{row['top100_kept']}/100"])
    D["by_pi"] = res
    rep.w("## 1. Prior reajustado y P(S ≤ 2) por cobertura π")
    rep.w("")
    rep.w(f"Estrato visual de `{BUILD}`: {len(ks):,} clústeres PRODUCT (k = identidades), el mismo conjunto con el que el "
          f"build ajustó su prior. ρ = {RHO}, λ = {LAM} para el prior (los del build). P(S ≤ 2) de cada elegible "
          f"({len(rows):,}) se recalcula con `stats.posterior_s` y las unidades pendientes guardadas en "
          f"`breakdown.pending.units` (ρ y λ del propio clúster). `breakdown` guarda como mucho 10 unidades: "
          f"{D['n_eligible_units_truncated']:,} elegibles ({D['n_candidates_units_truncated']:,} candidatos) tienen más, y "
          "para ellos el recálculo es optimista (cota superior de P(S ≤ 2)): los candidatos de la tabla son una **cota "
          "superior**.")
    rep.w("")
    rep.table(["π", "r", "μ", "E[S] a priori", "P(S ≤ 2 | K̃ = 1)", "P(S ≤ 2 | K̃ = 2)",
               "candidatos (FDR 0.10, tope 2α)", "top-100 del tester que siguen"], tab)
    c = res.get(1.0)
    if c: rep.w(f"Control π = 1: diferencia con el P(S ≤ 2) guardado en los elegibles con unidades completas: media "
          f"{c['control_mean_abs_diff_complete']:.2e}, máxima {c['control_max_abs_diff_complete']:.2e}; candidatos "
          f"{c['n_candidates']:,} frente a {D['n_candidates_written']:,} escritos.")
    rep.w("")
    rep.w("Con π < 1 el prior reajustado sube E[S] (un producto visto una vez tiene más proveedores fuera de la foto) y "
          "P(S ≤ 2 | k = 1) baja; la FDR recorta la lista entera, no solo la cola.")
    rep.w("")

    # Chao–Jost coverage on k
    cov = stats.good_turing_coverage(ks)
    c1 = stats.chao1(ks)
    D["chao_jost_coverage"] = cov
    D["chao1_products"] = c1
    # per-supplier coverage
    rs = q(
        """WITH ours AS (SELECT supplier_id, count(*) n FROM products WHERE is_active AND listing_kind = 'PRODUCT'
                         GROUP BY 1)
           SELECT o.n::float / s.products_count FROM suppliers s JOIN ours o USING (supplier_id)
           WHERE s.products_count > 0""")
    ratios = np.array([float(r[0]) for r in rs])
    D["supplier_coverage"] = {
        "n_suppliers_with_count": int(len(ratios)),
        "p10": float(np.percentile(ratios, 10)), "p25": float(np.percentile(ratios, 25)),
        "p50": float(np.percentile(ratios, 50)), "p75": float(np.percentile(ratios, 75)),
        "share_ge1": float((ratios >= 1).mean()), "share_lt05": float((ratios < 0.5).mean()),
    }
    n_sup = int(q("SELECT count(*) FROM suppliers")[0][0])
    rep.w("## 2. Otras medidas de cobertura")
    rep.w("")
    sc = D["supplier_coverage"]
    rep.table(["medida", "valor"], [
        ["cobertura de muestra de Chao–Jost sobre los k (incidencias proveedor–producto)", f"{cov:.3f}"],
        ["Chao1: productos estimados (vistos + no vistos) en el estrato visual", f"{c1:,.0f} (vistos {len(ks):,})"],
        ["proveedores con `products_count` de Dropi (enriquecimiento DropTools)", f"{sc['n_suppliers_with_count']:,} de {n_sup:,}"],
        ["listados activos que tenemos / `products_count`: p10 / p25 / p50 / p75",
         f"{sc['p10']:.2f} / {sc['p25']:.2f} / {sc['p50']:.2f} / {sc['p75']:.2f}"],
        ["proveedores con cobertura ≥ 1 / < 0.5", f"{100 * sc['share_ge1']:.1f} % / {100 * sc['share_lt05']:.1f} %"],
    ])
    rep.w("`products_count` es de un enriquecimiento anterior (mayo–junio) y puede contar productos privados o retirados; "
          "sirve de orden de magnitud, no de censo.")
    rep.w("")
    md, js = rep.save()
    print(f"escrito {md} y {js}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
