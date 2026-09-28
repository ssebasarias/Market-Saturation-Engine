"""Informe de ``tipo-v1`` sobre un build ya medido (``score_type_competition``): entregables por nivel de competencia
del tipo en las vistas 1…4 del explorador (con y sin ganancia mínima) y las listas de la vista «hasta m» en el orden
de la API (``score_m``), con y sin el filtro «competencia del tipo: baja», y con ``ordering=score_type``. Solo lectura;
usa las mismas expresiones de orden que ``views/v2/winners.py``.

    py scripts/analysis/type_competition_report.py --build cv2.7 --m 2 --min-margin 20000 --top 20 --out informe.md
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db.models import Count, F, Q  # noqa: E402

from saturation_engine.models import WinnerV2  # noqa: E402
from saturation_engine.views.v2.winners import _band_expr, _m_ordering, _type_rank_expr  # noqa: E402

LEVELS = ("low", "mid", "high")
LABEL = {"low": "baja", "mid": "media", "high": "alta", None: "sin determinar"}


def counts(build: str, min_margin: float | None) -> dict:
    out = {}
    for m in (1, 2, 3, 4):
        qs = WinnerV2.objects.filter(cluster__build_version=build, sat_view_m__isnull=False, sat_view_m__lte=m,
                                     gate_passed=True)
        if min_margin is not None:
            qs = qs.filter(value_margin_abs__gte=min_margin)
        agg = qs.aggregate(total=Count("id"), none=Count("id", filter=Q(type_level__isnull=True)),
                           **{lv: Count("id", filter=Q(type_level=lv)) for lv in LEVELS})
        out[m] = agg
    return out


def top(build: str, m: int, min_margin: float | None, n: int, *, level: str | None = None,
        ordering: str = "score_m") -> list[WinnerV2]:
    qs = WinnerV2.objects.select_related("cluster").filter(cluster__build_version=build, sat_view_m__isnull=False,
                                                           sat_view_m__lte=m, gate_passed=True)
    if min_margin is not None:
        qs = qs.filter(value_margin_abs__gte=min_margin)
    if level:
        qs = qs.filter(type_level=level)
    qs = qs.annotate(x_band=_band_expr(f"p_le{m}"), x_type=_type_rank_expr())
    return list(qs.order_by(*_m_ordering(ordering, m), "id")[:n])


def row(i: int, w: WinnerV2) -> str:
    tb = w.type_breakdown or {}
    noun = tb.get("noun") or "—"
    ex = "; ".join(f"«{(e.get('title') or '')[:38]}»" for e in (tb.get("examples") or [])[:2])
    return (f"| {i} | #{w.cluster_id} | {(w.cluster.canonical_title or '')[:48]} | {w.value_sale_price or 0:,.0f} | "
            f"{w.value_margin_abs or 0:,.0f} | {w.n_suppliers} | {w.type_suppliers if w.type_suppliers is not None else '—'} "
            f"| {LABEL.get(w.type_level)} | {noun} | {tb.get('noun_suppliers') if tb.get('noun_suppliers') is not None else '—'} "
            f"| {ex} |")


HEAD = ("| # | clúster | título | costo | ganancia | prov. producto | prov. tipo | nivel | sustantivo | prov. sustantivo "
        "| ejemplos del tipo |\n|---:|---|---|---:|---:|---:|---:|---|---|---:|---|")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--m", type=int, default=2)
    ap.add_argument("--min-margin", type=float, default=20000.0)
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--out", required=True)
    ap.add_argument("--json-out", default="")
    a = ap.parse_args()
    c_all = counts(a.build, None)
    c_mm = counts(a.build, a.min_margin)
    lines = [f"# Competencia del tipo en el explorador — `{a.build}`", "",
             "Generado por `scripts/analysis/type_competition_report.py` (solo lectura). Entregables = en la vista y con "
             "la compuerta de valor (`gate_passed`).", "",
             "## Entregables por nivel y vista", "",
             "| vista | ganancia mínima | entregables | baja | media | alta | sin determinar |",
             "|---|---|---:|---:|---:|---:|---:|"]
    for label, cc in (("—", c_all), (f"≥ {a.min_margin:,.0f}", c_mm)):
        for m in (1, 2, 3, 4):
            x = cc[m]
            t = x["total"] or 1
            lines.append(f"| {'1' if m == 1 else f'hasta {m}'} | {label} | {x['total']:,} | {x['low']:,} ({x['low'] / t:.0%}) "
                         f"| {x['mid']:,} ({x['mid'] / t:.0%}) | {x['high']:,} ({x['high'] / t:.0%}) | {x['none']:,} |")
    lines.append("")
    m = a.m
    sections = [
        (f"Los {a.top} primeros de «hasta {m}», ganancia ≥ {a.min_margin:,.0f}, orden por defecto (`score_m`): lo que vio "
         "el dueño", None, "score_m"),
        (f"Los {a.top} primeros con **competencia baja del tipo** (misma vista y orden, `type_level=low`)", "low", "score_m"),
        (f"Los {a.top} primeros con `ordering=score_type` (misma seguridad: menos competencia del tipo primero)", None,
         "score_type"),
    ]
    dump = {"counts_all": c_all, "counts_min_margin": c_mm, "lists": {}}
    for title, level, ordering in sections:
        ws = top(a.build, m, a.min_margin, a.top, level=level, ordering=ordering)
        lines += [f"## {title}", "", HEAD] + [row(i, w) for i, w in enumerate(ws, 1)] + [""]
        dump["lists"][f"{ordering}:{level or 'all'}"] = [
            {"cluster_id": w.cluster_id, "title": w.cluster.canonical_title, "cost": w.value_sale_price,
             "margin": w.value_margin_abs, "n_suppliers": w.n_suppliers, "type_suppliers": w.type_suppliers,
             "type_level": w.type_level, "noun": (w.type_breakdown or {}).get("noun"),
             "noun_suppliers": (w.type_breakdown or {}).get("noun_suppliers")} for w in ws]
    Path(a.out).write_text("\n".join(lines), encoding="utf-8")
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(dump, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
