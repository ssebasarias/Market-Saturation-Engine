"""Validación a mano de la **cabeza nueva** de la lista héroe (D-535, agente-concepto): ordenar por la medida de
concepto selecciona sus propios errores (un gancho débil da un conteo bajo y sube el producto), así que el criterio de
D-535 («ningún concepto con ≥ 10 identidades en el top-100») se comprueba con conteos ciegos del top-100 **después**
de reordenar, no con la medida. Lee los conteos de ``docs/evidencia/busqueda-concepto/anotaciones/conteo-part7…11``
(un representante por búsqueda distinta del top-100 de ``score_concept``), la medida actual de ``winners_v2`` y el
top-100 actual de la API. Solo lectura.

    py scripts/analysis/concept_head_validate.py --build cv2.7 --out docs/evidencia/busqueda-concepto/cabeza-validada-cv2.7.md
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from saturation_engine.models import WinnerV2  # noqa: E402
from saturation_engine.services.winners_v2 import concept_search as cs  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from concept_head_report import fetch  # noqa: E402

EV = Path(__file__).resolve().parents[2] / "docs" / "evidencia" / "busqueda-concepto"
TOL = 0.30


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.7")
    ap.add_argument("--parts", default="7,8,9,10,11")
    ap.add_argument("--top", type=int, default=100)
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    man = {}
    for n in a.parts.split(","):
        for f in glob.glob(str(EV / "anotaciones" / f"conteo-part{n}.json")):
            for x in json.loads(Path(f).read_text(encoding="utf-8")):
                man[int(x["cluster_id"])] = x
    ws = {w.cluster_id: w for w in WinnerV2.objects.filter(build_version=a.build, cluster_id__in=list(man))}
    # 1. the annotated clusters: measure (current rules) vs manual
    rows = []
    for cid, x in man.items():
        w = ws.get(cid)
        auto = w.concept_suppliers if w else None
        lvl = w.concept_level if w else None
        m = x["n_identidades"]
        rows.append({"cluster_id": cid, "auto": auto, "level": lvl, "manual": m, "range": x["rango"],
                     "concept": x["concepto"], "query": (w.concept_queries or [""])[0] if w else "",
                     "kind": (w.concept_breakdown or {}).get("kind") if w else None})
    det = [r for r in rows if r["level"]]
    within = sum(1 for r in det if abs(r["auto"] - r["manual"]) <= TOL * r["manual"] + 1e-9)
    same_lvl = sum(1 for r in det if r["level"] == cs.level_of(r["manual"]))
    fh = [r for r in det if r["level"] == "low" and r["manual"] > 6]
    fh10 = [r for r in det if r["level"] == "low" and r["manual"] >= 10]
    lowp = [r for r in det if r["level"] == "low"]
    # 2. the current top-N: manual count of each row (its cluster, or an annotated cluster with the same search)
    top, _ = fetch(a.build, "score_concept", a.top)
    by_query = {}
    for r in rows:
        by_query.setdefault(r["query"], r)
    lines_top = []
    ge10 = gt6 = annotated = 0
    for i, t in enumerate(top, 1):
        c = t.get("concept_competition") or {}
        q = (c.get("queries") or [""])[0]
        r = next((x for x in rows if x["cluster_id"] == t["cluster_id"]), None) or by_query.get(q)
        mv = r["manual"] if r else None
        if mv is not None:
            annotated += 1
            ge10 += mv >= 10
            gt6 += mv > 6
        lines_top.append(f"| {i} | {t['cluster_id']} | {(t.get('canonical_title') or '')[:44]} | «{q}» | "
                         f"{c.get('suppliers')} | {c.get('level') or 'sin det.'} | "
                         f"{'—' if mv is None else mv} | {'' if r is None else r['concept'][:50]} |")
    out = [f"# Validación ciega de la cabeza nueva (`{a.build}`, `ordering=score_concept`)", "",
           f"- Conteos a mano: {len(man)} clústeres (un representante por búsqueda distinta del top-100 reordenado "
           f"con las reglas de las 12:30; partes {a.parts}).",
           f"- Medida actual frente a la mano en esos {len(man)}: determinados {len(det)}; ±30 % {within}/{len(det)}; "
           f"mismo nivel {same_lvl}/{len(det)}; «≤ 3» con conteo manual > 6: **{len(fh)}** de {len(lowp)} "
           f"(≥ 10: {len(fh10)}).",
           f"- Top-{a.top} actual: {annotated} filas con conteo manual (propio o de la misma búsqueda); conceptos con "
           f"**≥ 10 identidades a mano: {ge10}**; con > 6: {gt6}.", "",
           "## Falsos «≤ 3» (conteo manual > 6)", ""]
    out += [f"- {r['cluster_id']} «{r['query']}»: medida {r['auto']}, a mano {r['manual']} {r['range']} — {r['concept']}"
            for r in sorted(fh, key=lambda r: -r["manual"])]
    out += ["", f"## Top-{a.top} actual con su conteo a mano", "",
            "| # | clúster | título | búsqueda | medida | nivel | a mano | concepto del anotador |",
            "|---:|---:|---|---|---:|---|---:|---|"] + lines_top
    out += ["", "## Los clústeres anotados", "", "| clúster | búsqueda | tipo | medida | nivel | a mano | rango |",
            "|---:|---|---|---:|---|---:|---|"]
    out += [f"| {r['cluster_id']} | «{r['query']}» | {r['kind']} | {r['auto']} | {r['level'] or 'sin det.'} | "
            f"{r['manual']} | {r['range']} |" for r in sorted(rows, key=lambda r: r["cluster_id"])]
    txt = "\n".join(out) + "\n"
    if a.out:
        Path(a.out).write_text(txt, encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
