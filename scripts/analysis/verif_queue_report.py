"""Informe de un lote de la cola ``verif`` (D-320): qué candidatos cubre, qué pares trae y cuánto podría verificar.

    py scripts/analysis/verif_queue_report.py --batch-dir docs/evidencia/etiquetas-claude/batches/b04 \
        --build cv2.5 --top 100 --out docs/evidencia/verif-queue/b04-informe.md

Solo lectura (``SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY``). Lee el ``pairs.json`` del lote y, de la BD, el
estado y la base de verificación de los candidatos de la cabeza (``winners_v2``) y **todos** sus pares ``verif:top``
posibles antes de los topes (``verif_queue.decision_pairs``, sin el kNN de títulos, que es lo lento). Escribe un markdown
con las tablas y un JSON al lado.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.models import WinnerV2  # noqa: E402
from saturation_engine.services.winners_v2 import evidence as ev  # noqa: E402
from saturation_engine.views.v2 import verif_queue as vq  # noqa: E402
from saturation_engine.views.v2.common import OptionalTables, pair_key  # noqa: E402


def _bucket(x, edges, fmt="{:.2f}"):
    if x is None:
        return "sin dato"
    lo = None
    for e in edges:
        if x < e:
            return f"< {fmt.format(e)}" if lo is None else f"{fmt.format(lo)}–{fmt.format(e)}"
        lo = e
    return f"≥ {fmt.format(lo)}"


def _table(title, counter, head=("valor", "pares"), order=None):
    rows = [f"| {head[0]} | {head[1]} |", "|---|---:|"]
    keys = order if order is not None else sorted(counter, key=lambda k: (-counter[k], str(k)))
    rows += [f"| {k} | {counter[k]} |" for k in keys if counter.get(k)]
    return [f"**{title}**", "", *rows, ""]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--batch-dir", type=Path, required=True)
    ap.add_argument("--build", required=True)
    ap.add_argument("--top", type=int, default=100)
    ap.add_argument("--strong-cos", type=float, default=vq.VerifOptions.strong_cos)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args(argv)
    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")

    recs = json.loads((args.batch_dir / "pairs.json").read_text(encoding="utf-8"))
    ot = OptionalTables()
    t0 = time.perf_counter()
    cands, order = vq.head_candidates(args.build, args.top)
    ident = vq.identity_version(args.build, "build")
    members = vq.cluster_members([c["cluster_id"] for c in cands], ident)
    idents, mem_of, sellable = defaultdict(set), defaultdict(set), []
    cluster_of = {}
    for m in members:
        mem_of[m["cluster_id"]].add(m["product_id"])
        if m["sellable"]:
            idents[m["cluster_id"]].add(m["ident"])
            sellable.append(m["product_id"])
            cluster_of[m["product_id"]] = m["cluster_id"]
    t1 = time.perf_counter()
    rows = vq.decision_pairs(ot, args.build, sellable, ident, args.strong_cos)
    t_a = time.perf_counter() - t1
    keys = {pair_key(r["pid_a"], r["pid_b"]) for r in rows}
    labeled = vq.labeled_keys(keys, ("HUMAN", "CLAUDE"))

    in_batch = {pair_key(r["pid_a"], r["pid_b"]): r for r in recs}
    by_cand_batch = defaultdict(Counter)
    for r in recs:
        by_cand_batch[r["context"]["winner_cluster_id"]][r["origin"]] += 1

    # eligible verif:top rows per candidate (before the caps), as the queue sees them
    elig = defaultdict(dict)
    for r in rows:
        cid = cluster_of[r["me"]]
        if r["other"] in mem_of[cid] or r["other_cluster"] == cid or r["other_ident"] in idents[cid]:
            continue
        elig[cid][pair_key(r["pid_a"], r["pid_b"])] = r

    winners = {w.cluster_id: w for w in WinnerV2.objects.filter(cluster_id__in=[c["cluster_id"] for c in cands])}
    status_basis = Counter()
    cover = Counter()
    per_cand = []
    for c in cands:
        cid = c["cluster_id"]
        w = winners.get(cid)
        bd = w.breakdown if w and isinstance(w.breakdown, dict) else {}
        basis = bd.get("verification_basis") or ev.verification_basis(bd.get("pending"))
        status = w.verification_status if w else "?"
        status_basis[f"{status} · {basis}"] += 1
        gray = [k for k, r in elig[cid].items() if r["band"] == "GRAY" and k not in labeled]
        gray_in = [k for k in gray if k in in_batch]
        n_batch = sum(by_cand_batch[cid].values())
        if n_batch == 0:
            kind = "sin pares en el lote"
        elif gray and len(gray_in) == len(gray):
            kind = "todos sus GRAY pendientes en el lote"
        elif gray:
            kind = "algún GRAY pendiente fuera del lote (tope)"
        else:
            kind = "sin GRAY pendientes; pares REJECT/ACCEPT/texto en el lote"
        cover[f"{status} · {kind}"] += 1
        per_cand.append({"rank": c["winner_rank"], "cluster_id": cid, "status": status, "basis": basis,
                         "gray_pending": len(gray), "gray_in_batch": len(gray_in),
                         "verif_top_possible": len([k for k in elig[cid] if k not in labeled]),
                         "verif_top": by_cand_batch[cid].get("verif:top", 0),
                         "verif_text": by_cand_batch[cid].get("verif:text", 0)})

    # signals of the batch pairs
    edges_v = [0.78, 0.85, 0.90, 0.93, 0.953]
    edges_t = [0.80, 0.85, 0.90, 0.95]
    by_origin_visual = defaultdict(Counter)
    by_origin_title = defaultdict(Counter)
    why_reject = Counter()
    text_cos = Counter()
    price = defaultdict(Counter)
    for r in recs:
        s = r.get("signals") or {}
        o = r["origin"]
        by_origin_visual[o][_bucket(s.get("visual_cos"), edges_v, "{:.3f}")] += 1
        tb = s.get("title_cos_bge")
        by_origin_title[o][_bucket(tb, edges_t)] += 1
        pr = s.get("price_ratio")
        price[o][_bucket(pr, [0.25, 0.5, 0.8], "{:.2f}")] += 1
        if o == "verif:top" and r["context"].get("band") == "REJECT":
            v, tm = s.get("visual_cos"), s.get("title_cos_minilm")
            if v is not None and v >= args.strong_cos:
                why_reject["visual ≥ 0.85"] += 1
            elif tm is not None and tm >= args.strong_cos:
                why_reject["título MiniLM ≥ 0.85 (visual < 0.85)"] += 1
            else:
                why_reject["solo título bge ≥ 0.85"] += 1
        if o == "verif:text":
            text_cos[_bucket(tb, edges_t)] += 1
    t_total = time.perf_counter() - t0

    # candidates by pairs
    out = {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"), "build": args.build, "top": args.top,
           "order": order, "identity_version": ident, "n_pairs": len(recs),
           "seconds_decision_pairs": round(t_a, 1), "seconds_total": round(t_total, 1),
           "status_basis": dict(status_basis), "coverage": dict(cover), "why_reject": dict(why_reject),
           "per_candidate": per_cand}
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix(".json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str),
                                             encoding="utf-8")
    L = [f"# Informe del lote `{args.batch_dir.name}` (cola `verif`, build `{args.build}`, top-{args.top})", "",
         f"- Generado: {out['generated_at']} con `py scripts/analysis/verif_queue_report.py --batch-dir "
         f"{args.batch_dir.as_posix()} --build {args.build} --top {args.top} --out {args.out.as_posix()}` (solo lectura).",
         f"- Orden de los candidatos: `{order}`; identidad `{ident}`; pares del lote: {len(recs)}.",
         f"- Tiempo: pares `verif:top` posibles de los {len(sellable)} miembros vendibles en {t_a:.1f} s "
         f"(el kNN de títulos no se repite aquí).", ""]
    L += _table("Estado y base de verificación de los candidatos en el build (antes del lote)", status_basis,
                ("estado · base", "candidatos"))
    L += _table("Qué cubre el lote por candidato", cover, ("estado · cobertura", "candidatos"))
    total_gray = sum(p["gray_pending"] for p in per_cand)
    total_gray_in = sum(p["gray_in_batch"] for p in per_cand)
    possible = sum(p["verif_top_possible"] for p in per_cand)
    L += [f"- Pares GRAY pendientes de otra identidad que tocan a los {len(cands)} candidatos: **{total_gray}**, de "
          f"ellos {total_gray_in} en el lote.",
          f"- Pares `verif:top` posibles antes de los topes (sin etiqueta): {possible}; en el lote: "
          f"{sum(p['verif_top'] for p in per_cand)}.", ""]
    L += _table("REJECT de `verif:top`: por qué entraron", why_reject, ("criterio", "pares"))
    order_v = ["< 0.780", "0.780–0.850", "0.850–0.900", "0.900–0.930", "0.930–0.953", "≥ 0.953", "sin dato"]
    for o in sorted(by_origin_visual):
        L += _table(f"`{o}`: coseno visual", by_origin_visual[o], ("visual", "pares"), order_v)
    order_t = ["< 0.80", "0.80–0.85", "0.85–0.90", "0.90–0.95", "≥ 0.95", "sin dato"]
    for o in sorted(by_origin_title):
        L += _table(f"`{o}`: coseno de título bge", by_origin_title[o], ("título bge", "pares"), order_t)
    order_p = ["< 0.25", "0.25–0.50", "0.50–0.80", "≥ 0.80", "sin dato"]
    for o in sorted(price):
        L += _table(f"`{o}`: cociente de precios (mín/máx)", price[o], ("cociente", "pares"), order_p)
    L += ["## Por candidato", "",
          "| rango | clúster | estado | base | GRAY pendientes | en el lote | `verif:top` posibles | `verif:top` | `verif:text` |",
          "|---:|---:|---|---|---:|---:|---:|---:|---:|"]
    L += [f"| {p['rank']} | {p['cluster_id']} | {p['status']} | {p['basis']} | {p['gray_pending']} | "
          f"{p['gray_in_batch']} | {p['verif_top_possible']} | {p['verif_top']} | {p['verif_text']} |" for p in per_cand]
    args.out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"informe → {args.out} ({t_total:.1f} s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
