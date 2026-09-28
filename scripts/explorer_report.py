"""Informe del explorador por saturación ``sat-v1`` (D-420…D-429) de un build: cuántos productos hay por «≤ m
proveedores», cuántos son entregables, por k, y una muestra por m. Solo lectura sobre las columnas que escribió
``score_winners_v2 --explorer | --explorer-only`` (migración 0025).

    py scripts/explorer_report.py --build cv2.7 --out docs/evidencia/explorador-saturacion/informe-cv2.7.md
    py scripts/explorer_report.py --build cv2.7 --min-margin 20000 --sample 10

La muestra por m son los entregables que **añade** el chip m (``sat_view_m = m``: seguros con ≤ m proveedores pero no
con ≤ m − 1), en el orden de la vista (``score_m`` = banda de P(S ≤ m) + ``value_score``) y con ganancia ≥
``--min-margin`` (20,000 COP por defecto, D-393). Además, los primeros entregables con k = 2, 3 y 4 proveedores vistos en
la vista 4. Títulos con dígitos largos enmascarados (``tester_export.mask_personal``); sin nombres de proveedores ni de
usuarios.
"""

from __future__ import annotations

import argparse
import os
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.services.winners_v2 import ranking as rk  # noqa: E402
from saturation_engine.services.winners_v2.tester_export import mask_personal  # noqa: E402

M_VALUES = (1, 2, 3, 4)
EDGES = rk.RANKINGS[rk.RANKING_V2]["order"]["lfdr_edges"]


def band_sql(field: str) -> str:
    n = len(EDGES)
    whens = " ".join(f"WHEN {field} >= {1.0 - e - 1e-12!r} THEN {n - i}" for i, e in enumerate(EDGES))
    return f"(CASE {whens} ELSE 0 END)"


def rows(sql: str, params: list) -> list[tuple]:
    with connection.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchall()


def money(x) -> str:
    return "—" if x is None else f"{float(x):,.0f}"


def pct(x) -> str:
    return "—" if x is None else f"{100 * float(x):.0f} %"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--build", required=True)
    ap.add_argument("--min-margin", type=float, default=20000.0, help="ganancia mínima de la muestra (COP)")
    ap.add_argument("--sample", type=int, default=10)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    b = a.build
    base = ("FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id "
            "WHERE c.build_version = %s AND c.level = 'PRODUCT'")
    ver = rows(f"SELECT w.explorer_version, COUNT(*) {base} AND w.explorer_version IS NOT NULL "
               "GROUP BY 1", [b])
    if not ver:
        print(f"el build {b} no tiene columnas del explorador (score_winners_v2 --explorer-only)", file=sys.stderr)
        return 2
    out = [f"# Explorador por saturación en `{b}`", "",
           f"Generado por `scripts/explorer_report.py --build {b} --min-margin {a.min_margin:.0f} --sample {a.sample}` "
           f"el {datetime.now().astimezone().isoformat(timespec='seconds')} (solo lectura; `mse_dev`). Versión: "
           + ", ".join(f"`{v}` ({n:,} clústeres)" for v, n in ver) + ".", ""]
    # ── counts ──
    out += ["## 1. Productos por «≤ m proveedores»", "",
            "| m | en la vista | entregables | … con ganancia ≥ " + money(a.min_margin) + " | entregables k=1 | k=2 | k=3 | "
            "k=4 | nuevos en m (entregables) | P(S ≤ m) media de la vista |", "|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for m in M_VALUES:
        r = rows(f"""SELECT COUNT(*), COUNT(*) FILTER (WHERE w.gate_passed),
                            COUNT(*) FILTER (WHERE w.gate_passed AND w.value_margin_abs >= %s),
                            COUNT(*) FILTER (WHERE w.gate_passed AND w.n_suppliers = 1),
                            COUNT(*) FILTER (WHERE w.gate_passed AND w.n_suppliers = 2),
                            COUNT(*) FILTER (WHERE w.gate_passed AND w.n_suppliers = 3),
                            COUNT(*) FILTER (WHERE w.gate_passed AND w.n_suppliers = 4),
                            COUNT(*) FILTER (WHERE w.gate_passed AND w.sat_view_m = %s),
                            AVG(w.p_le{m})
                     {base} AND w.sat_view_m IS NOT NULL AND w.sat_view_m <= %s""", [a.min_margin, m, b, m])[0]
        out.append(f"| {m} | {r[0]:,} | {r[1]:,} | {r[2]:,} | {r[3]:,} | {r[4]:,} | {r[5]:,} | {r[6]:,} | {r[7]:,} | "
                   f"{float(r[8] or 0):.3f} |")
    out += ["", "«Entregable» = pasa la compuerta de valor del build (`gate_passed`); la vista 2 es la lista del tester "
            "(candidatos v1). «Nuevos en m» = entran con ≤ m pero no con ≤ m − 1.", ""]
    # ── P(S ≤ m) by k over every scored cluster (not only the views) ──
    out += ["## 2. P(S ≤ m) media por k observado (todos los clústeres con explorador)", "",
            "| k | clústeres | P(S≤1) | P(S≤2) | P(S≤3) | P(S≤4) | con P(S≤4) ≥ 0.8 | en alguna vista | origen de P |",
            "|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for k, n, p1, p2, p3, p4, hi4, inview, src in rows(
            f"""SELECT w.n_suppliers, COUNT(*), AVG(w.p_le1), AVG(w.p_le2), AVG(w.p_le3), AVG(w.p_le4),
                       COUNT(*) FILTER (WHERE w.p_le4 >= 0.8), COUNT(w.sat_view_m),
                       string_agg(DISTINCT w.explorer_breakdown->>'p_source', ', ')
                {base} AND w.explorer_version IS NOT NULL GROUP BY 1 ORDER BY 1""", [b]):
        out.append(f"| {k} | {n:,} | {float(p1 or 0):.3f} | {float(p2 or 0):.3f} | {float(p3 or 0):.3f} | "
                   f"{float(p4 or 0):.3f} | {hi4:,} | {inview:,} | {src} |")
    out += ["", "Las filas `upper_bound` guardan una cota superior (unidades pendientes truncadas, §14.3): la media de "
            "P(S ≤ m) de esas filas está sesgada hacia arriba y no entran en ninguna vista salvo la 2.", ""]
    # ── samples ──
    cols = ("w.cluster_id, c.canonical_title, w.n_suppliers, w.explorer_breakdown->'s_ci90', w.p_le{m}, "
            "{band} + COALESCE(w.value_score, 0), w.value_sale_price, "
            "w.explorer_breakdown->'gate'->'values'->>'suggested_price', w.value_margin_abs, w.value_margin_rel, "
            "w.demand_users, w.is_candidate")
    head = ("| # | cluster | título | k visto | probable (90 %) | P(S ≤ m) | puntaje | costo | sugerido | ganancia | "
            "margen | dropshippers con inventario | tester |")
    sep = "|---:|---:|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---|"

    def table(sql_rows):
        lines = [head, sep]
        for i, (cid, t, k, ci, p, sc, sale, sugg, mg, rel, dem, cand) in enumerate(sql_rows, 1):
            ci = ci if isinstance(ci, list) else (__import__("json").loads(ci) if ci else None)
            rng = "—" if not ci else (f"{ci[0]}" if ci[0] == ci[1] else f"{ci[0]}–{ci[1]}")
            lines.append(f"| {i} | {cid} | {mask_personal(t or '').replace('|', '/')[:60]} | {k} | {rng} | "
                         f"{float(p):.3f} | {float(sc):.4f} | {money(sale)} | {money(sugg)} | {money(mg)} | {pct(rel)} | "
                         f"{dem or 0} | {'sí' if cand else 'no'} |")
        return lines

    out += ["## 3. Muestra por m: lo que añade cada chip", "",
            f"Entregables con `sat_view_m = m` y ganancia ≥ {money(a.min_margin)} COP, en el orden de la vista m "
            "(puntaje, luego P(S ≤ m), luego `cluster_id`). Para m = 1 es la cabeza de la vista.", ""]
    for m in M_VALUES:
        r = rows(f"""SELECT {cols.format(m=m, band=band_sql(f'w.p_le{m}'))} {base}
                     AND w.sat_view_m = %s AND w.gate_passed AND w.value_margin_abs >= %s
                     ORDER BY 6 DESC, 5 DESC, w.cluster_id LIMIT %s""", [b, m, a.min_margin, a.sample])
        out += [f"### m = {m}", ""] + table(r) + [""]
    out += ["## 4. Entregables con 2, 3 y 4 proveedores vistos (vista 4)", ""]
    for k in (2, 3, 4):
        r = rows(f"""SELECT {cols.format(m=4, band=band_sql('w.p_le4'))} {base}
                     AND w.sat_view_m IS NOT NULL AND w.gate_passed AND w.n_suppliers = %s AND w.value_margin_abs >= %s
                     ORDER BY 6 DESC, 5 DESC, w.cluster_id LIMIT %s""", [b, k, a.min_margin, a.sample])
        out += [f"### k = {k}", ""] + (table(r) if r else ["Ninguno: ningún clúster con k = "
                                                           f"{k} alcanza P(S ≤ 4) suficiente para la vista 4."]) + [""]
    text = "\n".join(out) + "\n"
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text, encoding="utf-8")
        print(f"escrito {a.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
