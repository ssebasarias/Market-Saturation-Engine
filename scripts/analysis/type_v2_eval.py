"""Precisión y recobrado de ``tipo-v1`` y ``tipo-v2`` sobre la muestra etiquetada a mano (agente-catalogo-2).

    py scripts/analysis/type_v2_eval.py --build cv2.8 \
        --sample docs/evidencia/catalogo-2/muestra.json --labels docs/evidencia/catalogo-2/etiquetas-muestra.csv \
        --out docs/evidencia/catalogo-2/evaluacion.json

Clases: H (héroe), V (variedad / catálogo), I (insumo o repuesto B2B). Predicción de ``tipo-v1``: ``catalog`` → V, lo
demás (``hero`` o sin medir) → H (sale en la vista de héroes). Predicción de ``tipo-v2``: ``catalog`` → V, ``insumo``
→ I, lo demás → H. «Fuera de héroes» = V ∪ I (lo que la vista por defecto no muestra). Solo lectura: ``tipo-v2`` se
calcula en memoria con el código del checkout (no lee lo escrito en la BD), así que sirve antes y después de aplicarlo.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

OUT = {"V", "I"}


def metrics(truth: list[str], pred: list[str]) -> dict:
    n = len(truth)
    conf = Counter(zip(truth, pred))

    def pr(pos: set[str]) -> dict:
        tp = sum(1 for t, p in zip(truth, pred) if t in pos and p in pos)
        pp = sum(1 for p in pred if p in pos)
        ap = sum(1 for t in truth if t in pos)
        return {"tp": tp, "predichos": pp, "reales": ap,
                "precision": round(tp / pp, 3) if pp else None, "recobrado": round(tp / ap, 3) if ap else None}

    heroes = [p for t, p in zip(truth, pred) if t == "H"]
    return {"n": n, "exactitud": round(sum(1 for t, p in zip(truth, pred) if t == p) / n, 3) if n else None,
            "fuera_de_heroes": pr(OUT), "variedad": pr({"V"}), "insumo": pr({"I"}),
            "heroes_conservados": {"n": len(heroes), "como_heroe": sum(1 for p in heroes if p == "H")},
            "confusion": {f"{t}→{p}": c for (t, p), c in sorted(conf.items())}}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.8")
    ap.add_argument("--sample", default=str(ROOT / "docs/evidencia/catalogo-2/muestra.json"))
    ap.add_argument("--labels", default=str(ROOT / "docs/evidencia/catalogo-2/etiquetas-muestra.csv"))
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    import django

    django.setup()
    from saturation_engine.services.winners_v2 import variety as tv2

    with open(a.sample, encoding="utf-8") as fh:
        sample = json.load(fh)
    with open(a.labels, encoding="utf-8") as fh:
        labels = {int(r["idx"]): r for r in csv.DictReader(fh)}
    runs = {"tipo-v2": tv2.measure(a.build, tv2.TYPE_V2),
            "tipo-v2 sin repuestos de vehículo": tv2.measure(a.build, {**tv2.TYPE_V2, "vehicle_parts": False})}
    rows = []
    for i, it in enumerate(sample):
        lab = labels[i]
        cid = int(it["cluster_id"])
        base = runs["tipo-v2"]
        k1 = base.v1.get(cid, (None,))[0]
        row = {"idx": i, "cluster_id": cid, "source": it["source"], "categoria": it.get("categoria"),
               "title": it["title"], "etiqueta": lab["etiqueta"], "dudoso": bool(lab.get("dudoso")),
               "nota": lab.get("nota"), "tipo-v1": "V" if k1 == "catalog" else "H", "v1_kind": k1}
        for name, run in runs.items():
            dec = run.decisions.get(cid)
            kind = tv2.final_kind(dec, k1) if dec else k1
            row[name] = {"catalog": "V", "insumo": "I"}.get(kind, "H")
            if name == "tipo-v2" and dec:
                row["regla"] = dec.rule
                row["grupo"] = dec.group_label
        rows.append(row)
    systems = ["tipo-v1", *runs]
    plan = [r for r in rows if r["source"] == "plan-cabeza"]
    rand = [r for r in rows if r["source"] != "plan-cabeza"]
    sure = [r for r in rows if not r["dudoso"]]
    subsets = {f"todo ({len(rows)})": rows, **({f"plan-cabeza ({len(plan)})": plan} if plan else {}),
               f"azar por categoría ({len(rand)})": rand, f"sin dudosos ({len(sure)})": sure}
    res = {name: {s: metrics([r["etiqueta"] for r in sub], [r[s] for r in sub]) for s in systems}
           for name, sub in subsets.items()}
    for name, by in res.items():
        print(f"\n## {name}")
        print(f"{'sistema':<36} {'fuera P':>8} {'fuera R':>8} {'V P':>6} {'V R':>6} {'I P':>6} {'I R':>6} "
              f"{'héroes ok':>10} {'exact.':>7}")
        for s, m in by.items():
            f, v, ii, h = m["fuera_de_heroes"], m["variedad"], m["insumo"], m["heroes_conservados"]
            print(f"{s:<36} {f['precision']!s:>8} {f['recobrado']!s:>8} {v['precision']!s:>6} {v['recobrado']!s:>6} "
                  f"{ii['precision']!s:>6} {ii['recobrado']!s:>6} {h['como_heroe']:>4}/{h['n']:<5} {m['exactitud']!s:>7}")
    print("\n## errores de tipo-v2 (etiqueta ≠ predicción)")
    for r in rows:
        if r["etiqueta"] != r["tipo-v2"]:
            print(f"  {r['idx']:>3} {r['etiqueta']}→{r['tipo-v2']} (v1 {r['tipo-v1']}) {r['regla']:<9} "
                  f"{(r['title'] or '')[:50]:<50} {'(dudoso)' if r['dudoso'] else ''} {r.get('grupo') or ''}")
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump({"build": a.build, "metrics": res, "rows": rows}, fh, ensure_ascii=False, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
