"""Informe de ``tipo-v1`` sobre un build ya medido (``score_type_competition``): entregables por nivel de competencia
del tipo y por clase de grupo («de catálogo» / «héroe», D-473) en las vistas 1…4 del explorador (con y sin ganancia
mínima), y las listas de la vista «hasta m» tal como las devuelve la API (misma vista, filtros y orden que la UI):
orden por defecto, «competencia del tipo: baja», ``ordering=score_type`` y **agrupando los tipos de catálogo**
(``group_catalog=1``). Solo lectura (llama a la vista de la API en proceso, sin servidor).

    py scripts/analysis/type_competition_report.py --build cv2.7 --m 2 --min-margin 20000 --top 20 --out informe.md
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db.models import Count, Q  # noqa: E402
from rest_framework.test import APIRequestFactory, force_authenticate  # noqa: E402

from saturation_engine.models import WinnerV2  # noqa: E402
from saturation_engine.views.v2.winners import WinnersV2View  # noqa: E402

LEVELS = ("low", "mid", "high")
LABEL = {"low": "baja", "mid": "media", "high": "alta", None: "sin determinar"}
KIND = {"catalog": "catálogo", "hero": "héroe", None: "—"}


def counts(build: str, min_margin: float | None) -> dict:
    out = {}
    for m in (1, 2, 3, 4):
        qs = WinnerV2.objects.filter(cluster__build_version=build, sat_view_m__isnull=False, sat_view_m__lte=m,
                                     gate_passed=True)
        if min_margin is not None:
            qs = qs.filter(value_margin_abs__gte=min_margin)
        agg = qs.aggregate(total=Count("id"), none=Count("id", filter=Q(type_level__isnull=True)),
                           catalog=Count("id", filter=Q(type_kind="catalog")),
                           hero=Count("id", filter=Q(type_kind="hero")),
                           catalog_groups=Count("type_group", filter=Q(type_kind="catalog"), distinct=True),
                           **{lv: Count("id", filter=Q(type_level=lv)) for lv in LEVELS})
        out[m] = agg
    return out


def api(params: dict) -> dict:
    user = SimpleNamespace(is_authenticated=True, is_staff=True, is_active=True, pk=0)
    req = APIRequestFactory().get("/api/v2/winners/", params)
    force_authenticate(req, user=user)
    resp = WinnersV2View.as_view()(req)
    resp.render()
    return resp.data


def row(i: int, c: dict) -> str:
    t = c.get("type_competition") or {}
    g = t.get("group") or {}
    x = c.get("explorer") or {}
    ex = "; ".join(f"«{(e.get('title') or '')[:34]}»" for e in (t.get("examples") or [])[:2])
    grp = "—"
    if g:
        grp = f"{KIND.get(g.get('kind'))} «{g.get("noun") or "sin sustantivo"}» {g.get('models')} mod. / {g.get('identities')} prov."
        if g.get("in_list") and g.get("kind") == "catalog":
            grp += f" · {g['in_list']} en la lista"
    return (f"| {i} | #{c['cluster_id']} | {(c.get('canonical_title') or '')[:44]} | {x.get('sale_price') or 0:,.0f} | "
            f"{x.get('margin_abs') or 0:,.0f} | {c['n_suppliers']} | "
            f"{t.get('suppliers') if t.get('suppliers') is not None else '—'} | {LABEL.get(t.get('level'))} | {grp} | {ex} |")


HEAD = ("| # | clúster | título | costo | ganancia | prov. producto | prov. tipo | competencia del tipo | grupo de tipo "
        "| ejemplos del tipo |\n|---:|---|---|---:|---:|---:|---:|---|---|---|")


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
    lines = [f"# Competencia del tipo y tipos de catálogo en el explorador — `{a.build}`", "",
             "Generado por `scripts/analysis/type_competition_report.py` (solo lectura). Entregables = en la vista y con "
             "la compuerta de valor (`gate_passed`). Las listas son las respuestas de la API (`/api/v2/winners/`) con "
             f"`max_suppliers={a.m}&deliverable=1&min_margin={a.min_margin:.0f}` y el parámetro de cada sección.", "",
             "## Entregables por nivel de competencia del tipo, clase de grupo y vista", "",
             "| vista | ganancia mínima | entregables | baja | media | alta | sin determinar | de catálogo (grupos) | héroe |",
             "|---|---|---:|---:|---:|---:|---:|---:|---:|"]
    for label, cc in (("—", c_all), (f"≥ {a.min_margin:,.0f}", c_mm)):
        for m in (1, 2, 3, 4):
            x = cc[m]
            t = x["total"] or 1
            lines.append(f"| {'1' if m == 1 else f'hasta {m}'} | {label} | {x['total']:,} | {x['low']:,} ({x['low'] / t:.0%}) "
                         f"| {x['mid']:,} ({x['mid'] / t:.0%}) | {x['high']:,} ({x['high'] / t:.0%}) | {x['none']:,} "
                         f"| {x['catalog']:,} ({x['catalog'] / t:.0%}; {x['catalog_groups']:,}) | {x['hero']:,} |")
    lines.append("")
    base = {"build": a.build, "max_suppliers": a.m, "deliverable": 1, "min_margin": int(a.min_margin),
            "page_size": a.top}
    sections = [
        ("orden por defecto (`score_m`): lo que vio el dueño", {}),
        ("**agrupando los tipos de catálogo** (`group_catalog=1`, D-473)", {"group_catalog": 1}),
        ("**solo productos héroe** (`type_kind=hero`)", {"type_kind": "hero"}),
        ("**competencia baja del tipo** (`type_level=low`)", {"type_level": "low"}),
        ("agrupando catálogo y `ordering=score_type` (misma seguridad: menos competencia del tipo primero)",
         {"group_catalog": 1, "ordering": "score_type"}),
    ]
    dump = {"counts_all": c_all, "counts_min_margin": c_mm, "lists": {}}
    for title, extra in sections:
        d = api({**base, **extra})
        lines += [f"## Los {a.top} primeros de «hasta {a.m}», ganancia ≥ {a.min_margin:,.0f}: {title}", "",
                  f"Total de la lista: {d['count']:,}" + (f"; conteos del tipo: {d.get('type_counts')}"
                                                          if d.get("type_counts") else ""), "",
                  HEAD] + [row(i, c) for i, c in enumerate(d["results"], 1)] + [""]
        dump["lists"][json.dumps(extra, sort_keys=True)] = {
            "count": d["count"], "type_counts": d.get("type_counts"),
            "results": [{"cluster_id": c["cluster_id"], "title": c.get("canonical_title"),
                         "cost": (c.get("explorer") or {}).get("sale_price"),
                         "margin": (c.get("explorer") or {}).get("margin_abs"), "n_suppliers": c["n_suppliers"],
                         "type": c.get("type_competition")} for c in d["results"]]}
    Path(a.out).write_text("\n".join(lines), encoding="utf-8")
    if a.json_out:
        Path(a.json_out).write_text(json.dumps(dump, indent=1, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"escrito {a.out}")


if __name__ == "__main__":
    main()
