"""Mide ``tipo-v2.1`` (insumo «oficio») sobre un build en dry-run (agente-insumos-2, 5 oct 2026, H-670).

Corre ``variety.measure`` con la configuración de ``tipo-v2.1``, compara con el ``type_kind`` guardado en
``winners_v2`` (``tipo-v2``) y escribe un JSON con los entregables que pasan a insumo (cuenta por categoría, los 12
primeros de la categoría antes y después, 20 ejemplos al azar). No escribe en la BD.

    py scripts/analysis/insumos2_medir.py --build cv2.9 --out docs/evidencia/insumos-2/medicion-cv2.9.json
"""
from __future__ import annotations

import argparse
import json
import os
import random
import sys
from collections import Counter

sys.path.insert(0, os.getcwd())
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
import django  # noqa: E402

django.setup()
from django.test import Client  # noqa: E402

from saturation_engine.services.winners_v2 import type_competition as tc  # noqa: E402
from saturation_engine.services.winners_v2 import variety as tv2  # noqa: E402


def head(client, build, cat, n=300):
    """Cluster ids and titles of the default view (scope=todos, exclude_catalog, deliverable) of a category."""
    params = {"scope": "todos", "exclude_catalog": 1, "deliverable": 1, "build": build, "page_size": n}
    if cat:
        params["categoria"] = cat
    d = client.get("/api/v2/winners/", params).json()
    return [(r["cluster_id"], r.get("title") or r.get("canonical_title"), r.get("category")) for r in d["results"]]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.9")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=20261005)
    a = ap.parse_args()
    run = tv2.measure(a.build, dict(tv2.TYPE_V21), identity_version="auto", progress=print)
    rows = tc._rows("""SELECT w.cluster_id, c.canonical_title, c.category_primary, w.type_kind, w.gate_passed
                       FROM winners_v2 w JOIN clusters_v2 c ON c.cluster_id = w.cluster_id
                       WHERE w.build_version = %s""", [a.build])
    new_insumo, per_cat, per_class, examples = {}, Counter(), Counter(), []
    for cid, title, cat, kind, gate in rows:
        dec = run.decisions.get(cid)
        if dec is None or dec.kind != tv2.KIND_INSUMO or kind == "insumo":
            continue
        if dec.detail.get("class") != "oficio":
            continue
        new_insumo[cid] = (title, cat, kind, gate, dec.detail.get("reason"))
        if gate and kind != "catalog":  # entregable de la vista por defecto
            per_cat[cat] += 1
            examples.append((cid, title, cat, dec.detail.get("reason")))
        per_class["oficio"] += 1
    base = Counter(c for _i, _t, c, k, g in rows if g and k not in ("catalog", "insumo"))
    rnd = random.Random(a.seed)
    sample = rnd.sample(examples, min(20, len(examples)))
    client = Client(HTTP_HOST="localhost")
    heads = {}
    for cat in ("Herramientas", "Ferretería y Cacharro", None):
        h = head(client, a.build, cat)
        before = h[:12]
        after = [x for x in h if x[0] not in new_insumo][:12]
        heads[cat or "global"] = {"antes": before, "despues": after,
                                   "salen_de_los_12": [x for x in before if x[0] in new_insumo]}
    out = {"build": a.build, "config": tv2.TYPE_V21, "clusters_nuevos_insumo_oficio": len(new_insumo),
           "entregables_vista_por_defecto_que_cambian": sum(per_cat.values()),
           "por_categoria": {k: {"cambian": v, "entregables_antes": base.get(k, 0),
                                  "pct": round(100 * v / max(base.get(k, 1), 1), 1)} for k, v in per_cat.most_common()},
           "heads": heads, "muestra_20": sample,
           "razones": Counter(v[4] for v in new_insumo.values()).most_common(40)}
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1, default=str)
    print(json.dumps({k: out[k] for k in ("clusters_nuevos_insumo_oficio", "entregables_vista_por_defecto_que_cambian",
                                           "por_categoria")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
