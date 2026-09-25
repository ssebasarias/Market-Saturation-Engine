"""Numbers for docs/evidencia/*-retrieval-v2.md, computed from candidate_pairs.

    py scripts/retrieval_report.py [--out PATH] [--examples 20] [--seed 42]

Every figure in the retrieval-v2 evidence comes from this script (SQL over
mse_dev), except the command timings, which come from the command logs.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

LANES = ["visual_knn", "title_knn_minilm", "title_knn_bge", "title_core_exact", "phash"]
SHORT = {"visual_knn": "V", "title_knn_minilm": "M", "title_knn_bge": "B", "title_core_exact": "T", "phash": "H"}
SELLABLE = "p.is_active AND p.listing_kind = 'PRODUCT'"


def q(sql, params=None):
    with connection.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def fmt(x, nd=3):
    if x is None:
        return "—"
    if isinstance(x, (int, np.integer)):
        return f"{int(x):,}"
    if isinstance(x, float) and float(x).is_integer() and abs(x) >= 1000:
        return f"{int(x):,}"
    return f"{x:,.{nd}f}"


def pct(a, b):
    return "—" if not b else f"{100.0 * float(a) / float(b):.1f} %"


def table(headers, rows):
    out = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        out.append("| " + " | ".join(str(c) for c in r) + " |")
    return "\n".join(out)


def quantiles(values, qs=(0, 10, 25, 50, 75, 90, 95, 99, 100), nd=3):
    v = np.asarray([x for x in values if x is not None], dtype=np.float64)
    if len(v) == 0:
        return ["—"] * len(qs)
    return [f"{float(np.percentile(v, qq)):,.{nd}f}" for qq in qs]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=None)
    ap.add_argument("--examples", type=int, default=20)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--no-probe", action="store_true", help="skip the kNN threshold probe (section 9)")
    args = ap.parse_args()
    md: list[str] = []
    w = md.append

    # ------------------------------------------------------------------ 0. embeddings
    (n_prod,), = q("SELECT count(*) FROM products")
    emb = q(
        "SELECT count(*), count(emb_bge), count(DISTINCT text_used), count(DISTINCT text_used_bge), "
        "min(computed_at), max(computed_at) FROM product_title_embeddings"
    )[0]
    versions = q(
        "SELECT model_versions->'minilm'->>'model', model_versions->'minilm'->>'input', "
        "model_versions->'minilm'->>'device', model_versions->'bge'->>'model', "
        "model_versions->'bge'->>'input', model_versions->'bge'->>'digest', count(*) "
        "FROM product_title_embeddings GROUP BY 1,2,3,4,5,6 ORDER BY 7 DESC"
    )
    w("## 1. Embeddings de título (`product_title_embeddings`)\n")
    w(table(["concepto", "valor"], [
        ["productos en `products`", fmt(n_prod)],
        ["filas en `product_title_embeddings`", fmt(emb[0])],
        ["con `emb_minilm` (MiniLM sobre `title_clean`)", fmt(emb[0])],
        ["con `emb_bge` (bge-m3 sobre `title_clean`)", fmt(emb[1])],
        ["textos distintos MiniLM (`text_used`)", fmt(emb[2])],
        ["textos distintos bge-m3 (`text_used_bge`)", fmt(emb[3])],
    ]))
    w("")
    w(table(["MiniLM", "entrada", "dispositivo", "bge", "entrada bge", "digest bge", "filas"],
            [[fmt(x) if isinstance(x, int) else str(x) for x in v] for v in versions]))
    w("")

    # ------------------------------------------------------------------ 1. pairs / lanes
    (n_uni,), = q(f"SELECT count(*) FROM products p WHERE {SELLABLE}")
    build = q("SELECT build_version, count(*), min(created_at) FROM candidate_pairs GROUP BY 1")
    tot = q(
        "SELECT count(*), count(*) FILTER (WHERE NOT same_supplier), count(*) FILTER (WHERE same_supplier) "
        "FROM candidate_pairs"
    )[0]
    w("## 2. Pares candidatos: totales y carriles\n")
    w(f"Universo: {fmt(n_uni)} listings activos `PRODUCT`. Build: "
      + ", ".join(f"`{b}` = {fmt(c)} pares ({t:%Y-%m-%d %H:%M} UTC)" for b, c, t in build) + ".\n")
    w(table(["concepto", "pares", "%"], [
        ["total de pares", fmt(tot[0]), "100 %"],
        ["entre proveedores distintos", fmt(tot[1]), pct(tot[1], tot[0])],
        ["mismo proveedor (variantes / negativos de calibración)", fmt(tot[2]), pct(tot[2], tot[0])],
    ]))
    w("")
    rows = []
    for lane in LANES:
        r = q(
            "SELECT count(*), count(*) FILTER (WHERE NOT same_supplier), count(*) FILTER (WHERE same_supplier), "
            "count(*) FILTER (WHERE jsonb_array_length(lanes) = 1) FROM candidate_pairs WHERE lanes ? %s",
            [lane],
        )[0]
        rows.append([f"`{lane}` ({SHORT[lane]})", fmt(r[0]), fmt(r[1]), fmt(r[2]), fmt(r[3]), pct(r[3], r[0])])
    w("Pares por carril (un par puede venir de varios carriles; «solo este carril» = exclusivos):\n")
    w(table(["carril", "pares", "entre proveedores", "mismo proveedor", "solo este carril", "% exclusivo"], rows))
    w("")

    # Venn: exact combinations
    combos = q(
        "SELECT lanes, count(*), count(*) FILTER (WHERE NOT same_supplier) FROM candidate_pairs "
        "GROUP BY lanes ORDER BY 2 DESC"
    )
    w("Combinaciones exactas de carriles (diagrama de Venn en forma de tabla; "
      "V = visual, M = MiniLM, B = bge-m3, T = title_core exacto, H = pHash):\n")
    crow = []
    for lanes, c, cx in combos:
        if isinstance(lanes, str):
            lanes = json.loads(lanes)
        key = "".join(SHORT[l] for l in LANES if l in lanes)
        crow.append([key, ", ".join(lanes), fmt(c), fmt(cx), pct(c, tot[0])])
    w(table(["clave", "carriles", "pares", "entre proveedores", "% del total"], crow))
    w("")
    # pairwise overlaps (cross-supplier)
    mat = []
    for a in LANES:
        row = [f"`{SHORT[a]}`"]
        for b in LANES:
            (c,), = q(
                "SELECT count(*) FROM candidate_pairs WHERE NOT same_supplier AND lanes ? %s AND lanes ? %s",
                [a, b],
            )
            row.append(fmt(c))
        mat.append(row)
    w("Solapamiento por pares de carriles (solo pares entre proveedores; diagonal = tamaño del carril):\n")
    w(table(["∩"] + [SHORT[l] for l in LANES], mat))
    w("")

    # ------------------------------------------------------------------ 2. degree
    deg = q(
        f"""WITH d AS (
              SELECT pid, count(*) n, count(*) FILTER (WHERE NOT same_supplier) nx FROM (
                SELECT pid_a pid, same_supplier FROM candidate_pairs
                UNION ALL SELECT pid_b, same_supplier FROM candidate_pairs) s GROUP BY pid)
            SELECT coalesce(d.n, 0), coalesce(d.nx, 0) FROM products p LEFT JOIN d ON d.pid = p.product_id
            WHERE {SELLABLE}"""
    )
    n_all = [r[0] for r in deg]
    n_x = [r[1] for r in deg]
    w("## 3. Pares por producto (grado en el grafo de candidatos)\n")
    w(table(["métrica", "n", "min", "p10", "p25", "p50", "p75", "p90", "p95", "p99", "max", "media", "con 0"], [
        ["pares por producto (todos)", fmt(len(n_all))] + quantiles(n_all, nd=0) + [f"{np.mean(n_all):.1f}", fmt(sum(1 for x in n_all if x == 0))],
        ["pares entre proveedores", fmt(len(n_x))] + quantiles(n_x, nd=0) + [f"{np.mean(n_x):.1f}", fmt(sum(1 for x in n_x if x == 0))],
    ]))
    w("")
    vis_deg = q(
        f"""WITH d AS (SELECT pid, count(*) nx FROM (
                SELECT pid_a pid FROM candidate_pairs WHERE NOT same_supplier
                UNION ALL SELECT pid_b FROM candidate_pairs WHERE NOT same_supplier) s GROUP BY pid)
            SELECT (e.product_id IS NOT NULL) has_vis, count(*), count(*) FILTER (WHERE coalesce(d.nx,0)=0)
            FROM products p LEFT JOIN d ON d.pid = p.product_id
            LEFT JOIN product_embeddings e ON e.product_id = p.product_id AND e.embedding_visual IS NOT NULL
            WHERE {SELLABLE} GROUP BY 1 ORDER BY 1 DESC"""
    )
    w(table(["con embedding visual", "productos", "sin ningún candidato de otro proveedor", "%"],
            [["sí" if h else "no", fmt(c), fmt(z), pct(z, c)] for h, c, z in vis_deg]))
    w("")

    # ------------------------------------------------------------------ 3. title_core groups vs kNN lanes
    groups = q(
        f"""WITH g AS (SELECT title_core FROM products p WHERE {SELLABLE} AND title_core <> ''
                       GROUP BY 1 HAVING count(DISTINCT supplier_id) >= 2)
            SELECT g.title_core,
                   bool_or(c.lanes ? 'visual_knn') v,
                   bool_or(c.lanes ? 'title_knn_minilm') m,
                   bool_or(c.lanes ? 'title_knn_bge') b,
                   bool_or(c.lanes ? 'visual_knn' OR c.lanes ? 'title_knn_bge') vb,
                   bool_or(c.visual_cos IS NOT NULL) has_vis_pair,
                   bool_or(c.lanes ? 'title_core_exact') t
            FROM g JOIN products pa ON pa.title_core = g.title_core AND pa.is_active AND pa.listing_kind='PRODUCT'
            JOIN candidate_pairs c ON c.pid_a = pa.product_id AND NOT c.same_supplier AND c.title_core_equal
            GROUP BY g.title_core"""
    )
    (n_groups,), = q(
        f"SELECT count(*) FROM (SELECT title_core FROM products p WHERE {SELLABLE} AND title_core <> '' "
        "GROUP BY 1 HAVING count(DISTINCT supplier_id) >= 2) g"
    )
    gv = sum(1 for g in groups if g[1])
    gm = sum(1 for g in groups if g[2])
    gb = sum(1 for g in groups if g[3])
    gvb = sum(1 for g in groups if g[4])
    g_elig = sum(1 for g in groups if g[5])
    gv_elig = sum(1 for g in groups if g[5] and g[1])
    gt = sum(1 for g in groups if g[6])
    w("## 4. Acuerdo entre carriles: los grupos de `title_core` exacto entre proveedores\n")
    w(f"Grupos de `title_core` idéntico con ≥ 2 proveedores distintos (universo vendible): **{fmt(n_groups)}**. "
      "Un grupo cuenta como «encontrado» por un carril si al menos uno de sus pares entre proveedores "
      "está en ese carril.\n")
    w(table(["carril", "grupos encontrados", "% de los grupos"], [
        ["`title_core_exact` (por construcción)", fmt(gt), pct(gt, n_groups)],
        ["`title_knn_minilm` (MiniLM sobre `title_clean`, con variantes)", fmt(gm), pct(gm, n_groups)],
        ["`title_knn_bge` (bge-m3 sobre `title_clean`, con variantes)", fmt(gb), pct(gb, n_groups)],
        ["`visual_knn` (independiente del texto)", fmt(gv), pct(gv, n_groups)],
        ["`visual_knn` ∪ `title_knn_bge`", fmt(gvb), pct(gvb, n_groups)],
        ["`visual_knn`, solo grupos con algún par con visual en ambos lados", f"{fmt(gv_elig)} / {fmt(g_elig)}", pct(gv_elig, g_elig)],
    ]))
    w("")
    pr = q(
        """SELECT count(*),
                  count(*) FILTER (WHERE lanes ? 'title_knn_minilm'),
                  count(*) FILTER (WHERE lanes ? 'title_knn_bge'),
                  count(*) FILTER (WHERE visual_cos IS NOT NULL),
                  count(*) FILTER (WHERE visual_cos IS NOT NULL AND lanes ? 'visual_knn'),
                  count(*) FILTER (WHERE lanes ? 'phash'),
                  count(*) FILTER (WHERE jsonb_array_length(lanes) = 1)
           FROM candidate_pairs WHERE lanes ? 'title_core_exact' AND NOT same_supplier"""
    )[0]
    w("A nivel de par (pares entre proveedores del carril `title_core_exact`):\n")
    w(table(["concepto", "pares", "%"], [
        ["pares `title_core_exact` entre proveedores", fmt(pr[0]), "100 %"],
        ["… también en `title_knn_minilm`", fmt(pr[1]), pct(pr[1], pr[0])],
        ["… también en `title_knn_bge`", fmt(pr[2]), pct(pr[2], pr[0])],
        ["… con embedding visual en ambos", fmt(pr[3]), pct(pr[3], pr[0])],
        ["… de ellos, también en `visual_knn`", fmt(pr[4]), pct(pr[4], pr[3])],
        ["… también en `phash`", fmt(pr[5]), pct(pr[5], pr[0])],
        ["… solo en `title_core_exact`", fmt(pr[6]), pct(pr[6], pr[0])],
    ]))
    w("")
    vc = q("SELECT visual_cos FROM candidate_pairs WHERE lanes ? 'title_core_exact' AND NOT same_supplier AND visual_cos IS NOT NULL")
    w("Coseno visual de los pares `title_core_exact` entre proveedores (¿el mismo título es la misma foto?):\n")
    w(table(["n", "min", "p10", "p25", "p50", "p75", "p90", "p95", "p99", "max"],
            [[fmt(len(vc))] + quantiles([x[0] for x in vc])]))
    w("")

    # ------------------------------------------------------------------ 4. distributions
    w("## 5. Distribución de señales en pares entre proveedores\n")
    sig_rows = []
    for col in ["visual_cos", "visual_max_img", "title_cos_minilm", "title_cos_bge", "token_jaccard", "price_ratio"]:
        vals = [r[0] for r in q(f"SELECT {col} FROM candidate_pairs WHERE NOT same_supplier AND {col} IS NOT NULL")]
        sig_rows.append([f"`{col}`", fmt(len(vals))] + quantiles(vals))
    w(table(["señal", "n", "min", "p10", "p25", "p50", "p75", "p90", "p95", "p99", "max"], sig_rows))
    w("")
    bins = [0.0, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 0.98, 1.0001]
    hist_rows = []
    for col in ["visual_cos", "visual_max_img", "title_cos_minilm", "title_cos_bge"]:
        vals = np.asarray([r[0] for r in q(f"SELECT {col} FROM candidate_pairs WHERE NOT same_supplier AND {col} IS NOT NULL")])
        h, _ = np.histogram(np.clip(vals, 0, 1), bins=bins)
        hist_rows.append([f"`{col}`"] + [fmt(int(x)) for x in h])
    labels = [f"[{bins[i]:.2f},{min(bins[i+1],1):.2f}{']' if i == len(bins) - 2 else ')'}" for i in range(len(bins) - 1)]
    w("Histograma (pares entre proveedores):\n")
    w(table(["señal"] + labels, hist_rows))
    w("")
    # per-lane medians
    lane_rows = []
    for lane in LANES:
        vals = q(
            "SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY visual_cos), "
            "percentile_cont(0.5) WITHIN GROUP (ORDER BY title_cos_minilm), "
            "percentile_cont(0.5) WITHIN GROUP (ORDER BY title_cos_bge), "
            "percentile_cont(0.5) WITHIN GROUP (ORDER BY token_jaccard), "
            "avg(mutual_visual::int), avg(mutual_title::int) "
            "FROM candidate_pairs WHERE NOT same_supplier AND lanes ? %s", [lane])[0]
        lane_rows.append([f"`{lane}`"] + [fmt(v) if v is not None else "—" for v in vals[:4]]
                         + [pct(vals[4] or 0, 1), pct(vals[5] or 0, 1)])
    w("Medianas por carril (pares entre proveedores) y fracción de aristas mutuas:\n")
    w(table(["carril", "visual_cos p50", "title_cos_minilm p50", "title_cos_bge p50", "token_jaccard p50",
             "mutual_visual", "mutual_title"], lane_rows))
    w("")

    # ------------------------------------------------------------------ 5. phash
    ph = q(
        "SELECT count(*) FILTER (WHERE phash_min_hamming IS NOT NULL), "
        "count(*) FILTER (WHERE phash_min_hamming <= 4), "
        "count(*) FILTER (WHERE phash_min_hamming <= 4 AND NOT same_supplier), "
        "count(*) FILTER (WHERE phash_min_hamming = 0 AND NOT same_supplier), "
        "count(*) FILTER (WHERE phash_min_hamming <= 4 AND NOT same_supplier AND jsonb_array_length(lanes) = 1), "
        "count(*) FILTER (WHERE phash_min_hamming <= 4 AND NOT same_supplier AND NOT (lanes ? 'visual_knn')) "
        "FROM candidate_pairs"
    )[0]
    hcov = q(
        f"SELECT count(DISTINCT h.product_id) FROM image_hashes h JOIN products p ON p.product_id = h.product_id "
        f"WHERE h.status = 'OK' AND h.phash_int IS NOT NULL AND {SELLABLE}"
    ) if q("SELECT to_regclass('image_hashes') IS NOT NULL")[0][0] else [(0,)]
    w("## 6. pHash\n")
    w(table(["concepto", "valor"], [
        ["productos vendibles con ≥ 1 pHash OK (cobertura al momento del build/enrich)", fmt(hcov[0][0])],
        ["pares con `phash_min_hamming` calculado", fmt(ph[0])],
        ["pares con `phash_min_hamming ≤ 4`", fmt(ph[1])],
        ["… entre proveedores distintos", fmt(ph[2])],
        ["… entre proveedores con distancia 0 (misma foto)", fmt(ph[3])],
        ["… entre proveedores que SOLO encontró el carril pHash", fmt(ph[4])],
        ["… entre proveedores fuera de `visual_knn`", fmt(ph[5])],
    ]))
    w("")

    bands = q(
        "SELECT CASE WHEN visual_cos IS NULL THEN 'sin visual' WHEN visual_cos >= 0.953 THEN '4. ≥ 0.953' "
        "WHEN visual_cos >= 0.783 THEN '3. [0.783, 0.953)' WHEN visual_cos >= 0.6 THEN '2. [0.6, 0.783)' "
        "ELSE '1. < 0.6' END, count(*), count(*) FILTER (WHERE phash_min_hamming = 0), avg(visual_max_img) "
        "FROM candidate_pairs WHERE NOT same_supplier AND phash_min_hamming <= 4 GROUP BY 1 ORDER BY 1"
    )
    w("Pares entre proveedores con `phash_min_hamming ≤ 4` según su coseno visual de centroides "
      "(¿la foto casi idéntica confirma el producto?):\n")
    w(table(["banda visual_cos", "pares", "con distancia 0", "visual_max_img medio"],
            [[b, fmt(c), fmt(c0), fmt(float(m)) if m is not None else "—"] for b, c, c0, m in bands]))
    w("")

    # ------------------------------------------------------------------ 6. examples
    ex = q(
        """SELECT c.pid_a, c.pid_b, c.supplier_a, c.supplier_b, pa.title, pb.title,
                  pa.sale_price, pb.sale_price, c.visual_cos, c.title_cos_minilm, c.title_cos_bge,
                  c.title_core_equal, c.phash_min_hamming, c.visual_max_img
           FROM candidate_pairs c JOIN products pa ON pa.product_id = c.pid_a
           JOIN products pb ON pb.product_id = c.pid_b
           WHERE NOT c.same_supplier AND c.lanes ? 'visual_knn'
             AND (c.lanes ? 'title_knn_minilm' OR c.lanes ? 'title_knn_bge')
           ORDER BY md5(c.pid_a::text || '-' || c.pid_b::text || %s) LIMIT %s""",
        [str(args.seed), args.examples],
    )
    (n_inter,), = q(
        "SELECT count(*) FROM candidate_pairs WHERE NOT same_supplier AND lanes ? 'visual_knn' "
        "AND (lanes ? 'title_knn_minilm' OR lanes ? 'title_knn_bge')"
    )
    w(f"## 7. {len(ex)} ejemplos de `visual_knn ∩ title_knn` (entre proveedores)\n")
    w(f"Muestra pseudoaleatoria reproducible (orden por md5 con semilla {args.seed}) de los "
      f"{fmt(n_inter)} pares entre proveedores que están en `visual_knn` y en algún carril de título.\n")

    def money(x):
        return "—" if x is None else f"{int(x):,}"

    def clip(s, n=48):
        s = (s or "").replace("|", "/").strip()
        return s if len(s) <= n else s[: n - 1] + "…"

    w(table(["pid A (prov.)", "título A", "precio A", "pid B (prov.)", "título B", "precio B",
             "vis", "vis_img", "MiniLM", "bge", "core=", "pH"],
            [[f"{a} ({sa})", clip(ta), money(pa_), f"{b} ({sb})", clip(tb), money(pb_), fmt(v, 2), fmt(vi, 2),
              fmt(m, 2), fmt(bg, 2), "sí" if ce else "no", "—" if ph_ is None else ph_]
             for a, b, sa, sb, ta, tb, pa_, pb_, v, m, bg, ce, ph_, vi in ex]))
    w("")

    # ------------------------------------------------------------------ 7. winners at risk
    w("## 8. Candidatos a ganador afectados (riesgo H-018: duplicados perdidos)\n")
    w("Productos vendibles cuyo grupo de `title_core` exacto tiene ≤ 2 proveedores (por título serían "
      "UNIQUE/LOW). «Candidato nuevo» = candidato de un proveedor que **no** está ya en su grupo de "
      "`title_core`: un duplicado potencial que el conteo por título no ve.\n")
    risk_sql = f"""
        WITH grp AS MATERIALIZED (
              SELECT title_core, count(DISTINCT supplier_id) ns FROM products p WHERE {SELLABLE} GROUP BY 1),
            grp_sup AS MATERIALIZED (
              SELECT DISTINCT title_core, supplier_id FROM products p WHERE {SELLABLE}),
            base AS MATERIALIZED (
              SELECT p.product_id, p.title_core, g.ns, (e.product_id IS NOT NULL) has_vis
              FROM products p JOIN grp g ON g.title_core = p.title_core
              LEFT JOIN product_embeddings e ON e.product_id = p.product_id AND e.embedding_visual IS NOT NULL
              WHERE {SELLABLE} AND g.ns <= 2),
            nb AS MATERIALIZED (
              SELECT pid_a pid, supplier_b osup, visual_cos, visual_max_img, phash_min_hamming,
                     title_cos_minilm, token_jaccard FROM candidate_pairs WHERE NOT same_supplier
              UNION ALL
              SELECT pid_b, supplier_a, visual_cos, visual_max_img, phash_min_hamming,
                     title_cos_minilm, token_jaccard FROM candidate_pairs WHERE NOT same_supplier),
            nbx AS MATERIALIZED (
              SELECT nb.*, (nb.visual_cos >= 0.953 OR nb.phash_min_hamming <= 4
                            OR (nb.visual_cos >= 0.783 AND (nb.title_cos_minilm >= 0.867 OR nb.token_jaccard >= 0.81))
                           ) AS acc
              FROM nb),
            agg AS (
              SELECT b.product_id,
                     bool_or(nb.visual_cos >= 0.90) any90,
                     bool_or(nb.visual_cos >= 0.90 AND gs.title_core IS NULL) v90,
                     bool_or(nb.visual_cos >= 0.953 AND gs.title_core IS NULL) v953,
                     bool_or(nb.visual_max_img >= 0.95 AND gs.title_core IS NULL) vi95,
                     bool_or(nb.phash_min_hamming <= 4 AND gs.title_core IS NULL) h4,
                     bool_or((nb.visual_cos >= 0.90 OR nb.phash_min_hamming <= 4) AND gs.title_core IS NULL) any_,
                     bool_or(nb.acc AND gs.title_core IS NULL) acc,
                     count(DISTINCT nb.osup) FILTER (WHERE nb.visual_cos >= 0.90 AND gs.title_core IS NULL) extra90,
                     count(DISTINCT nb.osup) FILTER (WHERE nb.acc AND gs.title_core IS NULL) extra_acc
              FROM base b JOIN nbx nb ON nb.pid = b.product_id
              LEFT JOIN grp_sup gs ON gs.title_core = b.title_core AND gs.supplier_id = nb.osup
              GROUP BY b.product_id)
        SELECT b.ns, count(*), count(*) FILTER (WHERE b.has_vis),
               count(*) FILTER (WHERE a.any90), count(*) FILTER (WHERE a.v90), count(*) FILTER (WHERE a.v953),
               count(*) FILTER (WHERE a.vi95), count(*) FILTER (WHERE a.h4), count(*) FILTER (WHERE a.any_),
               count(*) FILTER (WHERE b.ns + coalesce(a.extra90, 0) >= 3),
               count(*) FILTER (WHERE b.ns + coalesce(a.extra90, 0) >= 6),
               count(*) FILTER (WHERE a.acc),
               count(*) FILTER (WHERE b.ns + coalesce(a.extra_acc, 0) >= 3)
        FROM base b LEFT JOIN agg a ON a.product_id = b.product_id
        GROUP BY b.ns ORDER BY b.ns"""
    risk = [tuple(int(x) for x in rr) for rr in q(risk_sql)]
    tot_r = tuple(int(x) for x in np.sum(np.array(risk, dtype=np.int64), axis=0)) if risk else (0,) * 13
    rrows, trows = [], []
    for i, rr in enumerate(risk + [tot_r]):
        ns, n, nv, any90, v90, v953, vi95, h4, any_, to3, to6, acc, acc3 = rr
        label = "**total ≤ 2**" if i == len(risk) else f"{ns} proveedor(es)"
        rrows.append([label, fmt(n), fmt(nv), f"{fmt(any90)} ({pct(any90, nv)})", f"{fmt(v90)} ({pct(v90, nv)})",
                      f"{fmt(v953)} ({pct(v953, nv)})", fmt(vi95), fmt(h4), f"{fmt(any_)} ({pct(any_, n)})",
                      f"{fmt(acc)} ({pct(acc, n)})"])
        trows.append([label, fmt(n), f"{fmt(to3)} ({pct(to3, n)})", f"{fmt(to6)} ({pct(to6, n)})",
                      f"{fmt(acc3)} ({pct(acc3, n)})"])
    w(table(["grupo title_core", "productos", "con visual", "≥1 candidato de otro proveedor visual_cos ≥ 0.90",
             "≥1 candidato NUEVO visual_cos ≥ 0.90", "… NUEVO ≥ 0.953 (aceptación D-041)",
             "NUEVO visual_max_img ≥ 0.95", "NUEVO phash ≤ 4", "NUEVO visual ≥ 0.90 o phash ≤ 4 (% de productos)",
             "NUEVO que aceptaría D-041 (% de productos)"], rrows))
    w("")
    w("Regla de aceptación D-041 aplicada a los candidatos nuevos: `visual_cos ≥ 0.953` o `phash_min_hamming ≤ 4` "
      "o (`visual_cos ≥ 0.783` y (`title_cos_minilm ≥ 0.867` o `token_jaccard ≥ 0.81`)). Los porcentajes de las "
      "columnas visuales son sobre productos con visual.")
    w("")
    w("Cambio de tier si los candidatos nuevos fuesen duplicados reales (sin juez): proveedores del grupo + "
      "proveedores nuevos distintos. Con `visual_cos ≥ 0.90` es una cota superior (precisión estimada 0.58 con "
      "prior 2 %, estudio de similitud T9b); con la regla D-041 es la estimación operativa.\n")
    w(table(["grupo title_core", "productos", "vis ≥ 0.90: pasarían a ≥ 3 proveedores", "vis ≥ 0.90: pasarían a ≥ 6",
             "D-041: pasarían a ≥ 3 proveedores"], trows))
    w("")

    # ------------------------------------------------------------------ 9. lane thresholds probe
    if not args.no_probe:
        from saturation_engine.services import retrieval as r

        w("## 9. Calibración de los umbrales de los carriles kNN\n")
        w("Se recalcula el kNN exacto entre proveedores (k = 50) de cada espacio y se mide, para cada umbral, "
          "el tamaño del carril (pares no ordenados entre proveedores) y su recall sobre **positivos plata "
          "independientes del texto**: pares entre proveedores con `visual_cos ≥ 0.953` o `phash_min_hamming ≤ 4` "
          "(aceptación automática de D-041). «Filas llenas» = fracción de productos cuyo vecino nº 50 ya supera "
          "el umbral (el top-k trunca).\n")
        uni = r.load_universe()
        pos = np.array(q("SELECT pid_a, pid_b FROM candidate_pairs WHERE NOT same_supplier "
                         "AND (visual_cos >= 0.953 OR phash_min_hamming <= 4)"), dtype=np.int64).reshape(-1, 2)
        pa, pb = uni.rows_for(pos[:, 0]), uni.rows_for(pos[:, 1])
        poskeys = r.pair_key(*r.canonical(pa, pb))
        w(f"Positivos plata: {fmt(len(poskeys))} pares.\n")
        rows = []
        spaces = [("visual (centroide SigLIP)", r.load_visual(uni), (0.70, 0.75, 0.78, 0.80, 0.85)),
                  ("MiniLM (`title_clean`)", r.load_title(uni, "emb_minilm"), (0.60, 0.65, 0.70, 0.75, 0.80)),
                  ("bge-m3 (`title_clean`)", r.load_title(uni, "emb_bge"), (0.60, 0.65, 0.70, 0.75, 0.80))]
        cos_rows = []
        for name, sp, ths in spaces:
            groups = uni.suppliers[sp.items]
            idx, sims = r.knn_cosine(sp.matrix, 50, 1024, groups=groups, exclude_same_group=True)
            cs = r.row_cosines(sp.matrix, sp.row_of, pa, pb)
            cs = cs[np.isfinite(cs)]
            cos_rows.append([name, fmt(len(cs))] + [f"{np.percentile(cs, p):.3f}" for p in (5, 10, 25, 50, 75)])
            rank1 = sims[:, 0][np.isfinite(sims[:, 0])]
            for th in ths:
                src, dst, rank, _ = r.knn_edges(idx, sims, th)
                lane = r.undirected_lane(sp.items[src], sp.items[dst], rank)
                rec = float(np.isin(poskeys, r.pair_key(lane.lo, lane.hi)).mean()) if len(poskeys) else 0.0
                full = float(((sims >= th).sum(1) == 50).mean())
                rows.append([name, f"{th:.2f}", fmt(len(lane)), f"{rec:.3f}", f"{full:.3f}",
                             f"{np.percentile(rank1, 50):.3f}"])
        w(table(["espacio", "umbral", "pares entre proveedores", "recall positivos plata", "filas llenas",
                 "p50 del vecino nº 1"], rows))
        w("")
        w("Coseno de los positivos plata en cada espacio (cuánto se parecen los títulos de dos listings que "
          "comparten foto):\n")
        w(table(["espacio", "n", "p5", "p10", "p25", "p50", "p75"], cos_rows))
        w("")

    text = "\n".join(md) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"written {args.out}")
    else:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # cp1252 when redirected (H-124)
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
