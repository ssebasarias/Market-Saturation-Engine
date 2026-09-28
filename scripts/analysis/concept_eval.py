"""Validación de ``concepto-v1`` (D-535, agente-concepto) frente a los conteos manuales: el anexo B de research 07
(12 productos de la hoja H-535) y los conteos ciegos de los anotadores (``docs/evidencia/busqueda-concepto/``:
40 clústeres de la cabeza de la lista héroe de ``cv2.7`` + los 12 de la hoja; 26 con un segundo anotador).

Métricas: dentro de ±30 % del manual; dentro del rango del anotador ±30 %; mismo nivel (≤ 3 / 4–6 / 7–12 / > 12);
matriz de niveles y **falsos héroe** (automático ≤ 3 con consenso > 6), el error caro para el dropshipper (H-555).
Solo lectura de la BD (índice del catálogo activo y vectores bge-m3 de título).

    py scripts/analysis/concept_eval.py --tau-sem none,0.80,0.85 --out docs/evidencia/busqueda-concepto/eval-reglas.json
    py scripts/analysis/concept_eval.py --llm terms.json --tau-sem 0.85
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.services.winners_v2 import concept_search as cs  # noqa: E402

EV = Path(__file__).resolve().parents[2] / "docs" / "evidencia" / "busqueda-concepto"
#: Anexo B de research 07: identidades sg-v2 del concepto por expresión regular (cálculo del agente-investigacion-4).
ANNEX_B = {470370: 1, 510720: 15, 552216: 4, 521922: 143, 528077: 1, 531573: 13, 533581: 13, 545487: 32,
           545736: 4, 549110: 1, 555014: 7, 556351: 6}
TOL = 0.30


def within(auto: float, man: float) -> bool:
    return abs(auto - man) <= TOL * man + 1e-9


def in_range(auto: float, rng) -> bool:
    return (1 - TOL) * rng[0] - 1e-9 <= auto <= (1 + TOL) * rng[1] + 1e-9


def members(build: str, ids: list[int]) -> dict[int, list[int]]:
    with connection.cursor() as cur:
        cur.execute("SELECT cluster_id, product_id FROM cluster_membership_v2 WHERE build_version = %s "
                    "AND level = 'PRODUCT' AND cluster_id = ANY(%s)", [build, ids])
        out: dict[int, list[int]] = {}
        for c, p in cur.fetchall():
            out.setdefault(int(c), []).append(int(p))
    return out


def evaluate(sample, idx, vectors, first, second, *, tau, llm) -> tuple[list[dict], dict]:
    rows_of = {int(p): i for i, p in enumerate(idx.pids.tolist())}
    mem = members("cv2.7", [x["cluster_id"] for x in sample])
    out = []
    for x in sample:
        cid = x["cluster_id"]
        own = [rows_of[p] for p in mem.get(cid, []) if p in rows_of]
        titles = [x["canonical_title"] or ""] + [idx.titles[r] for r in own]
        terms = llm.get(str(cid)) if llm else None
        c = cs.concept_from_terms(terms, idx, titles) if terms and terms.get("sustantivo") else \
            cs.derive_concept(titles, idx)
        n = cs.count_concept(c, idx, own, vectors=vectors, tau_sem=tau)
        a1, a2 = first.get(cid), second.get(cid)
        ref = [v["n_identidades"] for v in (a1, a2) if v]
        r = {"cluster_id": cid, "set": x["set"], "title": x["canonical_title"], "kind": c.kind, "method": c.method,
             "queries": c.queries, "auto": n.suppliers, "semantic_added": n.semantic_added,
             "level": cs.concept_level_for(n.suppliers, c), "annex": ANNEX_B.get(cid),
             "a1": a1 and a1["n_identidades"], "a1_range": a1 and a1["rango"], "a1_concept": a1 and a1["concepto"],
             "a2": a2 and a2["n_identidades"], "a2_range": a2 and a2["rango"],
             "consensus": sum(ref) / len(ref) if ref else None}
        out.append(r)
    head = [r for r in out if r["set"] != "hoja-H535"]

    def rate(sel, fn):
        v = [fn(r) for r in sel]
        return {"ok": sum(v), "n": len(v), "pct": round(100 * sum(v) / max(len(v), 1), 1)}

    conf = Counter()
    false_hero = []
    for r in out:
        if r["consensus"] is None:
            continue
        al = r["level"] or "unknown"
        conf[f"{al}|{cs.level_of(round(r['consensus']))}"] += 1
        if al == "low" and r["consensus"] > 6:
            false_hero.append(r["cluster_id"])
    det = [r for r in out if r["level"]]
    m = {
        "annex_b": rate([r for r in out if r["annex"] is not None], lambda r: within(r["auto"], r["annex"])),
        "a1_all": rate([r for r in out if r["a1"] is not None], lambda r: within(r["auto"], r["a1"])),
        "a1_head": rate([r for r in head if r["a1"] is not None], lambda r: within(r["auto"], r["a1"])),
        "a1_range_head": rate([r for r in head if r["a1"] is not None], lambda r: in_range(r["auto"], r["a1_range"])),
        "consensus_head": rate([r for r in head if r["consensus"] is not None],
                               lambda r: within(r["auto"], r["consensus"])),
        "level_head": rate([r for r in head if r["consensus"] is not None],
                           lambda r: (r["level"] or "unknown") == cs.level_of(round(r["consensus"]))),
        "determined": {"n": len(det), "of": len(out)},
        "determined_consensus": rate([r for r in det if r["consensus"] is not None],
                                     lambda r: within(r["auto"], r["consensus"])),
        "a2_vs_a1": rate([r for r in out if r["a1"] is not None and r["a2"] is not None],
                         lambda r: within(r["a2"], r["a1"])),
        "a2_in_a1_range": rate([r for r in out if r["a1"] is not None and r["a2"] is not None],
                               lambda r: in_range(r["a2"], r["a1_range"])),
        "confusion_auto_x_consensus": dict(sorted(conf.items())),
        "false_hero": false_hero,
        "false_saturation": [r["cluster_id"] for r in out if r["level"] == "saturated" and r["consensus"] is not None
                             and r["consensus"] <= 3],
    }
    return out, m


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--tau-sem", default="none", help="lista separada por comas; none = sin recuperación semántica")
    ap.add_argument("--llm", default=None, help="JSON {cluster_id: términos} de concept_llm_terms.py")
    ap.add_argument("--identity-version", default="sg-v2")
    ap.add_argument("--out", default=None)
    ap.add_argument("--rows", action="store_true", help="imprime la tabla por clúster")
    ap.add_argument("--sample", default="muestra.json", help="muestra de docs/evidencia/busqueda-concepto/")
    ap.add_argument("--first", default="1,2,3,4", help="partes del primer anotador")
    ap.add_argument("--second", default="5,6", help="partes del segundo anotador")
    a = ap.parse_args()
    sample = json.loads((EV / a.sample).read_text(encoding="utf-8"))
    for x in sample:
        x.setdefault("set", "cabeza")
    first, second = {}, {}
    p1 = {int(n) for n in a.first.split(",") if n}
    p2 = {int(n) for n in a.second.split(",") if n}
    for f in sorted(glob.glob(str(EV / "anotaciones" / "conteo-part*.json"))):
        n = int(Path(f).stem.replace("conteo-part", ""))
        if n not in p1 | p2:
            continue
        for x in json.loads(Path(f).read_text(encoding="utf-8")):
            (first if n in p1 else second)[int(x["cluster_id"])] = x
    llm = json.loads(Path(a.llm).read_text(encoding="utf-8")) if a.llm else None
    idx = cs.load_index(a.identity_version)
    taus = [None if t.strip() == "none" else float(t) for t in a.tau_sem.split(",")]
    vectors = cs.load_vectors(idx) if any(t is not None for t in taus) else None
    res = {}
    sys.stdout.reconfigure(encoding="utf-8")
    for tau in taus:
        rows, m = evaluate(sample, idx, vectors, first, second, tau=tau, llm=llm)
        key = f"tau_sem={tau}" + (" · llm" if llm else "")
        res[key] = {"metrics": m, "rows": rows}
        print(f"\n== {key}")
        print(json.dumps({k: v for k, v in m.items() if k != "confusion_auto_x_consensus"}, ensure_ascii=False))
        print("niveles (auto|consenso):", json.dumps(m["confusion_auto_x_consensus"], ensure_ascii=False))
        if a.rows:
            for r in rows:
                print(f"{r['cluster_id']} {r['set'][:6]} | {str(r['title'])[:36]:36} | {r['kind']:9} | auto {r['auto']:4} "
                      f"(+{r['semantic_added']}) | anexo {r['annex']} | a1 {r['a1']} {r['a1_range']} | a2 {r['a2']} | "
                      f"{r['queries'][:2]}")
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
