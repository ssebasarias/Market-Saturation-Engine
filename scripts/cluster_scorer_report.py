"""Tables for the calibrated scorer in clustering v2 + winners v2 (D-145, D-147…D-149).

    py scripts/cluster_scorer_report.py --before cv2.1 --after cv2.2 \
        --out docs/evidencia/cluster-v2/tablas-scorer-cv2.2.md

Reads ``mse_dev`` (read-only): ``pair_decisions`` / ``clusters_v2`` / ``cluster_membership_v2`` /
``products`` / ``pair_scores`` / ``winners_v2`` of both builds, and re-scores both builds with the
winners model (dry, nothing is written) with and without ``pair_scores`` to separate the effect of
the clustering (SCORER edges and rejections) from the effect of ``q = p_same``. ``q`` is pinned to
the persisted run of each build, as ``scripts/winners_report.py`` does. Every number of
``docs/evidencia/2026-09-25-cluster-v2-cv22.md`` comes from this script, ``cluster_v2_report.py``,
``winners_report.py`` or the JSON summaries of the commands.
"""

from __future__ import annotations

import argparse
import os
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402

from saturation_engine.models import WinnerV2  # noqa: E402
from saturation_engine.services.winners_v2 import config as wconfig  # noqa: E402
from saturation_engine.services.winners_v2.pair_scores import attach_pair_scores  # noqa: E402
from saturation_engine.services.winners_v2.scoring import load_build, score_build  # noqa: E402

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
        return f"{x:,.4f}" if abs(x) < 1 else f"{x:,.1f}"
    if isinstance(x, int):
        return f"{x:,}"
    return str(x)


def table(headers: list[str], rows: list[list]) -> None:
    w("| " + " | ".join(headers) + " |")
    w("|" + "|".join("---" for _ in headers) + "|")
    for r in rows:
        w("| " + " | ".join(fmt(x) if not isinstance(x, str) else x.replace("|", "/") for x in r) + " |")
    w()


def cdn(path: str | None) -> str:
    if not path:
        return "—"
    base = os.environ.get("IMAGE_CDN_BASE") or getattr(settings, "IMAGE_CDN_BASE", "") or ""
    url = path if path.startswith("http") else base.rstrip("/") + "/" + path.lstrip("/")
    return f"[foto]({url})"


# =============================================================================
# 1. bands
# =============================================================================
def sec_bands(before: str, after: str) -> None:
    w("## 1. Bandas entre proveedores: antes / después del scorer")
    w()
    rows = {b: dict(q("""SELECT band, count(*) FROM pair_decisions WHERE build_version=%s AND NOT same_supplier
                          GROUP BY 1""", [b])) for b in (before, after)}
    table(["banda", f"`{before}`", f"`{after}`", "diferencia"],
          [[band, rows[before].get(band, 0), rows[after].get(band, 0),
            f"{rows[after].get(band, 0) - rows[before].get(band, 0):+,}"] for band in ("ACCEPT", "GRAY", "REJECT")])
    src = q("""SELECT COALESCE(band_source, 'NULL (GRAY)'), band, count(*) FROM pair_decisions
               WHERE build_version=%s AND NOT same_supplier GROUP BY 1, 2 ORDER BY 3 DESC""", [after])
    w(f"`band_source` en `{after}` (qué decidió la banda final):")
    w()
    table(["band_source", "banda", "pares"], [list(r) for r in src])
    # what the scorer decided, by the reason the pair had before it (cv2.1 = same rules + same judge cache)
    rows = q("""SELECT b.reason, a.reason, count(*), avg(a.p_same), sum(a.p_same)
                FROM pair_decisions a JOIN pair_decisions b
                  ON b.pid_a = a.pid_a AND b.pid_b = a.pid_b AND b.build_version = %s
                WHERE a.build_version = %s AND NOT a.same_supplier AND b.band = 'GRAY'
                GROUP BY 1, 2 ORDER BY 1, 3 DESC""", [before, after])
    w(f"Los pares GRAY de `{before}` en `{after}` (motivo previo → motivo nuevo; Σ p = duplicados esperados):")
    w()
    table(["motivo en " + before, "motivo en " + after, "pares", "p media", "Σ p"], [list(r) for r in rows])
    rows = q("""SELECT judge_priority, no_visual, count(*), sum(p_same),
                       percentile_cont(0.5) WITHIN GROUP (ORDER BY p_same),
                       percentile_cont(0.9) WITHIN GROUP (ORDER BY p_same)
                FROM pair_decisions WHERE build_version=%s AND band='GRAY' AND NOT same_supplier
                GROUP BY 1, 2 ORDER BY 1, 2""", [after])
    w(f"Zona gris que queda en `{after}` (clase `a` = toca un clúster con ≤ 2 proveedores en la 1.ª pasada):")
    w()
    table(["clase", "sin visual", "pares", "Σ p", "p mediana", "p90"], [list(r) for r in rows])
    (n, s_p, pmax) = q("""SELECT count(*), sum(p_same), max(p_same) FROM pair_decisions
                         WHERE build_version=%s AND reason='SCORER_REJECT'""", [after])[0]
    w(f"- `SCORER_REJECT`: {n:,} pares, Σ p = {s_p:,.1f} duplicados esperados que se dan por distintos "
      f"(p máx {pmax:.6f}).")
    acc = q("""SELECT count(*), count(DISTINCT p_same), min(p_same), max(p_same), avg(fused), min(fused),
                      sum((no_visual)::int)
               FROM pair_decisions WHERE build_version=%s AND reason='SCORER_ACCEPT'""", [after])[0]
    w(f"- `SCORER_ACCEPT`: {acc[0]:,} pares; {acc[1]} valor(es) distinto(s) de p ({acc[2]:.6f}–{acc[3]:.6f}): "
      f"la isotónica es escalonada y el umbral 0.90 coincide con su último bloque; `fused` medio {acc[4]:.3f} "
      f"(mín {acc[5]:.3f}); sin visual: {acc[6]}.")
    nd = q("SELECT count(DISTINCT p_same) FROM pair_scores WHERE model_version='ps1'")[0][0]
    w(f"- `pair_scores` ps1 tiene {nd:,} valores distintos de `p_same` en 701,545 pares.")
    w()


# =============================================================================
# 2. clusters
# =============================================================================
def _clusters(build: str):
    rows = q("""SELECT c.cluster_id, c.n_suppliers, c.competition_tier, c.representative_product_id, c.n_listings,
                       c.canonical_title
                FROM clusters_v2 c WHERE c.build_version=%s AND c.level='PRODUCT'""", [build])
    info = {r[0]: {"k": r[1], "tier": r[2], "rep": r[3], "n": r[4], "title": r[5]} for r in rows}
    of = {}
    members = defaultdict(list)
    for cid, pid in q("""SELECT m.cluster_id, m.product_id FROM cluster_membership_v2 m
                         JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
                         WHERE c.build_version=%s AND c.level='PRODUCT' AND m.level='PRODUCT'""", [build]):
        of[pid] = cid
        members[cid].append(pid)
    return info, of, members


def sec_clusters(before: str, after: str) -> dict:
    w("## 2. Clústeres: qué cambió con las aristas y los rechazos del scorer")
    w()
    ib, ob, mb = _clusters(before)
    ia, oa, ma = _clusters(after)
    # intra-cluster SCORER edges of the after build
    scorer_pairs = q("""SELECT pid_a, pid_b, p_same FROM pair_decisions WHERE build_version=%s
                        AND reason='SCORER_ACCEPT'""", [after])
    merged = [(a, b) for a, b, _ in scorer_pairs if oa.get(a) is not None and oa.get(a) == oa.get(b)]
    with_scorer = {oa[a] for a, b in merged}
    w(f"- {len(scorer_pairs)} pares `SCORER_ACCEPT`; {len(merged)} quedaron dentro del mismo clúster PRODUCT de "
      f"`{after}` (el average-linkage no unió los otros {len(scorer_pairs) - len(merged)}); "
      f"{len(with_scorer)} clústeres de `{after}` contienen al menos una arista SCORER interna.")
    ks = Counter(ia[c]["k"] for c in with_scorer)
    w(f"- Proveedores de esos {len(with_scorer)} clústeres: "
      + ", ".join(f"{k}: {v}" for k, v in sorted(ks.items())) + ".")
    w()
    # cv2.1 clusters with <= 2 suppliers: where did their representative go?
    trans = Counter()
    gained_scorer = gained_other = 0
    examples = []
    for cid, c in ib.items():
        if c["k"] > 2:
            continue
        ca = oa.get(c["rep"])
        if ca is None:
            continue
        ka = ia[ca]["k"]
        trans[(c["k"], ka if ka <= 3 else "≥4")] += 1
        if ka > c["k"]:
            if ca in with_scorer:
                gained_scorer += 1
                examples.append((c, ia[ca], ca))
            else:
                gained_other += 1
    n_le2 = sum(1 for c in ib.values() if c["k"] <= 2)
    w(f"Clústeres de `{before}` con ≤ 2 proveedores: {n_le2:,}. Proveedores del clúster de `{after}` que contiene "
      f"a su representante:")
    w()
    table(["k en " + before, "k en " + after, "clústeres"],
          [[a, b, n] for (a, b), n in sorted(trans.items(), key=lambda t: (t[0][0], str(t[0][1])))])
    w(f"- **Ganaron proveedores {gained_scorer + gained_other:,}** de esos clústeres: {gained_scorer:,} en un clúster "
      f"con arista SCORER interna y {gained_other:,} sin ella (el average-linkage reordenó las fusiones).")
    # clusters that lost suppliers (order dependence of average-linkage)
    lost = []
    for cid, c in ib.items():
        if c["k"] < 3:
            continue
        ca = oa.get(c["rep"])
        if ca is not None and ia[ca]["k"] < c["k"]:
            lost.append((c, ia[ca]))
    w(f"- Clústeres de `{before}` con ≥ 3 proveedores cuyo representante quedó en un clúster con **menos** "
      f"proveedores en `{after}`: {len(lost)} (una arista nueva cambia el orden de fusión del average-linkage).")
    w()
    if examples:
        w("Ejemplos (≤ 2 proveedores que ganaron proveedores por una arista SCORER):")
        w()
        table(["título (" + before + ")", "k antes", "k después", "listings después", "título del clúster nuevo"],
              [[(c["title"] or "")[:55], c["k"], a["k"], a["n"], (a["title"] or "")[:55]]
               for c, a, _ in sorted(examples, key=lambda t: (-t[1]["k"], t[0]["title"] or ""))[:12]])
    if lost:
        table(["título (" + before + ")", "k antes", "k después"],
              [[(c["title"] or "")[:60], c["k"], a["k"]] for c, a in lost[:10]])
    return {"with_scorer": with_scorer, "of_after": oa, "of_before": ob}


def sec_examples(after: str, n: int = 10, seed: int = 20260925) -> None:
    w(f"## 3. Muestra de pares `SCORER_ACCEPT` para revisar a ojo (`{after}`, {n} al azar, semilla {seed})")
    w()
    rows = q("""SELECT d.pid_a, d.pid_b, d.p_same, cp.visual_cos, cp.title_cos_minilm, d.fused,
                       pa.title_clean, pa.supplier_id, pa.sale_price, pa.url_image_s3,
                       pb.title_clean, pb.supplier_id, pb.sale_price, pb.url_image_s3
                FROM pair_decisions d
                JOIN candidate_pairs cp ON cp.pid_a = d.pid_a AND cp.pid_b = d.pid_b
                JOIN products pa ON pa.product_id = d.pid_a JOIN products pb ON pb.product_id = d.pid_b
                WHERE d.build_version=%s AND d.reason='SCORER_ACCEPT' ORDER BY d.pid_a, d.pid_b""", [after])
    rnd = random.Random(seed)
    pick = sorted(rnd.sample(rows, min(n, len(rows))), key=lambda r: -(r[5] or 0))
    table(["#", "A (título · proveedor · precio)", "B (título · proveedor · precio)", "p_same", "visual", "título",
           "fused", "fotos"],
          [[i + 1, f"{(r[6] or '')[:45]} · {r[7]} · ${float(r[8] or 0):,.0f}",
            f"{(r[10] or '')[:45]} · {r[11]} · ${float(r[12] or 0):,.0f}", r[2], r[3], r[4], r[5],
            f"{cdn(r[9])} / {cdn(r[13])}"] for i, r in enumerate(pick)])
    w("Lectura a mano de la muestra: ver la evidencia (§4).")
    w()


# =============================================================================
# 4. winners
# =============================================================================
def _pinned_cfg(build: str, **over) -> dict:
    cfg = wconfig.merged(**over)
    pinned = WinnerV2.objects.filter(cluster__build_version=build).values_list("breakdown", flat=True).first()
    pp = (pinned or {}).get("params") or {}
    if pp.get("q_gray_fused_edges") == cfg["q_gray_fused_edges"] and pp.get("q_gray_tiers") is not None:
        cfg["q_gray_tiers_override"] = pp["q_gray_tiers"]
        cfg["q_accept_override"] = pp["q_accept_unmerged"]
        cfg["q_counts_override"] = pp["q_judged_counts"]
    return cfg


def _summ(res) -> dict:
    rows = res.rows
    cand = [r for r in rows if r.is_candidate]
    return {
        "cand": len(cand),
        "fdr": res.fdr.fdr,
        "cut": res.fdr.p_cutoff,
        "status": Counter(r.status for r in rows),
        "status_cand": Counter(r.status for r in cand),
        "naive": sum(1 for r in rows if 1 <= r.k <= 2),
        "e_extra_cand": sum(sum(u.q * u.size for u in r.evidence.units) for r in cand),
    }


def sec_winners(before: str, after: str) -> dict:
    w("## 4. Ganadores: efecto del clustering y efecto de `q = p_same` por separado")
    w()
    w("Las cuatro combinaciones se puntúan en seco con el mismo código (`winner_score` wv2.2, α = 0.10, π = 1, "
      "`q` por tramo fijada a la corrida persistida de cada build). «q por tramo» = sin `pair_scores` (wv2.2); "
      "«q = p_same» = wv2.3 (D-148).")
    w()
    out = {}
    datas = {}
    for build in (before, after):
        t0 = time.monotonic()
        data = load_build(build, progress=lambda m: None)
        datas[build] = data
        base = score_build(data, _pinned_cfg(build, use_pair_scores=False))
        info = attach_pair_scores(data, wconfig.WINNERS_V1)
        ps = score_build(data, _pinned_cfg(build))
        out[(build, "tier")] = (_summ(base), base)
        out[(build, "p")] = (_summ(ps), ps)
        print(f"  {build}: cargado y puntuado ×2 en {time.monotonic() - t0:.0f} s; pair_scores {info}", flush=True)
    rows = []
    for build in (before, after):
        for mode, label in (("tier", "q por tramo"), ("p", "q = p_same")):
            s = out[(build, mode)][0]
            rows.append([f"`{build}`", label, s["naive"], s["cand"], s["fdr"], s["cut"],
                         ", ".join(f"{k} {v:,}" for k, v in sorted(s["status"].items())),
                         ", ".join(f"{k} {v:,}" for k, v in sorted(s["status_cand"].items())),
                         s["e_extra_cand"]])
    table(["build", "q", "1–2 prov.", "candidatos α=0.10", "FDR del conjunto", "p_low de corte", "estados (todos)",
           "estados (candidatos)", "Σ q·tamaño en candidatos"], rows)
    persisted = {b: q("""SELECT count(*) FILTER (WHERE is_candidate), count(*), max(w.breakdown->'params'->>'version')
                         FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
                         WHERE c.build_version=%s""", [b])[0] for b in (before, after)}
    w("Filas persistidas en `winners_v2`: " + "; ".join(
        f"`{b}` {v[0]:,} candidatos de {v[1]:,} (modelo {v[2]})" for b, v in persisted.items()) + ".")
    w()
    return {"out": out, "datas": datas}


def sec_sensitivity(after: str, ctx: dict) -> None:
    data = ctx["datas"][after]
    w(f"## 5. Sensibilidad de los candidatos de `{after}` a la escala de p (¿y si ps1 subestima?)")
    w()
    rows = []
    for scale in (0.5, 1.0, 2.0, 5.0, 10.0):
        res = score_build(data, _pinned_cfg(after, q_gray_scale=scale))
        s = _summ(res)
        rows.append([f"p × {scale:g}", s["cand"], s["fdr"], s["status_cand"].get("PENDING", 0), s["e_extra_cand"]])
    s = ctx["out"][(after, "tier")][0]
    rows.append(["q por tramo (sin pair_scores)", s["cand"], s["fdr"], s["status_cand"].get("PENDING", 0),
                 s["e_extra_cand"]])
    table(["variante", "candidatos", "FDR del conjunto", "candidatos PENDING", "Σ q·tamaño en candidatos"], rows)
    # residual risk: scorer-rejected pairs that touch candidates and could add a supplier
    res = ctx["out"][(after, "p")][1]
    cand = {r.cluster_id for r in res.rows if r.is_candidate}
    s_rej = n_rej = 0
    touched = set()
    s_pend = n_pend = 0
    for c in data.clusters:
        if c.cluster_id not in cand:
            continue
        own = c.suppliers
        for p in c.pairs:
            _, sups = data.unit_of(p.other_pid, p.other_supplier)
            if not (frozenset(sups) - own):
                continue
            if p.reason == "SCORER_REJECT":
                n_rej += 1
                s_rej += p.p_same or 0.0
                touched.add(c.cluster_id)
            elif p.band == "GRAY" and p.was_gray and p.p_same is not None and p.reason != "SCORER_ACCEPT":
                n_pend += 1
                s_pend += p.p_same
    w(f"- Riesgo residual en los {len(cand):,} candidatos de `{after}`: {n_rej:,} pares `SCORER_REJECT` que podrían "
      f"añadir un proveedor tocan {len(touched):,} candidatos, con Σ p = {s_rej:,.1f} duplicados esperados que ya no "
      f"se cuentan; los {n_pend:,} pares grises pendientes suman Σ p = {s_pend:,.1f}.")
    w()


def sec_status_transitions(before: str, after: str, ctx: dict) -> None:
    w("## 6. Transiciones de estado de los candidatos (por el representante del clúster)")
    w()
    rb = ctx["out"][(before, "tier")][1]
    ra = ctx["out"][(after, "p")][1]
    by_b = {r.cluster_id: r for r in rb.rows}
    by_a = {r.cluster_id: r for r in ra.rows}
    rep_a = {c.cluster_id: c.representative_product_id for c in ctx["datas"][after].clusters}
    of_b = ctx["datas"][before].cluster_of
    trans = Counter()
    only_scorer_verified = 0
    for cid, r in by_a.items():
        if not r.is_candidate:
            continue
        cb = of_b.get(rep_a.get(cid))
        rbx = by_b.get(cb)
        prev = ("candidato " + rbx.status) if rbx is not None and rbx.is_candidate else (
            "no candidato" if rbx is not None else "—")
        trans[(prev, r.status)] += 1
        ev = r.evidence
        if r.status == "VERIFIED" and ev.n_gray_scored > 0 and ev.n_gray_judged == 0:
            only_scorer_verified += 1
    table([f"`{before}` (q por tramo)", f"`{after}` candidato (q = p_same)", "clústeres"],
          [[a, b, n] for (a, b), n in sorted(trans.items(), key=lambda t: -t[1])])
    w(f"- Candidatos VERIFIED de `{after}` cuyos pares grises resolvió solo el scorer (sin juez): "
      f"{only_scorer_verified:,}.")
    w()


def sec_top(before: str, after: str, ctx: dict, top: int = 20) -> None:
    w(f"## 7. Top-{top}: `{before}` frente a `{after}` (filas persistidas, `winner_score` wv2.2)")
    w()

    def persisted(build):
        return q("""SELECT w.rank, w.cluster_id, c.canonical_title, w.n_suppliers, w.p_low_saturation,
                           w.verification_status, c.representative_product_id, w.is_candidate
                    FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
                    WHERE c.build_version=%s""", [build])

    pb, pa = persisted(before), persisted(after)
    of_b, of_a = ctx["datas"][before].cluster_of, ctx["datas"][after].cluster_of
    by_b = {r[1]: r for r in pb}
    by_a = {r[1]: r for r in pa}
    top_a = sorted((r for r in pa if r[0] is not None), key=lambda r: r[0])[:top]
    top_b = sorted((r for r in pb if r[0] is not None), key=lambda r: r[0])[:top]
    rows = []
    for r in top_a:
        rb = by_b.get(of_b.get(r[6]))
        rows.append([r[0], (r[2] or "")[:50], r[3], r[4], r[5],
                     rb[0] if rb and rb[0] else ("no candidato" if rb else "—"),
                     rb[4] if rb else None, rb[5] if rb else "—"])
    table(["rank " + after, "título", "prov.", "p_low", "estado", "rank " + before, "p_low " + before,
           "estado " + before], rows)
    left = []
    for r in top_b:
        ra = by_a.get(of_a.get(r[6]))
        if ra is not None and ra[0] is not None and ra[0] <= top:
            continue
        left.append([r[0], (r[2] or "")[:50], r[3], r[4], r[5],
                     ra[0] if ra and ra[0] else ("no candidato" if ra else "—"), ra[4] if ra else None,
                     ra[5] if ra else "—", ra[3] if ra else None])
    w(f"Los del top-{top} de `{before}` que salieron del top-{top} de `{after}`:")
    w()
    table(["rank " + before, "título", "prov.", "p_low", "estado", "rank " + after, "p_low " + after,
           "estado " + after, "prov. " + after], left)
    inter = sum(1 for r in top_a if (rb := by_b.get(of_b.get(r[6]))) is not None and rb[0] and rb[0] <= top)
    w(f"- Coinciden {inter} de {top} (por el representante del clúster).")
    w()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", default="cv2.1")
    ap.add_argument("--after", default="cv2.2")
    ap.add_argument("--out", default="docs/evidencia/cluster-v2/tablas-scorer-cv2.2.md")
    args = ap.parse_args()
    t0 = time.monotonic()
    w(f"# Tablas — scorer calibrado en clustering y ganadores (`{args.before}` → `{args.after}`)")
    w()
    w("Generado por `py scripts/cluster_scorer_report.py` sobre `mse_dev` (solo lectura; la puntuación de "
      "ganadores es en seco). No editar a mano.")
    w()
    sec_bands(args.before, args.after)
    sec_clusters(args.before, args.after)
    sec_examples(args.after)
    ctx = sec_winners(args.before, args.after)
    sec_sensitivity(args.after, ctx)
    sec_status_transitions(args.before, args.after, ctx)
    sec_top(args.before, args.after, ctx)
    w(f"({time.monotonic() - t0:.0f} s)")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text("\n".join(OUT) + "\n", encoding="utf-8")
    print(f"escrito {args.out} ({len(OUT)} líneas) en {time.monotonic() - t0:.0f} s")


if __name__ == "__main__":
    main()
