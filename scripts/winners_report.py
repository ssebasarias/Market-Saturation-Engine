"""Numbers for docs/evidencia/*-winners-v2.md (plan-v2 phase 4), computed from mse_dev.

    py scripts/winners_report.py --build cv2.1 --out docs/evidencia/2026-09-25-winners-v2.md

Re-runs the winners v2 model (``services/winners_v2``) over the PRODUCT clusters
of the build with the default parameters, checks it against the persisted
``winners_v2`` rows, and writes a Spanish Markdown report: fitted prior,
distributions of n_suppliers and P(S<=2), candidates at alpha 0.05/0.10/0.20,
top-50, comparison against the naive rule (n_suppliers <= 2), dropped
examples with their unresolved candidate pairs, and a sensitivity analysis
to rho, lambda, q and pi. Every figure comes from this script.
"""

from __future__ import annotations

import argparse
import os
import statistics
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.models import WinnerV2  # noqa: E402
from saturation_engine.services.winners_v2 import config as wconfig  # noqa: E402
from saturation_engine.services.winners_v2 import stats as st  # noqa: E402
from saturation_engine.services.winners_v2.evidence import KIND_ACCEPT, KIND_GRAY, KIND_JUDGED_SAME  # noqa: E402
from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores  # noqa: E402
from saturation_engine.services.winners_v2.scoring import load_build, score_build  # noqa: E402


# ── formatting helpers ────────────────────────────────────────────────────────
def md(x) -> str:
    return str(x if x is not None else "—").replace("|", "\\|").replace("\n", " ").strip()


def n(x) -> str:
    return f"{x:,}" if isinstance(x, int) else md(x)


def pct(a, b) -> str:
    return f"{a:,} ({100 * a / b:.1f} %)" if b else f"{a:,}"


def f3(x) -> str:
    return "—" if x is None else f"{x:.3f}"


def f4(x) -> str:
    return "—" if x is None else f"{x:.4f}"


def money(x) -> str:
    return "—" if x is None else f"{x:,.0f}"


def table(header: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(md(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def q(sql: str, params=None):
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def table_exists(name: str) -> bool:
    return bool(q("SELECT to_regclass(%s) IS NOT NULL", [name])[0][0])


# ── sections ──────────────────────────────────────────────────────────────────
def prior_section(res, data) -> str:
    pr = res.prior
    fp = pr.fit_params
    counts = data.prior_counts
    N = len(counts)
    smax = int(fp.get("smax") or st.support_size(max(counts), pr, fp.get("pi", 1.0)))
    pmf = pr.pmf(smax)
    obs = Counter(counts)
    seen = 1.0 - (1.0 - fp.get("pi", 1.0)) ** np.arange(smax + 1)
    z = float(pmf @ seen)
    rows = []
    for k in [1, 2, 3, 4, 5]:
        L = st._likelihood(k, float(fp["rho"]), float(fp["lam"]), float(fp["pi"]), smax)
        exp = N * float(pmf @ L) / z
        rows.append([k, n(obs.get(k, 0)), f"{exp:,.1f}"])
    tail_obs = sum(v for k, v in obs.items() if k >= 6)
    tail_exp = N - sum(float(r[2].replace(",", "")) for r in rows)
    rows.append(["≥ 6", n(tail_obs), f"{tail_exp:,.1f}"])
    cov = st.good_turing_coverage(counts)
    ch = st.chao1(counts)
    return "\n".join([
        "## 1. Prior empírico-Bayes de S (número real de proveedores)",
        "",
        f"Forma: `S = 1 + Y`, `Y ~ BinNeg(r, μ)` (mezcla Gamma–Poisson, research 04 §2.2). Ajuste por **máxima "
        f"verosimilitud marginal** sobre los conteos observados, deconvolucionando el error de clustering y el "
        f"muestreo (`fit_prior`, método `{pr.method}`). Conteos usados: **{data.prior_source}** "
        f"({'clústeres PRODUCT del build; con estrato visual, solo los que tienen embedding visual, donde ρ es alto y la deconvolución está bien identificada' if data.prior_source.startswith('build') else 'grupos de title_core exacto del catálogo, porque el build tiene menos de 200 clústeres'}). "
        "El prior ajustado se aplica a todos los clústeres.",
        "",
        table(["parámetro", "valor"], [
            ["r", f4(pr.r)], ["μ", f4(pr.mu)], ["E[S]", f4(pr.mean())],
            ["Var[S]", f4(pr.mu + pr.mu ** 2 / pr.r)],
            ["P(S = 1)", f4(pmf[1])], ["P(S = 2)", f4(pmf[2])], ["P(S ≥ 3)", f4(1 - pmf[1] - pmf[2])],
            ["n (conteos)", n(pr.n_obs)], ["ρ̄ usado en la deconvolución", f3(fp["rho"])],
            ["λ usado", f4(fp["lam"])], ["π", f3(fp["pi"])], ["log-verosimilitud", f"{pr.loglik:,.2f}"],
            ["convergió", fp.get("converged")],
        ]),
        "",
        "Ajuste: frecuencia observada de `k` frente a la esperada por el modelo (prior → muestreo → error de clustering):",
        "",
        table(["k observado", "clústeres", "esperados por el modelo"], rows),
        "",
        f"Cobertura muestral de Good–Turing / Chao–Jost sobre estos conteos: **Ĉ = {f4(cov)}**; Chao1 = "
        f"{'—' if ch is None else f'{ch:,.0f}'} productos (observados {N:,}). Con `f1` dominante, Ĉ baja no significa "
        "que falten proveedores de *estos* productos: mide la probabilidad de que un listado nuevo sea de un "
        "producto ya visto. La cobertura externa del catálogo de Dropi (π) sigue desconocida (D-008).",
    ])


def dist_section(res, data) -> str:
    rows = res.rows
    tiers = Counter(r.tier for r in rows)
    order = ["NONE", "UNIQUE", "LOW", "MEDIUM", "HIGH", "SATURATED"]
    rng = {"NONE": "0", "UNIQUE": "1", "LOW": "2", "MEDIUM": "3–5", "HIGH": "6–10", "SATURATED": "> 10"}
    N = len(rows)
    ks = [r.k for r in rows]
    mism = data.recount_mismatches
    lines = [
        "## 2. Distribución de proveedores distintos por clúster PRODUCT",
        "",
        "Recuento con `saturation_metrics.distinct_active_suppliers` (proveedores distintos con listados activos "
        "`PRODUCT`), no el valor almacenado.",
        "",
        table(["tier", "proveedores", "clústeres"], [[t, rng[t], pct(tiers.get(t, 0), N)] for t in order]),
        "",
        f"Media {statistics.fmean(ks):.3f}; máximo {max(ks)}; clústeres con 1 proveedor {ks.count(1):,}, "
        f"con 2 {ks.count(2):,}.",
        "",
        f"Discrepancias entre `clusters_v2.n_suppliers` y el recuento: **{len(mism)}**.",
    ]
    if mism:
        lines += ["", table(["cluster_id", "almacenado", "recuento"],
                            [[m["cluster_id"], m["stored"], m["recount"]] for m in mism[:15]])]
    return "\n".join(lines)


def evidence_section(res, data) -> str:
    naive = [r for r in res.rows if 1 <= r.k <= 2]
    Nn = len(naive)
    units = [len(r.evidence.units) for r in naive]
    bins = [(0, 0), (1, 1), (2, 5), (6, 20), (21, 10 ** 9)]
    ub = [[f"{a}" if a == b else (f"{a}–{b}" if b < 10 ** 9 else f"> {a - 1}"),
           pct(sum(1 for u in units if a <= u <= b), Nn)] for a, b in bins]
    kinds = Counter(u.kind for r in naive for u in r.evidence.units)
    frag = sum(1 for r in naive for u in r.evidence.units if u.size >= 2)
    gray_pairs = sum(r.evidence.n_gray_pairs for r in naive)
    gray_judged = sum(r.evidence.n_gray_judged for r in naive)
    gray_pend = sum(r.evidence.n_gray_pending for r in naive)
    gray_scored = sum(getattr(r.evidence, "n_gray_scored", 0) for r in naive)
    units_scored = sum(getattr(r.evidence, "n_units_scored", 0) for r in naive)
    vis = sum(1 for r in naive if r.has_visual)
    stock = sum(1 for r in naive if r.in_stock)
    marg = [r.margin for r in naive if r.margin is not None]
    qc = res.rows[0].breakdown["params"]["q_judged_counts"] if res.rows else {"gray_tiers": [], "accept": [0, 0]}
    params = res.rows[0].breakdown["params"] if res.rows else {}
    tier_lab = params.get("q_gray_tier_labels") or [f"tramo {i}" for i in range(len(res.q_gray))]
    sens = params.get("judge_sensitivity")
    qrows = [[f"gris sin juzgar, {lab}", f"Beta{tuple(res.cfg['q_gray_prior'])}", f"{c[0]} / {c[1]}", f4(q)]
             for lab, c, q in zip(tier_lab, qc["gray_tiers"], res.q_gray)]
    qrows.append(["aceptado por reglas pero sin fusionar", f"Beta{tuple(res.cfg['q_accept_prior'])}",
                  f"{qc['accept'][0]} / {qc['accept'][1]}", f4(res.q_accept)])
    qrows.append(["juzgado SAME pero sin fusionar", "precisión del juez", "—", f4(res.cfg["q_judged_same"])])
    lines = [
        "## 3. Evidencia alrededor de los clústeres con ≤ 2 proveedores",
        "",
        f"Fuente de pares: **{data.source}**" + (f" (build `{data.source_build}`)" if data.source_build else "") + ".",
        f"Probabilidad `q` de que una unidad pendiente sea un duplicado real (media posterior Beta con los pares "
        f"juzgados; fuente: {res.rows[0].breakdown['params']['q_gray_source'] if res.rows else data.q_gray_source}):",
        "",
        table(["unidad pendiente", "prior", "juzgados SAME / DIFFERENT", "q"], qrows),
        "",
        (f"En los tramos grises, el número de SAME se divide por la sensibilidad del juez ({sens}) antes de "
         "actualizar la Beta (el juez de texto dice «mismo» al 60–70 % de los pares de título idéntico y al "
         "20–40 % de la banda visual ≥ 0.95); no se resta su tasa de falso «mismo»." if sens and sens != 1.0 else
         "Sin corrección por la sensibilidad del juez."),
        "",
        table(["concepto", "valor"], [
            ["clústeres con 1–2 proveedores («ganadores ingenuos»)", n(Nn)],
            ["pares grises entre proveedores que los tocan", n(gray_pairs)],
            ["… juzgados", pct(gray_judged, gray_pairs)],
            ["… pendientes (sin juez o juez inseguro)", pct(gray_pend, gray_pairs)],
            ["… resueltos por el scorer calibrado del clusterizador (`SCORER_*`, D-147)", pct(gray_scored, gray_pairs)],
            ["unidades pendientes: gris sin juzgar", n(kinds.get(KIND_GRAY, 0))],
            ["… con `q` = 1 − Π(1 − p_same) de `pair_scores` (D-148)", n(units_scored)],
            ["unidades pendientes: aceptado sin fusionar", n(kinds.get(KIND_ACCEPT, 0))],
            ["unidades pendientes: juzgado SAME sin fusionar", n(kinds.get(KIND_JUDGED_SAME, 0))],
            ["unidades que son otro clúster con ≥ 2 proveedores nuevos (fragmento)", n(frag)],
            [f"con embedding visual (ρ = {res.cfg['rho_visual']}; si no, ρ = {res.cfg['rho_text_only']})", pct(vis, Nn)],
            ["con stock > 0", pct(stock, Nn)],
            ["con margen calculable", pct(len(marg), Nn)],
            ["margen mediano", f3(statistics.median(marg)) if marg else "—"],
        ]),
        "",
        "Unidades pendientes por clúster (cada una: otro clúster o proveedor sin resolver que podría ser el mismo producto):",
        "",
        table(["unidades", "clústeres"], ub),
    ]
    band_rows = judge_rates_by_band(data)
    if band_rows:
        lines += ["", "Pares juzgados usados para estimar `q` (tasa de SAME/VARIANT por banda previa al juez y "
                  "score fusionado 0.6·visual + 0.4·título):", "",
                  table(["banda previa", "con foto", "fused", "juzgados", "SAME/VARIANT", "tasa"], band_rows)]
    return "\n".join(lines)


def judge_rates_by_band(data) -> list[list]:
    """SAME rate of the judged pairs used for q, by band before the judge and fused bin."""
    edges = [0.0, 0.6, 0.7, 0.75, 0.8, 0.85, 0.9, 10.0]
    labs = ["< 0.6", "0.6–0.7", "0.7–0.75", "0.75–0.8", "0.8–0.85", "0.85–0.9", "≥ 0.9"]
    agg: dict[tuple[str, str, str], list[int]] = {}
    for row in data.judged_samples:
        bi, fz, v = row[0], row[1], row[2]
        photo = "sí" if (row[3] if len(row) > 3 else True) else "no"
        if fz is None:
            lab = "sin fused"
        else:
            lab = labs[max(0, min(len(labs) - 1, int(np.searchsorted(edges, fz, side="right")) - 1))]
        c = agg.setdefault((bi, photo, lab), [0, 0])
        c[0] += 1
        c[1] += v == "SAME"
    order = {lab: i for i, lab in enumerate(labs + ["sin fused"])}
    return [[bi, photo, lab, n(tot), n(same), f"{same / tot:.3f}"]
            for (bi, photo, lab), (tot, same) in sorted(agg.items(), key=lambda kv: (kv[0][0], kv[0][1], order[kv[0][2]]))]


def plow_section(res) -> str:
    edges = [0, 0.1, 0.5, 0.8, 0.9, 0.95, 0.99, 1.0000001]
    labs = ["[0, 0.1)", "[0.1, 0.5)", "[0.5, 0.8)", "[0.8, 0.9)", "[0.9, 0.95)", "[0.95, 0.99)", "[0.99, 1]"]
    rows = []
    for k in (1, 2):
        ps = [r.p_low for r in res.rows if r.k == k]
        lbs = [r.p_low_lb for r in res.rows if r.k == k]
        h = np.histogram(ps, bins=edges)[0] if ps else [0] * 7
        hl = np.histogram(lbs, bins=edges)[0] if lbs else [0] * 7
        for i, lab in enumerate(labs):
            rows.append([k, lab, n(int(h[i])), n(int(hl[i]))])
    k3 = [r.p_low for r in res.rows if r.k >= 3]
    return "\n".join([
        "## 4. Distribución de P(S ≤ 2)",
        "",
        "`p_low` = probabilidad posterior con los parámetros nominales; `p_low_lb` = cota conservadora "
        "(ρ y q en su percentil 10/90 desfavorable de una Beta con 30 pseudo-observaciones, λ = 0).",
        "",
        table(["k", "intervalo", "clústeres (p_low)", "clústeres (p_low_lb)"], rows),
        "",
        f"Clústeres con ≥ 3 proveedores: {len(k3):,}; su `p_low` máximo es {f4(max(k3)) if k3 else '—'} "
        "(solo puede venir de intrusos, λ).",
    ])


def candidates_section(res, data, alphas=(0.05, 0.10, 0.20)) -> tuple[str, dict]:
    rows, sel = [], {}
    for a in alphas:
        for cap_label, cap in (("2·α", None), ("sin tope (FDR pura)", 1.0)):
            cfg = {**res.cfg, "alpha": a, "lfdr_max": cap}
            same = a == res.cfg["alpha"] and cap == res.cfg.get("lfdr_max")
            r = res if same else score_build(data, cfg, prior=res.prior)
            c = [x for x in r.rows if x.is_candidate]
            sel[(a, cap_label)] = r
            byk = Counter(x.k for x in c)
            bys = Counter(x.status for x in c)
            rows.append([a, cap_label, n(len(c)), f4(r.fdr.fdr), f4(r.fdr.p_cutoff), n(byk.get(1, 0)),
                         n(byk.get(2, 0)), ", ".join(f"{k} {v:,}" for k, v in sorted(bys.items())) or "—"])
    return "\n".join([
        "## 5. Candidatos por nivel de FDR bayesiana",
        "",
        "Elegibles: 1–2 proveedores, ≥ `min_listings` listados vendibles, precio plausible, estado ≠ REJECTED. Se "
        "ordenan por `p_low` y se toma el mayor prefijo cuyo promedio de `1 − p_low` (FDR bayesiana esperada) sea "
        "≤ α (research 04 §2.3). Por defecto, además, cada candidato debe tener `1 − p_low ≤ 2·α` (tope local, "
        "Efron 2010: fdr local ≤ 0.2 con α = 0.10); la fila «sin tope» es la regla literal del encargo.",
        "",
        table(["α", "tope local", "candidatos", "FDR esperada del conjunto", "p_low mínimo", "con 1 proveedor",
               "con 2 proveedores", "estado"], rows),
    ]), sel


def top_section(res, top=50) -> str:
    c = sorted((r for r in res.rows if r.is_candidate), key=lambda r: r.rank)[:top]
    rows = [[r.rank, r.cluster_id, (r.canonical_title or "")[:70], r.k, f4(r.p_low), f4(r.p_low_lb),
             int(r.s_upper90), f3(r.margin), r.status, f"{money(r.price_min)} – {money(r.price_max)}",
             f4(r.winner_score)] for r in c]
    return "\n".join([
        f"## 6. Top-{top} ganadores v2 (α = {res.cfg['alpha']})",
        "",
        "Orden = `winner_score` (wv2.2): `p_low` + 0.02·margen + 0.01·foto + 0.005·log1p(listados) "
        "− 0.005·sin pares + 0.001·stock normalizado; empates exactos separados por 1e-9 (docs/winners-v2.md §5).",
        "",
        table(["rank", "cluster", "título canónico", "prov.", "p_low", "p_low_lb", "S₉₀", "margen", "estado",
               "precio (COP)", "score"], rows) if rows else "_Sin candidatos._",
    ])


def _no_pending_p(r, res):
    smax = st.support_size(r.k + 1, res.prior, res.cfg["pi"])
    return st.p_low_saturation(st.posterior_s(r.k, res.prior, r.rho, r.lam, res.cfg["pi"], smax=smax))


def _full_recall_p(r, res):
    smax = st.support_size(r.k + 1, res.prior, res.cfg["pi"])
    return st.p_low_saturation(st.posterior_s(r.k, res.prior, res.cfg["rho_visual"], r.lam, res.cfg["pi"], smax=smax))


def drop_reasons(res):
    cutoff = res.fdr.p_cutoff if res.fdr.p_cutoff is not None else 1.0
    out = []
    for r in res.rows:
        if not 1 <= r.k <= 2 or r.is_candidate:
            continue
        if r.status == "REJECTED":
            why = "el juez confirmó duplicados (REJECTED)"
        elif r.ineligible_reason:
            why = r.ineligible_reason
        else:
            p0 = _no_pending_p(r, res)
            if r.evidence.units and p0 >= cutoff:
                kinds = {u.kind for u in r.evidence.units}
                if any(u.size >= 2 for u in r.evidence.units):
                    why = "pares sin resolver con un clúster de ≥ 2 proveedores (posible fragmento)"
                elif KIND_ACCEPT in kinds or KIND_JUDGED_SAME in kinds:
                    why = "pares aceptados sin fusionar"
                else:
                    why = "pares grises sin juzgar"
            elif not r.has_visual and _full_recall_p(r, res) >= cutoff:
                why = f"baja cobertura de recuperación (sin embedding visual, ρ = {res.cfg['rho_text_only']})"
            else:
                why = f"{r.k} proveedores: el prior y ρ no alcanzan el corte"
        out.append((r, why))
    return out


def naive_section(res, examples=10) -> str:
    naive = [r for r in res.rows if 1 <= r.k <= 2]
    kept = [r for r in naive if r.is_candidate]
    dropped = drop_reasons(res)
    reasons = Counter(w for _, w in dropped)
    by_k = Counter((r.k, w) for r, w in dropped)
    rows = [[w, n(c), n(by_k.get((1, w), 0)), n(by_k.get((2, w), 0))] for w, c in reasons.most_common()]
    lines = [
        "## 7. Regla ingenua (≤ 2 proveedores, sin incertidumbre) frente a v2",
        "",
        f"Ganadores ingenuos: **{len(naive):,}** clústeres con 1–2 proveedores. Candidatos v2 (α = "
        f"{res.cfg['alpha']}): **{len(kept):,}**. Descartados: **{len(dropped):,}** "
        f"({100 * len(dropped) / max(len(naive), 1):.1f} %).",
        "",
        "Motivo del descarte (atribución contrafactual al mismo corte de `p_low`: ¿pasaría sin los pares pendientes? "
        "¿pasaría con ρ visual?):",
        "",
        table(["motivo", "descartados", "con 1 proveedor", "con 2 proveedores"], rows) if rows else "_Ninguno._",
    ]
    ex = sorted(
        ((r, w) for r, w in dropped if r.evidence.units),
        key=lambda t: (-_no_pending_p(t[0], res), -(t[0].margin or 0), t[0].cluster_id),
    )[:examples]
    if ex:
        pids = set()
        for r, _ in ex:
            pids |= {u.best_pair.member_pid for u in r.evidence.units[:3]} | {u.best_pair.other_pid for u in r.evidence.units[:3]}
        info = {int(pid): (t, sup, name, price) for pid, t, sup, name, price in q(
            """SELECT p.product_id, p.title, p.supplier_id, COALESCE(s.store_name, s.name), p.sale_price
               FROM products p LEFT JOIN suppliers s ON s.supplier_id = p.supplier_id
               WHERE p.product_id = ANY(%s)""", [sorted(pids)])}
        lines += ["", f"### {len(ex)} ejemplos de ganadores ingenuos descartados", "",
                  "Los más «seguros» sin los pares pendientes (mayor `p_low` si se ignoraran). Se muestran hasta 3 "
                  "unidades pendientes por clúster: miembro ↔ listado de otro proveedor."]
        for r, w in ex:
            lines += ["", f"**Clúster {r.cluster_id} — {md(r.canonical_title)}** · {r.k} proveedor(es) · "
                          f"p_low {f4(r.p_low)} (sin pendientes: {f4(_no_pending_p(r, res))}) · {r.status} · "
                          f"{len(r.evidence.units)} unidades pendientes · motivo: {w}", ""]
            prow = []
            for u in r.evidence.units[:3]:
                a, b = u.best_pair.member_pid, u.best_pair.other_pid
                ia, ib = info.get(a, ("?", None, None, None)), info.get(b, ("?", None, None, None))
                prow.append([f"#{a} {ia[0][:45]}", f"{ia[2] or ia[1]}", f"#{b} {ib[0][:45]}", f"{ib[2] or ib[1]}",
                             money(None if ib[3] is None else float(ib[3])), f3(u.best_pair.visual_cos),
                             f3(u.best_pair.title_cos), u.best_pair.band, u.kind, u.size, f3(u.q)])
            lines.append(table(["miembro", "proveedor", "candidato", "proveedor", "precio", "visual_cos", "title_cos",
                                "banda", "tipo", "prov. nuevos", "q"], prow))
    return "\n".join(lines)


def sensitivity_section(res, data) -> str:
    base_prior = res.prior
    naive_ids = {r.cluster_id for r in res.rows if 1 <= r.k <= 2}
    grid = [
        ("base", {}, "fijo"),
        ("modelo «rho» del encargo (sin unidades pendientes)", {"error_model": "rho"}, "fijo"),
        ("ρ bajo (0.80 visual / 0.45 texto)", {"rho_visual": 0.80, "rho_text_only": 0.45}, "fijo"),
        ("ρ alto (0.98 / 0.75)", {"rho_visual": 0.98, "rho_text_only": 0.75}, "fijo"),
        ("q_gray × 0.5", {"q_gray_scale": 0.5}, "fijo"),
        ("q_gray × 2", {"q_gray_scale": 2.0}, "fijo"),
        ("q aceptado sin fusionar 0.3", {"q_accept_override": 0.3}, "fijo"),
        ("q aceptado sin fusionar 0.8", {"q_accept_override": 0.8}, "fijo"),
        ("q gris único (sin tiers de fused, re-estimada)", {"q_gray_fused_edges": [], "q_gray_tiers_override": None,
                                                           "q_counts_override": None}, "fijo"),
        ("FDR pura (sin tope local)", {"lfdr_max": 1.0}, "fijo"),
        ("intrusos: tasa 0 (λ = 0)", {"intruder_rate": 0.0}, "fijo"),
        ("intrusos: tasa 0.25", {"intruder_rate": 0.25}, "fijo"),
        ("λ = 0.05 constante (encargo)", {"lam": 0.05}, "fijo"),
        ("π = 0.9", {"pi": 0.9}, "fijo"),
        ("π = 0.5", {"pi": 0.5}, "fijo"),
        ("π = 0.25", {"pi": 0.25}, "fijo"),
        ("π = 0.5, prior re-ajustado", {"pi": 0.5}, "re-ajustado"),
        ("π = 0.25, prior re-ajustado", {"pi": 0.25}, "re-ajustado"),
    ]
    rows = []
    t0 = time.monotonic()
    for label, over, prior_mode in grid:
        cfg = {**res.cfg, **over}
        r = res if not over else score_build(data, cfg, prior=None if prior_mode == "re-ajustado" else base_prior)
        naive = [x for x in r.rows if x.cluster_id in naive_ids]
        cand = sum(1 for x in r.rows if x.is_candidate)
        rows.append([label, prior_mode, n(cand), f4(statistics.fmean([x.p_low for x in naive])) if naive else "—",
                     n(sum(1 for x in naive if x.p_low >= 0.9)), f4(r.fdr.p_cutoff)])
    return "\n".join([
        "## 8. Sensibilidad del número de candidatos (α = 0.10)",
        "",
        "Cada fila cambia un parámetro y deja el resto en su valor por defecto. «Prior fijo» = el prior ajustado en "
        "la corrida base (aísla el efecto del parámetro); «re-ajustado» = empírico-Bayes consistente con el nuevo π.",
        "",
        table(["variante", "prior", "candidatos", "p_low medio (≤ 2 prov.)", "p_low ≥ 0.9", "p_low mínimo elegido"],
              rows),
        "",
        f"({time.monotonic() - t0:.0f} s para {len(grid)} corridas.)",
    ])


def _pending_gray_pairs(r, c, data) -> list:
    """Unjudged gray pairs of cluster ``c`` that could add a supplier (the judge's work for it)."""
    own = c.suppliers
    out = []
    for p in c.pairs:
        if p.band != "GRAY" or p.verdict is not None or not p.was_gray:
            continue
        _, sups = data.unit_of(p.other_pid, p.other_supplier)
        if frozenset(sups) - own:
            out.append(p)
    return out


def queue_section(res, data, queue_out: str | None = None, limit: int = 20000) -> str:
    """How many gray pairs the judge must see to verify the best PENDING candidates, or to
    recover the naive winners dropped for unresolved pairs (value of information)."""
    by_id = {c.cluster_id: c for c in data.clusters}
    pend = sorted((r for r in res.rows if r.is_candidate and r.status == "PENDING"), key=lambda r: r.rank)
    dropped = [r for r, w in drop_reasons(res) if w.startswith("pares") and r.status == "PENDING"]
    dropped.sort(key=lambda r: (-_no_pending_p(r, res), r.cluster_id))

    def cumulative(rows, cuts):
        seen: set = set()
        out, i = [], 0
        for cut in cuts:
            while i < min(cut, len(rows)):
                r = rows[i]
                for p in _pending_gray_pairs(r, by_id[r.cluster_id], data):
                    seen.add((min(p.member_pid, p.other_pid), max(p.member_pid, p.other_pid)))
                i += 1
            out.append([f"primeros {min(cut, len(rows)):,}" if cut < len(rows) else f"todos ({len(rows):,})",
                        n(len(seen))])
            if cut >= len(rows):
                break
        return out

    cuts = [50, 100, 500, 1000, 5000, 10 ** 9]
    lines = [
        "## 9. Cola de verificación para el juez (valor de la información)",
        "",
        "Pares grises distintos, sin juzgar, que habría que juzgar para verificar los candidatos PENDING (en orden "
        "de `rank`) o para recuperar ganadores ingenuos descartados por pares sin resolver (en orden de `p_low` "
        "sin pendientes). Solo cuentan los pares que podrían añadir un proveedor.",
        "",
        table(["candidatos PENDING", "pares grises a juzgar"], cumulative(pend, cuts)),
        "",
        table(["descartados recuperables", "pares grises a juzgar"], cumulative(dropped, cuts)),
    ]
    if queue_out:
        import csv

        seen: set = set()
        with open(queue_out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["orden", "motivo", "cluster_id", "rank", "p_low", "pid_miembro", "pid_otro",
                        "proveedor_otro", "fused", "visual_cos", "title_cos", "q", "proveedores_nuevos"])
            order = 0
            for motive, rows in (("verificar candidato", pend), ("recuperar descartado", dropped)):
                for r in rows:
                    c = by_id[r.cluster_id]
                    q_of = {(u.best_pair.member_pid, u.best_pair.other_pid): u for u in r.evidence.units}
                    for p in sorted(_pending_gray_pairs(r, c, data), key=lambda p: -(p.fused or 0.0)):
                        key = (min(p.member_pid, p.other_pid), max(p.member_pid, p.other_pid))
                        if key in seen or order >= limit:
                            continue
                        seen.add(key)
                        order += 1
                        u = q_of.get((p.member_pid, p.other_pid))
                        w.writerow([order, motive, r.cluster_id, r.rank or "", f"{r.p_low:.4f}", p.member_pid,
                                    p.other_pid, p.other_supplier, f3(p.fused), f3(p.visual_cos), f3(p.title_cos),
                                    "" if u is None else f"{u.q:.4f}", "" if u is None else u.size])
        lines += ["", f"Cola en orden de prioridad (primeros {len(seen):,} pares; cubre primero todos los candidatos "
                      f"PENDING): `{Path(queue_out).as_posix()}`."]
    return "\n".join(lines)


def _persisted(build: str) -> dict:
    rows = q(
        """SELECT w.cluster_id, w.n_suppliers, w.p_low_saturation, w.is_candidate, w.verification_status,
                  w.rank, c.canonical_title
           FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
           WHERE c.build_version = %s AND c.level = 'PRODUCT'""",
        [build],
    )
    members = q(
        """SELECT m.cluster_id, m.product_id FROM cluster_membership_v2 m
           JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
           WHERE c.build_version = %s AND c.level = 'PRODUCT' AND m.level = 'PRODUCT'""",
        [build],
    )
    by_c: dict[int, list[int]] = {}
    for cid, pid in members:
        by_c.setdefault(int(cid), []).append(int(pid))
    return {"rows": rows, "members": by_c}


def compare_section(build: str, other: str) -> str:
    a, b = _persisted(build), _persisted(other)
    if not a["rows"] or not b["rows"]:
        return f"## 10. Comparación con `{other}`\n\n_Sin filas `winners_v2` persistidas para alguno de los dos builds._"

    def summary(d):
        rows = d["rows"]
        st_ = Counter(r[4] for r in rows)
        naive = sum(1 for r in rows if r[1] is not None and 1 <= r[1] <= 2)
        cand = [r for r in rows if r[3]]
        return [n(len(rows)), n(naive), n(len(cand)),
                ", ".join(f"{k} {v:,}" for k, v in sorted(st_.items())),
                ", ".join(f"{k} {v:,}" for k, v in sorted(Counter(r[4] for r in cand).items()))]

    def cand_products(d):
        out = set()
        for r in d["rows"]:
            if r[3]:
                out |= set(d["members"].get(int(r[0]), []))
        return out

    sa, sb = summary(a), summary(b)
    pa, pb = cand_products(a), cand_products(b)
    lines = [
        f"## 10. Comparación con el build `{other}` (filas `winners_v2` persistidas)",
        "",
        table(["concepto", f"`{build}`", f"`{other}`"], [
            ["clústeres PRODUCT", sa[0], sb[0]],
            ["con 1–2 proveedores", sa[1], sb[1]],
            ["candidatos", sa[2], sb[2]],
            ["estados (todos)", sa[3], sb[3]],
            ["estados (candidatos)", sa[4], sb[4]],
        ]),
        "",
        "A nivel de producto (listados que pertenecen a un clúster candidato):",
        "",
        table(["concepto", "listados"], [
            [f"candidatos en ambos builds", n(len(pa & pb))],
            [f"solo en `{build}`", n(len(pa - pb))],
            [f"solo en `{other}`", n(len(pb - pa))],
        ]),
    ]
    rej = sorted((r for r in a["rows"] if r[4] == "REJECTED"), key=lambda r: (r[1], r[0]))[:10]
    if rej:
        lines += ["", f"Ejemplos de clústeres REJECTED en `{build}` (el juez encontró duplicados que llevan a ≥ 3 "
                      "proveedores):", "",
                  table(["cluster", "título canónico", "proveedores"],
                        [[r[0], (r[6] or "")[:70], r[1]] for r in rej])]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--build", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--alpha", type=float, default=0.10)
    ap.add_argument("--pi", type=float, default=1.0)
    ap.add_argument("--decisions-build", default=None)
    ap.add_argument("--prior-source", default="auto", choices=["auto", "build", "title_core"])
    ap.add_argument("--top", type=int, default=50)
    ap.add_argument("--examples", type=int, default=10)
    ap.add_argument("--notes", default=None, help="Markdown file appended verbatim as the hand-written reading")
    ap.add_argument("--compare-build", default=None, help="another build to compare against (persisted rows)")
    ap.add_argument("--queue-out", default=None, help="CSV with the prioritised judge queue")
    ap.add_argument("--queue-limit", type=int, default=20000, help="rows in --queue-out")
    ap.add_argument("--no-pin", action="store_true", help="re-estimate q instead of pinning the persisted values")
    ap.add_argument("--no-pair-scores", action="store_true",
                    help="q of pending gray pairs from their tier only (no pair_scores, D-148)")
    ap.add_argument("--agent", default="agente-ganadores", help="author shown in the header")
    ap.add_argument("--branch", default="feat/winners-v2", help="branch shown in the header")
    args = ap.parse_args()

    cfg = wconfig.merged(alpha=args.alpha, pi=args.pi, use_pair_scores=False if args.no_pair_scores else None)
    # Pin q to the persisted run: pair_judgments grows while the judge agents work, and
    # the report must describe exactly what score_winners_v2 wrote.
    pinned = WinnerV2.objects.filter(cluster__build_version=args.build).values_list("breakdown", flat=True).first()
    pin_note = "q re-estimada ahora (no hay filas persistidas del mismo modelo)"
    pp = (pinned or {}).get("params") or {}
    if not args.no_pin and pp.get("version") == cfg["version"] and pp.get("q_gray_fused_edges") == cfg["q_gray_fused_edges"]:
        cfg["q_gray_tiers_override"] = pp["q_gray_tiers"]
        cfg["q_accept_override"] = pp["q_accept_unmerged"]
        cfg["q_counts_override"] = pp["q_judged_counts"]
        cfg["q_source_override"] = pp.get("q_gray_source")
        pin_note = "q fijada a la de la corrida persistida de `score_winners_v2`"
    t0 = time.monotonic()
    data = load_build(args.build, decisions_build=args.decisions_build, cfg=cfg, prior_source=args.prior_source,
                      progress=lambda m: print(" ", m, flush=True))
    ps_info = attach_pair_scores(data, cfg)
    if ps_info.get("enabled"):
        ps_note = (f"`p_same` de `pair_scores` {ps_info['model_version']} en "
                   f"{ps_info.get('n_gray_pending_with_score', 0):,} de {ps_info.get('n_gray_pending', 0):,} pares "
                   "grises pendientes (q = p; por unidad 1 − Π(1 − p)); el resto, q por tramo (D-148)")
    else:
        ps_note = "q por tramo (sin `pair_scores`)"
    t1 = time.monotonic()
    res = score_build(data, cfg)
    t2 = time.monotonic()
    persisted = WinnerV2.objects.filter(cluster__build_version=args.build)
    p_total = persisted.count()
    p_cand = persisted.filter(is_candidate=True).count()
    model_cand = sum(1 for r in res.rows if r.is_candidate)
    s = res.summary()

    parts = [
        f"# Evidencia — Ganadores v2 (build `{args.build}`)",
        "",
        f"- Generado: {datetime.now().strftime('%Y-%m-%d %H:%M')} (hora local) por "
        f"`py scripts/winners_report.py --build {args.build} --out {args.out}`. Agente: `{args.agent}`, "
        f"rama `{args.branch}`. Modelo `{cfg['version']}`.",
        "- Modelo y fórmulas: [`docs/winners-v2.md`](../winners-v2.md); decisiones D-070…D-079 y hallazgos "
        "H-070…H-079 en `docs/bitacora/`.",
        "- **Procedencia de las cifras:** las secciones 0–9 (y 10, si existe) son la salida literal de este script (SQL sobre "
        "`mse_dev` + el modelo de `saturation_engine/services/winners_v2`). Nada está escrito a mano"
        + (f"; la sección final («Lectura») sí, desde `{args.notes}`." if args.notes else "."),
        "",
        "## 0. Corrida",
        "",
        table(["concepto", "valor"], [
            ["clústeres PRODUCT", n(s["clusters"])],
            ["con ≥ 1 proveedor vendible", n(s["with_suppliers"])],
            ["con 1–2 proveedores (regla ingenua)", n(s["naive_winners"])],
            ["elegibles (1–2 prov., no REJECTED, listados suficientes)", n(s["eligible"])],
            [f"candidatos v2 (α = {args.alpha}, π = {args.pi})", n(model_cand)],
            ["FDR bayesiana esperada del conjunto", f4(s["fdr"])],
            ["estados", ", ".join(f"{k} {v:,}" for k, v in s["status"].items())],
            ["fuente de pares", f"{s['source']} ({s['source_build'] or '—'})"],
            ["λ (intrusos por clúster)", f4(res.rows[0].breakdown["params"]["lam"]) if res.rows else "—"],
            ["`winners_v2` persistidos para el build", f"{p_total:,} filas, {p_cand:,} candidatos "
             f"({'coincide' if p_cand == model_cand and p_total == len(res.rows) else 'NO coincide: re-ejecutar score_winners_v2'})"],
            ["tiempo carga / puntuación", f"{t1 - t0:.1f} s / {t2 - t1:.1f} s"],
            ["parámetros `q`", pin_note],
            ["`q` de pares grises pendientes", ps_note],
        ]),
        "",
        prior_section(res, data),
        "",
        dist_section(res, data),
        "",
        evidence_section(res, data),
        "",
        plow_section(res),
        "",
    ]
    cand_md, _ = candidates_section(res, data)
    parts += [cand_md, "", top_section(res, args.top), "", naive_section(res, args.examples), "",
              sensitivity_section(res, data), "", queue_section(res, data, args.queue_out, args.queue_limit), ""]
    if args.compare_build:
        parts += [compare_section(args.build, args.compare_build), ""]
    if args.notes:
        parts += [Path(args.notes).read_text(encoding="utf-8").rstrip(), ""]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {out} in {time.monotonic() - t0:.0f} s")


if __name__ == "__main__":
    main()
