"""Efecto de ``marca-v1`` en la vista «todos» de un build (agente-marca, D-561): cuántos clústeres cambian de nivel,
cuántos protegen las guardas de tipo y de uso, y qué nombres suben más niveles. Lee las columnas ``brand_*`` y
``concept_*`` ya escritas en ``winners_v2``. Solo lectura. Escribe una tabla Markdown y un JSON.

Uso: py scripts/exp/brand_level_report.py --build cv2.8 --out docs/evidencia/competencia-marca/cv2.8-niveles
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

ORDER = ("muy_baja", "baja", "media", "alta", "descartable")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.8")
    ap.add_argument("--out", required=True)
    ap.add_argument("--top", type=int, default=60)
    a = ap.parse_args()

    import django

    django.setup()
    from saturation_engine.models import WinnerV2
    from saturation_engine.views.v2.builders import saturation_level, saturation_level_sat

    qs = (WinnerV2.objects.filter(build_version=a.build)
          .only("id", "cluster_id", "gate_passed", "sat_view_m", "n_suppliers", "brand_phrase", "brand_suppliers",
                "brand_version", "brand_breakdown", "concept_breakdown", "concept_level", "concept_suppliers",
                "cluster__canonical_title")
          .select_related("cluster"))
    before, after, moves = Counter(), Counter(), Counter()
    measured = named = 0
    guard = Counter()
    concept_guard = Counter()
    raised_by: dict[str, list] = defaultdict(list)
    buckets = Counter()
    for w in qs.iterator(chunk_size=5000):
        b0, b1 = saturation_level_sat(w), saturation_level(w)
        before[b0] += 1
        after[b1] += 1
        if b0 != b1:
            moves[f"{b0} → {b1}"] += 1
            raised_by[w.brand_phrase or "?"].append((w.brand_suppliers, w.cluster.canonical_title or ""))
        if w.brand_version:
            measured += 1
            bd = w.brand_breakdown or {}
            if w.brand_phrase:
                named += 1
                n = w.brand_suppliers or 0
                buckets["1" if n <= 1 else "2" if n == 2 else "3-4" if n <= 4 else "5-12" if n <= 12 else ">12"] += 1
            low = (w.n_suppliers or 0) <= 2 and b0 in ("muy_baja", "baja")
            if low and bd.get("use_blocked"):
                guard["uso"] += 1
            if low and bd.get("type_blocked"):
                guard["tipo"] += 1
            if low and (bd.get("use_blocked") or bd.get("type_blocked")):
                guard["alguna"] += 1
        cb = w.concept_breakdown or {}
        if cb.get("use_mismatch"):
            concept_guard["uso_distinto"] += 1
            if (w.n_suppliers or 0) <= 2 and b0 in ("muy_baja", "baja"):
                concept_guard["uso_distinto_k_le2_muy_baja_baja"] += 1
    top = sorted(raised_by.items(), key=lambda x: -len(x[1]))[: a.top]
    summ = {
        "build": a.build, "brand_measured": measured, "brand_with_name": named,
        "brand_suppliers": {k: buckets.get(k, 0) for k in ("1", "2", "3-4", "5-12", ">12")},
        "levels_before": {k: before.get(k, 0) for k in ORDER}, "levels_after": {k: after.get(k, 0) for k in ORDER},
        "moves": dict(sorted(moves.items())), "moves_total": sum(moves.values()),
        "protected_low_k": dict(guard), "concept_guard": dict(concept_guard),
        "distinct_phrases_raising": len(raised_by),
    }
    Path(a.out + ".json").write_text(json.dumps({"summary": summ, "top": [
        {"phrase": p, "clusters": len(v), "examples": [{"suppliers": n, "title": t} for n, t in v[:3]]} for p, v in top]},
        ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# marca-v1 en la vista «todos» de `{a.build}`", "", "Generado por `scripts/exp/brand_level_report.py`; "
          "no editado a mano.", "", "```", json.dumps(summ, ensure_ascii=False, indent=1), "```", "",
          f"## Nombres que más niveles suben (top {a.top} de {len(raised_by)})", "",
          "| nombre | clústeres que suben | ejemplos (identidades con el nombre: título) |", "|---|---:|---|"]
    for p, v in top:
        ex = " · ".join(f"{n}: {t[:40]}" for n, t in v[:3]).replace("|", "/")
        md.append(f"| {p} | {len(v)} | {ex} |")
    Path(a.out + ".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
