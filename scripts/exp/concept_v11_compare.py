"""``concepto-v1`` → ``concepto-v1.1`` en un build (agente-marca, D-562): cambios de nivel del concepto, conceptos con
«uso distinto» y los casos del dueño. Compara un volcado previo de las columnas ``concept_*`` (JSON
``{cluster_id: [suppliers, level, version, queries]}``, exportado antes de reescribir) con lo que hay ahora en
``winners_v2``. Solo lectura. Escribe Markdown y JSON.

Uso: py scripts/exp/concept_v11_compare.py --build cv2.8 --before antes.json --out docs/evidencia/competencia-marca/concepto-v1.1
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

CASES = {1941117: "Bolsa agua térmica cólicos peluche", 1992320: "Bolsa térmica cólicos peluche",
         2146201: "Bolsa térmica cólicos peluche Stitch", 2147882: "Peluche Stitch bolsa agua caliente cólicos",
         1891878: "Faja piernas hinchadas Vitality", 2023726: "DermaMag", 1871450: "Vaso snack dúo",
         1944096: "Filtro silencioso acuario"}
LEVELS = ("low", "mid", "high", "saturated", None)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.8")
    ap.add_argument("--before", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    import django

    django.setup()
    from saturation_engine.models import ClusterMembershipV2, WinnerV2
    from saturation_engine.views.v2.builders import saturation_level_sat

    before = {int(k): v for k, v in json.load(open(a.before, encoding="utf-8")).items()}
    trans = Counter()
    mism = Counter()
    n_after = 0
    for w in (WinnerV2.objects.filter(build_version=a.build)
              .only("cluster_id", "gate_passed", "sat_view_m", "n_suppliers", "concept_level", "concept_version",
                    "concept_breakdown").iterator(chunk_size=5000)):
        if w.concept_version:
            n_after += 1
        b = before.get(w.cluster_id)
        if b is not None or w.concept_version:
            trans[(b[1] if b else "no medido", w.concept_level if w.concept_version else "no medido")] += 1
        bd = w.concept_breakdown or {}
        if bd.get("use_mismatch"):
            lv = saturation_level_sat(w)
            mism["total"] += 1
            mism[f"nivel {lv}"] += 1
            if (w.n_suppliers or 0) <= 2 and lv in ("muy_baja", "baja"):
                mism["k<=2 en muy_baja/baja"] += 1
            if w.concept_level in ("high", "saturated"):
                mism["concepto 7-12 o >12"] += 1
    cases = []
    for pid, name in CASES.items():
        m = ClusterMembershipV2.objects.filter(build_version=a.build, product_id=pid, level="PRODUCT").first()
        w = WinnerV2.objects.filter(cluster_id=m.cluster_id).first() if m else None
        b = before.get(m.cluster_id) if m else None
        bd = (w.concept_breakdown or {}) if w else {}
        cases.append({"product_id": pid, "caso": name, "antes": b and [b[0], b[1], b[3]],
                      "ahora": w and w.concept_version and [w.concept_suppliers, w.concept_level, w.concept_queries],
                      "uso": bd.get("use_needed"), "uso_identidades": bd.get("use_suppliers"),
                      "uso_distinto": bd.get("use_mismatch")})
    summ = {"build": a.build, "medidos_antes": len(before), "medidos_ahora": n_after,
            "transiciones": {f"{x} → {y}": n for (x, y), n in sorted(trans.items(), key=lambda t: -t[1])},
            "uso_distinto": dict(mism)}
    Path(a.out + ".json").write_text(json.dumps({"summary": summ, "cases": cases}, ensure_ascii=False, indent=1,
                                                default=str), encoding="utf-8")
    md = [f"# concepto-v1 → concepto-v1.1 en `{a.build}`", "", "Generado por `scripts/exp/concept_v11_compare.py`; "
          "no editado a mano.", "", "```", json.dumps(summ, ensure_ascii=False, indent=1), "```", "",
          "| product | caso | antes (identidades, nivel, búsquedas) | ahora | uso pedido | identidades con el uso | "
          "uso distinto |", "|---:|---|---|---|---|---:|---|"]
    for c in cases:
        md.append(f"| {c['product_id']} | {c['caso']} | {c['antes'] or '—'} | {c['ahora'] or '—'} | "
                  f"{c['uso'] or '—'} | {c['uso_identidades'] if c['uso_identidades'] is not None else '—'} | "
                  f"{'sí' if c['uso_distinto'] else 'no'} |")
    Path(a.out + ".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(summ, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
