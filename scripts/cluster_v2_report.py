"""Evidence tables for clustering v2 (reads mse_dev; writes Markdown).

    py scripts/cluster_v2_report.py --before cv2.1-nj --after cv2.1 \
        --out docs/evidencia/cluster-v2/tablas.md

Every number of docs/evidencia/2026-09-25-cluster-v2.md comes from this script
(SQL over pair_decisions / clusters_v2 / cluster_membership_v2 / products) or from
the summary JSON written by ``build_clusters_v2 --summary-json``.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

import numpy as np  # noqa: E402
from django.db import connection  # noqa: E402

OUT: list[str] = []


def w(line: str = "") -> None:
    OUT.append(line)


def q(sql: str, params=None) -> list[tuple]:
    with connection.cursor() as cur:
        cur.execute(sql, params or [])
        return cur.fetchall()


def fmt(x) -> str:
    if x is None:
        return "—"
    if isinstance(x, float):
        return f"{x:,.3f}"
    if isinstance(x, int):
        return f"{x:,}"
    return str(x)


def table(headers: list[str], rows: list[list]) -> None:
    w("| " + " | ".join(headers) + " |")
    w("|" + "|".join("---" for _ in headers) + "|")
    for r in rows:
        w("| " + " | ".join(fmt(x) if not isinstance(x, str) else x.replace("|", "/") for x in r) + " |")
    w()


def money(x) -> str:
    return "—" if x is None else f"${float(x):,.0f}"


# =============================================================================
def sec_bands(before: str, after: str) -> None:
    w("## 1. Bandas sobre los pares entre proveedores")
    w()
    n_cross = q("SELECT count(*) FROM pair_decisions WHERE build_version=%s AND NOT same_supplier", [before])[0][0]
    n_same = q("SELECT count(*) FROM pair_decisions WHERE build_version=%s AND same_supplier", [before])[0][0]
    w(f"Pares en `pair_decisions` del build `{before}`: {n_cross + n_same:,} ({n_cross:,} entre proveedores, "
      f"{n_same:,} del mismo proveedor → banda `SAME_SUPPLIER`).")
    w()
    rows = q("""SELECT band, reason, count(*), avg(fused), min(fused), max(fused)
                FROM pair_decisions WHERE build_version=%s AND NOT same_supplier
                GROUP BY 1,2 ORDER BY 1, 3 DESC""", [before])
    table(["banda", "motivo", "pares", "% entre prov.", "fused medio", "fused mín", "fused máx"],
          [[b, r, n, f"{100 * n / n_cross:.2f} %", a, mi, ma] for b, r, n, a, mi, ma in rows])
    tot = Counter()
    for b, _r, n, *_ in rows:
        tot[b] += n
    table(["banda", "pares", "%"], [[b, n, f"{100 * n / n_cross:.2f} %"] for b, n in tot.most_common()])
    # fused histogram per band
    edges = [0.0, 0.5, 0.6, 0.7, 0.8, 0.85, 0.9, 0.95, 1.01]
    rows = q("""SELECT band, width_bucket(fused, %s) AS b, count(*) FROM pair_decisions
                WHERE build_version=%s AND NOT same_supplier AND fused IS NOT NULL GROUP BY 1,2 ORDER BY 1,2""",
             [edges, before])
    by = defaultdict(dict)
    for b, bucket, n in rows:
        by[b][bucket] = n
    labels = [f"[{edges[i]:.2f},{edges[i + 1]:.2f})" for i in range(len(edges) - 1)]
    table(["banda \\ fused"] + labels, [[b] + [by[b].get(i + 1, 0) for i in range(len(labels))] for b in sorted(by)])
    # gray queue
    rows = q("""SELECT judge_priority, no_visual, count(*), sum((fused >= 0.85)::int), sum((fused >= 0.80)::int)
                FROM pair_decisions WHERE build_version=%s AND band='GRAY' AND NOT same_supplier
                GROUP BY 1,2 ORDER BY 1,2""", [before])
    w("Cola gris (clase `a` = toca un clúster con ≤ 2 proveedores tras la pasada solo-ACCEPT):")
    w()
    table(["clase", "sin visual", "pares grises", "fused ≥ 0.85", "fused ≥ 0.80"], [list(r) for r in rows])
    if after:
        rows = q("""SELECT band_initial, band, reason, count(*) FROM pair_decisions
                    WHERE build_version=%s AND NOT same_supplier AND band_initial <> band
                    GROUP BY 1,2,3 ORDER BY 4 DESC""", [after])
        w(f"Cambios de banda en `{after}` (caché del juez, juez en vivo y scorer calibrado `SCORER_*`):")
        w()
        table(["banda inicial", "banda final", "motivo", "pares"], [list(r) for r in rows])


def sec_judge(after: str, summary: dict | None) -> None:
    w(f"## 2. Juez en la zona gris (build `{after}`)")
    w()
    rows = q("""SELECT judge_model, judge_mode, judge_prompt_version, judge_cached, judge_relation, band, count(*),
                       avg(judge_confidence)
                FROM pair_decisions WHERE build_version=%s AND judge_relation IS NOT NULL
                GROUP BY 1,2,3,4,5,6 ORDER BY 7 DESC""", [after])
    table(["modelo", "modo", "prompt", "caché", "relación", "banda final", "pares", "confianza media"],
          [list(r) for r in rows])
    rows = q("""SELECT judge_priority, band, count(*) FROM pair_decisions
                WHERE build_version=%s AND judge_relation IS NOT NULL GROUP BY 1,2 ORDER BY 1,2""", [after])
    table(["clase", "banda final", "pares juzgados"], [list(r) for r in rows])
    if summary:
        j = summary.get("judge", {})
        lv = j.get("live") or {}
        w("Estadísticas de la corrida (resumen JSON):")
        w()
        w("```json")
        w(json.dumps({k: j.get(k) for k in ("cache_rows", "cache_applied", "cache_trusted_models", "prompt_version",
                                            "listwise_prompt_version", "listwise", "text_model", "live_changes",
                                            "live_by_class")}, ensure_ascii=False, indent=1))
        w(json.dumps({k: lv.get(k) for k in ("n_batches", "n_text_pairs", "n_text_listwise_pairs",
                                             "n_text_single_pairs", "n_cached_hits", "n_failures", "text_call_s",
                                             "text_s_per_pair", "relations_text", "stopped", "elapsed_s",
                                             "errors")}, ensure_ascii=False, indent=1))
        w("```")
        w()


def cluster_stats(build: str) -> dict:
    rows = q("""SELECT c.cluster_id, c.n_listings, c.n_suppliers, c.competition_tier FROM clusters_v2 c
                WHERE c.build_version=%s AND c.level='PRODUCT'""", [build])
    sizes = np.array([r[1] for r in rows])
    nsup = np.array([r[2] for r in rows])
    tiers = Counter(r[3] for r in rows)
    tiers_p = Counter()
    for r in rows:
        tiers_p[r[3]] += r[1]
    rep = q("""SELECT m.cluster_id, count(*) - count(DISTINCT p.supplier_id)
               FROM cluster_membership_v2 m JOIN products p ON p.product_id = m.product_id
               WHERE m.build_version=%s AND m.level='PRODUCT' GROUP BY 1 HAVING count(*) > 1""", [build])
    pure = sum(1 for _, dup in rep if dup == 0)
    return {"sizes": sizes, "nsup": nsup, "tiers": tiers, "tiers_p": tiers_p, "purity": pure / max(1, len(rep)),
            "n_multi": len(rep)}


def sec_clusters(before: str, after: str) -> None:
    w("## 3. Clústeres PRODUCT")
    w()
    stats = {b: cluster_stats(b) for b in (before, after) if b}
    head = ["métrica"] + [f"`{b}`" for b in stats]
    rows = []

    def add(name, fn):
        rows.append([name] + [fn(s) for s in stats.values()])

    add("clústeres PRODUCT", lambda s: len(s["sizes"]))
    add("singletons", lambda s: int((s["sizes"] == 1).sum()))
    add("clústeres con ≥ 2 miembros", lambda s: int((s["sizes"] > 1).sum()))
    add("clústeres con ≥ 2 proveedores", lambda s: int((s["nsup"] >= 2).sum()))
    add("productos en clústeres con ≥ 2 proveedores", lambda s: int(s["sizes"][s["nsup"] >= 2].sum()))
    add("clústeres con ≥ 3 proveedores", lambda s: int((s["nsup"] >= 3).sum()))
    add("tamaño máximo", lambda s: int(s["sizes"].max()))
    add("p99 del tamaño (≥ 2 miembros)", lambda s: float(np.percentile(s["sizes"][s["sizes"] > 1], 99)))
    add("máx. proveedores en un clúster", lambda s: int(s["nsup"].max()))
    add("pureza (clústeres ≥ 2 miembros sin proveedor repetido)", lambda s: f"{s['purity']:.3f}")
    table(head, rows)
    edges = [(1, 1), (2, 2), (3, 3), (4, 5), (6, 10), (11, 20), (21, 50), (51, 200)]
    labs = ["1", "2", "3", "4–5", "6–10", "11–20", "21–50", "51–200"]
    w("Histograma de tamaño (listings por clúster PRODUCT):")
    w()
    table(["build"] + labs, [[f"`{b}`"] + [int(((s["sizes"] >= lo) & (s["sizes"] <= hi)).sum()) for lo, hi in edges]
                             for b, s in stats.items()])
    sedges = [(1, 1), (2, 2), (3, 5), (6, 10), (11, 1000)]
    slabs = ["1", "2", "3–5", "6–10", "> 10"]
    w("Proveedores distintos activos por clúster:")
    w()
    table(["build"] + slabs, [[f"`{b}`"] + [int(((s["nsup"] >= lo) & (s["nsup"] <= hi)).sum()) for lo, hi in sedges]
                              for b, s in stats.items()])
    order = ["UNIQUE", "LOW", "MEDIUM", "HIGH", "SATURATED"]
    w("Tiers (clústeres / listings):")
    w()
    table(["build"] + order, [[f"`{b}`"] + [f"{s['tiers'].get(t, 0):,} / {s['tiers_p'].get(t, 0):,}" for t in order]
                              for b, s in stats.items()])
    rows = q("""SELECT join_method, count(*) FROM cluster_membership_v2 WHERE build_version=%s AND level='PRODUCT'
                GROUP BY 1 ORDER BY 2 DESC""", [after or before])
    w(f"Método de unión de las membresías PRODUCT (`{after or before}`):")
    w()
    table(["join_method", "listings"], [list(r) for r in rows])


def members_of(cluster_id: int, limit: int = 8) -> list[tuple]:
    return q("""SELECT p.product_id, p.supplier_id, p.sale_price, COALESCE(p.title_clean, p.title), m.join_method
                FROM cluster_membership_v2 m JOIN products p ON p.product_id=m.product_id
                WHERE m.cluster_id=%s ORDER BY p.supplier_id, p.product_id LIMIT %s""", [cluster_id, limit])


def show_cluster(cid: int, title: str, n: int, s: int, tier: str, coh, limit: int = 6) -> None:
    mem = members_of(cid, 100)
    w(f"- **#{cid} «{title}»** — {n} listings, {s} proveedores, tier {tier}, coherencia {fmt(coh)}")
    for pid, sup, price, t, jm in mem[:limit]:
        w(f"  - {pid} · prov. {sup} · {money(price)} · {t[:60]} · `{jm}`")
    if len(mem) > limit:
        w(f"  - … {len(mem) - limit} listings más")


def sec_examples(build: str) -> None:
    w(f"## 4. Ejemplos de clústeres PRODUCT (`{build}`, muestra reproducible por md5)")
    w()
    w("### 4.1 Quince clústeres con ≥ 3 proveedores")
    w()
    rows = q("""SELECT cluster_id, canonical_title, n_listings, n_suppliers, competition_tier, coherence_mean
                FROM clusters_v2 WHERE build_version=%s AND level='PRODUCT' AND n_suppliers >= 3
                ORDER BY md5(cluster_id::text || 'cv2') LIMIT 15""", [build])
    for r in rows:
        show_cluster(*r)
    w()
    w("### 4.2 Diez clústeres con 2 proveedores")
    w()
    rows = q("""SELECT cluster_id, canonical_title, n_listings, n_suppliers, competition_tier, coherence_mean
                FROM clusters_v2 WHERE build_version=%s AND level='PRODUCT' AND n_suppliers = 2
                ORDER BY md5(cluster_id::text || 'cv2') LIMIT 10""", [build])
    for r in rows:
        show_cluster(*r)
    w()
    w("### 4.3 Los 5 clústeres más grandes")
    w()
    rows = q("""SELECT cluster_id, canonical_title, n_listings, n_suppliers, competition_tier, coherence_mean
                FROM clusters_v2 WHERE build_version=%s AND level='PRODUCT'
                ORDER BY n_listings DESC, n_suppliers DESC LIMIT 5""", [build])
    for r in rows:
        show_cluster(*r, limit=4)
    w()


def product_cluster(build: str) -> dict[int, tuple]:
    rows = q("""SELECT m.product_id, c.cluster_id, c.n_suppliers, c.competition_tier FROM cluster_membership_v2 m
                JOIN clusters_v2 c ON c.cluster_id=m.cluster_id
                WHERE m.build_version=%s AND m.level='PRODUCT'""", [build])
    return {r[0]: (r[1], r[2], r[3]) for r in rows}


def sec_judge_examples(before: str, after: str) -> None:
    w(f"## 5. Pares donde el juez o el scorer cambió el resultado (`{before}` → `{after}`)")
    w()
    pb, pa = product_cluster(before), product_cluster(after)
    rows = q("""SELECT d.pid_a, d.pid_b, d.fused, d.judge_relation, d.judge_confidence, d.judge_mode, d.judge_cached,
                       d.band, cp.visual_cos, cp.title_cos_minilm,
                       pa.title_clean, pa.supplier_id, pa.sale_price, pb.title_clean, pb.supplier_id, pb.sale_price,
                       d.reason, d.p_same, d.scorer_version
                FROM pair_decisions d
                JOIN candidate_pairs cp ON cp.pid_a=d.pid_a AND cp.pid_b=d.pid_b
                JOIN products pa ON pa.product_id=d.pid_a JOIN products pb ON pb.product_id=d.pid_b
                WHERE d.build_version=%s AND d.band_initial='GRAY' AND d.band IN ('ACCEPT','REJECT')
                ORDER BY (d.band='ACCEPT') DESC, d.fused DESC""", [after])
    changed = []
    for r in rows:
        a, b = r[0], r[1]
        before_t = (pb.get(a), pb.get(b))
        after_t = (pa.get(a), pa.get(b))
        tier_change = before_t[0] and after_t[0] and (before_t[0][2] != after_t[0][2] or before_t[1][2] != after_t[1][2])
        changed.append((bool(tier_change), r, before_t, after_t))
    changed.sort(key=lambda x: (not x[0], x[1][7] != "ACCEPT", -(x[1][2] or 0)))
    n_acc = sum(1 for c in changed if c[1][7] == "ACCEPT")
    n_rej = len(changed) - n_acc
    n_tier = sum(1 for c in changed if c[0])
    w(f"Pares grises decididos: {len(changed)} ({n_acc} ACCEPT, {n_rej} REJECT); en {n_tier} de ellos "
      f"cambió el tier de alguno de los dos listings.")
    w()
    for tier_change, r, bt, at in changed[:8]:
        (pid_a, pid_b, fused, rel, conf, mode, cached, band, vis, ttl, ta, sa, pra, tb, sb, prb, reason, ps, sver) = r
        who = (f"scorer {sver} p_same {ps:.4f}" if str(reason or "").startswith("SCORER") and ps is not None
               else f"juez {rel} {fmt(conf)}, modo {mode}{', caché' if cached else ''}")
        w(f"- **{pid_a} ↔ {pid_b}** → {band} ({who}); "
          f"fused {fmt(fused)}, visual {fmt(vis)}, título {fmt(ttl)}")
        w(f"  - A: «{(ta or '')[:60]}» · prov. {sa} · {money(pra)} — antes: clúster #{bt[0][0]} "
          f"({bt[0][1]} prov., {bt[0][2]}) → después: #{at[0][0]} ({at[0][1]} prov., {at[0][2]})")
        w(f"  - B: «{(tb or '')[:60]}» · prov. {sb} · {money(prb)} — antes: clúster #{bt[1][0]} "
          f"({bt[1][1]} prov., {bt[1][2]}) → después: #{at[1][0]} ({at[1][1]} prov., {at[1][2]})")
    w()


def sec_before_after(before: str, after: str) -> None:
    w(f"## 6. Antes / después (`{before}` → `{after}`)")
    w()
    pb, pa = product_cluster(before), product_cluster(after)
    trans = Counter()
    for pid, (cid, ns, tier) in pb.items():
        if pid in pa:
            trans[(tier, pa[pid][2])] += 1
    order = ["UNIQUE", "LOW", "MEDIUM", "HIGH", "SATURATED"]
    table(["antes \\ después"] + order, [[t0] + [trans.get((t0, t1), 0) for t1 in order] for t0 in order])
    changed = sum(n for (t0, t1), n in trans.items() if t0 != t1)
    w(f"Listings cuyo tier cambió: **{changed:,}** de {len(pb):,}.")
    # clusters <=2 in before whose products are now in >=3-supplier clusters
    clusters_before = defaultdict(list)
    for pid, (cid, ns, tier) in pb.items():
        clusters_before[cid].append((pid, ns))
    low_to_high = 0
    low_total = 0
    for cid, mem in clusters_before.items():
        if mem[0][1] <= 2:
            low_total += 1
            if any(pa.get(pid, (None, 0))[1] >= 3 for pid, _ in mem):
                low_to_high += 1
    w(f"Clústeres con ≤ 2 proveedores en `{before}`: {low_total:,}; de ellos **{low_to_high:,}** tienen ahora "
      f"algún listing en un clúster con ≥ 3 proveedores.")
    w()
    for build in (before, after):
        rows = q("""SELECT count(*) FILTER (WHERE n_suppliers <= 2), count(*) FILTER (WHERE n_suppliers_verified IS NOT NULL),
                           count(*) FILTER (WHERE n_suppliers <= 2 AND n_suppliers_verified IS NOT NULL)
                    FROM clusters_v2 WHERE build_version=%s AND level='PRODUCT'""", [build])
        w(f"- `{build}`: clústeres ≤ 2 proveedores {rows[0][0]:,}; con `n_suppliers_verified` {rows[0][1]:,} "
          f"(de ellos ≤ 2 proveedores: {rows[0][2]:,}).")
    w()


H005 = [
    ("Muñeco Baby Yoda peluche", "baby yoda"),
    ("Proyector astronauta", "proyector astronauta|astronauta proyector"),
    ("Cepillo secador one step", "one step|one-step"),
    ("Cámara espía A9", "espia.*a9|a9.*espia|camara a9|mini camara a9"),
    ("Audífonos F9", "audifonos.*f9|f9.*audifonos|aud.fonos.*f9"),
]


def sec_h005(build: str) -> None:
    w(f"## 7. Casos H-005 (`{build}`)")
    w()
    for name, pattern in H005:
        rows = q("""SELECT p.product_id, p.supplier_id, p.sale_price, COALESCE(p.title_clean, p.title),
                        c.cluster_id, c.n_suppliers, c.competition_tier, c.n_listings, m.join_method
                 FROM products p
                 JOIN cluster_membership_v2 m ON m.product_id=p.product_id AND m.build_version=%s AND m.level='PRODUCT'
                 JOIN clusters_v2 c ON c.cluster_id=m.cluster_id
                 WHERE lower(COALESCE(p.title_clean, p.title)) ~ %s
                 ORDER BY c.n_suppliers DESC, c.cluster_id, p.product_id""", [build, pattern])
        sups = {r[1] for r in rows}
        clusters = Counter(r[4] for r in rows)
        w(f"### {name} — patrón `{pattern}`")
        w()
        w(f"{len(rows)} listings de {len(sups)} proveedores en {len(clusters)} clústeres PRODUCT.")
        w()
        seen = set()
        trows = []
        for r in rows:
            if r[4] in seen:
                continue
            seen.add(r[4])
            hits = [x for x in rows if x[4] == r[4]]
            trows.append([f"#{r[4]}", r[7], r[5], r[6], len(hits), "; ".join(sorted({(x[3] or '')[:40] for x in hits}))[:120]])
        table(["clúster", "listings", "proveedores", "tier", "coinciden", "títulos"], trows[:10])


def sec_families(build: str) -> None:
    w(f"## 8. Nivel FAMILY (`{build}`)")
    w()
    rows = q("""SELECT count(*), sum(n_listings), count(concept_key), count(dominio_uso)
                FROM clusters_v2 WHERE build_version=%s AND level='FAMILY'""", [build])
    n, nl, nk, nd = rows[0]
    kids = q("""SELECT count(*), count(parent_id) FROM clusters_v2 WHERE build_version=%s AND level='PRODUCT'""", [build])[0]
    w(f"{n:,} familias con {nl or 0:,} listings; {nk} con `concept_key` real y {nd} con `dominio_uso`; "
      f"{kids[1]:,} de {kids[0]:,} clústeres PRODUCT tienen `parent`.")
    w()
    rows = q("""SELECT f.cluster_id, f.canonical_title, f.dominio_uso, f.n_listings, f.n_suppliers, count(c.cluster_id)
                FROM clusters_v2 f JOIN clusters_v2 c ON c.parent_id=f.cluster_id
                WHERE f.build_version=%s AND f.level='FAMILY'
                GROUP BY 1,2,3,4,5 ORDER BY 6 DESC, 4 DESC LIMIT 10""", [build])
    table(["familia", "título", "dominio", "listings", "proveedores", "clústeres PRODUCT"], [list(r) for r in rows])
    sizes = [r[0] for r in q("""SELECT count(*) FROM clusters_v2 c JOIN clusters_v2 f ON c.parent_id=f.cluster_id
                                WHERE f.build_version=%s GROUP BY f.cluster_id""", [build])]
    if sizes:
        sizes = np.array(sizes)
        w(f"Clústeres PRODUCT por familia: mediana {np.median(sizes):.0f}, p90 {np.percentile(sizes, 90):.0f}, "
          f"máx {sizes.max()}.")
        w()


def sec_chaining(build: str) -> None:
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    w(f"## 9. Diagnóstico: componentes conexas del grafo ACCEPT frente al average-linkage (`{build}`)")
    w()
    rows = q("""SELECT pid_a, pid_b FROM pair_decisions WHERE build_version=%s AND band='ACCEPT'""", [build])
    pids = sorted({p for r in rows for p in r})
    idx = {p: i for i, p in enumerate(pids)}
    a = np.array([idx[r[0]] for r in rows])
    b = np.array([idx[r[1]] for r in rows])
    g = coo_matrix((np.ones(len(a)), (a, b)), shape=(len(pids), len(pids)))
    nc, lab = connected_components(g, directed=False)
    sizes = np.bincount(lab)
    top = np.argsort(-sizes)[:3]
    w(f"Con las mismas aristas ACCEPT, las componentes conexas darían {nc:,} grupos; los tres mayores tienen "
      f"{', '.join(str(int(sizes[t])) for t in top)} listings (el average-linkage acota el mayor clúster a "
      f"{q('SELECT max(n_listings) FROM clusters_v2 WHERE build_version=%s AND level=%s', [build, 'PRODUCT'])[0][0]}).")
    w()
    comp = [pids[i] for i in np.flatnonzero(lab == top[0])]
    trows = q("""SELECT COALESCE(title_clean, title), count(*) FROM products WHERE product_id = ANY(%s)
                 GROUP BY 1 ORDER BY 2 DESC LIMIT 12""", [comp])
    w("Títulos más frecuentes de la componente mayor (lo que las componentes conexas habrían fusionado):")
    w()
    table(["título", "listings"], [[t[:60], n] for t, n in trows])
    ncl = q("""SELECT count(DISTINCT m.cluster_id) FROM cluster_membership_v2 m
               WHERE m.build_version=%s AND m.level='PRODUCT' AND m.product_id = ANY(%s)""", [build, comp])[0][0]
    w(f"El average-linkage reparte esa componente en {ncl} clústeres PRODUCT.")
    w()


def main() -> None:
    utf8_stdio()  # without --out the report ('≥ ↔ →') goes to stdout (H-181)
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", default="cv2.1-nj")
    ap.add_argument("--after", default="cv2.1")
    ap.add_argument("--summary-after", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--label-before", default="sin juez", help="what distinguishes --before (title)")
    ap.add_argument("--label-after", default="con juez", help="what distinguishes --after (title)")
    args = ap.parse_args()
    summary = None
    if args.summary_after and Path(args.summary_after).exists():
        summary = json.loads(Path(args.summary_after).read_text(encoding="utf-8"))
    w(f"# Tablas de clustering v2 — `{args.before}` ({args.label_before}) y `{args.after}` ({args.label_after})")
    w()
    w("Generado por `py scripts/cluster_v2_report.py` sobre `mse_dev`. No editar a mano.")
    w()
    sec_bands(args.before, args.after)
    sec_judge(args.after, summary)
    sec_clusters(args.before, args.after)
    sec_examples(args.after)
    sec_judge_examples(args.before, args.after)
    sec_before_after(args.before, args.after)
    sec_h005(args.after)
    sec_families(args.after)
    sec_chaining(args.after)
    text = "\n".join(OUT) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"escrito {args.out} ({len(OUT)} líneas)")
    else:
        sys.stdout.write(text)


if __name__ == "__main__":
    main()
