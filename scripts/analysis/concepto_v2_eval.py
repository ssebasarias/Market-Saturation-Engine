"""``concepto-v1.1`` frente a ``concepto-v2`` en el conjunto de verdad de las sondas de Dropi (agente-concepto-v2,
H-705…). Lee ``docs/evidencia/concepto-v2/verdad.json`` (etiquetas a mano del orquestador sobre sondas reales, sin
usar ``concept_level``), mide v2 en el clúster de ``--build`` de cada producto y escribe la tabla caso por caso.
Solo lectura de la BD; las respuestas del LLM se guardan en ``--llm-cache`` (re-ejecutar no vuelve a llamar).

    py scripts/analysis/concepto_v2_eval.py --build cv2.9 --llm-cache docs/evidencia/concepto-v2/llm-cache.json \
        --out docs/evidencia/concepto-v2/eval-verdad.md --json-out docs/evidencia/concepto-v2/eval-verdad.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from saturation_engine.services.winners_v2 import concept_search as cs  # noqa: E402
from saturation_engine.services.winners_v2 import concept_v2 as cv  # noqa: E402
from saturation_engine.services.winners_v2 import type_competition as tc  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FULL = ("high", "saturated")


class CachedLLM:
    """LLM calls memoised by (model, prompt, schema) in a JSON file."""

    def __init__(self, path: Path | None, model: str):
        self.path, self.model = path, model
        self.data = json.loads(path.read_text(encoding="utf-8")) if path and path.exists() else {}
        self.fn = None
        self.calls = 0

    def __call__(self, prompt, schema, system, think=False):
        parts = [self.model, system, prompt, schema] + (["think"] if think else [])
        key = hashlib.sha1(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()
        if key in self.data:
            return self.data[key]["data"], {"latency_s": self.data[key].get("latency_s"), "cached": True}
        if self.fn is None:
            self.fn = cv.ollama_fn(self.model)
        data, tm = self.fn(prompt, schema, system, think=think)
        self.calls += 1
        self.data[key] = {"data": data, "latency_s": tm.get("latency_s")}
        if self.path:
            self.path.write_text(json.dumps(self.data, ensure_ascii=False), encoding="utf-8")
        return data, tm


def cluster_inputs(build: str, pids: list[int], idx: cs.SearchIndex) -> dict[int, dict]:
    """product_id → its cluster, member rows of the index, titles (canonical, representative, members) and category."""
    rows = cs._rows("""SELECT m.product_id, m.cluster_id, c.canonical_title, rp.title, c.category_primary,
                              array_agg(m2.product_id)
                       FROM cluster_membership_v2 m
                       JOIN clusters_v2 c ON c.cluster_id = m.cluster_id
                       LEFT JOIN products rp ON rp.product_id = c.representative_product_id
                       JOIN cluster_membership_v2 m2 ON m2.cluster_id = m.cluster_id AND m2.build_version = m.build_version
                       WHERE m.build_version = %s AND m.level = 'PRODUCT' AND m.product_id = ANY(%s)
                       GROUP BY 1, 2, 3, 4, 5""", [build, pids])
    import numpy as np

    out = {}
    for pid, cid, ct, rt, cat, members in rows:
        pos = np.searchsorted(idx.pids, sorted(members))
        own = [int(p) for p, m in zip(pos, sorted(members)) if p < len(idx.pids) and idx.pids[p] == m]
        titles = [t for t in (ct, rt) if t] + [idx.listing_title(r) for r in own if idx.listing_title(r)]
        out[int(pid)] = {"cluster_id": int(cid), "own": own, "titles": titles, "category": cat}
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", default="cv2.9")
    ap.add_argument("--truth", default=str(ROOT / "docs/evidencia/concepto-v2/verdad.json"))
    ap.add_argument("--model", default=cv.CONCEPT_V2["model"])
    ap.add_argument("--llm-cache", default=None)
    ap.add_argument("--out", default=None)
    ap.add_argument("--json-out", default=None)
    ap.add_argument("--rerender", default=None, help="solo reescribe --out desde este JSON de una corrida anterior")
    ap.add_argument("--cfg", action="append", default=[], help="clave=valor sobre CONCEPT_V2 (JSON o texto)")
    a = ap.parse_args()
    if a.rerender:  # only rewrite --out from an earlier --json-out
        d = json.loads(Path(a.rerender).read_text(encoding="utf-8"))
        for x in d["cases"]:
            if isinstance(x.get("v1_queries"), str):  # jsonb by a raw cursor arrives as text (H-614)
                x["v1_queries"] = json.loads(x["v1_queries"])
        Path(a.rerender).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        write_md(d["cases"], d["summary"], d["summary"]["build"], a.out)
        return
    cfg = dict(cv.CONCEPT_V2)
    for kv in a.cfg:
        k, v = kv.split("=", 1)
        try:
            cfg[k] = json.loads(v)
        except json.JSONDecodeError:
            cfg[k] = v
    truth = json.loads(Path(a.truth).read_text(encoding="utf-8"))["casos"]
    t0 = time.monotonic()
    idx = cs.load_index(tc.default_identity_version(a.build))
    vec = cs.load_vectors(idx)
    print(f"índice y vectores: {len(idx):,} ({time.monotonic() - t0:.0f} s)", flush=True)
    inputs = cluster_inputs(a.build, [c["pid"] for c in truth], idx)
    v1 = {int(c): (lv, n, json.loads(q) if isinstance(q, str) else q) for c, lv, n, q in cs._rows(
        "SELECT cluster_id, concept_level, concept_suppliers, concept_queries FROM winners_v2 WHERE build_version = %s "
        "AND cluster_id = ANY(%s)", [a.build, [v["cluster_id"] for v in inputs.values()]])}
    llm = CachedLLM(Path(a.llm_cache) if a.llm_cache else None, a.model)
    res = []
    for c in truth:
        inp = inputs.get(c["pid"])
        if inp is None:
            res.append({**c, "missing": True})
            continue
        r = cv.measure_cluster(inp["titles"], inp["category"], inp["own"], idx, vec, llm, cfg)
        lv1, n1, q1 = v1.get(inp["cluster_id"], (None, None, None))
        cands = []
        if r:
            bd = r["breakdown"]
        res.append({**c, "cluster_id": inp["cluster_id"], "title": inp["titles"][0] if inp["titles"] else "",
                    "v1_level": lv1, "v1_n": n1, "v1_queries": q1,
                    "v2_level": r["level"] if r else None, "v2_n": r["suppliers"] if r else None,
                    "v2_queries": r["queries"] if r else None, "v2_breakdown": r["breakdown"] if r else None,
                    "v2s_n": r["breakdown"]["same_suppliers"] if r else None,
                    "v2s_level": cs.level_of(r["breakdown"]["same_suppliers"]) if r else None})
        print(f"{c['label']:9} {c['pid']:>8} v1 {lv1}/{n1}  v2 {res[-1]['v2_level']}/{res[-1]['v2_n']} "
              f"mismo {res[-1]['v2s_level']}/{res[-1]['v2s_n']} "
              f"{(r or {}).get('queries')}", flush=True)
    # titles of accepted / rejected examples for reading
    ex = [e["product_id"] for x in res if x.get("v2_breakdown") for e in
          x["v2_breakdown"]["examples"] + x["v2_breakdown"]["rejected_examples"]]
    tit = cs.example_titles(ex)
    for x in res:
        bd = x.get("v2_breakdown")
        if bd:
            for e in bd["examples"] + bd["rejected_examples"]:
                e["title"] = tit.get(e["product_id"])

    def score(key):
        pos = [x for x in res if x["label"] == "lleno"]
        neg = [x for x in res if x["label"] == "poco"]
        return {"lleno_high_sat": sum(1 for x in pos if x.get(key) in FULL), "n_lleno": len(pos),
                "poco_low_mid": sum(1 for x in neg if x.get(key) not in FULL), "n_poco": len(neg)}

    summary = {"build": a.build, "model": a.model, "cfg_overrides": a.cfg, "llm_calls": llm.calls, "v1.1": score("v1_level"),
               "v2": score("v2_level"), "v2_mismo": score("v2s_level"), "timing_s": round(time.monotonic() - t0, 1)}
    print(json.dumps(summary, ensure_ascii=False))
    if a.json_out:
        Path(a.json_out).write_text(json.dumps({"summary": summary, "cases": res}, ensure_ascii=False, indent=1),
                                    encoding="utf-8")
    if a.out:
        write_md(res, summary, a.build, a.out)


def write_md(res: list, summary: dict, build: str, out: str) -> None:
    if True:
        lines = [f"# concepto-v1.1 frente a concepto-v2 en el conjunto de verdad (`{build}`)", "",
                 "Generado por `scripts/analysis/concepto_v2_eval.py`. «lleno» = ≥ 5 identidades venden la misma "
                 "función según la sonda de Dropi; acierto en «lleno» = `high` o `saturated`; acierto en «poco» = "
                 "`low`, `mid` o sin determinar.", "",
                 f"- v1.1: llenos detectados **{summary['v1.1']['lleno_high_sat']}/{summary['v1.1']['n_lleno']}**, "
                 f"fuertes conservados **{summary['v1.1']['poco_low_mid']}/{summary['v1.1']['n_poco']}**",
                 f"- v2: llenos detectados **{summary['v2']['lleno_high_sat']}/{summary['v2']['n_lleno']}**, "
                 f"fuertes conservados **{summary['v2']['poco_low_mid']}/{summary['v2']['n_poco']}**", "",
                 "| etiqueta | fuente | pid | clúster | producto | v1.1 (búsqueda) | v2 | búsquedas v2 | aceptados (ejemplos) |",
                 "|---|---|---:|---:|---|---|---|---|---|"]
        for x in res:
            bd = x.get("v2_breakdown") or {}
            exs = "; ".join((e.get("title") or "")[:40] for e in bd.get("examples", [])[:3])
            lines.append(f"| {x['label']} | {x['src']} | {x['pid']} | {x.get('cluster_id', '')} | {x['nota']} | "
                         f"{x.get('v1_level') or 'sin det.'} {x.get('v1_n')} («{', '.join(x.get('v1_queries') or [])}») | "
                         f"**{x.get('v2_level') or 'sin det.'} {x.get('v2_n')}** | {', '.join(x.get('v2_queries') or [])} | "
                         f"{exs} |")
        Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
