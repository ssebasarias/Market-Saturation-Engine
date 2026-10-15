"""Cabeza de ``?orden=exito`` antes y después de escribir ``concepto-v2`` (agente-concepto-v2). Lee dos respuestas de la
API guardadas con ``scripts/analysis/exito_api_local.py`` y la copia de ``concept_*`` de v1.1
(``raw_data/concepto-v2/v11-cv2.9.csv``), y escribe la tabla de cambios y la distribución de niveles. Solo lectura.

    py scripts/analysis/concepto_v2_cabeza.py --antes docs/evidencia/concepto-v2/api-cabeza-antes.json \
        --despues docs/evidencia/concepto-v2/api-cabeza-despues.json --v11 <checkout>/raw_data/concepto-v2/v11-cv2.9.csv \
        --build cv2.9 --out docs/evidencia/concepto-v2/cabeza.md
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from saturation_engine.services.winners_v2 import concept_search as cs  # noqa: E402

LV = (*cs.LEVELS, None)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--antes", required=True)
    ap.add_argument("--despues", required=True)
    ap.add_argument("--v11", required=True)
    ap.add_argument("--build", default="cv2.9")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    before = json.loads(Path(a.antes).read_text(encoding="utf-8"))["results"]
    after = json.loads(Path(a.despues).read_text(encoding="utf-8"))["results"]
    v11 = {}
    with open(a.v11, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            v11[int(r["cluster_id"])] = (r["concept_level"] or None, r["concept_suppliers"] or None)
    now = {int(c): (lv, n, v) for c, lv, n, v in cs._rows(
        "SELECT cluster_id, concept_level, concept_suppliers, concept_version FROM winners_v2 WHERE build_version = %s",
        [a.build])}
    measured = [c for c, (_, _, v) in now.items() if v == "concepto-v2"]
    pos_b = {int(r["cluster_id"]): i for i, r in enumerate(before, 1)}
    pos_a = {int(r["cluster_id"]): i for i, r in enumerate(after, 1)}
    n = len(after)
    stay = len(set(pos_b) & set(pos_a))
    lines = [f"# Cabeza de `?orden=exito` antes y después de `concepto-v2` (`{a.build}`)", "",
             "Generado por `scripts/analysis/concepto_v2_cabeza.py`.", "",
             f"- Clústeres con `concepto-v2`: **{len(measured):,}**; el resto conserva `concepto-v1.1`.",
             f"- De los {n} primeros siguen **{stay}**; entran {n - stay}, salen {len(set(pos_b) - set(pos_a))}.", ""]

    def dist(ids, getter):
        c = Counter(getter(x) for x in ids)
        return " · ".join(f"{k or 'sin det.'} {c.get(k, 0):,}" for k in LV)

    lines += ["## Niveles", "",
              "| conjunto | v1.1 | ahora |", "|---|---|---|",
              f"| clústeres medidos con v2 ({len(measured):,}) | {dist(measured, lambda c: v11.get(c, (None,))[0])} | "
              f"{dist(measured, lambda c: now[c][0])} |",
              f"| todo `{a.build}` ({len(now):,}) | {dist(list(now), lambda c: v11.get(c, (None,))[0])} | "
              f"{dist(list(now), lambda c: now[c][0])} |", ""]
    trans = Counter((v11.get(c, (None,))[0] or "sin det.", now[c][0] or "sin det.") for c in measured)
    lines += ["Transiciones v1.1 → v2 en los medidos: " + "; ".join(f"{x} → {y}: {k}" for (x, y), k in
                                                                  sorted(trans.items(), key=lambda t: -t[1])), ""]
    lines += [f"## Los {n} primeros después", "",
              "| # | antes | clúster | título | categoría | concepto v1.1 | concepto ahora | éxito |",
              "|---:|---:|---:|---|---|---|---|---:|"]
    for i, r in enumerate(after, 1):
        c = int(r["cluster_id"])
        cc = r.get("concept_competition") or {}
        lv1 = v11.get(c, (None, None))
        lines.append(f"| {i} | {pos_b.get(c, '—')} | {c} | {(r.get('canonical_title') or r.get('title') or '')[:45]} | "
                     f"{r.get('category_primary') or ''} | {lv1[0] or 'sin det.'} {lv1[1] or ''} | "
                     f"{cc.get('level') or 'sin det.'} {cc.get('suppliers') or ''} ({cc.get('version') or ''}) | "
                     f"{round(float((r.get('exito') or {}).get('score') or 0), 1)} |")
    gone = [r for r in before if int(r["cluster_id"]) not in pos_a]
    lines += ["", "## Salen de la cabeza", "", "| antes | clúster | título | concepto v1.1 | concepto ahora |",
              "|---:|---:|---|---|---|"]
    for r in gone:
        c = int(r["cluster_id"])
        lv1 = v11.get(c, (None, None))
        lines.append(f"| {pos_b[c]} | {c} | {(r.get('canonical_title') or r.get('title') or '')[:45]} | "
                     f"{lv1[0] or 'sin det.'} {lv1[1] or ''} | {now[c][0] or 'sin det.'} {now[c][1] or ''} |")
    Path(a.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:12]))


if __name__ == "__main__":
    main()
