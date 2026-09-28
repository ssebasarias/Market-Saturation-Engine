"""Efecto de ``concepto-v1`` en la lista héroe (D-535, agente-concepto): cuántos héroe «hasta 2» tienen un concepto
con > 6 y > 12 identidades, el top-40 antes (``score_m``) y después (``score_concept``) y el criterio de D-535 (ningún
concepto con ≥ 10 identidades en el top-100). Lee la API real (``WinnersV2View``) con los filtros de la vista por
defecto de /v2/ganadores (``max_suppliers=2&deliverable=1&exclude_catalog=1``). Solo lectura.

    py scripts/analysis/concept_head_report.py --build cv2.7 --out docs/evidencia/busqueda-concepto/cabeza-cv2.7.md
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from types import SimpleNamespace  # noqa: E402

from rest_framework.test import APIRequestFactory, force_authenticate  # noqa: E402

from saturation_engine.models import WinnerV2  # noqa: E402
from saturation_engine.views.v2.winners import WinnersV2View  # noqa: E402

USER = SimpleNamespace(is_authenticated=True, is_staff=True, is_active=True, pk=0)
BASE = "max_suppliers=2&deliverable=1&exclude_catalog=1"


def fetch(build: str, ordering: str, top: int, extra: str = "") -> tuple[list[dict], dict]:
    f = APIRequestFactory()
    rows, meta, page = [], {}, 1
    while len(rows) < top:
        req = f.get(f"/api/v2/winners/?build={build}&{BASE}&ordering={ordering}&page_size=100&page={page}{extra}")
        force_authenticate(req, user=USER)
        r = WinnersV2View.as_view()(req)
        r.render()
        d = json.loads(r.content)
        if not meta:
            meta = {k: v for k, v in d.items() if k != "results"}
        res = d.get("results") or []
        if not res:
            break
        rows.extend(res)
        page += 1
    return rows[:top], meta


def cc(r: dict) -> dict:
    return r.get("concept_competition") or {}


def line(i: int, r: dict) -> str:
    c = cc(r)
    n = c.get("suppliers")
    lvl = c.get("level") or "sin det."
    q = (c.get("queries") or [""])[0]
    t = (r.get("canonical_title") or "").replace("|", "/")[:48]
    return f"| {i} | {r['cluster_id']} | {t} | {r.get('n_suppliers')} | «{q}» | {n} | {lvl} |"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--top", type=int, default=100)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    b = a.build
    qs = WinnerV2.objects.filter(build_version=b, sat_view_m__isnull=False, sat_view_m__lte=2, gate_passed=True) \
        .exclude(type_kind="catalog")
    tot = qs.count()
    measured = qs.exclude(concept_version=None)
    det = measured.exclude(concept_level=None)
    lv = Counter(measured.values_list("concept_level", flat=True))
    gt6 = det.filter(concept_suppliers__gt=6).count()
    gt12 = det.filter(concept_suppliers__gt=12).count()
    le2 = qs.filter(n_suppliers__lte=2)
    before, meta = fetch(b, "score_m", a.top)
    after, meta2 = fetch(b, "score_concept", a.top)
    ge10_before = [r for r in before if cc(r).get("level") and (cc(r).get("suppliers") or 0) >= 10]
    ge10_after = [r for r in after if cc(r).get("level") and (cc(r).get("suppliers") or 0) >= 10]
    und_after = [r for r in after if cc(r) and not cc(r).get("level")]
    lines = [f"# concepto-v1 en la lista héroe de `{b}` (vista por defecto: hasta 2, con valor, sin tipos de catálogo)", "",
             f"- Héroe «hasta 2» con la compuerta de valor: **{tot:,}** (todos «≤ 2 proveedores» vistos: "
             f"{le2.count():,}); medidos {measured.count():,}.",
             f"- Nivel del concepto: ≤ 3 {lv.get('low', 0):,} · 4–6 {lv.get('mid', 0):,} · 7–12 {lv.get('high', 0):,} · "
             f"> 12 {lv.get('saturated', 0):,} · sin determinar {lv.get(None, 0):,}.",
             f"- Con concepto determinado de **> 6 identidades: {gt6:,}** ({100 * gt6 / max(tot, 1):.1f} %); "
             f"**> 12: {gt12:,}** ({100 * gt12 / max(tot, 1):.1f} %).",
             f"- Criterio de D-535 (ningún concepto con ≥ 10 identidades en el top-{a.top}): antes (`score_m`) "
             f"**{len(ge10_before)}**; después (`score_concept`) **{len(ge10_after)}**; sin determinar en el top-{a.top} "
             f"después: {len(und_after)}.",
             f"- `meta.concept_counts` de la API: {json.dumps(meta2.get('concept_counts'), ensure_ascii=False)}", "",
             "## Top-40 antes (`ordering=score_m`)", "",
             "| # | clúster | título | prov. vistos | búsqueda | identidades del concepto | nivel |", "|---:|---:|---|---:|---|---:|---|"]
    lines += [line(i, r) for i, r in enumerate(before[:40], 1)]
    lines += ["", "## Top-40 después (`ordering=score_concept`, orden por defecto propuesto en D-541)", "",
              "| # | clúster | título | prov. vistos | búsqueda | identidades del concepto | nivel |",
              "|---:|---:|---|---:|---|---:|---|"]
    lines += [line(i, r) for i, r in enumerate(after[:40], 1)]
    if ge10_before:
        lines += ["", f"## Conceptos con ≥ 10 identidades en el top-{a.top} antes", ""]
        lines += [f"- #{before.index(r) + 1} {r['cluster_id']} {r.get('canonical_title')}: «{(cc(r).get('queries') or [''])[0]}» "
                  f"{cc(r).get('suppliers')}" for r in ge10_before]
    if ge10_after:
        lines += ["", f"## Conceptos con ≥ 10 identidades en el top-{a.top} después", ""]
        lines += [f"- #{after.index(r) + 1} {r['cluster_id']} {r.get('canonical_title')}: «{(cc(r).get('queries') or [''])[0]}» "
                  f"{cc(r).get('suppliers')}" for r in ge10_after]
    txt = "\n".join(lines) + "\n"
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(txt, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
