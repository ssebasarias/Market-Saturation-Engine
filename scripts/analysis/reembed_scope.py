"""Alcance de H-566: ¿cuántos embeddings visuales son de una foto que la fila ya no tiene? (agente-reembed, H-570/H-571)

Solo lectura (sesión ``READ ONLY``). Reconstruye con los JSONL archivados por el loader (``raw_data/processed``) qué URL
tenía cada fila de ``product_images`` al vectorizarla y la compara con la de hoy
(``services/embedding_freshness.classify``); añade la señal «URL de hoy repetida en otra posición del producto»
(reordenación, H-365) y cruza con los entregables de un build.

    py scripts/analysis/reembed_scope.py --history-dir ../market-saturation-engine/raw_data/processed \
        --build cv2.8 --json-out docs/evidencia/reembed/alcance.json \
        --sample-out docs/evidencia/reembed/muestra.csv --csv-out <scratch>/veredictos.csv

La muestra (``--sample-out``) es estratificada por veredicto (semilla fija) y es la entrada de
``reembed_sample_check.py`` (re-vectoriza en CPU la foto de hoy y compara el coseno con el embedding guardado).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from saturation_engine.console import utf8_stdio  # noqa: E402

utf8_stdio()
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402

from saturation_engine.services import embedding_freshness as ef  # noqa: E402

SAMPLE_PER_STRATUM = {
    ef.STALE_HISTORY: 30, ef.FRESH_HISTORY: 30, ef.STALE_CHANGED_AFTER: 25, ef.STALE_AMBIGUOUS: 15,
    ef.FRESH_NO_WRITES: 15, ef.UNKNOWN_MISMATCH: 15,
    ef.UNKNOWN_BEFORE_HISTORY + "|dup": 30, ef.UNKNOWN_BEFORE_HISTORY + "|nodup": 40,
    ef.UNKNOWN_NO_HISTORY + "|pos0": 20, ef.UNKNOWN_NO_HISTORY + "|pos>0": 20,
}


def deliverables_affected(cur, build: str, products_by_class: dict[str, set[int]]) -> dict:
    cur.execute("""
        SELECT w.cluster_id, w.rank_v2, m.product_id
        FROM winners_v2 w JOIN cluster_membership_v2 m ON m.cluster_id = w.cluster_id AND m.build_version = w.build_version
        WHERE w.build_version = %s AND w.is_deliverable
    """, (build,))
    members: dict[int, set[int]] = defaultdict(set)
    rank: dict[int, int | None] = {}
    for cid, rk, pid in cur.fetchall():
        members[int(cid)].add(int(pid))
        rank[int(cid)] = rk
    out = {"deliverables": len(members), "member_products": len(set().union(*members.values())) if members else 0}
    for cls, pids in products_by_class.items():
        hit = [cid for cid, ms in members.items() if ms & pids]
        top = lambda n: sum(1 for c in hit if rank[c] is not None and rank[c] <= n)  # noqa: E731
        out[cls] = {"deliverables": len(hit), "top100": top(100), "top1000": top(1000),
                    "member_products": len(set().union(*(members[c] & pids for c in hit))) if hit else 0}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--history-dir", required=True)
    ap.add_argument("--build", default="cv2.8")
    ap.add_argument("--json-out")
    ap.add_argument("--csv-out")
    ap.add_argument("--sample-out")
    ap.add_argument("--seed", type=int, default=566)
    args = ap.parse_args(argv)
    t0 = time.perf_counter()

    files = ef.archived_files(args.history_dir)
    hist = ef.build_url_history(files)
    t_hist = time.perf_counter() - t0
    print(f"historial: {hist.files} archivos, {hist.records:,} registros, {len(hist.changes):,} filas "
          f"(desde {hist.start}) en {t_hist:.0f} s", flush=True)

    with connection.cursor() as cur:
        cur.execute("SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY")
        with_fresh = ef.has_freshness_columns(cur)
        rows = ef.fetch_embedding_rows(cur, with_freshness=with_fresh, only_unmarked=False)
        keys_by_product = ef.product_url_keys(cur)
    print(f"embeddings: {len(rows):,} (columnas 0029: {with_fresh})", flush=True)

    verdicts: dict[int, str] = {}
    strata: dict[int, str] = {}
    n_changes = Counter()
    for r in rows:
        ch = hist.changes.get((r.product_id, r.position))
        v = ef.classify(r, ch, hist.start)
        verdicts[r.image_id] = v
        strata[r.image_id] = ef.stratum(v, r, keys_by_product.get(r.product_id))
        n_changes[len(ch) if ch else 0] += 1

    summary = ef.summarize(verdicts, rows)
    by_stratum = Counter(strata.values())
    epoch = Counter((("antes" if (r.processed_at and hist.start and r.processed_at < hist.start) else "despues"),
                     verdicts[r.image_id].split(":")[0]) for r in rows)
    classes = {"stale": {r.product_id for r in rows if verdicts[r.image_id].startswith("stale")},
               "unknown": {r.product_id for r in rows if verdicts[r.image_id].startswith("unknown")},
               "unknown_before_history_dup": {r.product_id for r in rows
                                              if strata[r.image_id] == ef.UNKNOWN_BEFORE_HISTORY + "|dup"}}
    with connection.cursor() as cur:
        cur.execute("SET TRANSACTION READ ONLY")
        deliv = deliverables_affected(cur, args.build, classes)

    out = {
        "history": {"files": hist.files, "records": hist.records, "rows": len(hist.changes),
                    "start_utc": hist.start.isoformat() if hist.start else None,
                    "changes_per_row": {str(k): v for k, v in sorted(n_changes.items())}},
        "embeddings": len(rows), "freshness_columns": with_fresh,
        "by_verdict": summary, "by_stratum": dict(sorted(by_stratum.items())),
        "by_epoch": {f"{a}|{b}": n for (a, b), n in sorted(epoch.items())},
        "products": {k: len(v) for k, v in classes.items()},
        "build": args.build, "deliverables": deliv,
        "window_s": {"read_before": ef.READ_BEFORE.total_seconds(), "commit_after": ef.COMMIT_AFTER.total_seconds()},
        "seconds": round(time.perf_counter() - t0, 1),
    }
    print(json.dumps(out, ensure_ascii=False, indent=1), flush=True)
    if args.json_out:
        Path(args.json_out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.csv_out:
        with open(args.csv_out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["image_id", "product_id", "position", "verdict", "stratum", "processed_at", "url"])
            for r in rows:
                w.writerow([r.image_id, r.product_id, r.position, verdicts[r.image_id], strata[r.image_id],
                            r.processed_at.isoformat() if r.processed_at else "", r.url])
    if args.sample_out:
        rng = random.Random(args.seed)
        by: dict[str, list] = defaultdict(list)
        for r in rows:
            by[strata[r.image_id]].append(r)
        with open(args.sample_out, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["image_id", "product_id", "position", "verdict", "stratum", "processed_at", "url"])
            for st, n in SAMPLE_PER_STRATUM.items():
                pool = sorted(by.get(st, []), key=lambda r: r.image_id)
                for r in rng.sample(pool, min(n, len(pool))):
                    w.writerow([r.image_id, r.product_id, r.position, verdicts[r.image_id], st,
                                r.processed_at.isoformat() if r.processed_at else "", r.url])
    return 0


if __name__ == "__main__":
    sys.exit(main())
