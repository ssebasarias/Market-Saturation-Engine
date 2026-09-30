"""Informe de ``tipo-v2`` (agente-catalogo-2): decisiones por ganador de un build, sin escribir en la BD.

    py scripts/analysis/type_v2_report.py --build cv2.8 --out decisiones.jsonl
    py scripts/analysis/type_v2_report.py --build cv2.8 --out decisiones.jsonl --clusters 706633,694345

Escribe una línea JSON por ganador (clúster, título, categoría, entregable, vista, tipo-v1, tipo-v2, regla y detalle)
y un resumen por regla y palabra en la salida estándar. Solo lectura.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.8")
    ap.add_argument("--out", required=True)
    ap.add_argument("--clusters", default=None, help="solo imprime estos clústeres (coma)")
    a = ap.parse_args()

    import django

    django.setup()
    from saturation_engine.services.winners_v2 import variety as tv2

    run = tv2.measure(a.build, tv2.TYPE_V2, progress=lambda m: print(" ", m, file=sys.stderr))
    meta = {int(c): (t, cat, g, v) for c, t, cat, g, v in tv2._rows(
        "SELECT w.cluster_id, c.canonical_title, c.category_primary, w.gate_passed, w.sat_view_m FROM winners_v2 w "
        "JOIN clusters_v2 c ON c.cluster_id = w.cluster_id WHERE w.build_version = %s", [a.build])}
    want = {int(x) for x in a.clusters.split(",")} if a.clusters else None
    by_rule: Counter = Counter()
    by_word: Counter = Counter()
    with open(a.out, "w", encoding="utf-8") as fh:
        for cid, dec in sorted(run.decisions.items()):
            t, cat, gate, view = meta.get(cid, (None, None, None, None))
            k1 = run.v1[cid][0]
            row = {"cluster_id": cid, "title": t, "categoria": cat, "gate": gate, "view_m": view, "v1": k1,
                   "v2": tv2.final_kind(dec, k1), "rule": dec.rule, "group": dec.group_label, "detail": dec.detail}
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            if gate:
                by_rule[(dec.rule, k1, row["v2"])] += 1
                for w in dec.detail.get("use", []) + dec.detail.get("forms", []):
                    by_word[(dec.rule, w)] += 1
                if dec.rule == "insumo":
                    by_word[("insumo", dec.detail.get("class"))] += 1
            if want and cid in want:
                print(json.dumps(row, ensure_ascii=False))
    print("\n# entregables por regla (v1 → v2)")
    for (r, k1, k2), n in by_rule.most_common():
        print(f"{n:>7,}  {r:<10} {k1} → {k2}")
    print("\n# palabras que deciden (entregables)")
    for (r, w), n in by_word.most_common(60):
        print(f"{n:>7,}  {r:<10} {w}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
